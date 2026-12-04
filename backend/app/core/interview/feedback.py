"""
Interview Feedback — 360-degree structured final evaluation and performance scorecard.
"""
from __future__ import annotations

import re
import json
from typing import Any, Optional, Dict, List

from loguru import logger
from pydantic import BaseModel, Field

from app.core.interview.prompts import build_scoring_rubric
from app.core.interview.schemas import _coerce_optional_score, _coerce_score, _coerce_string_list


def build_structured_feedback_prompt(
    role: str,
    company: str,
    total_questions: int = 6,
) -> str:
    """System prompt for the 360-degree JSON evaluation report."""
    rubric = build_scoring_rubric(role)
    return (
        f"You are the Hiring Committee evaluating a fresher candidate at {company}.\n"
        f"Role: {role} (Fresher level)\n\n"
        f"SCORING RUBRIC:\n{rubric}\n\n"
        "Your task: produce an objective, accuracy-grounded 360-degree candidate evaluation scorecard based STRICTLY on `answered_phases`, `phase_evaluations`, and `transcript`.\n"
        "ACCURACY RULES:\n"
        "- Never invent strengths or answers the candidate did not actually give. Return `\"strengths\": []` when no real strengths were shown.\n"
        "- Evaluate ONLY rounds present in `answered_phases`. If later technical, coding, project, or company rounds appear in `unreached_phases`, NEVER claim the candidate failed or ignored unasked prompts — note clearly that the session ended early.\n"
        "- Category scores (0-100 integer or `null`): score `communication` if at least 1 answer was given (use 0-15 for name-only, empty, or evasive replies). Set `technical_depth` to `null` if no technical/coding/project round (Q2-Q5) was answered; set `problem_solving` to `null` if no coding/design round (Q3/Q5) was answered; set `culture_fit` to `null` if Q4/Q6 were not reached.\n"
        "- Penalize skipped, name-only, empty, shallow, or off-topic answers honestly (0-15 for non-answers/name-only, 16-49 for weak attempts).\n"
        "- Include `question_reviews` ONLY for rounds listed in `answered_phases` (matching their actual performance on a 0-100 integer scale).\n\n"
        "Return ONLY a single valid JSON object with EXACTLY this structure:\n"
        "{\n"
        '  "overall_score": 82.0,\n'
        '  "hiring_verdict": "Strong Hire" | "Hire" | "Leaning Hire" | "Leaning No Hire" | "No Hire",\n'
        '  "executive_summary": "Comprehensive 1-2 sentence assessment of candidate capability and readiness.",\n'
        '  "category_scores": {\n'
        '    "technical_depth": 85.0,\n'
        '    "problem_solving": 80.0,\n'
        '    "communication": 88.0,\n'
        '    "culture_fit": 82.0\n'
        "  },\n"
        '  "strengths": ["Max 3 concise strengths demonstrated"],\n'
        '  "improvements": ["Max 3 concise growth areas"],\n'
        '  "advice": ["Max 2 concise high-yield study topics"],\n'
        '  "question_reviews": [\n'
        '    {\n'
        '      "question_number": 1,\n'
        '      "question": "Short summary of question asked",\n'
        '      "score": 85.0,\n'
        '      "candidate_takeaway": "1 concise sentence on what candidate answered well or missed",\n'
        '      "gold_standard_answer": "1-2 concise fresher-friendly sentences summarizing the ideal approach"\n'
        "    }\n"
        "  ]\n"
        "}"
    )


class QuestionReviewItem(BaseModel):
    question_number: int = 1
    question: str = ""
    score: float = 0.0
    candidate_takeaway: str = ""
    gold_standard_answer: str = ""


class FeedbackReport(BaseModel):
    overall_score: float = Field(ge=0, le=100)
    hiring_verdict: str = "Incomplete"
    executive_summary: str = ""
    category_scores: Dict[str, Optional[float]] = Field(default_factory=lambda: {
        "technical_depth": None,
        "problem_solving": None,
        "communication": None,
        "culture_fit": None,
    })
    strengths: List[str] = Field(default_factory=list)
    improvements: List[str] = Field(default_factory=list)
    advice: List[str] = Field(default_factory=list)
    question_reviews: List[QuestionReviewItem] = Field(default_factory=list)


def parse_feedback_report(raw: Any) -> FeedbackReport | None:
    """Tolerant parser for the structured 360 feedback JSON. Returns None if unusable."""
    if isinstance(raw, str):
        text = raw.strip()
        # strip fences
        m = re.search(r"```(?:json)?\s*(.*?)\s*```", text, re.DOTALL)
        if m:
            text = m.group(1).strip()
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            text = text[start : end + 1]
        try:
            raw = json.loads(text)
        except Exception:
            return None
    if not isinstance(raw, dict):
        return None

    overall_val = _coerce_optional_score(
        raw.get("overall_score", raw.get("score", raw.get("final_score", raw.get("rating")))),
        strict_100=True,
    )
    if overall_val is None:
        return None
    overall = overall_val

    # Determine verdict
    raw_verdict = str(raw.get("hiring_verdict", raw.get("verdict", ""))).strip()
    if not raw_verdict:
        if overall >= 88: raw_verdict = "Strong Hire"
        elif overall >= 75: raw_verdict = "Hire"
        elif overall >= 65: raw_verdict = "Leaning Hire"
        elif overall >= 50: raw_verdict = "Leaning No Hire"
        else: raw_verdict = "No Hire"

    # Category scores (preserve None for unassessed categories rather than fabricating defaults)
    raw_cats = raw.get("category_scores") if isinstance(raw.get("category_scores"), dict) else {}
    category_scores = {
        key: _coerce_optional_score(raw_cats.get(key), strict_100=True)
        for key in ("technical_depth", "problem_solving", "communication", "culture_fit")
    }

    # Question reviews
    q_reviews: List[QuestionReviewItem] = []
    raw_reviews = raw.get("question_reviews", [])
    if isinstance(raw_reviews, list):
        for idx, qr in enumerate(raw_reviews, start=1):
            if isinstance(qr, dict):
                q_reviews.append(QuestionReviewItem(
                    question_number=qr.get("question_number", idx),
                    question=str(qr.get("question", "")).strip(),
                    score=_coerce_score(qr.get("score"), strict_100=True, default=round(overall, 1)),
                    candidate_takeaway=str(qr.get("candidate_takeaway", qr.get("feedback", ""))).strip(),
                    gold_standard_answer=str(qr.get("gold_standard_answer", qr.get("model_answer", ""))).strip(),
                ))

    return FeedbackReport(
        overall_score=round(max(0.0, min(100.0, overall)), 1),
        hiring_verdict=raw_verdict,
        executive_summary=str(raw.get("executive_summary", raw.get("summary", "")) or "").strip(),
        category_scores=category_scores,
        strengths=_coerce_string_list(raw.get("strengths", []))[:5],
        improvements=_coerce_string_list(raw.get("improvements", raw.get("areas_of_improvement", [])))[:5],
        advice=_coerce_string_list(raw.get("advice", raw.get("actionable_advice", [])))[:4],
        question_reviews=q_reviews,
    )


def render_feedback_markdown(report: FeedbackReport) -> str:
    """Render a structured report into rich markdown matching expected contracts."""
    def bullets(items: list[str], default: str) -> str:
        items = [str(i).strip() for i in items if str(i).strip()]
        if not items:
            return f"- {default}"
        return "\n".join(f"- {i[:140]}" for i in items)

    def fmt_cat(key: str) -> str:
        val = report.category_scores.get(key)
        return f"{int(round(val))}%" if isinstance(val, (int, float)) else "Not Assessed"

    if report.overall_score < 20:
        default_summary = "Minimal or no substantive responses were recorded during this session."
    elif report.overall_score < 50:
        default_summary = "Session ended with incomplete coverage or foundational gaps across answered rounds."
    else:
        default_summary = "Evaluation summary generated from the completed interview rounds."

    summary = report.executive_summary or default_summary

    md_parts = [
        "That concludes our interview today. Thank you for your time. Here is your detailed performance analysis.\n",
        f"### 🎯 Hiring Verdict: **{report.hiring_verdict}** ({int(round(report.overall_score))}/100)\n",
        f"**Executive Summary:** {summary}\n",
        "**Category Breakdown:**",
        f"- **Technical Depth & Core Foundations:** {fmt_cat('technical_depth')}",
        f"- **Problem Solving & Complexity:** {fmt_cat('problem_solving')}",
        f"- **Structured Communication:** {fmt_cat('communication')}",
        f"- **Culture & Principle Alignment:** {fmt_cat('culture_fit')}\n",
        "**Strengths:**",
        f"{bullets(report.strengths, 'No clear strengths demonstrated in the submitted responses')}\n",
        "**Areas of Improvement:**",
        f"{bullets(report.improvements, 'Provide structured, detailed responses across all interview rounds')}\n",
        "**Actionable Advice:**",
        f"{bullets(report.advice, 'Practice concise structured introductions and core fundamentals for the role')}\n",
    ]

    if report.question_reviews:
        md_parts.append("### 🔍 Question-by-Question Gold-Standard Review\n")
        for qr in report.question_reviews:
            q_title = qr.question if qr.question else f"Question {qr.question_number}"
            md_parts.append(f"#### Q{qr.question_number}: {q_title}")
            if qr.candidate_takeaway:
                md_parts.append(f"*Assessment:* {qr.candidate_takeaway}")
            if qr.gold_standard_answer:
                md_parts.append(f"**Staff-Engineer Gold-Standard:**\n> {qr.gold_standard_answer}\n")

    md_parts.append(f"OVERALL SCORE : {int(round(report.overall_score))}/100")
    return "\n".join(md_parts)


def average_phase_scores(phase_scores: list[float]) -> float | None:
    """Mean of recorded per-phase scores, or None when empty."""
    if not phase_scores:
        return None
    return round(sum(phase_scores) / len(phase_scores), 1)


def verdict_from_score(score: float, is_incomplete: bool = False) -> str:
    """Map numeric 0-100 score consistently to standardized hiring verdict."""
    if is_incomplete and score < 50:
        return "Incomplete"
    if score >= 88:
        return "Strong Hire"
    if score >= 75:
        return "Hire"
    if score >= 65:
        return "Leaning Hire"
    if score >= 50:
        return "Leaning No Hire"
    return "No Hire"


_CATEGORY_PHASE_MAP: dict[str, set[int]] = {
    "communication": {1, 2, 3, 4, 5, 6},
    "technical_depth": {2, 3, 4, 5},
    "problem_solving": {3, 5},
    "culture_fit": {4, 6},
}


def build_fallback_feedback_report(
    final_score: float,
    verdict: str,
    answered_phases: list[int],
    phase_evaluations: list[dict],
    total_questions: int = 6,
) -> FeedbackReport:
    """Build an accurate structured scorecard when LLM JSON generation is unavailable."""
    eval_by_phase = {int(pe["phase"]): pe for pe in phase_evaluations if pe.get("phase")}
    answered_count = len(answered_phases) or len(eval_by_phase)

    if answered_count <= 0:
        summary = "No candidate answers were recorded during this session."
    elif answered_count < total_questions:
        summary = (
            f"Interview concluded early after {answered_count} of {total_questions} rounds; "
            "unreached rounds were marked Not Assessed."
        )
    else:
        summary = "Structured evaluation compiled from completed round assessments."

    weak_notes = []
    strong_notes = []
    q_reviews: list[QuestionReviewItem] = []
    for pe in phase_evaluations:
        weak_notes.extend(pe.get("weak_areas") or [])
        strong_notes.extend(pe.get("strong_areas") or [])
        q_num = int(pe.get("phase") or len(q_reviews) + 1)
        weak_str = ", ".join(pe.get("weak_areas") or [])
        q_reviews.append(QuestionReviewItem(
            question_number=q_num,
            question=str(pe.get("phase_title") or pe.get("question") or f"Question {q_num}"),
            score=round(float(pe.get("score", final_score)), 1),
            candidate_takeaway=(
                f"Needs work on: {weak_str}." if weak_str
                else ("Solid response in this round." if float(pe.get("score", 0)) >= 65 else "Limited depth recorded.")
            ),
            gold_standard_answer="",
        ))

    if not q_reviews and answered_phases:
        for q_num in answered_phases:
            pe = eval_by_phase.get(q_num, {})
            q_reviews.append(QuestionReviewItem(
                question_number=q_num,
                question=str(pe.get("phase_title") or f"Question {q_num}"),
                score=round(float(pe.get("score", final_score)), 1),
                candidate_takeaway="Limited evidence recorded.",
                gold_standard_answer="",
            ))

    return FeedbackReport(
        overall_score=round(max(0.0, min(100.0, final_score)), 1),
        hiring_verdict=verdict,
        executive_summary=summary,
        category_scores={key: None for key in _CATEGORY_PHASE_MAP},
        strengths=list(dict.fromkeys(strong_notes))[:3],
        improvements=list(dict.fromkeys(weak_notes))[:3] or ["Complete more rounds with detailed examples."],
        advice=["Practice structured answers using concrete project or technical details."],
        question_reviews=q_reviews,
    )


def reconcile_scorecard_with_evidence(
    report: FeedbackReport,
    answered_phases: list[int],
    phase_evaluations: list[dict],
    final_score: float,
    total_questions: int = 6,
) -> FeedbackReport:
    """Keep scorecard verdict, category availability, and question scores grounded in answered phases."""
    phase_set = {int(p) for p in answered_phases}
    eval_by_phase = {int(pe["phase"]): pe for pe in phase_evaluations if pe.get("phase")}
    if not phase_set and eval_by_phase:
        phase_set = set(eval_by_phase.keys())

    is_incomplete = len(phase_set) < total_questions
    report.overall_score = round(max(0.0, min(100.0, final_score)), 1)
    report.hiring_verdict = verdict_from_score(report.overall_score, is_incomplete=is_incomplete)

    reconciled_cats: dict[str, Optional[float]] = {}
    for cat, required_phases in _CATEGORY_PHASE_MAP.items():
        active_phases = sorted(phase_set & required_phases)
        if not active_phases:
            reconciled_cats[cat] = None
            continue

        ev_scores = [float(eval_by_phase[p]["score"]) for p in active_phases if p in eval_by_phase]
        raw_cat = report.category_scores.get(cat)
        cat_val = float(raw_cat) if isinstance(raw_cat, (int, float)) else (
            round(sum(ev_scores) / len(ev_scores), 1) if ev_scores else report.overall_score
        )
        # Prevent weak per-phase answers from producing inflated category bars
        if ev_scores and max(ev_scores) < 50.0:
            cat_val = min(cat_val, round(max(ev_scores) + 5.0, 1), 49.0)
        reconciled_cats[cat] = round(max(0.0, min(100.0, cat_val)), 1)

    report.category_scores = reconciled_cats

    # Keep question reviews limited to actually answered phases & aligned with weak evaluations
    if phase_set:
        filtered_reviews = []
        for qr in report.question_reviews:
            if qr.question_number not in phase_set:
                continue
            pe = eval_by_phase.get(qr.question_number)
            if pe is not None:
                ev_score = float(pe.get("score", qr.score))
                if ev_score < 25.0 and qr.score > ev_score + 5.0:
                    qr.score = round(ev_score, 1)
                elif ev_score < 50.0 and qr.score > 49.0:
                    qr.score = 49.0
            filtered_reviews.append(qr)
        report.question_reviews = filtered_reviews

    has_real_strength = any(pe.get("strong_areas") for pe in phase_evaluations)
    if report.overall_score < 15.0 and not has_real_strength:
        report.strengths = []

    return report


def combine_final_score(
    report_score: float | None,
    phase_scores: list[float],
    answered_count: int | None = None,
    total_questions: int | None = None,
) -> float:
    """Blend holistic report score with per-phase evidence and apply fair completion weighting."""
    phase_avg = average_phase_scores(phase_scores)

    if answered_count is not None and answered_count <= 0 and not phase_scores:
        logger.info("[interview] Zero answered questions — assigning 0.0 final score.")
        return 0.0

    if report_score is not None and phase_avg is not None:
        blended = round(0.5 * report_score + 0.5 * phase_avg, 1)
    elif report_score is not None:
        blended = report_score
    elif phase_avg is not None:
        blended = phase_avg
    else:
        logger.warning("[interview] No report score and no phase scores — returning 0.0")
        return 0.0

    # Cap incomplete interviews strictly by completion ratio without an inflated baseline floor.
    if answered_count is not None and total_questions and total_questions > 0 and answered_count < total_questions:
        completion_ratio = max(0.0, min(1.0, answered_count / total_questions))
        max_ceiling = round(100.0 * completion_ratio, 1)
        if blended > max_ceiling:
            logger.info(
                f"[interview] Applying incomplete-session ceiling: "
                f"answered={answered_count}/{total_questions}, {blended} -> {max_ceiling}"
            )
            blended = max_ceiling

    return round(max(0.0, min(100.0, blended)), 1)