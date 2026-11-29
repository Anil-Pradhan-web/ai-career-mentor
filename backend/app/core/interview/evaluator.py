"""
Interview Evaluator — the private per-answer judge.

Runs AFTER the candidate answers but BEFORE the interviewer speaks, producing a
structured `AnswerEvaluation`. This is the foundation of accurate scoring and
real adaptive difficulty: the visible interviewer no longer has to evaluate,
decide, AND question in a single call.

Two tiers:
  1. LLM judge (cheap, non-streaming, JSON) — provider fallback chain.
  2. Deterministic rules fallback — never blocks the user when keys are missing
     or the provider fails.
"""
from __future__ import annotations

from loguru import logger

from app.core.config import settings
from app.core.observability import track_llm_call
from app.core.interview.llm import _get_openai_client, _is_under_cooldown, _apply_provider_cooldown
from app.core.interview.schemas import AnswerEvaluation
from app.core.llm_config import LLMConfigManager


# Process-lifetime telemetry: how often the LLM judge is unavailable and the
# deterministic heuristic carries scoring. Detects provider/accuracy regressions.
RULE_FALLBACK_USED = {"count": 0}


EVALUATOR_SYSTEM_PROMPT = """You are an expert interviewer EVALUATOR. Your job is to judge a candidate's answer to an interview question — you are NOT the interviewer and you do not ask questions.

Judge the answer for correctness, depth, structure, and communication against the expected level for the phase. Output ONLY a single valid JSON object with exactly these keys:
{
  "score": <0-100>,
  "verdict": "weak" | "acceptable" | "strong",
  "off_topic": <bool, true if the answer does not address the question>,
  "hint_needed": <bool, true if the candidate is clearly stuck or gave a very shallow answer>,
  "next_action": "hint" | "followup" | "advance",
  "weak_areas": ["<max 3 short tags, e.g. 'time complexity'>"],
  "strong_areas": ["<max 3 short tags>"],
  "ideal_model_answer": "<A comprehensive 10/10 Staff-Engineer Gold-Standard Answer demonstrating technical precision, architectural trade-offs, and STAR structure>",
  "company_principle_alignment": "<How well this answer reflects company values e.g. Operational Ownership, Scalability, Bias for Action>",
  "follow_up_prompt": "<Targeted follow-up probing edge cases or scalability if score < 75, else empty string>"
}
Rules:
- score 0-49 reject-level, 50-74 needs improvement, 75-89 strong, 90-100 exceptional (relative to the candidate's experience level).
- next_action: "hint" if verdict is weak (give guidance and let them retry), "followup" if verdict is strong (probe deeper), otherwise "advance".
- Empty arrays are allowed; never invent concepts the candidate did not mention.
- ideal_model_answer MUST be concrete and educational so the candidate immediately sees how an elite staff engineer would phrase the answer.
"""


def _build_evaluator_user_prompt(
    phase: int,
    question: str,
    answer: str,
    experience_level: str,
    candidate_context: str = "",
) -> str:
    context_block = f"Candidate profile so far:\n{candidate_context}\n\n" if candidate_context else ""
    return (
        f"{context_block}"
        f"Phase: {phase}\n"
        f"Experience level: {experience_level}\n\n"
        f"QUESTION ASKED:\n{question}\n\n"
        f"CANDIDATE ANSWER:\n{answer}\n\n"
        "Evaluate this single answer and return the JSON object."
    )


def _rule_based_evaluation(question: str, answer: str) -> AnswerEvaluation:
    """Deterministic heuristic evaluation used when the LLM judge is unavailable.

    Detects empty answers, boilerplate stubs, and explicit evasion before applying
    length-relative heuristics so weak answers reliably receive low scores and hints.
    """
    text = (answer or "").strip()
    if not text:
        return AnswerEvaluation(
            score=20.0,
            verdict="weak",
            off_topic=True,
            hint_needed=True,
            next_action="hint",
            weak_areas=["empty response"],
            ideal_model_answer="An elite answer directly addresses the core engineering challenge, analyzes time/space complexity, and handles edge cases.",
            company_principle_alignment="No response provided; missing active engagement.",
            follow_up_prompt="What initial assumptions would you make about input scale and constraints?"
        )

    lower = text.lower()
    # Strip unmodified boilerplate template code from word/content check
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
            score=22.0,
            verdict="weak",
            off_topic=False,
            hint_needed=True,
            next_action="hint",
            weak_areas=["unanswered / skipped concept"],
            ideal_model_answer="Even when uncertain, reason aloud from first principles about constraints, brute-force ideas, and trade-offs.",
            company_principle_alignment="Needs structured first-principles reasoning instead of skipping.",
            follow_up_prompt="Let's break it down simply: what core inputs and outputs are we dealing with here?"
        )

    words = len(text.split())
    q_words = max(1, len(str(question).split()))
    ratio = words / q_words

    if words < 12:
        return AnswerEvaluation(
            score=32.0,
            verdict="weak",
            hint_needed=True,
            next_action="hint",
            weak_areas=["very short answer"],
            ideal_model_answer="A complete answer explains the core solution step-by-step with practical examples and discusses trade-offs.",
            company_principle_alignment="Demonstrates initial awareness, but lacks execution depth.",
            follow_up_prompt="Could you walk through a concrete example or trade-off for this approach?"
        )
    if words < 25 or ratio < 0.5:
        return AnswerEvaluation(
            score=55.0,
            verdict="weak",
            hint_needed=True,
            next_action="hint",
            weak_areas=["lacks depth / detail"],
            ideal_model_answer="A strong answer structures the explanation clearly, references concrete mechanisms, and covers failure/edge cases.",
            company_principle_alignment="Shows basic understanding; needs deeper analysis of edge cases and reliability.",
            follow_up_prompt="How would your approach handle high concurrency or boundary edge cases?"
        )
    if words < 60:
        return AnswerEvaluation(
            score=72.0,
            verdict="acceptable",
            next_action="advance",
            ideal_model_answer="A 10/10 answer articulates design trade-offs, complexity bounds, and production observability.",
            company_principle_alignment="Solid technical reasoning aligned with engineering standards.",
            follow_up_prompt=""
        )
    return AnswerEvaluation(
        score=84.0,
        verdict="strong",
        next_action="followup",
        ideal_model_answer="An exceptional Staff-Engineer answer: addresses system constraints, failure modes, concurrency, and metrics-driven outcomes.",
        company_principle_alignment="Strong technical ownership and clear communication aligned with senior hiring bars.",
        follow_up_prompt="If traffic or data volume increases 100x, which bottleneck breaks first and how do you mitigate it?"
    )


async def evaluate_answer(
    question: str,
    answer: str,
    phase: int,
    experience_level: str = "fresher",
    candidate_context: str = "",
    provider: str = "groq",
) -> AnswerEvaluation:
    """Evaluate one answer. Returns a valid `AnswerEvaluation` — never raises.

    Prefers the LLM judge; falls back to deterministic heuristics on any
    provider failure or malformed output.
    """
    config = LLMConfigManager.get_agent_config("interview_evaluator")
    fallback_chain = config["fallback_chain"]

    if provider and provider not in fallback_chain:
        chain = [provider] + fallback_chain
    elif provider:
        chain = [provider] + [p for p in fallback_chain if p != provider]
    else:
        chain = fallback_chain

    user_prompt = _build_evaluator_user_prompt(phase, question or "", answer or "", experience_level, candidate_context)

    from app.core.llm_config import parse_model_candidates

    import time
    last_err: Exception | None = None

    for provider_name in chain:
        if _is_under_cooldown(provider_name):
            continue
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
                start = time.time()
                resp = await client.chat.completions.create(
                    model=model_name,
                    messages=[
                        {"role": "system", "content": EVALUATOR_SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.2,
                    max_tokens=512,
                )
                content = (resp.choices[0].message.content or "").strip()
                latency = time.time() - start
                input_tokens = max(1, (len(EVALUATOR_SYSTEM_PROMPT) + len(user_prompt)) // 4)
                output_tokens = max(1, len(content) // 4)
                try:
                    track_llm_call(provider_name, latency, input_tokens, output_tokens)
                except Exception:
                    pass

                if not content:
                    raise ValueError("Evaluator returned empty content")

                ev = AnswerEvaluation.from_raw(content)
                logger.info(
                    f"[interview] Evaluator → phase={phase} score={ev.score} "
                    f"verdict={ev.verdict} action={ev.next_action} (provider={provider_name}, model={model_name})"
                )
                return ev
            except Exception as e:
                logger.warning(f"[interview] Evaluator LLM failed for {provider_name} ({model_name}): {e}")
                last_err = e
                msg_lower = str(e).lower()
                if "404" in msg_lower or "model_not_found" in msg_lower or "unavailable for free" in msg_lower:
                    continue
                if "429" in msg_lower or "rate" in msg_lower:
                    continue
                break

        if last_err:
            msg_lower = str(last_err).lower()
            try:
                if "429" in msg_lower or "rate" in msg_lower:
                    _apply_provider_cooldown(provider_name)
            except Exception:
                pass

    if last_err:
        logger.warning(f"[interview] Evaluator used rule-based fallback ({last_err.__class__.__name__})")
    RULE_FALLBACK_USED["count"] += 1

    ev = _rule_based_evaluation(question or "", answer or "")
    logger.info(f"[interview] Evaluator (rule-based) → phase={phase} score={ev.score} verdict={ev.verdict}")
    return ev