"""
Interview Schemas — Pydantic models shared across the interview engine.

These give structured, validated shape to the previously freeform pieces:
  - CandidateProfile  → rolling candidate memory (was an unvalidated JSON blob)
  - AnswerEvaluation  → private per-answer evaluation (was implicit in the stream)
  - PhaseScore        → per-phase partial score, persisted for the final grade
"""
from __future__ import annotations

import json
import re
from typing import Any, Optional

from loguru import logger
from pydantic import BaseModel, Field


# Aliases a raw dict might use for each field, so LLM drift doesn't break us.
_VERDICT_ALIASES = {
    "strong": {"strong", "good", "excellent", "great", "pass", "correct", "hired"},
    "weak": {"weak", "poor", "bad", "fail", "incorrect", "wrong", "confused", "lost", "struggled", "off"},
    "acceptable": {"acceptable", "ok", "okay", "average", "fair", "adequate", "passable", "moderate", "partial"},
}
_ACTION_ALIASES = {
    "hint": {"hint", "simplify", "easier", "rephrase", "guide", "nudge", "help"},
    "followup": {"followup", "follow_up", "follow up", "deepen", "deep-dive", "deep dive", "probe", "dig", "dive"},
    "advance": {"advance", "next", "proceed", "continue", "move", "progress", "pass"},
}


def _first_of(data: dict, *keys: str, default: Any = "") -> Any:
    """Return the first non-empty value among the candidate keys."""
    for k in keys:
        v = data.get(k)
        if v is not None and v != "":
            return v
    return default


def _coerce_string_list(value: Any) -> list[str]:
    if not value:
        return []
    if isinstance(value, str):
        # Accept newline- or comma-delimited lists from the model
        return [s.strip() for s in re.split(r"[,;\n]", value) if s.strip()]
    if isinstance(value, list):
        out: list[str] = []
        for v in value:
            if isinstance(v, str) and v.strip():
                out.append(v.strip())
            elif isinstance(v, (int, float)):
                out.append(str(v))
        return out
    return []


def _coerce_optional_score(value: Any, *, strict_100: bool = True) -> float | None:
    """Coerce a score/rating to 0-100 float, returning None if absent or unparseable."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        val = float(value)
        if 0 <= val <= 100:
            if not strict_100 and 0 < val <= 5:
                return round(val * 20, 1)
            if not strict_100 and 5 < val <= 10:
                return round(val * 10, 1)
            return round(val, 1)
        if val < 0:
            return 0.0
        return None
    if isinstance(value, str):
        text = value.strip()
        if not text or text.lower() in ("null", "none", "n/a", "na", "not assessed"):
            return None
        m = re.search(r"(\d+(?:\.\d+)?)\s*/\s*(\d+)", text)
        if m:
            num, denom = float(m.group(1)), float(m.group(2))
            if denom > 0:
                return round(max(0.0, min(100.0, (num / denom) * 100)), 1)
        m = re.search(r"(\d+(?:\.\d+)?)\s*%", text)
        if m:
            v = float(m.group(1))
            return round(v, 1) if 0 <= v <= 100 else None
        m = re.search(r"(-?\d+(?:\.\d+)?)", text)
        if m:
            return _coerce_optional_score(float(m.group(1)), strict_100=strict_100)
    return None


def _coerce_score(value: Any, *, strict_100: bool = True, default: float = 0.0) -> float:
    """Coerce score/rating to a 0-100 float from any common format."""
    parsed = _coerce_optional_score(value, strict_100=strict_100)
    return default if parsed is None else parsed


def _reconcile_score_and_verdict(score: float, verdict: str, has_explicit_score: bool) -> float:
    """Guarantee numeric score matches qualitative verdict bounds (prevents e.g. score=100 + verdict=weak)."""
    if not has_explicit_score:
        return {"weak": 20.0, "acceptable": 65.0, "strong": 84.0}.get(verdict, 50.0)
    if verdict == "weak":
        return min(score, 49.0)
    if verdict == "acceptable":
        return max(50.0, min(score, 74.0))
    if verdict == "strong":
        return max(75.0, score)
    return score


def _coerce_verdict(value: Any) -> str:
    """Map any model wording back to one of strong/acceptable/weak."""
    if isinstance(value, str):
        text = value.strip().lower()
        for verdict, alias_set in _VERDICT_ALIASES.items():
            if text in alias_set:
                return verdict
        # token overlap (e.g. "very weak", "quite strong")
        tokens = set(re.split(r"\W+", text)) - {""}
        if tokens & _VERDICT_ALIASES["weak"]:
            return "weak"
        if tokens & _VERDICT_ALIASES["strong"]:
            return "strong"
        if tokens & _VERDICT_ALIASES["acceptable"]:
            return "acceptable"
        # fallback by numeric score
        score = _coerce_score(text, strict_100=True, default=50.0)
        if score >= 75:
            return "strong"
        if score >= 50:
            return "acceptable"
        return "weak"
    if isinstance(value, bool):
        return "strong" if value else "weak"
    return "acceptable"


def _coerce_action(value: Any, verdict: str) -> str:
    """Map model wording back to hint/followup/advance, defaulting from verdict."""
    if isinstance(value, str):
        text = value.strip().lower().replace("_", " ").replace("-", " ")
        for action, alias_set in _ACTION_ALIASES.items():
            if text in alias_set:
                return action
        tokens = set(re.split(r"\W+", text)) - {""}
        for action, alias_set in _ACTION_ALIASES.items():
            if tokens & alias_set:
                return action
    # Deterministic default from verdict:
    if verdict == "weak":
        return "hint"
    if verdict == "strong":
        return "advance"
    return "advance"


class CandidateProfile(BaseModel):
    """Validated rolling candidate profile injected into interviewer prompts."""

    weak_areas: list[str] = Field(default_factory=list)
    strong_areas: list[str] = Field(default_factory=list)
    communication_score: float = Field(default=100.0, ge=0, le=100)

    # ── Coercion helpers ────────────────────────────────────────────────────
    @classmethod
    def from_raw(cls, raw: Any) -> "CandidateProfile":
        """Parse a raw LLM JSON blob (str or dict) into a valid profile.

        Never raises: corrupt output degrades to a default instead of poisoning
        the next prompt with garbage.
        """
        if isinstance(raw, str):
            try:
                raw = json.loads(raw)
            except Exception:
                logger.warning("[interview] Rolling profile was not valid JSON — using default.")
                return cls()
        if not isinstance(raw, dict):
            return cls()

        comm = raw.get("communication_score", raw.get("communication", 100))
        try:
            comm = float(comm)
        except (TypeError, ValueError):
            comm = 100.0
        comm = max(0.0, min(100.0, comm))

        return cls(
            weak_areas=_coerce_string_list(raw.get("weak_areas", raw.get("weak", [])))[:12],
            strong_areas=_coerce_string_list(raw.get("strong_areas", raw.get("strong", [])))[:12],
            communication_score=round(comm, 1),
        )

    def to_prompt_text(self) -> str:
        """Compact, safe representation for insertion into system prompts."""
        weak = ", ".join(self.weak_areas) or "none so far"
        strong = ", ".join(self.strong_areas) or "none so far"
        return (
            f"WEAK AREAS: {weak}\n"
            f"STRONG AREAS: {strong}\n"
            f"COMMUNICATION SCORE: {self.communication_score:.1f}/100"
        )


class AnswerEvaluation(BaseModel):
    """Structured private evaluation of a single candidate answer."""

    score: float = Field(ge=0, le=100)
    verdict: str = "acceptable"  # weak | acceptable | strong
    off_topic: bool = False
    hint_needed: bool = False
    next_action: str = "advance"  # hint | followup | advance
    weak_areas: list[str] = Field(default_factory=list)
    strong_areas: list[str] = Field(default_factory=list)
    follow_up_prompt: Optional[str] = ""

    @classmethod
    def from_raw(cls, raw: Any) -> "AnswerEvaluation":
        """Coerce a raw LLM JSON dict into a valid evaluation (tolerant)."""
        if isinstance(raw, str):
            text = raw.strip()
            fence = re.search(r"```(?:json)?\s*(.*?)\s*```", text, re.DOTALL)
            if fence:
                text = fence.group(1).strip()
            start, end = text.find("{"), text.rfind("}")
            if start != -1 and end > start:
                text = text[start : end + 1]
            try:
                raw = json.loads(text)
            except Exception:
                return cls._error_default()
        if not isinstance(raw, dict):
            return cls._error_default()

        raw_score_val = _first_of(raw, "score", "rating", "marks", "grade", default=None)
        parsed_score = _coerce_optional_score(raw_score_val, strict_100=True)
        has_explicit_score = parsed_score is not None
        score = parsed_score if parsed_score is not None else 0.0

        raw_verdict = _first_of(raw, "verdict", "assessment", "result", "grade_level", default="")
        if raw_verdict != "":
            verdict = _coerce_verdict(raw_verdict)
        else:
            verdict = "strong" if score >= 75 else ("acceptable" if score >= 50 else "weak")

        score = _reconcile_score_and_verdict(score, verdict, has_explicit_score)

        action = _coerce_action(
            _first_of(raw, "next_action", "action", "next_step", "recommendation", default=""), verdict
        )

        off_topic = bool(raw.get("off_topic", raw.get("offtopic", False)))
        hint_needed = bool(raw.get("hint_needed", raw.get("needs_hint", raw.get("hint", False))))

        # Keep verdict & action aligned so weak/off-topic answers do not masquerade as advance
        if off_topic and action == "advance":
            action = "hint"
            hint_needed = True
        if verdict == "weak" and not hint_needed and action != "advance":
            hint_needed = True

        return cls(
            score=round(max(0.0, min(100.0, score)), 1),
            verdict=verdict,
            off_topic=off_topic,
            hint_needed=hint_needed,
            next_action=action,
            weak_areas=_coerce_string_list(raw.get("weak_areas", raw.get("weak", [])))[:6],
            strong_areas=_coerce_string_list(raw.get("strong_areas", raw.get("strong", [])))[:6],
            follow_up_prompt=str(raw.get("follow_up_prompt") or raw.get("follow_up") or "").strip(),
        )

    @classmethod
    def _error_default(cls) -> "AnswerEvaluation":
        """Last-resort evaluation when the model output is unusable."""
        return cls(
            score=50.0,
            verdict="acceptable",
            off_topic=False,
            hint_needed=False,
            next_action="advance",
            weak_areas=[],
            strong_areas=[],
            follow_up_prompt="",
        )


class ProblemCard(BaseModel):
    """Structured coding or system-design brief shown cleanly alongside spoken dialogue."""

    title: str = ""
    statement: str = ""
    example: str = ""
    constraints: list[str] = Field(default_factory=list)
    starter_code: str = ""
    starter_language: str = "python"

    @classmethod
    def from_raw(cls, raw: Any, default_language: str = "python") -> "ProblemCard | None":
        """Extract a clean `ProblemCard` from LLM JSON dict, returning None if unusable."""
        if not isinstance(raw, dict):
            return None
        title = str(raw.get("problem_title") or raw.get("title") or "").strip()
        statement = str(raw.get("problem_statement") or raw.get("statement") or raw.get("description") or "").strip()
        if not title and not statement:
            return None
        example = str(raw.get("example") or raw.get("sample_io") or "").strip()
        constraints = _coerce_string_list(raw.get("constraints", []))[:5]
        starter_code = str(raw.get("starter_code") or "").rstrip()
        lang = str(raw.get("starter_language") or raw.get("language") or default_language).strip().lower() or default_language
        return cls(
            title=title[:120],
            statement=statement[:1600],
            example=example[:500],
            constraints=constraints,
            starter_code=starter_code[:2000],
            starter_language=lang,
        )


class PhaseScore(BaseModel):
    """Per-phase partial score, used to weight the final grade."""

    phase: int = Field(ge=1, le=12)
    name: str = ""
    score: float = Field(ge=0, le=100)
    verdict: str = "acceptable"

    @classmethod
    def from_evaluation(cls, phase: int, name: str, ev: AnswerEvaluation) -> "PhaseScore":
        return cls(phase=phase, name=name, score=ev.score, verdict=ev.verdict)