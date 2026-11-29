"""
Roadmap Agents — LLM-powered roadmap structure and details generation.

These are the agent runner functions imported by workflow.py for the LangGraph pipeline
and by the API layer for the standalone /roadmap/generate endpoint.
"""
import json as _json
import time
from loguru import logger

from app.core.roadmap.prompts import ROADMAP_SYSTEM_PROMPT, ROADMAP_DETAILS_SYSTEM_PROMPT


def run_roadmap_structure(
    target_role: str,
    skill_gaps: list[str],
    market_trend: str = "Stable",
    provider: str | None = None,
    custom_prompt: str | None = None,
    resume_analysis: dict | None = None,
    experience_level: str = "intermediate",
    learning_style: str = "balanced",
) -> list[dict]:
    """
    Roadmap Structure Agent.

    Generates an 8-week roadmap tailored to resume skills, experience level,
    and target role skill gaps.

    Provider/model selection is handled centrally by LLMConfigManager.
    Returns list of week dicts. Returns empty list on failure.
    """
    from app.core import llm_client

    if custom_prompt:
        user_content = custom_prompt
    else:
        # ── Retrieve latest parsed Resume for candidate profile context ──────────────────
        resume_context = ""
        if resume_analysis:
            yoe = resume_analysis.get("years_of_experience", 0)
            tech_skills = resume_analysis.get("technical_skills", []) or []
            strengths = resume_analysis.get("top_strengths", []) or []

            # Determine user level
            level = "Fresher / Entry-Level (0-2 YOE)" if yoe <= 0 else "Beginner (0-2 YOE)"
            if yoe >= 5:
                level = "Advanced (5+ YOE)"
            elif yoe >= 2:
                level = "Intermediate (2-5 YOE)"

            known_skills_str = ", ".join(str(s) for s in tech_skills[:30]) if tech_skills else "Not specified"
            strengths_str = "; ".join(str(s) for s in strengths[:3]) if strengths else ""

            resume_context = (
                f"Candidate's Background Profile (Extracted from Resume):\n"
                f"- Experience Level: {level} ({yoe} Years of Experience)\n"
                f"- Verified Technical Skills (Already Known — build upon these instead of re-teaching basics): {known_skills_str}\n"
            )
            if strengths_str:
                resume_context += f"- Demonstrated Highlights: {strengths_str}\n"
            resume_context += "\n"

        # ── Learning Style & Experience Preferences ───────────────────────
        level_clean = experience_level.lower().strip()
        if "beginner_to_intermediate" in level_clean or "beginner" in level_clean:
            level_description = (
                "FOUNDATION TO INTERMEDIATE. Teach concepts step-by-step from fundamentals before production scaling; "
                "prioritize clear mental models, core implementation, and practical testing. Only cover architecture or DevOps/cloud topics "
                "to the extent explicitly listed in Candidate's Skill Gaps."
            )
        else:
            level_description = (
                "INTERMEDIATE TO ADVANCED. Focus on production patterns, distributed systems, system design, scalability, caching, "
                "concurrency, optimization, containerization, CI/CD pipelines, and high-performance APIs."
            )

        pref_instruction = (
            f"CANDIDATE PERSONALIZATION PREFERENCES:\n"
            f"- Targeted Skill Level: {level_description}\n"
            f"- Preferred Learning Style: {learning_style.upper()}\n\n"
        )

        gaps_formatted = "\n".join(f"  {i+1}. {g}" for i, g in enumerate(skill_gaps))
        user_content = (
            f"Target Role: {target_role}\n\n"
            f"Candidate's Skill Gaps:\n{gaps_formatted}\n\n"
            f"{resume_context}"
            f"{pref_instruction}"
            "ROADMAP OBJECTIVE:\n"
            "Design a realistic 8-week progression path that transforms the candidate "
            "from their current level into an interview-ready engineer.\n\n"
            "SKILL GAP COVERAGE RULE (HIGHEST PRIORITY):\n"
            "- EVERY skill gap listed above MUST be addressed by at least one week.\n"
            "- Every week's 'skill_gap_addressed' field MUST be copied VERBATIM from the Skill Gaps list above.\n"
            "- Do NOT invent new skill gaps, paraphrase them, or leave the field empty.\n"
            "- Prioritize the skill gaps in the order they matter for the target role, "
            "placing foundational gaps in early weeks and advanced gaps in later weeks.\n\n"

            "ROADMAP STRUCTURE:\n\n"
            "Weeks 1-2:\n"
            "- Core foundations\n"
            "- Essential concepts\n"
            "- Critical missing fundamentals\n\n"
            "Weeks 3-4:\n"
            "- Intermediate real-world implementation\n"
            "- Practical engineering workflows\n"
            "- Industry tooling and debugging\n\n"
            "Weeks 5-6:\n"
            "- Advanced architecture\n"
            "- Scalability and optimization\n"
            "- Production-level engineering concepts\n\n"
            "Weeks 7-8:\n"
            "- Portfolio-grade capstone projects\n"
            "- Real-world deployment\n"
            "- Resume-quality achievements\n"
            "- Interview preparation through implementation\n\n"

            "CONTENT QUALITY RULES:\n\n"
            "1. Every topic must be highly specific.\n"
            "BAD: 'Learn Databases'\n"
            "GOOD: 'Implementing PostgreSQL indexing and query optimization for high-traffic APIs'\n\n"
            "2. Ensure logical progression — each week must build naturally on previous weeks.\n\n"

            "STRICT OUTPUT RULES:\n"
            "- Return ONLY raw valid JSON.\n"
            "- No markdown. No explanations. No conversational text. No comments. No trailing commas.\n"
            "- Output EXACTLY 8 objects.\n\n"

            "REQUIRED OUTPUT FORMAT (Array of exactly 8 objects):\n"
            "[\n"
            "  {\n"
            '    "week": 1,\n'
            '    "topic": "Specific, crisp technical topic title (4-8 words)",\n'
            '    "skill_gap_addressed": "exact skill gap from the list above",\n'
            '    "estimated_hours": 12,\n'
            '    "mini_project": "Concise actionable hands-on build task",\n'
            '    "success_criteria": "Measurable completion criteria sentence",\n'
            '    "why_it_matters": "Real-world engineering value sentence",\n'
            '    "youtube_query": "Descriptive tutorial search query matching the week title",\n'
            '    "article_query": "Topic + key sub-concepts + official documentation guide",\n'
            '    "github_keywords": "2-4 core tech keywords",\n'
            '    "practice_query": "Topic + core concepts for interview MCQ check"\n'
            "  }\n"
            "]"
        )

    result = llm_client.run_roadmap_structure(
        system_prompt=ROADMAP_SYSTEM_PROMPT,
        user_content=user_content,
        max_tokens=4500,
        provider=provider,
    )

    if not result:
        logger.warning("Roadmap structure agent returned no result.")
        return []

    # Parse the JSON result
    from app.core.roadmap.helpers import parse_agent_json
    from app.agents.registry import parse_json

    weeks = []
    try:
        parsed = None
        try:
            parsed = parse_agent_json(str(result))
        except Exception as err:
            logger.debug(f"parse_agent_json attempt: {err}, trying parse_json")
            parsed = parse_json(result if isinstance(result, str) else str(result))

        if isinstance(parsed, dict):
            for key in ("weeks", "roadmap", "plan", "learning_plan"):
                if key in parsed and isinstance(parsed[key], list):
                    weeks = parsed[key]
                    break
        elif isinstance(parsed, list):
            weeks = parsed

        if weeks:
            logger.info(f"Successfully parsed {len(weeks)} roadmap weeks from LLM.")
            return weeks[:8]
        else:
            logger.warning(f"Parsed roadmap structure yielded 0 weeks. Raw preview: {str(result)[:200]}")
            return []
    except Exception as e:
        logger.error(f"Failed to parse roadmap structure: {e}. Raw preview: {str(result)[:200]}")
        return []


def run_roadmap_details_batch(
    week_chunk: list[dict],
    target_role: str,
    provider: str | None = None,
) -> list[dict]:
    """
    Roadmap Details Batch Agent.

    Takes a chunk (2-3 weeks) of roadmap skeleton and fleshes them out with
    mini_projects, search queries, why_it_matters, success_criteria, etc.

    Provider/model selection is handled centrally by LLMConfigManager.
    Returns list of enriched week dicts. Returns input chunk on failure.
    """
    from app.core import llm_client

    user_content = (
        f"Target Role: {target_role}\n\n"
        f"Flesh out the following week structures with detailed content:\n"
        f"{_json.dumps(week_chunk, indent=2)}"
    )

    result = llm_client.run_roadmap_details(
        system_prompt=ROADMAP_DETAILS_SYSTEM_PROMPT,
        user_content=user_content,
        provider=provider,
    )

    if not result:
        logger.warning("Roadmap details batch returned no result, using input as fallback.")
        return week_chunk

    try:
        from app.agents.registry import parse_json
        parsed = parse_json(result if isinstance(result, str) else str(result))
        enriched = parsed if isinstance(parsed, list) else []
        # Handle dict-wrapped results
        if isinstance(parsed, dict):
            for key in ("weeks", "roadmap", "plan", "learning_plan", "items", "data", "curriculum"):
                if key in parsed and isinstance(parsed[key], list):
                    enriched = parsed[key]
                    break
            else:
                for val in parsed.values():
                    if isinstance(val, list) and val and isinstance(val[0], dict):
                        enriched = val
                        break

        if enriched and len(enriched) > 0:
            merged = []
            for i, week in enumerate(week_chunk):
                if i < len(enriched) and isinstance(enriched[i], dict):
                    merged_week = {**week, **{k: v for k, v in enriched[i].items() if v is not None}}
                    merged.append(merged_week)
                else:
                    merged.append(week)
            return merged
        logger.warning(f"Roadmap details returned {len(enriched)} weeks, expected {len(week_chunk)}. Using fallback.")
        return week_chunk
    except Exception:
        return week_chunk
