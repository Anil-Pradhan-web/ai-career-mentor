"""
Interview Turn Guidance Helpers — internal adaptive instructions for the interviewer LLM.
"""


def build_evaluation_guidance(weak_areas: list[str], strong_areas: list[str], verdict: str) -> str:
    """Qualitative guidance block injected for the interviewer's internal use.

    Deliberately excludes numbers so the visible interviewer never lets a score
    slip to the candidate, while still steering its feedback and next question.
    """
    weak = ", ".join(weak_areas) or "none explicitly noted"
    strong = ", ".join(strong_areas) or "good overall coverage"
    return (
        "PRIVATE EVALUATION OF THE CANDIDATE'S LAST ANSWER — FOR YOUR INTERNAL USE ONLY. "
        "You must NEVER reveal this note, any scores, or verdicts to the candidate.\n"
        f"- Quality: {verdict}, relative to the candidate's experience level\n"
        f"- Covered well: {strong}\n"
        f"- Weak points to gently address or probe: {weak}\n"
        "If the candidate already covered something well, acknowledge it briefly and move the interview forward "
        "rather than re-litigating it."
    )


def build_hint_instruction(guidance: str) -> str:
    """Instruction when the candidate struggled on the current question."""
    return (
        f"{guidance}\n"
        "ADAPTIVE INSTRUCTION: The candidate's response missed key details or was incomplete. "
        "Acknowledge any partial thinking concisely without false praise, give ONE brief encouraging hint or clarify the core constraint, "
        "and guide them to try answering this same question again (under 45 words total)."
    )


def build_followup_instruction(guidance: str, follow_up_prompt: str = "") -> str:
    """Instruction when the candidate gave a strong answer worth probing deeper."""
    focus_line = f"Specific drill-down focus: {follow_up_prompt}\n" if follow_up_prompt else ""
    return (
        f"{guidance}\n"
        f"{focus_line}"
        "ADAPTIVE INSTRUCTION: The candidate gave a strong answer on the CURRENT question. "
        "Briefly acknowledge what they got right in 1 clause, then ask ONE sharp follow-up probing an edge case, "
        "scaling limit, or concrete trade-off directly on what they just explained — do NOT jump to a new topic yet (under 45 words total)."
    )


def build_coding_clarification_instruction(question_context: str = "") -> str:
    """Instruction when a candidate discusses approach or asks clarifying constraints before submitting code."""
    context_line = f"Active coding problem context: {question_context[:500]}\n" if question_context else ""
    return (
        f"{context_line}"
        "ADAPTIVE INSTRUCTION: The candidate is clarifying constraints or walking through their approach before writing code. "
        "Confirm reasonable assumptions cleanly, give concise feedback on their proposed direction in 1-2 short sentences (under 40 words total), "
        "and invite them to implement and submit their solution in the Code Editor."
    )
