"""
Interview Evaluator — ultra-fast private per-answer judge.

Runs AFTER the candidate answers but BEFORE the interviewer speaks, producing a
compact `AnswerEvaluation` (score, verdict, weak/strong tags, next_action, and
optional follow-up). Comprehensive gold-standard model answers are reserved for
the final 360-degree scorecard so turn latency stays minimal.
"""
from __future__ import annotations

import asyncio
from loguru import logger

from app.core.config import settings
from app.core import provider_health
from app.core.interview.llm import (
    _apply_provider_cooldown,
    _extra_body_for_model,
    _extract_rate_limit_wait_secs,
    _get_openai_client,
    _is_rate_limit_error,
    _is_retryable_model_error,
    _is_under_cooldown,
    _provider_has_key,
)
from app.core.interview.schemas import AnswerEvaluation
from app.core.llm_config import LLMConfigManager, parse_model_candidates


# Process-lifetime telemetry: how often the LLM judge is unavailable and the
# deterministic heuristic carries scoring. Detects provider/accuracy regressions.
RULE_FALLBACK_USED = {"count": 0}


EVALUATOR_SYSTEM_PROMPT = """You are a fast interviewer EVALUATOR judging a candidate's single answer — do NOT role-play as the interviewer.

Output ONLY a single compact JSON object with these exact keys:
{
  "score": <integer 0-100 on strict 100-point rubric>,
  "verdict": "weak" | "acceptable" | "strong",
  "off_topic": <bool, true if the answer ignores or evades the question>,
  "hint_needed": <bool, true if the candidate is stuck or very shallow>,
  "next_action": "hint" | "followup" | "advance",
  "weak_areas": ["<max 3 short tags>"],
  "strong_areas": ["<max 3 short tags>"],
  "follow_up_prompt": "<1 concise question>"
}
Rules:
- Keep score strictly aligned with verdict on a raw 0-100 integer scale (NEVER output 1-5 or 1-10 ratings):
  * 0-15 weak: non-answer, name-only on a multi-part question, empty, "idk"/"skip", or off-topic under ~8 words with zero substance.
  * 16-49 weak: shallow, confused, or missing core explanation.
  * 50-74 acceptable: basic understanding with noticeable gaps.
  * 75-89 strong: solid fresher explanation.
  * 90-100 strong: exceptional clarity and depth.
- next_action: "hint" when verdict is "weak" or off_topic=true; "followup" when verdict is "strong" and a drill-down on their claim or edge case adds signal; else "advance".
- follow_up_prompt: if verdict is "weak" or off_topic, write 1 supportive nudge/hint probing the missing core idea; if verdict is "strong", write 1 sharp follow-up question probing a specific claim, edge case, or trade-off they just mentioned; if "acceptable", return "".
- Never invent concepts the candidate did not mention.
"""


def _build_evaluator_user_prompt(
    phase: int,
    question: str,
    answer: str,
    experience_level: str,
    candidate_context: str = "",
) -> str:
    context_block = f"Candidate profile so far:\n{candidate_context}\n\n" if candidate_context else ""
    safe_q = (question or "")[:1000]
    safe_a = (answer or "")[:6000]
    phase_rule = (
        "PHASE 1 RULE: Keep Phase 1 strictly as an intro warm-up — for any clear intro covering education and skills, "
        'prefer next_action="advance" so resume project architecture waits for Phase 4. Only use "hint" if shallow/incomplete; '
        "never ask deep project architecture follow-ups during Phase 1.\n\n"
        if phase == 1
        else ""
    )
    return (
        f"{context_block}"
        f"Phase: {phase}\n"
        f"Experience level: {experience_level}\n\n"
        f"QUESTION ASKED:\n{safe_q}\n\n"
        f"CANDIDATE ANSWER:\n{safe_a}\n\n"
        f"{phase_rule}"
        "Evaluate this single answer and return ONLY the compact JSON object."
    )


def _rule_based_evaluation(question: str, answer: str) -> AnswerEvaluation:
    """Deterministic heuristic evaluation used when the LLM judge is unavailable."""
    text = (answer or "").strip()
    if not text:
        return AnswerEvaluation(
            score=0.0,
            verdict="weak",
            off_topic=True,
            hint_needed=True,
            next_action="hint",
            weak_areas=["empty response"],
            follow_up_prompt="What initial assumptions would you make about input scale and constraints?",
        )

    lower = text.lower()
    non_stub_lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip()
        and not line.strip().startswith("# Write your solution code here")
        and line.strip() not in ("def solution():", "pass", "```python", "```")
    ]
    evasion_phrases = ("i don't know", "i dont know", "no idea", "not sure", "skip this", "pass")
    if not non_stub_lines or (len(text.split()) <= 8 and any(p in lower for p in evasion_phrases)):
        return AnswerEvaluation(
            score=5.0,
            verdict="weak",
            off_topic=False,
            hint_needed=True,
            next_action="hint",
            weak_areas=["unanswered / skipped concept"],
            follow_up_prompt="Let's break it down simply: what core inputs and outputs are we dealing with here?",
        )

    words = len(text.split())
    q_words = max(1, len(str(question).split()))
    ratio = words / q_words

    if words < 5:
        return AnswerEvaluation(
            score=8.0,
            verdict="weak",
            hint_needed=True,
            next_action="hint",
            weak_areas=["minimal / non-substantive response"],
            follow_up_prompt="Could you expand beyond a few words with your background, skills, or reasoning?",
        )
    if words < 12:
        return AnswerEvaluation(
            score=18.0,
            verdict="weak",
            hint_needed=True,
            next_action="hint",
            weak_areas=["very short answer"],
            follow_up_prompt="Could you walk through a concrete example or trade-off for this approach?",
        )
    if words < 25 or ratio < 0.5:
        return AnswerEvaluation(
            score=35.0,
            verdict="weak",
            hint_needed=True,
            next_action="hint",
            weak_areas=["lacks depth / detail"],
            follow_up_prompt="How would your solution handle edge cases like empty, negative, or duplicate inputs?",
        )
    if words < 60:
        return AnswerEvaluation(
            score=72.0,
            verdict="acceptable",
            next_action="advance",
        )
    return AnswerEvaluation(
        score=84.0,
        verdict="strong",
        next_action="followup",
        follow_up_prompt="Nice explanation — could you briefly walk through the time and space complexity or one possible trade-off?",
    )


async def evaluate_answer(
    question: str,
    answer: str,
    phase: int,
    experience_level: str = "fresher",
    candidate_context: str = "",
    provider: str = "groq",
) -> AnswerEvaluation:
    """Evaluate one answer. Returns a valid `AnswerEvaluation` — never raises."""
    config = LLMConfigManager.get_agent_config("interview_evaluator")
    fallback_chain = config["fallback_chain"]

    if provider and provider not in fallback_chain:
        chain = [provider] + fallback_chain
    elif provider:
        chain = [provider] + [p for p in fallback_chain if p != provider]
    else:
        chain = fallback_chain

    configured_chain = [p for p in chain if _provider_has_key(p)]
    active_chain = [p for p in configured_chain if not _is_under_cooldown(p)] or configured_chain

    user_prompt = _build_evaluator_user_prompt(phase, question or "", answer or "", experience_level, candidate_context)
    last_err: Exception | None = None

    for provider_name in active_chain:
        client = _get_openai_client(provider_name)
        if provider_name in ("google", "gemini"):
            models_to_try = parse_model_candidates(settings.GOOGLE_MODEL)
        else:
            agent_model = LLMConfigManager.get_model_for_agent("interview_evaluator")
            models_to_try = parse_model_candidates(agent_model) + [
                m for m in parse_model_candidates(settings.GROQ_MODEL)
                if m not in parse_model_candidates(agent_model)
            ]

        for model_name in models_to_try:
            try:
                req_kwargs: dict = {
                    "model": model_name,
                    "messages": [
                        {"role": "system", "content": EVALUATOR_SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                    "response_format": {"type": "json_object"},
                    "temperature": 0.2,
                    "max_tokens": 900,
                }
                extra_body = _extra_body_for_model(provider_name, model_name)
                if extra_body:
                    req_kwargs["extra_body"] = extra_body
                resp = await asyncio.wait_for(
                    client.chat.completions.create(**req_kwargs),
                    timeout=12.0,
                )
                content = (resp.choices[0].message.content or "").strip()

                if not content:
                    raise ValueError("Evaluator returned empty content")

                ev = AnswerEvaluation.from_raw(content)
                provider_health.record_provider_success(provider_name)
                logger.info(
                    f"[interview] Evaluator -> phase={phase} score={ev.score} "
                    f"verdict={ev.verdict} action={ev.next_action} (provider={provider_name}, model={model_name})"
                )
                return ev
            except Exception as e:
                logger.warning(f"[interview] Evaluator LLM failed for {provider_name} ({model_name}): {e}")
                last_err = e
                if _is_retryable_model_error(e):
                    continue
                break

        if last_err and _is_rate_limit_error(last_err):
            _apply_provider_cooldown(provider_name, _extract_rate_limit_wait_secs(last_err) or 15.0)

    if last_err:
        logger.warning(f"[interview] Evaluator used rule-based fallback ({last_err.__class__.__name__})")
    RULE_FALLBACK_USED["count"] += 1

    ev = _rule_based_evaluation(question or "", answer or "")
    logger.info(f"[interview] Evaluator (rule-based) -> phase={phase} score={ev.score} verdict={ev.verdict}")
    return ev