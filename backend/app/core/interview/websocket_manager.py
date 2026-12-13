"""
Interview WebSocket Manager — Ultra-low-latency conversational orchestrator.
Delivers real-time streaming dialogue, per-turn private answer evaluation, adaptive probing,
guardrail-sanitized Edge-TTS voice pipelining, and accuracy-grounded 360-degree scorecards.
"""
import json
import re
import asyncio
from datetime import datetime, timezone
import time as _time
from typing import Optional, Any
from loguru import logger
from fastapi import WebSocket, WebSocketDisconnect
from starlette.websockets import WebSocketState

from app.core.rate_limit import check_daily_limit, increment_usage
from app.core.activity import log_activity
from app.core.interview.session import (
    _get_user_from_token,
    build_compressed_resume_summary,
    active_sessions,
    _purge_stale_sessions,
    extract_session_meta,
    upsert_session_meta,
    visible_chat_history,
)
from app.core.interview.prompts import (
    _build_interview_system_prompt,
    build_challenge_brief_prompt,
    build_conclusion_prompt,
    get_interview_phase_spec,
    sanitize_prompt_input,
    select_session_topics,
)
from app.core.interview.llm import (
    _stream_llm_response,
    _generate_json_non_stream,
)
from app.core.interview.constants import INTERVIEW_MODES
from app.core.interview.evaluator import evaluate_answer
from app.core.interview.memory import reset_profile, update_candidate_profile
from app.core.interview.schemas import CandidateProfile, PhaseScore, ProblemCard
from app.core.interview.state import (
    build_evaluation_guidance,
    build_hint_instruction,
    build_followup_instruction,
    build_coding_clarification_instruction,
)
from app.core.interview.guardrails import (
    looks_like_hypothetical_design,
    looks_like_premature_goodbye,
    strip_markdown,
    validate_clean_spoken_turn,
    clean_spoken_response,
)
from app.core.interview.feedback import (
    build_fallback_feedback_report,
    build_structured_feedback_prompt,
    parse_feedback_report,
    reconcile_scorecard_with_evidence,
    render_feedback_markdown,
    combine_final_score,
    verdict_from_score,
)

MAX_CANDIDATE_MESSAGE_CHARS = 12000

_GENERIC_RESUME_HEADERS = {
    "projects", "project", "experience", "work history", "employment", "skills",
    "technical skills", "education", "summary", "profile", "achievements",
}


def _extract_built_project_name(resume_summary: str | None) -> str:
    """Extract the leading project title from compressed resume text for grounded Q4 fallbacks."""
    if not resume_summary or not isinstance(resume_summary, str):
        return ""
    m = re.search(r"projects?\s*:?\s*\n+(.+)", resume_summary, re.IGNORECASE)
    if not m:
        return ""
    candidate_line = m.group(1).strip()
    title_match = re.match(r"^[-•*\d.)\s]*([A-Za-z0-9][A-Za-z0-9 ._+&-]{2,40}?)(?:\s*[—–\-|:(]|$)", candidate_line)
    if not title_match:
        return ""
    title = " ".join(title_match.group(1).split()).strip(" .,-:")
    if not title or title.lower() in _GENERIC_RESUME_HEADERS or len(title.split()) > 5:
        return ""
    return title


# ── Safe WebSocket Transmission Helpers ─────────────────────────────────────

async def _safe_send_json(ws: WebSocket, payload: dict) -> bool:
    """Send JSON payload safely, return False if client disconnected."""
    try:
        if ws.client_state != WebSocketState.CONNECTED:
            return False
        await ws.send_json(payload)
        return True
    except WebSocketDisconnect:
        return False
    except Exception as e:
        logger.debug(f"WS send skipped (client closed): {type(e).__name__}")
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

def _restore_int_counter(raw: Any) -> dict[int, int]:
    """Deserialize string-keyed SQLite JSON dicts cleanly back into {int: int}."""
    restored: dict[int, int] = {}
    if isinstance(raw, dict):
        for k, v in raw.items():
            try:
                restored[int(k)] = int(v)
            except (TypeError, ValueError):
                pass
    return restored


def _serialize_session_meta(session_data: dict) -> dict[str, Any]:
    """Build serializable metadata snapshot persisted inside InterviewSession.chat_history."""
    profile = session_data.get("profile")
    phase_scores = session_data.get("phase_scores") or []
    return {
        "role": session_data.get("role", "Software Engineer"),
        "company": session_data.get("company", "A top tech company"),
        "candidate_name": session_data.get("candidate_name", ""),
        "role_level": "fresher",
        "mode": "full_mock",
        "q2_topic": session_data.get("q2_topic"),
        "q3_archetype": session_data.get("q3_archetype"),
        "q2_topic_id": (session_data.get("q2_topic") or {}).get("id", ""),
        "q3_archetype_id": (session_data.get("q3_archetype") or {}).get("id", ""),
        "question_count": session_data.get("question_count", 0),
        "total_questions": session_data.get("total_questions", 6),
        "profile": profile.model_dump() if profile else CandidateProfile().model_dump(),
        "phase_scores": [ps.model_dump() for ps in phase_scores],
        "phase_evaluations": session_data.get("phase_evaluations", []),
        "phase_probe_count": {str(k): v for k, v in (session_data.get("phase_probe_count") or {}).items()},
        "phase_clarify_count": {str(k): v for k, v in (session_data.get("phase_clarify_count") or {}).items()},
        "total_probes": int(session_data.get("total_probes", 0) or 0),
        "quota_charged": bool(session_data.get("quota_charged", False)),
    }


def _build_persisted_history(session_data: dict) -> list[dict[str, Any]]:
    """Combine clean visible chat history with persisted session_meta envelope."""
    return upsert_session_meta(session_data.get("history", []), _serialize_session_meta(session_data))


def _is_coding_approach_clarification(
    candidate_text: str,
    requires_code: bool,
    clarify_used: int,
) -> bool:
    """True when candidate outlines approach or clarifies constraints before coding (once per coding block)."""
    if not requires_code or clarify_used >= 1:
        return False
    text = (candidate_text or "").strip()
    if not text or "```" in text:
        return False
    lower = text.lower()
    evasion_phrases = ("i don't know", "i dont know", "no idea", "not sure", "skip", "pass")
    if any(p in lower for p in evasion_phrases):
        return False
    # Treat multi-line code or explicit code keywords as an actual code solution attempt
    if "\n" in text and any(tok in text for tok in ("def ", "class ", "function ", "return ", "SELECT ", "=>", "{")):
        return False
    return len(text.split()) >= 3


async def _charge_quota_if_eligible(
    session_data: dict,
    current_user_id: str,
    role: str,
    conclude_early: bool = False,
) -> None:
    """Charge interview usage once minimum engagement is met (>=2 evaluated turns)."""
    if session_data.get("quota_charged"):
        return
    evaluated_turns = len(session_data.get("phase_evaluations") or [])
    if evaluated_turns < 2:
        return
    await asyncio.to_thread(increment_usage, current_user_id, "interview")
    await asyncio.to_thread(log_interview_start, current_user_id, role)
    session_data["quota_charged"] = True


async def _generate_challenge_brief_turn(
    websocket: WebSocket,
    transcript_messages: list[dict],
    role: str,
    company: str,
    phase_spec: dict,
    provider: str,
    profile: CandidateProfile | None,
    tts_queue: asyncio.Queue,
    tts_enabled: bool,
    tts_generation: int,
    fallback_system_prompt: str,
    fallback_turn_prompt: str,
    avoid_titles: list[str] | None = None,
) -> tuple[str, dict | None]:
    """Generate a structured coding/design ProblemCard + concise spoken intro without blocking TTS."""
    requires_code = bool(phase_spec.get("requires_code", False))
    candidate_ctx = profile.to_prompt_text() if profile else ""
    brief_prompt = build_challenge_brief_prompt(
        role=role,
        company=company,
        requires_code=requires_code,
        phase_spec=phase_spec,
        candidate_context=candidate_ctx,
        avoid_titles=avoid_titles,
    )
    context_msgs = transcript_messages[-4:] if transcript_messages else [
        {"role": "user", "content": f"Present the challenge for {role} at {company} (fresher level)."}
    ]
    raw = await _generate_json_non_stream(
        context_msgs,
        brief_prompt,
        agent_name="interview",
        provider=provider,
        max_tokens=1400,
    )
    card = ProblemCard.from_raw(raw) if isinstance(raw, dict) else None
    spoken_intro = clean_spoken_response(str((raw or {}).get("spoken_intro") or ""))

    if card is not None:
        if not spoken_intro or len(spoken_intro) < 8:
            spoken_intro = (
                f"Let's tackle a practical coding exercise next. Review {card.title} on the card and walk me through or code your approach."
                if requires_code
                else f"Let's work through a focused design scenario. Take a look at {card.title} and start by outlining your assumptions and core components."
            )
        if not requires_code:
            card.starter_code = ""
            card.starter_language = ""
        await _safe_send_json(websocket, {
            "role": "interviewer_stream",
            "content": spoken_intro,
            "fragment": spoken_intro,
        })
        if tts_enabled:
            await tts_queue.put((tts_generation, spoken_intro))
        return spoken_intro, card.model_dump()

    # Fallback cleanly to normal streaming if brief JSON failed
    streamed = await _stream_llm_response(
        context_msgs,
        websocket,
        fallback_turn_prompt or fallback_system_prompt,
        provider=provider,
        tts_queue=tts_queue,
        tts_enabled=tts_enabled,
        tts_generation=tts_generation,
    )
    return clean_spoken_response(streamed), None


def load_initial_interview_data(session_id: str, current_user_id: str, current_user_name: str, role: str):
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

        raw_history = list(session.chat_history or [])
        session_status = session.status or "in_progress"
        session_score = session.score

        latest_resume = db.query(Resume).filter(
            Resume.user_id == current_user_id
        ).order_by(Resume.uploaded_at.desc()).first()

        candidate_name = current_user_name
        if latest_resume:
            from app.core.resume.ats_engine import (
                extract_candidate_name_from_resume_text,
                sanitize_candidate_name,
            )

            resume_candidate_name = ""
            if latest_resume.parsed_content and isinstance(latest_resume.parsed_content, dict):
                raw_parsed_name = (
                    latest_resume.parsed_content.get("candidate_name")
                    or latest_resume.parsed_content.get("name")
                )
                resume_candidate_name = sanitize_candidate_name(raw_parsed_name)
            if not resume_candidate_name and latest_resume.raw_text:
                resume_candidate_name = extract_candidate_name_from_resume_text(latest_resume.raw_text)
            if resume_candidate_name:
                candidate_name = resume_candidate_name

        resume_summary = None
        if latest_resume:
            class DummyUser:
                def __init__(self, name):
                    self.name = name
            dummy_user = DummyUser(current_user_name)
            resume_summary = build_compressed_resume_summary(latest_resume, dummy_user, candidate_name=candidate_name)

        recent_q2: list[str] = []
        recent_q3: list[str] = []
        recent_topic_ids: list[str] = []
        prior_sessions = (
            db.query(InterviewSession)
            .filter(InterviewSession.user_id == current_user_id, InterviewSession.id != session_id)
            .order_by(InterviewSession.created_at.desc())
            .limit(6)
            .all()
        )
        for prev in prior_sessions:
            prev_meta = extract_session_meta(prev.chat_history)
            if prev_meta.get("q2_topic_id"):
                recent_topic_ids.append(str(prev_meta["q2_topic_id"]))
            if prev_meta.get("q3_archetype_id"):
                recent_topic_ids.append(str(prev_meta["q3_archetype_id"]))
            for msg in visible_chat_history(prev.chat_history):
                if msg.get("role") != "interviewer" or msg.get("is_follow_up"):
                    continue
                if msg.get("question_number") == 2 and msg.get("content"):
                    recent_q2.append(str(msg["content"])[:140])
                elif msg.get("question_number") == 3:
                    pc = msg.get("problem_card")
                    title = pc.get("title") if isinstance(pc, dict) else ""
                    if title:
                        recent_q3.append(str(title))
                    elif msg.get("content"):
                        recent_q3.append(str(msg["content"])[:100])

        recent_hints = {"q2": recent_q2, "q3": recent_q3, "topic_ids": recent_topic_ids}
        return raw_history, session_status, session_score, candidate_name, resume_summary, recent_hints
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
                session.chat_history = list(chat_history)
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

def _format_message_with_problem_card(msg: dict) -> str:
    """Include attached ProblemCard text so LLM context, evaluator, and scorecard see full problem constraints."""
    content = str(msg.get("content") or "").strip()
    pc = msg.get("problem_card")
    if isinstance(pc, dict) and (pc.get("title") or pc.get("statement")):
        parts = [content] if content else []
        title = pc.get("title", "")
        stmt = pc.get("statement", "")
        example = pc.get("example", "")
        constraints = pc.get("constraints") or []
        block = f"\n[Problem Brief: {title}]\n{stmt}".strip()
        if example:
            block += f"\nExample: {example}"
        if constraints:
            block += "\nConstraints: " + "; ".join(str(c) for c in constraints)
        parts.append(block)
        return "\n".join(parts).strip()
    return content


def _build_llm_messages(history: list, max_turns: int = 12) -> list:
    """Build recent chat history for the interviewer LLM context."""
    selected_history = [m for m in history if m.get("role") in ("interviewer", "candidate")]
    if len(selected_history) > max_turns:
        selected_history = selected_history[:2] + selected_history[-(max_turns - 2):]

    llm_messages = []
    for msg in selected_history:
        formatted = _format_message_with_problem_card(msg)
        if formatted:
            r = "assistant" if msg["role"] == "interviewer" else "user"
            llm_messages.append({"role": r, "content": formatted})
    return llm_messages


def _last_interviewer_question(history: list) -> str:
    """Return the most recent interviewer prompt/question plus active ProblemCard if present."""
    last_msg = None
    for msg in reversed(history):
        if msg.get("role") == "interviewer" and msg.get("type") in ("question", "first_question", None):
            if msg.get("content") or msg.get("problem_card"):
                last_msg = msg
                break
    if not last_msg:
        return ""
    base = _format_message_with_problem_card(last_msg)
    # If the latest turn was a follow-up/clarification without its own ProblemCard, attach the card from the same round
    if not last_msg.get("problem_card") and last_msg.get("question_number") is not None:
        q_num = last_msg.get("question_number")
        for earlier in reversed(history):
            if (
                earlier is not last_msg
                and earlier.get("role") == "interviewer"
                and earlier.get("question_number") == q_num
                and isinstance(earlier.get("problem_card"), dict)
            ):
                pc_text = _format_message_with_problem_card({"content": "", "problem_card": earlier["problem_card"]})
                if pc_text:
                    return f"{pc_text}\nFollow-up: {base}".strip()
                break
    return base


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
    provider: str,
    total_questions: int = 6,
) -> float:
    """Generates accuracy-grounded 360-degree scorecard blending report & per-turn evaluations."""
    completed_at_now = datetime.now(timezone.utc)

    clean_transcript = []
    candidate_answers = 0
    for msg in session_data["history"]:
        role_m = msg.get("role", "")
        msg_type = msg.get("type", "")
        if role_m == "system" or msg_type in ("feedback", "session_meta"):
            continue
        formatted = _format_message_with_problem_card(msg)
        if not formatted:
            continue
        if role_m == "candidate":
            candidate_answers += 1
        label = "Interviewer" if role_m == "interviewer" else "Candidate"
        clean_transcript.append(f"{label}: {formatted}")
    transcript_text = "\n\n".join(clean_transcript)

    phase_scores_objs: list[PhaseScore] = session_data.get("phase_scores", [])
    raw_phase_scores = [ps.score for ps in phase_scores_objs]
    phase_evaluations = session_data.get("phase_evaluations", [])
    profile = session_data.get("profile")

    report_score: float | None = None
    feedback_content = ""
    scorecard_data = None
    parsed_report = None

    answered_phases = sorted({int(pe["phase"]) for pe in phase_evaluations if pe.get("phase")})
    if not answered_phases and candidate_answers > 0:
        inferred: set[int] = set()
        last_seen_q = 1
        for msg in session_data["history"]:
            if msg.get("role") == "interviewer" and msg.get("question_number"):
                last_seen_q = int(msg["question_number"])
            elif msg.get("role") == "candidate":
                inferred.add(last_seen_q)
        answered_phases = sorted(inferred) or [1]

    answered_phase_details: list[dict] = []
    unreached_phases: list[dict] = []
    for qn in range(1, total_questions + 1):
        spec = get_interview_phase_spec(
            qn,
            total_questions,
            role=role,
            company=company,
            q2_topic=session_data.get("q2_topic"),
            q3_archetype=session_data.get("q3_archetype"),
            avoid_q2=session_data.get("avoid_q2"),
        )
        entry = {"question_number": qn, "stage_name": spec.get("phase_title", f"Question {qn}")}
        if qn in answered_phases:
            answered_phase_details.append(entry)
        else:
            unreached_phases.append(entry)

    try:
        feedback_prompt = build_structured_feedback_prompt(
            role, company, total_questions=total_questions
        )
        user_payload = {
            "role": role,
            "company": company,
            "role_level": "fresher",
            "completion": {
                "answered_questions": len(answered_phases) or len(phase_evaluations) or candidate_answers,
                "total_planned_questions": total_questions,
            },
            "answered_phases": answered_phase_details,
            "unreached_phases": unreached_phases,
            "candidate_profile": profile.model_dump() if profile else {},
            "phase_evaluations": phase_evaluations,
            "transcript": transcript_text[:8000],
        }
        user_content = json.dumps(user_payload, ensure_ascii=False)

        raw = await _generate_json_non_stream(
            [{"role": "user", "content": user_content}],
            feedback_prompt,
            agent_name="interview_feedback",
            provider=provider,
            max_tokens=2000,
            timeout=28.0,
        )

        parsed_report = parse_feedback_report(raw)
        if parsed_report is not None:
            report_score = parsed_report.overall_score
            logger.info(f"[interview] Raw structured scorecard generated: score={report_score}, verdict={parsed_report.hiring_verdict}")
        else:
            logger.warning("[interview] Scorecard JSON parse failed; using deterministic summary fallback.")
    except Exception as e:
        logger.warning(f"[interview] Structured feedback error: {e}")

    answered_count = len(answered_phases) if answered_phases else (len(phase_evaluations) or candidate_answers)
    final_score = combine_final_score(
        report_score, raw_phase_scores, answered_count=answered_count, total_questions=total_questions
    )

    is_incomplete = answered_count < total_questions
    verdict = verdict_from_score(final_score, is_incomplete=is_incomplete)
    if parsed_report is None:
        parsed_report = build_fallback_feedback_report(
            final_score=final_score,
            verdict=verdict,
            answered_phases=answered_phases,
            phase_evaluations=phase_evaluations,
            total_questions=total_questions,
        )
    parsed_report = reconcile_scorecard_with_evidence(
        parsed_report,
        answered_phases=answered_phases,
        phase_evaluations=phase_evaluations,
        final_score=final_score,
        total_questions=total_questions,
    )
    feedback_content = render_feedback_markdown(parsed_report)
    scorecard_data = parsed_report.model_dump()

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
        chat_history=_build_persisted_history(session_data),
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
    provider: str,
    tts_enabled: bool = True,
):
    """Orchestrates real-time conversational streaming, per-turn accuracy evaluation, non-blocking TTS, and state."""
    active_session_key = None
    session_data = None

    role = sanitize_prompt_input(role, max_len=80, default="Software Engineer")
    company = sanitize_prompt_input(company, max_len=80, default="A top tech company")
    company_style = sanitize_prompt_input(company_style, max_len=240, default="")
    company_tier = sanitize_prompt_input(company_tier, max_len=32, default="other")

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
            if isinstance(init_data, dict) and init_data.get("type") == "auth" and init_data.get("token"):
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

    logger.info(f"[interview] WebSocket client accepted for session {session_id} (user={current_user_id}, role={role}, company={company})")
    if not await _safe_send_json(websocket, {"role": "system", "content": "Connected. Preparing your interview..."}):
        return

    res = await asyncio.to_thread(load_initial_interview_data, session_id, current_user_id, current_user_name, role)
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

    raw_history, session_status, persisted_score, candidate_name, resume_summary, recent_hints = res
    meta = extract_session_meta(raw_history)
    chat_history = visible_chat_history(raw_history)

    if meta:
        role = sanitize_prompt_input(meta.get("role"), max_len=80, default=role)
        company = sanitize_prompt_input(meta.get("company"), max_len=80, default=company)
        if meta.get("candidate_name"):
            candidate_name = sanitize_prompt_input(meta.get("candidate_name"), max_len=60, default=candidate_name)

    topic_selection = select_session_topics(
        role=role,
        recent_q2_questions=recent_hints.get("q2"),
        recent_q3_titles=recent_hints.get("q3"),
        recent_topic_ids=recent_hints.get("topic_ids"),
    )
    q2_topic = meta.get("q2_topic") if isinstance(meta.get("q2_topic"), dict) else topic_selection["q2_topic"]
    q3_archetype = meta.get("q3_archetype") if isinstance(meta.get("q3_archetype"), dict) else topic_selection["q3_archetype"]
    avoid_q2 = topic_selection["avoid_q2"]
    avoid_q3 = topic_selection["avoid_q3"]

    counted_questions = len([
        m for m in chat_history
        if (m.get("role") == "interviewer" and m.get("type") in ("question", "first_question") and not m.get("is_follow_up"))
    ])
    restored_q_count = int(meta.get("question_count") or counted_questions or 0)

    total_questions = int(meta.get("total_questions") or INTERVIEW_MODES["full_mock"]["default_questions"])
    active_session_key = f"{current_user_id}:{session_id}"

    system_prompt = _build_interview_system_prompt(
        role=role,
        company=company,
        company_style=company_style,
        company_tier=company_tier,
        resume_summary=resume_summary,
        candidate_name=candidate_name,
        total_questions=total_questions,
        q2_topic=q2_topic,
        q3_archetype=q3_archetype,
    )

    _purge_stale_sessions()

    restored_scores: list[PhaseScore] = []
    for raw_ps in meta.get("phase_scores") or []:
        if isinstance(raw_ps, dict):
            try:
                restored_scores.append(PhaseScore(**raw_ps))
            except Exception:
                pass

    restored_probe_count = _restore_int_counter(meta.get("phase_probe_count"))
    restored_clarify_count = _restore_int_counter(meta.get("phase_clarify_count"))

    active_sessions[active_session_key] = {
        "history": chat_history,
        "question_count": restored_q_count,
        "total_questions": total_questions,
        "system_prompt": system_prompt,
        "role": role,
        "company": company,
        "candidate_name": candidate_name,
        "q2_topic": q2_topic,
        "q3_archetype": q3_archetype,
        "avoid_q2": avoid_q2,
        "avoid_q3": avoid_q3,
        "created_at": _time.time(),
        "profile": CandidateProfile.from_raw(meta.get("profile")) if meta.get("profile") else reset_profile(),
        "phase_scores": restored_scores,
        "phase_evaluations": list(meta.get("phase_evaluations") or []),
        "phase_probe_count": restored_probe_count,
        "phase_clarify_count": restored_clarify_count,
        "total_probes": int(meta.get("total_probes", 0) or 0),
        "quota_charged": bool(meta.get("quota_charged", False)),
        "tts_enabled": bool(tts_enabled),
        "tts_generation": 0,
    }
    session_data = active_sessions[active_session_key]

    # ── Background Non-Blocking Guardrailed Edge-TTS Worker ─────────────────
    persistent_tts_queue: asyncio.Queue = asyncio.Queue()

    async def _persistent_tts_worker():
        while True:
            item = await persistent_tts_queue.get()
            if item is None:
                persistent_tts_queue.task_done()
                break
            try:
                if isinstance(item, tuple):
                    item_gen, paragraph = item
                    if item_gen != session_data.get("tts_generation", 0) or not session_data.get("tts_enabled", True):
                        continue
                else:
                    paragraph = item
                    if not session_data.get("tts_enabled", True):
                        continue

                spoken_clean = strip_markdown(paragraph)
                if len(spoken_clean.strip()) >= 8 and websocket.client_state == WebSocketState.CONNECTED:
                    from app.core.voice.voice_engine import generate_audio_base64
                    audio_result = await generate_audio_base64(spoken_clean)
                    if (
                        audio_result
                        and audio_result.get("audio")
                        and session_data.get("tts_enabled", True)
                        and (not isinstance(item, tuple) or item[0] == session_data.get("tts_generation", 0))
                    ):
                        await _safe_send_json(websocket, {
                            "role": "interviewer",
                            "audio": audio_result["audio"],
                            "format": audio_result.get("format", "mp3"),
                            "fragment": True,
                        })
            except Exception as e:
                logger.error(f"TTS pipeline error: {e}")
            finally:
                persistent_tts_queue.task_done()

    tts_worker_task = asyncio.create_task(_persistent_tts_worker())

    # ── Resume Existing Session OR Send Opening Question ────────────────────
    try:
        if session_data["history"]:
            last_q_msg = next((m for m in reversed(session_data["history"]) if m.get("role") == "interviewer"), {})
            active_problem_card = next(
                (m.get("problem_card") for m in reversed(session_data["history"]) if m.get("role") == "interviewer" and m.get("problem_card")),
                None,
            )
            existing_feedback = next((m for m in reversed(session_data["history"]) if m.get("type") == "feedback"), None)
            await _safe_send_json(websocket, {
                "role": "system",
                "type": "session_resume",
                "messages": [m for m in session_data["history"] if m.get("type") != "feedback"],
                "question_number": max(1, session_data["question_count"]),
                "total_questions": total_questions,
                "phase_title": last_q_msg.get("phase_title", ""),
                "requires_code": bool(last_q_msg.get("requires_code", False)),
                "problem_card": active_problem_card,
                "completed": session_status == "completed",
                "score": persisted_score if persisted_score is not None else (existing_feedback.get("score") if existing_feedback else None),
                "feedback": existing_feedback.get("content", "") if existing_feedback else "",
                "scorecard": existing_feedback.get("scorecard") if existing_feedback else None,
            })
            if session_status == "completed":
                await _safe_close(websocket, code=1000)
                return
        else:
            phase_1 = get_interview_phase_spec(
                1, total_questions, role=role, company=company
            )
            first_user_prompt = (
                f"I am ready to begin the fresher interview at {company} for the {role} position.\n"
                f"CURRENT STAGE: {phase_1.get('stage_name', phase_1['phase_title'])}\n"
                f"OBJECTIVE: {phase_1['phase_goal']}\n"
                f"TARGET CONCEPTS: {phase_1['concept_guidance']}\n"
                f"COMPANY DOMAIN: Frame context naturally around {phase_1['company_context']}.\n\n"
                "INSTRUCTIONS FOR YOUR OPENING TURN:\n"
                f"1. Give a warm, friendly one-sentence welcome to {company}'s interview.\n"
                f"2. Ask ONE crisp opening question: {phase_1['concept_guidance']}.\n"
                "3. Ask ONLY ONE question. Keep tone conversational, encouraging, and fresher-friendly.\n"
                "4. Keep your entire spoken response under 40 words total."
            )
            if websocket.client_state != WebSocketState.CONNECTED:
                return

            first_msg = [{"role": "user", "content": first_user_prompt}]
            problem_card = None

            try:
                if phase_1.get("requires_brief_card"):
                    msg_content, problem_card = await _generate_challenge_brief_turn(
                        websocket=websocket,
                        transcript_messages=[],
                        role=role,
                        company=company,
                        phase_spec=phase_1,
                        provider=provider,
                        profile=session_data["profile"],
                        tts_queue=persistent_tts_queue,
                        tts_enabled=session_data["tts_enabled"],
                        tts_generation=session_data["tts_generation"],
                        fallback_system_prompt=system_prompt,
                        fallback_turn_prompt=first_user_prompt,
                    )
                else:
                    msg_content = await _stream_llm_response(
                        first_msg,
                        websocket,
                        system_prompt,
                        provider=provider,
                        tts_queue=persistent_tts_queue,
                        tts_enabled=session_data["tts_enabled"],
                        tts_generation=session_data["tts_generation"],
                    )
            except Exception as e:
                logger.error(f"Opening interview turn failed: {e}")
                await _safe_send_json(websocket, {"role": "system", "type": "error", "content": "Failed to start interview. Please retry."})
                await _safe_close(websocket, code=1011)
                return

            if websocket.client_state != WebSocketState.CONNECTED:
                return

            msg_content = clean_spoken_response(msg_content or "")
            ok_turn, _reasons = validate_clean_spoken_turn(msg_content)
            if not msg_content or (not ok_turn and len(msg_content.strip()) < 10):
                msg_content = f"Hi {candidate_name}, welcome to your {company} interview! To get us started, could you briefly introduce yourself, your background, and the skills you enjoy working with?"

            q1_frame = {
                "role": "interviewer",
                "type": "question",
                "content": msg_content,
                "question_number": 1,
                "total_questions": total_questions,
                "phase_title": phase_1["phase_title"],
                "requires_code": phase_1.get("requires_code", False),
                "problem_card": problem_card,
            }
            session_data["history"].append(dict(q1_frame))
            session_data["question_count"] = 1

            await asyncio.to_thread(update_session_state, session_id, chat_history=_build_persisted_history(session_data))
            await _safe_send_json(websocket, q1_frame)

        # ── Conversational Streaming Loop ───────────────────────────────────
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
                except Exception:
                    parsed_incoming = None

                if isinstance(parsed_incoming, dict):
                    ctrl_type = parsed_incoming.get("type")
                    if ctrl_type == "ping":
                        await _safe_send_text(websocket, "__pong__")
                        continue
                    if ctrl_type == "auth":
                        # Redundant post-subprotocol auth frame — ignore so JWT never enters history/LLM
                        continue
                    if ctrl_type == "tts_preference":
                        enabled = bool(parsed_incoming.get("enabled", True))
                        session_data["tts_enabled"] = enabled
                        if not enabled:
                            session_data["tts_generation"] += 1
                        continue

                    if parsed_incoming.get("action") in ("conclude_early", "wrap_up"):
                        conclude_early = True
                    candidate_text = str(parsed_incoming.get("content") or parsed_incoming.get("text") or "").strip()
                    if not conclude_early and not candidate_text:
                        continue

            if raw_incoming in ("__conclude__", "wrap_up_early"):
                conclude_early = True
                candidate_text = ""

            if len(candidate_text) > MAX_CANDIDATE_MESSAGE_CHARS:
                candidate_text = candidate_text[:MAX_CANDIDATE_MESSAGE_CHARS]

            # Supersede any unfinished audio synthesis from the previous interviewer turn
            session_data["tts_generation"] += 1

            curr_q = max(1, session_data.get("question_count", 1))
            last_ev = None
            curr_spec = get_interview_phase_spec(
                curr_q,
                total_questions,
                role=role,
                company=company,
                q2_topic=session_data.get("q2_topic"),
                q3_archetype=session_data.get("q3_archetype"),
                avoid_q2=session_data.get("avoid_q2"),
            )

            if candidate_text and not conclude_early:
                session_data["history"].append({"role": "candidate", "content": candidate_text})
                await asyncio.to_thread(update_session_state, session_id, chat_history=_build_persisted_history(session_data))

                last_question_asked = _last_interviewer_question(session_data["history"])
                clarify_used = session_data["phase_clarify_count"].get(curr_q, 0)

                if _is_coding_approach_clarification(
                    candidate_text,
                    bool(curr_spec.get("requires_code", False)),
                    clarify_used,
                ):
                    session_data["phase_clarify_count"][curr_q] = clarify_used + 1
                    clarify_prompt = (
                        f"{system_prompt}\n\n"
                        f"{build_coding_clarification_instruction(last_question_asked)}"
                    )
                    transcript_messages = _build_llm_messages(session_data["history"])
                    try:
                        msg_content = await _stream_llm_response(
                            transcript_messages,
                            websocket,
                            clarify_prompt,
                            provider=provider,
                            tts_queue=persistent_tts_queue,
                            tts_enabled=session_data["tts_enabled"],
                            tts_generation=session_data["tts_generation"],
                        )
                    except Exception as e:
                        logger.warning(f"Coding clarification stream failed: {e}")
                        msg_content = ""

                    msg_content = clean_spoken_response(msg_content)
                    if not msg_content:
                        msg_content = "Good approach! Assumptions are clear — go ahead and implement your solution in the Code Editor and submit when ready."

                    clarify_frame = {
                        "role": "interviewer",
                        "type": "question",
                        "is_follow_up": True,
                        "is_clarification": True,
                        "content": msg_content,
                        "question_number": curr_q,
                        "total_questions": total_questions,
                        "phase_title": curr_spec["phase_title"],
                        "requires_code": True,
                    }
                    session_data["history"].append(dict(clarify_frame))
                    await asyncio.to_thread(update_session_state, session_id, chat_history=_build_persisted_history(session_data))
                    await _safe_send_json(websocket, clarify_frame)
                    continue

                profile = session_data["profile"]
                is_retry = session_data["phase_probe_count"].get(curr_q, 0) > 0

                last_ev = await evaluate_answer(
                    question=last_question_asked,
                    answer=candidate_text,
                    phase=curr_q,
                    experience_level="fresher",
                    candidate_context=profile.to_prompt_text(),
                    provider=provider,
                )
                session_data["profile"] = update_candidate_profile(profile, last_ev)
                _record_phase_evaluation(
                    session_data, curr_q, curr_spec["phase_title"], last_question_asked, last_ev, is_retry=is_retry
                )

            await _charge_quota_if_eligible(session_data, current_user_id, role, conclude_early=conclude_early)
            await asyncio.to_thread(update_session_state, session_id, chat_history=_build_persisted_history(session_data))

            probe_count_for_phase = session_data["phase_probe_count"].get(curr_q, 0)
            total_probes = session_data.get("total_probes", 0)
            wants_hint = bool(last_ev and (last_ev.next_action == "hint" or last_ev.off_topic or last_ev.verdict == "weak"))
            wants_followup = bool(
                last_ev
                and not wants_hint
                and last_ev.verdict == "strong"
                and last_ev.next_action == "followup"
                and bool((last_ev.follow_up_prompt or "").strip())
            )
            should_probe_same_phase = (
                not conclude_early
                and last_ev is not None
                and probe_count_for_phase < 1
                and total_probes < 4
                and curr_q < total_questions
                and (wants_hint or wants_followup)
            )

            candidate_turn_count = len([m for m in session_data["history"] if m.get("role") == "candidate"])
            max_session_turns = total_questions + 5
            is_final_turn = (
                conclude_early
                or candidate_turn_count >= max_session_turns
                or (curr_q >= total_questions and not should_probe_same_phase)
            )
            transcript_messages = _build_llm_messages(session_data["history"])

            if is_final_turn:
                await _safe_send_json(websocket, {"role": "system", "content": "Interview concluding..."})

                safe_name = (
                    candidate_name.strip()
                    if candidate_name and candidate_name.strip().lower() not in ("administrator", "admin", "user", "root", "none")
                    else "there"
                )
                if conclude_early and not candidate_text:
                    # Skip open-ended LLM wrap-up on unanswered button clicks so the AI never answers its own question
                    msg_content = (
                        f"Thank you for your time today, {safe_name}! That wraps up our {company} interview session, "
                        "and I'm compiling your 360-degree performance scorecard now."
                    )
                else:
                    conclude_turn_prompt = build_conclusion_prompt(
                        candidate_name=candidate_name,
                        company=company,
                        role=role,
                        concluded_early=conclude_early,
                    )
                    conclude_messages = list(transcript_messages[-2:]) if transcript_messages else []
                    if not conclude_messages or conclude_messages[-1].get("role") != "user":
                        conclude_messages.append(
                            {"role": "user", "content": "Please conclude the interview and summarize my scorecard next."}
                        )
                    try:
                        msg_content = await _stream_llm_response(
                            conclude_messages,
                            websocket,
                            conclude_turn_prompt,
                            provider=provider,
                            tts_queue=persistent_tts_queue,
                            tts_enabled=session_data["tts_enabled"],
                            tts_generation=session_data["tts_generation"],
                        )
                    except Exception as e:
                        logger.warning(f"Concluding remark stream failed: {e}")
                        msg_content = ""

                    msg_content = clean_spoken_response(msg_content)
                    ok_conclude, _ = validate_clean_spoken_turn(msg_content, forbid_question=True)
                    if not ok_conclude:
                        non_q = [s.strip() for s in re.split(r"(?<=[.!])\s+", msg_content) if s.strip() and "?" not in s]
                        trimmed_wrap = " ".join(non_q).strip()
                        msg_content = (
                            trimmed_wrap
                            if trimmed_wrap and len(trimmed_wrap.split()) >= 5
                            else f"Thank you for your time today, {safe_name}! That concludes our interview session. I'll now prepare your detailed 360-degree scorecard."
                        )

                conclude_frame = {
                    "role": "interviewer",
                    "type": "concluding",
                    "content": msg_content,
                    "question_number": curr_q,
                    "total_questions": total_questions,
                }
                session_data["history"].append(dict(conclude_frame))
                await _safe_send_json(websocket, conclude_frame)

                await _generate_feedback_report(
                    websocket, session_id, session_data, role, company, provider,
                    total_questions=total_questions
                )

                await _safe_close(websocket, code=1000)
                break

            elif should_probe_same_phase:
                session_data["phase_probe_count"][curr_q] = probe_count_for_phase + 1
                session_data["total_probes"] = total_probes + 1

                guidance = build_evaluation_guidance(last_ev.weak_areas, last_ev.strong_areas, last_ev.verdict)
                adaptive_instruction = (
                    build_hint_instruction(guidance)
                    if wants_hint
                    else build_followup_instruction(guidance, last_ev.follow_up_prompt or "")
                )
                off_topic_note = (
                    "The candidate went off-topic or skipped key assumptions — firmly redirect them back to the active question."
                    if last_ev.off_topic else ""
                )
                probe_prompt = (
                    f"{system_prompt}\n\n"
                    f"CURRENT INTERVIEW STAGE (STAY ON CURRENT TOPIC): {curr_spec['phase_title']}\n"
                    f"TARGET CONCEPTS: {curr_spec['concept_guidance']}\n"
                    f"{adaptive_instruction}\n"
                    f"{off_topic_note}\n"
                    f"SUGGESTED FOLLOW-UP FOCUS: {last_ev.follow_up_prompt or curr_spec['concept_guidance']}\n"
                    "Keep your response under 45 words total, acknowledge accurately (no false praise), and ask ONE crisp follow-up on the active topic."
                )

                try:
                    msg_content = await _stream_llm_response(
                        transcript_messages,
                        websocket,
                        probe_prompt,
                        provider=provider,
                        tts_queue=persistent_tts_queue,
                        tts_enabled=session_data["tts_enabled"],
                        tts_generation=session_data["tts_generation"],
                    )
                except Exception as e:
                    logger.warning(f"Follow-up probe stream failed: {e}")
                    msg_content = ""

                msg_content = clean_spoken_response(msg_content)
                if not msg_content:
                    msg_content = last_ev.follow_up_prompt or (
                        "Let's focus on the core constraint here — how would you structure the step-by-step approach?"
                        if wants_hint
                        else "Could you walk through how that choice holds up under key edge cases or scaling trade-offs?"
                    )

                probe_frame = {
                    "role": "interviewer",
                    "type": "question",
                    "is_follow_up": True,
                    "content": msg_content,
                    "question_number": curr_q,
                    "total_questions": total_questions,
                    "phase_title": f"{curr_spec['phase_title']} (Follow-Up)",
                    "requires_code": curr_spec.get("requires_code", False),
                }
                session_data["history"].append(dict(probe_frame))
                await asyncio.to_thread(update_session_state, session_id, chat_history=_build_persisted_history(session_data))
                await _safe_send_json(websocket, probe_frame)

            else:
                next_q = curr_q + 1
                phase_spec = get_interview_phase_spec(
                    next_q,
                    total_questions,
                    role=role,
                    company=company,
                    q2_topic=session_data.get("q2_topic"),
                    q3_archetype=session_data.get("q3_archetype"),
                    avoid_q2=session_data.get("avoid_q2"),
                )

                adaptive_block = (
                    build_evaluation_guidance(last_ev.weak_areas, last_ev.strong_areas, last_ev.verdict)
                    if last_ev is not None else ""
                )

                company_ctx_line = (
                    "RESUME ANCHOR: Pick ONE project the candidate ALREADY BUILT in their resume and ask how they actually implemented, structured, or debugged it in past tense. NEVER ask 'Imagine you need to design...'."
                    if next_q == 4
                    else f"COMPANY CONTEXT ({company}): Ground naturally in {phase_spec['company_context']}."
                )
                stage_guard_line = (
                    f"STAGE RULE: Ask ONE concrete LLD scenario (APIs, schema, workflow) for {company}; NEVER ask 'how does your experience fit into {company}' or culture-fit values here."
                    if next_q == 5
                    else (
                        "STAGE RULE: Ask ONE genuine closing engineering alignment question ending with (?); NEVER say goodbye or end the session on this turn."
                        if next_q == 6
                        else ""
                    )
                )

                turn_prompt = (
                    f"{system_prompt}\n\n"
                    f"NEXT INTERVIEW TURN ({next_q} of {total_questions} — {phase_spec.get('stage_name', phase_spec['phase_title'])}):\n"
                    f"OBJECTIVE: {phase_spec['phase_goal']}\n"
                    f"TARGET CONCEPTS: {phase_spec['concept_guidance']}\n"
                    f"{company_ctx_line}\n"
                    f"{stage_guard_line}\n"
                    f"{adaptive_block}\n\n"
                    "INSTRUCTIONS FOR THIS TURN:\n"
                    "1. Give a concise, encouraging 1-sentence reaction bridging from the candidate's previous answer (honest if weak).\n"
                    f"2. Ask ONE clear question on: {phase_spec['concept_guidance']}.\n"
                    "3. Keep difficulty approachable for a fresher candidate — focus on conceptual understanding, never trick questions.\n"
                    "4. Keep the total spoken turn under 40-55 words."
                )

                problem_card = None
                try:
                    if phase_spec.get("requires_brief_card"):
                        msg_content, problem_card = await _generate_challenge_brief_turn(
                            websocket=websocket,
                            transcript_messages=transcript_messages,
                            role=role,
                            company=company,
                            phase_spec=phase_spec,
                            provider=provider,
                            profile=session_data["profile"],
                            tts_queue=persistent_tts_queue,
                            tts_enabled=session_data["tts_enabled"],
                            tts_generation=session_data["tts_generation"],
                            fallback_system_prompt=system_prompt,
                            fallback_turn_prompt=turn_prompt,
                            avoid_titles=session_data.get("avoid_q3"),
                        )
                    else:
                        msg_content = await _stream_llm_response(
                            transcript_messages,
                            websocket,
                            turn_prompt,
                            provider=provider,
                            tts_queue=persistent_tts_queue,
                            tts_enabled=session_data["tts_enabled"],
                            tts_generation=session_data["tts_generation"],
                        )
                except Exception as e:
                    logger.warning(f"Turn {next_q} stream failed: {e}")
                    msg_content = ""

                msg_content = clean_spoken_response(msg_content)
                forbid_hypothetical = (next_q == 4)
                ok_turn, _reasons = validate_clean_spoken_turn(
                    msg_content,
                    require_question=not bool(phase_spec.get("requires_brief_card")),
                    forbid_hypothetical=forbid_hypothetical,
                )
                if (
                    not msg_content
                    or looks_like_premature_goodbye(msg_content)
                    or (forbid_hypothetical and looks_like_hypothetical_design(msg_content))
                    or (not ok_turn and (len(msg_content.strip()) < 10 or "?" not in msg_content))
                ):
                    if next_q == 2:
                        topic_label = (session_data.get("q2_topic") or {}).get("topic", "core computer science fundamentals")
                        msg_content = f"Let's move to core fundamentals: how would you explain {topic_label} in simple practical terms?"
                    elif next_q == 4:
                        proj_name = _extract_built_project_name(resume_summary)
                        if proj_name:
                            msg_content = (
                                f"In the {proj_name} project you already built, how did you structure its main implementation "
                                "and solve the toughest technical issue?"
                            )
                        else:
                            msg_content = (
                                "In the main project you already built from your resume, how did you design its data flow, "
                                "pick your core stack, and debug the toughest technical challenge?"
                            )
                    elif next_q == 5:
                        msg_content = f"Imagine designing a lightweight feature for {role} at {company}: how would you structure the main endpoints and database schema?"
                    elif next_q == 6:
                        msg_content = f"When building user-facing features at {company}, what engineering practice matters most to you for reliability and user trust?"
                    else:
                        msg_content = f"For our next topic in this {role} interview, how would you approach {phase_spec['phase_goal'].lower()}?"

                next_frame = {
                    "role": "interviewer",
                    "type": "question",
                    "content": msg_content,
                    "question_number": next_q,
                    "total_questions": total_questions,
                    "phase_title": phase_spec["phase_title"],
                    "requires_code": phase_spec.get("requires_code", False),
                    "problem_card": problem_card,
                }
                session_data["history"].append(dict(next_frame))
                session_data["question_count"] = next_q

                await asyncio.to_thread(update_session_state, session_id, chat_history=_build_persisted_history(session_data))
                await _safe_send_json(websocket, next_frame)

    except (WebSocketDisconnect, RuntimeError):
        logger.info(f"WebSocket client disconnected for session {session_id}")
    except Exception as e:
        logger.error(f"WebSocket error in interview {session_id}: {e}", exc_info=True)
    finally:
        try:
            session_data["tts_generation"] += 1
            await persistent_tts_queue.put(None)
            await asyncio.wait_for(tts_worker_task, timeout=2)
        except Exception:
            if not tts_worker_task.done():
                tts_worker_task.cancel()
        try:
            if session_data and session_data.get("history"):
                await asyncio.to_thread(update_session_state, session_id, chat_history=_build_persisted_history(session_data))
        except Exception:
            pass
        if active_session_key in active_sessions:
            del active_sessions[active_session_key]
        logger.info(f"Session {session_id} cleanup finished.")
