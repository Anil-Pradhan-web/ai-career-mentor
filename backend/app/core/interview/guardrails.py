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


def validate_clean_spoken_turn(text: str, max_words: int = 220) -> tuple[bool, list[str]]:
    """Validate spoken interviewer turn for formatting cleanliness and length."""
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
    if count_questions(text) > 2:
        reasons.append(f"multiple questions ({count_questions(text)})")
    if len(text.split()) > max_words:
        reasons.append(f"too long ({len(text.split())} words > {max_words})")
    return len(reasons) == 0, reasons