"""
Interview Guardrails — enforce clean spoken output and sanitize TTS / display turns.
"""
from __future__ import annotations

import re

# Markdown / list / role-play signals that must never reach the candidate
_MARKDOWN_PATTERN = re.compile(r"(\*\*|##|```|`|^\s*[-•*]\s|\d+\.\s)", re.MULTILINE)
_EMOJI_PATTERN = re.compile(
    "[\U0001F000-\U0001FAFF☀-➿️☺-〿⬀-⯿←-⇿]"
)
_ROLEPLAY_PATTERN = re.compile(
    r"\b(as (the|the candidate|you are)|i'll (play|be) .?(the candidate|candidate)|let's switch|pretend to be (you|me))\b",
    re.IGNORECASE,
)
_META_PREFIX_RE = re.compile(r"^\s*(?:Interviewer|Question\s*\d+|Phase\s*\d+|Step\s*\d+)\s*:\s*", re.IGNORECASE)
_PREMATURE_GOODBYE_RE = re.compile(
    r"\b(we['’]?ll be in touch|we will be in touch|that concludes|this concludes|interview is (?:now )?complete|"
    r"have a (?:great|wonderful|good) day|compiling your (?:360[- ]degree )?(?:performance )?scorecard)\b",
    re.IGNORECASE,
)
_HYPOTHETICAL_DESIGN_RE = re.compile(
    r"\b(imagine\s+you\s+(?:need|have|were)\s+to\s+design|imagine\s+designing|"
    r"suppose\s+you\s+(?:need|were|are)\s+(?:building|designing|tasked)|"
    r"design\s+a\s+(?:new|brand[- ]new|hypothetical))\b",
    re.IGNORECASE,
)


def strip_markdown(text: str) -> str:
    """Light sanitizer for TTS/display — returns text without markdown markers."""
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"\*(.*?)\*", r"\1", text)
    text = re.sub(r"_(.*?)_", r"\1", text)
    text = re.sub(r"`{1,3}", "", text)
    text = re.sub(r"^\s*[-•*]\s+", "", text, flags=re.MULTILINE)
    return text.strip()


def clean_spoken_response(text: str) -> str:
    """Strip meta-tags and inline markdown noise before persisting or sending final turn text."""
    if not text:
        return ""
    cleaned = _META_PREFIX_RE.sub("", text.strip())
    return strip_markdown(cleaned)


def count_questions(text: str) -> int:
    """Number of question marks — proxy for single-question enforcement."""
    return text.count("?")


def contains_markdown(text: str) -> bool:
    return bool(_MARKDOWN_PATTERN.search(text))


def contains_emoji(text: str) -> bool:
    return bool(_EMOJI_PATTERN.search(text))


def contains_roleplay(text: str) -> bool:
    return bool(_ROLEPLAY_PATTERN.search(text))


def looks_like_premature_goodbye(text: str) -> bool:
    """Detect closing sign-offs or scorecard handoffs emitted during active Q1-Q6 turns."""
    if not text or not text.strip():
        return False
    normalized = text.strip()
    if _PREMATURE_GOODBYE_RE.search(normalized) and count_questions(normalized) == 0:
        return True
    if re.search(r"\bwe['’]?ll be in touch\b", normalized, re.IGNORECASE):
        return True
    return False


def looks_like_hypothetical_design(text: str) -> bool:
    """Detect prompts framing an existing resume project as a hypothetical new design exercise."""
    if not text or not text.strip():
        return False
    return bool(_HYPOTHETICAL_DESIGN_RE.search(text.strip()))


def validate_clean_spoken_turn(
    text: str,
    max_words: int = 220,
    *,
    require_question: bool = False,
    forbid_question: bool = False,
    forbid_hypothetical: bool = False,
) -> tuple[bool, list[str]]:
    """Validate spoken interviewer turn for formatting cleanliness, length, and turn intent."""
    reasons: list[str] = []
    if not text or not text.strip():
        return False, ["empty response"]
    text = text.strip()
    if contains_markdown(text):
        reasons.append("markdown / list formatting detected")
    if contains_emoji(text):
        reasons.append("emoji detected")
    if contains_roleplay(text):
        reasons.append("role-play detected")
    q_count = count_questions(text)
    if forbid_question and q_count > 0:
        reasons.append(f"question not allowed in concluding turn ({q_count})")
    elif require_question:
        if looks_like_premature_goodbye(text):
            reasons.append("premature goodbye on active turn")
        elif q_count == 0:
            reasons.append("missing closing question on active turn")
    if forbid_hypothetical and looks_like_hypothetical_design(text):
        reasons.append("hypothetical design phrasing on built-project turn")
    if q_count > 2:
        reasons.append(f"multiple questions ({q_count})")
    if len(text.split()) > max_words:
        reasons.append(f"too long ({len(text.split())} words > {max_words})")
    return len(reasons) == 0, reasons