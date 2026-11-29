"""
Interview WebSocket Manager — Ultra-low-latency conversational orchestrator.
Delivers real-time streaming dialogue, per-turn private answer evaluation, adaptive probing,
guardrail-sanitized Edge-TTS voice pipelining, and accuracy-grounded 360-degree scorecards.
"""
import json
import asyncio
from datetime import datetime, timezone
import time as _time
from typing import Optional, Dict, Any, List
from loguru import logger
from fastapi import WebSocket, WebSocketDisconnect
from starlette.websockets import WebSocketState

from app.core.rate_limit import check_daily_limit, increment_usage
from app.core.activity import log_activity
from app.core.interview.session import (
    _get_user_from_token,
    build_compressed_resume_summary,
    _extract_interview_score,
    active_sessions,
    _purge_stale_sessions,
)
from app.core.interview.prompts import (
    _build_interview_system_prompt,
    _build_feedback_system_prompt,
    get_interview_phase_spec,
)
from app.core.interview.llm import (
    _stream_llm_response,
    _generate_feedback_non_stream,
    _generate_json_non_stream,
)
from app.core.interview.constants import INTERVIEW_MODES
from app.core.interview.evaluator import evaluate_answer
from app.core.interview.memory import reset_profile, update_candidate_profile
from app.core.interview.schemas import PhaseScore
from app.core.interview.state import (
    build_evaluation_guidance,
    build_hint_instruction,
    build_followup_instruction,
)
from app.core.interview.guardrails import (
    strip_markdown,
    validate_clean_spoken_turn,
)
from app.core.interview.feedback import (
    build_structured_feedback_prompt,
    parse_feedback_report,
    render_feedback_markdown,
    combine_final_score,
    verdict_from_score,
)


# ── Safe WebSocket Transmission Helpers ─────────────────────────────────────

async def _safe_send_json(ws: WebSocket, payload: dict) -> bool:
    """Send JSON payload safely, return False if client disconnected."""
    try:
        if ws.client_state != WebSocketState.CONNECTED:
            return False
        await ws.send_json(payload)
        return True
    except Exception as e:
        logger.warning(f"WS send failed (client gone): {type(e).__name__}")
        return False


async def _safe_send_text(ws: WebSocket, text: str) -> bool:
    """Send raw text safely, return False if client disconnected."""
    try:
        if ws.client_state != WebSocketState.CONNECTED:
            return False
        await ws.send_text(text)
        return True
    except Exception:
        return False


async def _safe_close(ws: WebSocket, code: int = 1000) -> None:
    """Close WebSocket connection safely."""
    try:
        if ws.client_state == WebSocketState.CONNECTED:
            await ws.close(code=code)
    except Exception:
        pass


# ── Database Operations ─────────────────────────────────────────────────────

def load_initial_interview_data(session_id: str, current_user_id: str, current_user_name: str, role: str, type: str):
    from app.core.database import SessionLocal
    from app.models.models import InterviewSession, Resume
    db = SessionLocal()
    try:
        session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
        if not session:
            try:
                check_daily_limit(current_user_id, "interview")
            except Exception as e:
                from fastapi import HTTPException
                detail = e.detail if isinstance(e, HTTPException) else str(e)
                return {"error": "limit_exceeded", "message": detail}
            session = InterviewSession(id=session_id, user_id=current_user_id, target_role=role)
            db.add(session)
            db.commit()
            db.refresh(session)
        elif session.user_id != current_user_id:
            return {"error": "unauthorized", "message": "This interview session does not belong to you."}

        chat_history = session.chat_history or []

        latest_resume = db.query(Resume).filter(
            Resume.user_id == current_user_id
        ).order_by(Resume.uploaded_at.desc()).first()

        candidate_name = current_user_name
        if latest_resume:
            if latest_resume.parsed_content and isinstance(latest_resume.parsed_content, dict):
                extracted_name = latest_resume.parsed_content.get("name") or latest_resume.parsed_content.get("candidate_name")
                if extracted_name and isinstance(extracted_name, str) and len(extracted_name.strip()) > 1:
                    candidate_name = extracted_name.strip()

        resume_summary = None
        if latest_resume:
            class DummyUser:
                def __init__(self, name):
                    self.name = name
            dummy_user = DummyUser(current_user_name)
            resume_summary = build_compressed_resume_summary(latest_resume, dummy_user, candidate_name=candidate_name)

        return chat_history, candidate_name, resume_summary
    finally:
        db.close()


def update_session_state(session_id: str, chat_history: list = None, status: str = None, completed_at=None, score: float = None):
    from app.core.database import SessionLocal
    from app.models.models import InterviewSession
    db = SessionLocal()
    try:
        session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
        if session:
            if chat_history is not None:
                session.chat_history = chat_history
            if status is not None:
                session.status = status
            if completed_at is not None:
                session.completed_at = completed_at
            if score is not None:
                session.score = score
            db.commit()
    finally:
        db.close()


def log_interview_start(current_user_id: str, role: str):
    from app.core.database import SessionLocal
    db = SessionLocal()
    try:
        log_activity(db, current_user_id, f"Started Mock Interview for {role}", "interview")
    finally:
        db.close()


# ── Context Assembly Helpers ────────────────────────────────────────────────

def _build_llm_messages(history: list, max_turns: int = 12) -> list:
    """Build recent chat history for the interviewer LLM context."""
    selected_history = [m for m in history if m.get("role") in ("interviewer", "candidate")]
    if len(selected_history) > max_turns:
        selected_history = selected_history[:2] + selected_history[-(max_turns - 2):]

    llm_messages = []
    for msg in selected_history:
        if msg.get("content"):
            r = "assistant" if msg["role"] == "interviewer" else "user"
            llm_messages.append({"role": r, "content": msg["content"]})
    return llm_messages


def _last_interviewer_question(history: list) -> str:
    """Return the most recent interviewer prompt/question from session history."""
    for msg in reversed(history):
        if msg.get("role") == "interviewer" and msg.get("type") in ("question", "first_question", None):
            content = msg.get("content", "")
            if content:
                return content
    return ""


def _record_phase_evaluation(
    session_data: dict,
    phase_num: int,
    phase_title: str,
    question: str,
    ev,
    is_retry: bool = False,
) -> None:
    """Store or update the evaluated score for `phase_num` cleanly."""
    ps = PhaseScore.from_evaluation(phase_num, phase_title, ev)
    phase_scores: list[PhaseScore] = session_data.setdefault("phase_scores", [])
    evaluations: list[dict] = session_data.setdefault("phase_evaluations", [])

    eval_entry = {
        "phase": phase_num,
        "phase_title": phase_title,
        "question": question[:300],
        "score": ev.score,
        "verdict": ev.verdict,
        "off_topic": ev.off_topic,
        "strong_areas": ev.strong_areas,
        "weak_areas": ev.weak_areas,
    }

    if is_retry and phase_scores and phase_scores[-1].phase == phase_num:
        # Weight 40% original attempt + 60% retried clarified response
        blended_phase_score = round(0.4 * phase_scores[-1].score + 0.6 * ev.score, 1)
        phase_scores[-1] = PhaseScore(phase=phase_num, name=phase_title, score=blended_phase_score, verdict=ev.verdict)
        eval_entry["score"] = blended_phase_score
        evaluations[-1] = eval_entry
    else:
        phase_scores.append(ps)
        evaluations.append(eval_entry)


# ── 360-Degree Feedback & Scorecard Generation ─────────────────────────────

async def _generate_feedback_report(
    websocket: WebSocket,
    session_id: str,
    session_data: dict,
    role: str,
    company: str,
    interview_type: str,
    provider: str,
    role_level: str = "fresher",
    total_questions: int = 6
) -> float:
    """Generates accuracy-grounded 360-degree scorecard blending report & per-turn evaluations."""
    completed_at_now = datetime.now(timezone.utc)

    clean_transcript = []
    candidate_answers = 0
    for msg in session_data["history"]:
        role_m = msg.get("role", "")
        content = msg.get("content", "")
        msg_type = msg.get("type", "")
        if role_m == "system" or not content or msg_type == "feedback":
            continue
        if role_m == "candidate":
            candidate_answers += 1
        label = "Interviewer" if role_m == "interviewer" else "Candidate"
        clean_transcript.append(f"{label}: {content}")
    transcript_text = "\n\n".join(clean_transcript)

    phase_scores_objs: list[PhaseScore] = session_data.get("phase_scores", [])
    raw_phase_scores = [ps.score for ps in phase_scores_objs]
    phase_evaluations = session_data.get("phase_evaluations", [])
    profile = session_data.get("profile")

    report_score: float | None = None
    feedback_content = ""
    scorecard_data = None
    parsed_report = None

    try:
        feedback_prompt = build_structured_feedback_prompt(
            role, company, interview_type, role_level, total_questions=total_questions
        )
        user_payload = {
            "role": role,
            "company": company,
            "interview_type": interview_type,
            "role_level": role_level,
            "completion": {
                "answered_questions": len(phase_evaluations) or candidate_answers,
                "total_planned_questions": total_questions,
            },
            "candidate_profile": profile.model_dump() if profile else {},
            "phase_evaluations": phase_evaluations,
            "transcript": transcript_text[:12000],
        }
        user_content = json.dumps(user_payload, ensure_ascii=False)

        raw = await _generate_json_non_stream(
            [{"role": "user", "content": user_content}],
            feedback_prompt,
            agent_name="interview_feedback",
            provider=provider,
            max_tokens=1400,
        )

        parsed_report = parse_feedback_report(raw)
        if parsed_report is not None:
            report_score = parsed_report.overall_score
            logger.info(f"[interview] Raw structured scorecard generated: score={report_score}, verdict={parsed_report.hiring_verdict}")
        else:
            logger.warning("[interview] Scorecard JSON parse failed; falling back to legacy evaluation.")
    except Exception as e:
        logger.warning(f"[interview] Structured feedback error: {e}")

    answered_count = len(phase_evaluations) if phase_evaluations else candidate_answers

    # Fallback if structured generation was empty or failed
    if parsed_report is None and candidate_answers > 0:
        feedback_prompt_legacy = _build_feedback_system_prompt(role, company, interview_type, role_level)
        legacy_text = await _generate_feedback_non_stream(
            [{"role": "user", "content": f"Interview transcript:\n{transcript_text}"}],
            feedback_prompt_legacy,
            provider=provider,
        )
        report_score = _extract_interview_score(legacy_text)
        final_score = combine_final_score(
            report_score, raw_phase_scores, answered_count=answered_count, total_questions=total_questions
        )
        feedback_content = legacy_text
    else:
        final_score = combine_final_score(
            report_score, raw_phase_scores, answered_count=answered_count, total_questions=total_questions
        )

    is_incomplete = answered_count < total_questions
    if parsed_report is not None:
        parsed_report.overall_score = final_score
        parsed_report.hiring_verdict = verdict_from_score(final_score, is_incomplete=is_incomplete)
        feedback_content = render_feedback_markdown(parsed_report)
        scorecard_data = parsed_report.model_dump()
    elif not feedback_content:
        verdict = verdict_from_score(final_score, is_incomplete=True)
        feedback_content = (
            f"### Hiring Verdict: **{verdict}** ({int(round(final_score))}/100)\n\n"
            "**Executive Summary:** Session ended before completing sufficient questions for a full hiring signal.\n\n"
            f"OVERALL SCORE : {int(round(final_score))}/100"
        )

    feedback_frame = {
        "role": "interviewer",
        "type": "feedback",
        "content": feedback_content,
        "scorecard": scorecard_data,
        "score": final_score,
    }
    session_data["history"].append(feedback_frame)

    await asyncio.to_thread(
        update_session_state,
        session_id,
        chat_history=session_data["history"],
        status="completed",
        completed_at=completed_at_now,
        score=final_score,
    )

    await _safe_send_json(websocket, feedback_frame)
    await _safe_send_json(websocket, {
        "role": "system",
        "content": "Interview Completed.",
        "score": final_score,
        "scorecard": scorecard_data,
    })
    return final_score


# ── Core WebSocket Orchestrator ─────────────────────────────────────────────

async def handle_websocket_connection(
    websocket: WebSocket,
    session_id: str,
    role: str,
    company: str,
    company_style: str | None,
    company_tier: str | None,
    token: str | None,
    type: str,
    provider: str,
    role_level: str = "fresher",
    mode: str = "full_mock",
    topic_focus: str = "",
    db: Any = None,
):
    """Orchestrates real-time conversational streaming, per-turn accuracy evaluation, TTS audio, and state."""
    active_session_key = None
    session_data = None

    # Enforce strict 2-mode support (`full_mock` | `topic_drill`)
    normalized_mode = mode if mode in INTERVIEW_MODES else "full_mock"
    effective_interview_type = "behavioral" if (normalized_mode == "topic_drill" and topic_focus == "behavioral") else (
        "technical" if normalized_mode == "topic_drill" else type
    )

    resolved_token = token
    negotiated_subprotocol = None

    raw_protocols = websocket.headers.get("sec-websocket-protocol", "")
    if not resolved_token and raw_protocols:
        protocols = [p.strip() for p in raw_protocols.split(",") if p.strip()]
        if len(protocols) >= 2 and protocols[0] in ("access_token", "bearer"):
            resolved_token = protocols[1]
            negotiated_subprotocol = protocols[0]
        elif len(protocols) == 1 and "." in protocols[0]:
            resolved_token = protocols[0]
            negotiated_subprotocol = "access_token"

    if not resolved_token:
        auth_hdr = websocket.headers.get("authorization", "")
        if auth_hdr.lower().startswith("bearer "):
            resolved_token = auth_hdr[7:].strip()

    from app.core.database import SessionLocal
    temp_db = SessionLocal()
    try:
        current_user = _get_user_from_token(resolved_token, temp_db)
        if current_user:
            current_user_id = str(current_user.id)
            current_user_name = current_user.name
        else:
            current_user_id = None
            current_user_name = None
    finally:
        temp_db.close()

    if not current_user_id:
        await websocket.accept(subprotocol=negotiated_subprotocol)
        try:
            init_frame_raw = await asyncio.wait_for(websocket.receive_text(), timeout=4.0)
            init_data = json.loads(init_frame_raw)
            if init_data.get("type") == "auth" and init_data.get("token"):
                temp_db2 = SessionLocal()
                try:
                    current_user = _get_user_from_token(init_data["token"], temp_db2)
                    if current_user:
                        current_user_id = str(current_user.id)
                        current_user_name = current_user.name
                finally:
                    temp_db2.close()
        except Exception:
            pass

        if not current_user_id:
            await _safe_send_json(websocket, {
                "role": "system",
                "type": "error",
                "content": "Authentication required. Please log in again to practice mock interviews.",
            })
            await _safe_close(websocket, code=1008)
            logger.warning(f"[interview] WebSocket auth rejected for session {session_id} - missing or invalid JWT.")
            return
    else:
        await websocket.accept(subprotocol=negotiated_subprotocol)

    logger.info(f"[interview] WebSocket client accepted for session {session_id} (user={current_user_id}, role={role}, company={company}, mode={normalized_mode})")
    if not await _safe_send_json(websocket, {"role": "system", "content": "Connected. Preparing your interview..."}):
        return

    res = await asyncio.to_thread(load_initial_interview_data, session_id, current_user_id, current_user_name, role, effective_interview_type)
    if isinstance(res, dict) and res.get("error") == "limit_exceeded":
        await _safe_send_json(websocket, {
            "role": "system",
            "type": "rate_limit",
            "content": res.get("message", "Your daily interview limit has been reached."),
        })
        await _safe_close(websocket, code=1013)
        return
    if isinstance(res, dict) and res.get("error") == "unauthorized":
        await _safe_send_json(websocket, {
            "role": "system",
            "type": "error",
            "content": res.get("message", "Unauthorized session access."),
        })
        await _safe_close(websocket, code=1008)
        return

    chat_history, candidate_name, resume_summary = res
    question_count = len([
        m for m in chat_history
        if (m.get("role") == "interviewer" and m.get("type") in ("question", "first_question") and not m.get("is_follow_up"))
    ])

    mode_config = INTERVIEW_MODES[normalized_mode]
    total_questions = mode_config["default_questions"]
    active_session_key = f"{current_user_id}:{session_id}"

    system_prompt = _build_interview_system_prompt(
        role=role,
        company=company,
        company_style=company_style or "",
        company_tier=company_tier or "other",
        interview_type=effective_interview_type,
        resume_summary=resume_summary,
        candidate_name=candidate_name,
        session_id=session_id,
        role_level=role_level,
        mode=normalized_mode,
        topic_focus=topic_focus,
        total_questions=total_questions,
    )

    _purge_stale_sessions()

    if active_session_key not in active_sessions:
        active_sessions[active_session_key] = {
            "history": chat_history,
            "question_count": question_count,
            "total_questions": total_questions,
            "system_prompt": system_prompt,
            "mode": normalized_mode,
            "topic_focus": topic_focus,
            "created_at": _time.time(),
            "role_level": role_level,
            "profile": reset_profile(),
            "phase_scores": [],
            "phase_evaluations": [],
            "phase_probe_count": {},
            "total_probes": 0,
        }

    session_data = active_sessions[active_session_key]

    # ── Background Guardrailed Edge-TTS Worker ──────────────────────────────
    persistent_tts_queue = asyncio.Queue()

    async def _persistent_tts_worker():
        while True:
            try:
                paragraph = await asyncio.wait_for(persistent_tts_queue.get(), timeout=180)
            except asyncio.TimeoutError:
                break
            if paragraph is None:
                persistent_tts_queue.task_done()
                break
            spoken_clean = strip_markdown(paragraph)
            if spoken_clean:
                try:
                    from app.core.voice.voice_engine import generate_audio_base64
                    audio_result = await generate_audio_base64(spoken_clean)
                    if audio_result and audio_result.get("audio"):
                        await _safe_send_json(websocket, {
                            "role": "interviewer",
                            "audio": audio_result["audio"],
                            "fragment": True,
                        })
                except Exception as e:
                    logger.error(f"TTS pipeline error: {e}")
            persistent_tts_queue.task_done()

    tts_worker_task = asyncio.create_task(_persistent_tts_worker())

    # ── Send Opening Question if New Session ────────────────────────────────
    if not session_data["history"]:
        phase_1 = get_interview_phase_spec(
            1, total_questions, mode=normalized_mode, topic_focus=topic_focus,
            interview_type=effective_interview_type, role=role, company=company, role_level=role_level
        )
        first_user_prompt = (
            f"I am ready to begin the {role} interview at {company} (Seniority: {role_level}).\n"
            f"CURRENT PHASE: {phase_1['phase_title']}\n"
            f"PHASE OBJECTIVE: {phase_1['phase_goal']}\n"
            f"TARGET CONCEPTS: {phase_1['concept_guidance']}\n"
            f"COMPANY DOMAIN: Frame the context around {phase_1['company_context']} (assessing '{phase_1['principle']}').\n\n"
            f"INSTRUCTIONS FOR YOUR OPENING TURN:\n"
            f"1. Give a warm, realistic one-sentence welcome as an interviewer at {company}.\n"
            f"2. Ask your opening question strictly addressing {phase_1['phase_title']} ({phase_1['concept_guidance']}).\n"
            f"3. Ask EXACTLY ONE question. Do not bundle multiple sub-questions.\n"
            f"4. Keep your entire spoken response crisp (under 45 words total)."
        )
        if websocket.client_state != WebSocketState.CONNECTED:
            return

        first_msg = [{"role": "user", "content": first_user_prompt}]

        try:
            msg_content = await _stream_llm_response(
                first_msg, websocket, system_prompt, provider=provider, tts_queue=persistent_tts_queue
            )
        except Exception as e:
            logger.error(f"Opening interview turn failed: {e}")
            await _safe_send_json(websocket, {"role": "system", "type": "error", "content": "Failed to start interview. Please retry."})
            await _safe_close(websocket, code=1011)
            return

        if websocket.client_state != WebSocketState.CONNECTED:
            return

        ok_turn, _reasons = validate_clean_spoken_turn(msg_content or "")
        if not msg_content or not ok_turn and len((msg_content or "").strip()) < 10:
            msg_content = f"Hello {candidate_name}, welcome to your {company} interview! To begin, could you walk me through a technical system or project you recently designed and your core architectural decisions?"

        session_data["history"].append({
            "role": "interviewer",
            "type": "question",
            "content": msg_content,
            "question_number": 1,
            "total_questions": total_questions,
            "phase_title": phase_1["phase_title"],
            "company_principle_alignment": phase_1["principle"],
            "requires_code": phase_1.get("requires_code", False),
        })
        session_data["question_count"] = 1

        await asyncio.to_thread(update_session_state, session_id, chat_history=session_data["history"])

        await _safe_send_json(websocket, {
            "role": "interviewer",
            "type": "question",
            "content": msg_content,
            "question_number": 1,
            "total_questions": total_questions,
            "phase_title": phase_1["phase_title"],
            "company_principle_alignment": phase_1["principle"],
            "requires_code": phase_1.get("requires_code", False),
        })

        if websocket.client_state == WebSocketState.CONNECTED:
            increment_usage(current_user_id, "interview")
            await asyncio.to_thread(log_interview_start, current_user_id, role)

    # ── Conversational Streaming Loop ───────────────────────────────────────
    try:
        while True:
            raw_incoming = await websocket.receive_text()

            if raw_incoming == "__ping__":
                await _safe_send_text(websocket, "__pong__")
                continue

            raw_incoming = raw_incoming.strip()
            if not raw_incoming:
                continue

            conclude_early = False
            candidate_text = raw_incoming

            if raw_incoming.startswith("{") and raw_incoming.endswith("}"):
                try:
                    parsed_incoming = json.loads(raw_incoming)
                    if parsed_incoming.get("action") in ("conclude_early", "wrap_up"):
                        conclude_early = True
                    candidate_text = parsed_incoming.get("content") or parsed_incoming.get("text") or candidate_text
                except Exception:
                    pass

            if raw_incoming in ("__conclude__", "wrap_up_early"):
                conclude_early = True

            curr_q = session_data.get("question_count", 1)

            # Evaluate candidate answer via private evaluator before advancing
            last_ev = None
            curr_spec = get_interview_phase_spec(
                curr_q, total_questions, mode=normalized_mode, topic_focus=topic_focus,
                interview_type=effective_interview_type, role=role, company=company, role_level=role_level
            )

            if candidate_text and not conclude_early:
                session_data["history"].append({"role": "candidate", "content": candidate_text})
                await asyncio.to_thread(update_session_state, session_id, chat_history=session_data["history"])

                last_question_asked = _last_interviewer_question(session_data["history"])
                profile = session_data["profile"]
                is_retry = session_data["phase_probe_count"].get(curr_q, 0) > 0

                last_ev = await evaluate_answer(
                    question=last_question_asked,
                    answer=candidate_text,
                    phase=curr_q,
                    experience_level=role_level,
                    candidate_context=profile.to_prompt_text(),
                    provider=provider,
                )
                session_data["profile"] = update_candidate_profile(profile, last_ev)
                _record_phase_evaluation(
                    session_data, curr_q, curr_spec["phase_title"], last_question_asked, last_ev, is_retry=is_retry
                )

            # Determine whether to probe same phase once (max 1 probe per phase, max 2 probes/session)
            probe_count_for_phase = session_data["phase_probe_count"].get(curr_q, 0)
            total_probes = session_data.get("total_probes", 0)
            should_probe_same_phase = (
                not conclude_early
                and last_ev is not None
                and probe_count_for_phase < 1
                and total_probes < 2
                and curr_q < total_questions
                and (last_ev.next_action == "hint" or last_ev.off_topic or last_ev.verdict == "weak")
            )

            is_final_turn = conclude_early or (curr_q >= total_questions and not should_probe_same_phase)
            transcript_messages = _build_llm_messages(session_data["history"])

            if is_final_turn:
                conclude_turn_prompt = (
                    f"{system_prompt}\n\n"
                    "CURRENT STAGE: FINAL WRAP-UP & CONCLUSION.\n"
                    "INSTRUCTIONS:\n"
                    "1. Briefly acknowledge the candidate's last answer honestly in 1 sentence (no false praise).\n"
                    "2. Thank them warmly for their time and state that evaluation is complete.\n"
                    "3. Inform them that you are assembling their 360-degree performance scorecard.\n"
                    "4. Do NOT ask any further questions."
                )

                await _safe_send_json(websocket, {"role": "system", "content": "Interview concluding..."})

                msg_content = await _stream_llm_response(
                    transcript_messages, websocket, conclude_turn_prompt, provider=provider, tts_queue=persistent_tts_queue
                )
                if not msg_content:
                    msg_content = "Thank you for your time today! That concludes our interview session. I'll now prepare your detailed 360-degree scorecard."

                session_data["history"].append({
                    "role": "interviewer",
                    "type": "concluding",
                    "content": msg_content,
                    "question_number": curr_q,
                    "total_questions": total_questions,
                })
                await _safe_send_json(websocket, {
                    "role": "interviewer",
                    "type": "concluding",
                    "content": msg_content,
                    "question_number": curr_q,
                    "total_questions": total_questions,
                })

                await asyncio.sleep(2)

                await _generate_feedback_report(
                    websocket, session_id, session_data, role, company, effective_interview_type, provider,
                    role_level=role_level, total_questions=total_questions
                )

                await asyncio.sleep(2)
                await _safe_close(websocket, code=1000)
                break

            elif should_probe_same_phase:
                # ── Adaptive Hint / Clarification Probe Within Current Phase ──
                session_data["phase_probe_count"][curr_q] = probe_count_for_phase + 1
                session_data["total_probes"] = total_probes + 1

                guidance = build_evaluation_guidance(last_ev.weak_areas, last_ev.strong_areas, last_ev.verdict)
                hint_block = build_hint_instruction(guidance)
                off_topic_note = (
                    "The candidate went off-topic or skipped key assumptions — firmly redirect them back to the exact question."
                    if last_ev.off_topic else ""
                )
                probe_prompt = (
                    f"{system_prompt}\n\n"
                    f"CURRENT INTERVIEW PHASE (CLARIFYING FOLLOW-UP): {curr_spec['phase_title']}\n"
                    f"TARGET CONCEPTS: {curr_spec['concept_guidance']}\n"
                    f"{hint_block}\n"
                    f"{off_topic_note}\n"
                    f"SUGGESTED FOLLOW-UP FOCUS: {last_ev.follow_up_prompt or curr_spec['concept_guidance']}\n"
                    "Keep your response under 45 words total, acknowledge concisely (no false flattery), give a brief nudge, and ask ONE crisp follow-up question."
                )

                msg_content = await _stream_llm_response(
                    transcript_messages, websocket, probe_prompt, provider=provider, tts_queue=persistent_tts_queue
                )
                if not msg_content:
                    msg_content = last_ev.follow_up_prompt or "Let's focus directly on the core constraint here — how would you structure the step-by-step approach?"

                session_data["history"].append({
                    "role": "interviewer",
                    "type": "question",
                    "is_follow_up": True,
                    "content": msg_content,
                    "question_number": curr_q,
                    "total_questions": total_questions,
                    "phase_title": f"{curr_spec['phase_title']} (Follow-Up)",
                    "company_principle_alignment": curr_spec["principle"],
                    "requires_code": curr_spec.get("requires_code", False),
                })
                await asyncio.to_thread(update_session_state, session_id, chat_history=session_data["history"])

                await _safe_send_json(websocket, {
                    "role": "interviewer",
                    "type": "question",
                    "is_follow_up": True,
                    "content": msg_content,
                    "question_number": curr_q,
                    "total_questions": total_questions,
                    "phase_title": f"{curr_spec['phase_title']} (Follow-Up)",
                    "company_principle_alignment": curr_spec["principle"],
                    "requires_code": curr_spec.get("requires_code", False),
                })

            else:
                # ── Advance to Next Phase with Private Adaptive Guidance ──────
                next_q = curr_q + 1
                phase_spec = get_interview_phase_spec(
                    next_q, total_questions, mode=normalized_mode, topic_focus=topic_focus,
                    interview_type=effective_interview_type, role=role, company=company, role_level=role_level
                )

                adaptive_block = ""
                if last_ev is not None:
                    guidance = build_evaluation_guidance(last_ev.weak_areas, last_ev.strong_areas, last_ev.verdict)
                    if last_ev.verdict == "strong" or last_ev.next_action == "followup":
                        adaptive_block = build_followup_instruction(guidance)
                    else:
                        adaptive_block = guidance

                turn_prompt = (
                    f"{system_prompt}\n\n"
                    f"CURRENT INTERVIEW PHASE: Question {next_q} of {total_questions} — {phase_spec['phase_title']}\n"
                    f"PHASE OBJECTIVE: {phase_spec['phase_goal']}\n"
                    f"TARGET CONCEPTS: {phase_spec['concept_guidance']}\n"
                    f"COMPANY CONTEXT ({company}): Ground this question in {phase_spec['company_context']} (assessing '{phase_spec['principle']}').\n"
                    f"{adaptive_block}\n\n"
                    f"INSTRUCTIONS FOR THIS TURN:\n"
                    f"1. Give a concise, honest 1-sentence reaction to the candidate's previous answer (no false praise if weak).\n"
                    f"2. Transition into CURRENT PHASE and ask ONE focused question on: {phase_spec['concept_guidance']}.\n"
                    f"3. Calibrate complexity cleanly for a {role_level} candidate.\n"
                    f"4. Keep the total spoken turn under 45-60 words."
                )

                msg_content = await _stream_llm_response(
                    transcript_messages, websocket, turn_prompt, provider=provider, tts_queue=persistent_tts_queue
                )

                ok_turn, _reasons = validate_clean_spoken_turn(msg_content or "")
                if not msg_content or (not ok_turn and len((msg_content or "").strip()) < 10):
                    msg_content = f"Moving forward to round {next_q}: in the context of {company}'s systems, how would you address {phase_spec['concept_guidance']}?"

                session_data["history"].append({
                    "role": "interviewer",
                    "type": "question",
                    "content": msg_content,
                    "question_number": next_q,
                    "total_questions": total_questions,
                    "phase_title": phase_spec["phase_title"],
                    "company_principle_alignment": phase_spec["principle"],
                    "requires_code": phase_spec.get("requires_code", False),
                })
                session_data["question_count"] = next_q

                await asyncio.to_thread(update_session_state, session_id, chat_history=session_data["history"])

                await _safe_send_json(websocket, {
                    "role": "interviewer",
                    "type": "question",
                    "content": msg_content,
                    "question_number": next_q,
                    "total_questions": total_questions,
                    "phase_title": phase_spec["phase_title"],
                    "company_principle_alignment": phase_spec["principle"],
                    "requires_code": phase_spec.get("requires_code", False),
                })

    except (WebSocketDisconnect, RuntimeError):
        logger.info(f"WebSocket client disconnected for session {session_id}")
    except Exception as e:
        logger.error(f"WebSocket error in interview {session_id}: {e}", exc_info=True)
    finally:
        try:
            if persistent_tts_queue:
                await persistent_tts_queue.put(None)
                await asyncio.wait_for(tts_worker_task, timeout=5)
        except Exception:
            if not tts_worker_task.done():
                tts_worker_task.cancel()
        try:
            if session_data and session_data.get("history"):
                await asyncio.to_thread(update_session_state, session_id, chat_history=session_data["history"])
        except Exception:
            pass
        if active_session_key in active_sessions:
            del active_sessions[active_session_key]
        logger.info(f"Session {session_id} cleanup finished.")
