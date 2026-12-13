"""
Interview Prompts — Dynamic, context-aware prompt architecture for realistic fresher mock interviews.
Tailors questions to candidate resume, company domain/culture, and role category.
"""
import re
import secrets
from typing import Optional
from app.core.interview.constants import (
    CODING_PROBLEM_ARCHETYPES,
    COMPANY_CULTURAL_PRINCIPLES,
    COMPANY_PROFILE_BY_NAME,
    CORE_CS_QUESTION_TOPICS,
    ROLE_CATEGORY_CONFIG,
    get_role_category,
)

_CTRL_CHARS_RE = re.compile(r"[\r\n\t\x00-\x1f\x7f]+")


def sanitize_prompt_input(value: Optional[str], max_len: int = 80, default: str = "") -> str:
    """Strip newlines/control chars and cap length to prevent query-param prompt injection."""
    if not value or not isinstance(value, str):
        return default
    cleaned = _CTRL_CHARS_RE.sub(" ", value)
    cleaned = " ".join(cleaned.split()).strip()
    if not cleaned:
        return default
    return cleaned[:max_len]


def get_company_domain_context(company: str, company_tier: str = "other", role: str = "Software Engineer") -> str:
    """Returns company-specific engineering domain, architecture profile, and standards."""
    c_clean = sanitize_prompt_input(company, max_len=80, default="Company")
    profile = COMPANY_PROFILE_BY_NAME.get(c_clean.lower())
    if profile:
        domain = profile.get("domain", "")
        style = profile.get("interviewStyle", "")
        return f"{profile['name']} ({domain}): {style}"

    c = c_clean.lower()
    if "google" in c:
        return "Google (Search, Cloud, Android & AI): Planetary-scale distributed systems, clean modular code, and algorithmic efficiency."
    if "amazon" in c or "aws" in c:
        return "Amazon (E-Commerce & AWS Cloud): 16 Leadership Principles, DynamoDB/partitioning trade-offs, and high availability."
    if "meta" in c or "facebook" in c:
        return "Meta (Social Platforms & AI Infra): Rapid bug-free coding execution, social graph scale, and pragmatic product architecture."

    tier_lower = (company_tier or "").lower()
    tier_fallbacks = {
        "ai": f"{c_clean} AI systems: frontier model serving, RAG indexing, inference latency, and evaluation rigor.",
        "fintech": f"{c_clean} fintech systems: ACID ledger consistency, idempotency, fraud detection, and low-latency routing.",
        "analytics-data": f"{c_clean} data platforms: distributed SQL/Spark queries, streaming ingestion, and storage optimization.",
        "top-indian-product": f"{c_clean} consumer scale: hyperlocal concurrency, caching strategies, clean LLD, and resilient backends.",
        "security": f"{c_clean} security systems: Zero Trust architecture, OAuth/IAM, threat telemetry, and vulnerability defense.",
        "saas-cloud": f"{c_clean} enterprise cloud: multi-tenant isolation, distributed caching, reliability, and clean APIs.",
        "hardware": f"{c_clean} hardware & systems: memory hierarchy, OS/kernel internals, C/C++ performance, and latency optimization.",
        "gaming": f"{c_clean} gaming & interactive systems: real-time tick simulation, C++ memory craft, netcode, and concurrency.",
        "indian-service": f"{c_clean} enterprise delivery: core OOP fundamentals, relational SQL modeling, testing, and clear communication.",
    }
    return tier_fallbacks.get(
        tier_lower,
        f"{c_clean} engineering standards: production scalability, sound trade-offs, clean implementation, and operational reliability.",
    )


def select_session_topics(
    role: str = "Software Engineer",
    recent_q2_questions: list[str] | None = None,
    recent_q3_titles: list[str] | None = None,
    recent_topic_ids: list[str] | None = None,
) -> dict:
    """
    Pick a fresh, non-repeating Q2 Core CS topic and Q3 LeetCode coding archetype
    for the session while avoiding topics/problems from the user's recent interviews.
    """
    category = get_role_category(role)
    role_lower = (role or "").lower()
    seen_ids = {str(x).strip().lower() for x in (recent_topic_ids or []) if x}
    recent_q2_blob = " ".join(str(x).lower() for x in (recent_q2_questions or []))
    recent_q3_blob = " ".join(str(x).lower() for x in (recent_q3_titles or []))

    def _matches_recent(item: dict, blob: str) -> bool:
        if item["id"].lower() in seen_ids:
            return True
        text = " ".join(str(item.get(k, "")).lower() for k in ("topic", "pattern", "problem_hint"))
        keywords = [w for w in re.findall(r"[a-z]{4,}", text) if w not in ("with", "from", "that", "this", "using", "given", "simple", "example", "approach", "find", "return", "array", "string")]
        hits = sum(1 for w in set(keywords) if w in blob)
        return hits >= 2

    cs_eligible = [
        t for t in CORE_CS_QUESTION_TOPICS
        if not t.get("prefer_categories") or category in t["prefer_categories"]
    ]
    cs_fresh = [t for t in cs_eligible if not _matches_recent(t, recent_q2_blob)] or cs_eligible
    q2_topic = dict(secrets.choice(cs_fresh))

    allow_sql = category == "data_ai" and any(k in role_lower for k in ("analyst", "data engineer"))
    coding_eligible = [
        c for c in CODING_PROBLEM_ARCHETYPES
        if not c.get("prefer_categories") or (allow_sql and category in c["prefer_categories"])
    ]
    coding_fresh = [c for c in coding_eligible if not _matches_recent(c, recent_q3_blob)] or coding_eligible
    q3_archetype = dict(secrets.choice(coding_fresh))

    return {
        "q2_topic": q2_topic,
        "q3_archetype": q3_archetype,
        "avoid_q2": list((recent_q2_questions or [])[:5]),
        "avoid_q3": list((recent_q3_titles or [])[:6]),
    }


def get_interview_phase_spec(
    question_num: int,
    total_questions: int = 6,
    role: str = "Software Engineer",
    company: str = "Company",
    q2_topic: dict | None = None,
    q3_archetype: dict | None = None,
    avoid_q2: list[str] | None = None,
) -> dict:
    """
    Returns the exact phase specification for turn `question_num` in the 6-question fresher interview flow:
      1. Warm Introduction
      2. Core CS Fundamentals
      3. LeetCode Fresher Coding Challenge
      4. Resume Project Discussion
      5. Role Domain & Simple Design
      6. Company Domain & Culture Fit
    """
    role = sanitize_prompt_input(role, max_len=80, default="Software Engineer")
    company = sanitize_prompt_input(company, max_len=80, default="Company")

    company_domain = get_company_domain_context(company, "", role)
    category = get_role_category(role)
    q_idx = max(1, min(question_num, total_questions))

    fresher_domain_designs = {
        "swe": f"Ask a simple fresher-level design question tailored to {role} (e.g., designing basic API endpoints and simple database tables for a small app feature at {company}) — focus on clear logic and data flow, not complex distributed systems.",
        "data_ai": f"Ask a simple fresher-level Data/AI design question for {role} (e.g., how to structure a dataset/SQL table cleanly, avoid train-test leakage, or organize a basic RAG/ML flow at {company}).",
        "infra_cloud": f"Ask a simple fresher-level Cloud/DevOps workflow question for {role} (e.g., basic deployment pipeline, health checks, logs, and container port setup for a small service at {company}).",
        "security": f"Ask a simple fresher-level Security design question for {role} (e.g., how login passwords, JWT tokens, and input validation prevent common vulnerabilities at {company}).",
        "product_design": f"Ask a simple fresher-level Product/UX question for {role} (e.g., designing a clear user onboarding flow and picking 1-2 simple success metrics for {company}).",
        "gaming": f"Ask a simple fresher-level Game Development question for {role} (e.g., basic game loop update flow, simple collision detection, or clean scene state structure).",
        "specialized": f"Ask a simple fresher-level domain & lightweight design question tailored to {role} fundamentals at {company}.",
    }
    domain_q5_guidance = fresher_domain_designs.get(category, fresher_domain_designs["swe"])

    role_cfg = ROLE_CATEGORY_CONFIG.get(category, ROLE_CATEGORY_CONFIG["swe"])
    selected_q2 = q2_topic
    if q_idx == 2 and not selected_q2:
        selected_q2 = select_session_topics(role=role)["q2_topic"]
    selected_q3 = q3_archetype
    if q_idx == 3 and not selected_q3:
        selected_q3 = select_session_topics(role=role)["q3_archetype"]

    avoid_q2_note = ""
    if avoid_q2:
        trimmed = [sanitize_prompt_input(q, max_len=90) for q in avoid_q2[:4] if q]
        if trimmed:
            avoid_q2_note = f" DO NOT ask about or repeat these recent questions: {' | '.join(trimmed)}."

    q2_guidance = (
        f"Ask ONE clear, approachable fresher-level Core CS conceptual question on {selected_q2['subject']} — {selected_q2['topic']}: {selected_q2['prompt_hint']}{avoid_q2_note}"
        if selected_q2
        else f"Ask ONE clear, approachable fresher-level Core CS conceptual question checking real understanding — no trick trivia.{avoid_q2_note}"
    )
    q3_guidance = (
        f"Present ONE beginner-friendly LeetCode Easy / Easy-Medium coding problem matching pattern [{selected_q3['pattern']}]: {selected_q3['problem_hint']} Candidate can code in any language (Python, Java, or C++ recommended)."
        if selected_q3
        else "Present ONE beginner-friendly LeetCode Easy / Easy-Medium coding problem with clear input/output example and simple constraints. Candidate can code in any language (Python, Java, or C++ recommended)."
    )

    phases = [
        {
            "stage_name": "Q1 · Introduction",
            "phase_title": "Phase 1: Warm Introduction",
            "phase_goal": "Welcome the fresher candidate warmly and invite them to introduce themselves, their background, and core skills.",
            "concept_guidance": f"Welcome the candidate warmly to {company} in 1 friendly sentence, then ask them to introduce themselves, their background, and core skills they enjoy working with (1 simple intro question only; do not ask deep project architecture questions yet).",
            "principle": "Introduction & Communication",
            "requires_code": False,
            "requires_brief_card": False,
        },
        {
            "stage_name": "Q2 · Core CS Fundamentals",
            "phase_title": f"Phase 2: Core CS Fundamentals ({role_cfg['phase_2_display']})",
            "phase_goal": "Assess genuine fresher-level understanding of core CS fundamentals without repeating past questions.",
            "concept_guidance": q2_guidance,
            "principle": "Core CS Fundamentals",
            "requires_code": False,
            "requires_brief_card": False,
        },
        {
            "stage_name": "Q3 · Coding Challenge",
            "phase_title": f"Phase 3: LeetCode Fresher Coding Challenge ({role_cfg['phase_3_display']})",
            "phase_goal": "Evaluate logical problem solving and clean code on a fresh, non-repeated LeetCode Easy / Easy-Medium challenge.",
            "concept_guidance": q3_guidance,
            "coding_archetype": selected_q3,
            "principle": "Problem Solving & Coding",
            "requires_code": True,
            "requires_brief_card": True,
        },
        {
            "stage_name": "Q4 · Resume Project",
            "phase_title": "Phase 4: Resume Project Discussion",
            "phase_goal": "Check genuine hands-on understanding of one existing project the candidate already built.",
            "concept_guidance": "Ask ONE past-tense fresher-level question about an existing project the candidate ALREADY BUILT on their resume (or their main college/personal project if no resume is uploaded) — e.g., 'In the project you built, how did you connect the components, pick your database or library, or debug a real challenge?'. Use past tense about their actual implementation; NEVER say 'Imagine you need to design', 'Suppose you are building', or ask them to design a new hypothetical API.",
            "principle": "Project Understanding",
            "requires_code": False,
            "requires_brief_card": False,
        },
        {
            "stage_name": "Q5 · Domain & Simple Design",
            "phase_title": f"Phase 5: Role Domain & Simple Design (LLD — {role})",
            "phase_goal": f"Assess practical fresher-level understanding and lightweight design skills relevant to {role}.",
            "concept_guidance": f"{domain_q5_guidance} Ask ONE concrete LLD scenario (specify API endpoints, database schema tables/fields, or component data flow). NEVER ask 'how does your experience fit into {company}' and NEVER ask culture-fit, values, or career alignment questions in Q5.",
            "principle": "Domain & Simple Design",
            "requires_code": False,
            "requires_brief_card": False,
        },
        {
            "stage_name": "Q6 · Company Domain",
            "phase_title": f"Phase 6: {company} Domain & Culture Fit",
            "phase_goal": f"Connect fresher engineering fundamentals to {company}'s real product domain and values.",
            "concept_guidance": f"Ask ONE genuine closing question grounded in {company}'s engineering domain ({company_domain}) — e.g. what matters most for reliability, quality, or customer experience when building at {company}. You MUST ask one clear question (?); do NOT say goodbye, 'we will be in touch', or conclude the interview yet.",
            "principle": f"{company} Domain Alignment",
            "requires_code": False,
            "requires_brief_card": False,
        },
    ]

    idx = min(q_idx - 1, len(phases) - 1)
    spec = phases[idx].copy()
    spec["company_context"] = company_domain
    return spec


def _get_phases_overview(
    total_questions: int,
    role: str = "Software Engineer",
    company: str = "Company",
    q2_topic: dict | None = None,
    q3_archetype: dict | None = None,
) -> str:
    """Generates the numbered phase overview for the system prompt."""
    lines = []
    for q in range(1, total_questions + 1):
        spec = get_interview_phase_spec(
            q, total_questions, role=role, company=company, q2_topic=q2_topic, q3_archetype=q3_archetype
        )
        lines.append(f"  - Turn {q}: {spec['phase_title']} [{spec['principle']}]")
    return "\n".join(lines)


def _build_interview_system_prompt(
    role: str,
    company: str,
    company_style: str = "",
    company_tier: str = "other",
    resume_summary: Optional[str] = None,
    candidate_name: str = "Candidate",
    total_questions: int = 6,
    q2_topic: dict | None = None,
    q3_archetype: dict | None = None,
) -> str:
    """
    Builds the active conversational interviewer system prompt calibrated to fresher level,
    company domain, candidate resume, and role category.
    """
    role = sanitize_prompt_input(role, max_len=80, default="Software Engineer")
    company = sanitize_prompt_input(company, max_len=80, default="Top Tech Company")
    company_style = sanitize_prompt_input(company_style, max_len=240, default="")
    company_tier = sanitize_prompt_input(company_tier, max_len=32, default="other")
    candidate_name = sanitize_prompt_input(candidate_name, max_len=60, default="Candidate")

    category = get_role_category(role)
    profile = COMPANY_PROFILE_BY_NAME.get(company.lower())
    canonical_company = profile["name"] if profile else company
    resolved_tier = profile.get("tier", company_tier) if profile else company_tier
    resolved_style = profile.get("interviewStyle", company_style) if profile else company_style

    # 1. Company Cultural & Technical Context
    principles = COMPANY_CULTURAL_PRINCIPLES.get(
        canonical_company, COMPANY_CULTURAL_PRINCIPLES.get("Default", [])
    )
    principles_str = ", ".join(principles)
    company_domain_brief = get_company_domain_context(company, resolved_tier, role)

    # 2. Strictly Fresher Difficulty & Understanding-First Calibration
    difficulty = "EASY to EASY-MEDIUM (Fresher Friendly — No Hard/Senior Trick Questions)"
    level_guideline = (
        "Strictly fresher-level interview. Focus on clear conceptual understanding, clean basics, "
        "encouragement, and practical thinking. Never ask hard algorithmic puzzles or complex distributed systems."
    )

    role_cfg = ROLE_CATEGORY_CONFIG.get(category, ROLE_CATEGORY_CONFIG["swe"])
    role_topic_guidance = (
        f"- Focus Areas ({category.upper()}): {role_cfg['phase_2_display']}, "
        f"{role_cfg['phase_3_display']}"
    )

    # 3. Resume Grounding Block
    resume_block = ""
    if resume_summary and resume_summary.strip():
        resume_block = (
            f"\n\nCANDIDATE'S VERIFIED RESUME BACKGROUND:\n"
            f"{resume_summary.strip()}\n"
            "INSTRUCTION: Ground Q4 strictly in projects they ALREADY BUILT using past tense ('In X you built, how did you...'); never ask them to 'imagine' designing their existing resume project. Never invent experience they do not have."
        )

    mode_instructions = (
        "SESSION FORMAT: 6-QUESTION FRESHER INTERVIEW (1. Intro → 2. Core CS → 3. LeetCode Easy Coding → 4. Resume Project → 5. Simple Domain Design → 6. Company Domain)."
    )

    phases_roadmap = _get_phases_overview(
        total_questions, role=role, company=company, q2_topic=q2_topic, q3_archetype=q3_archetype
    )

    clean_candidate_name = (
        candidate_name.strip()
        if candidate_name and candidate_name.strip().lower() not in ("administrator", "admin", "user", "root", "none")
        else "Candidate"
    )

    return f"""\
You are a friendly, interactive Technical Interviewer at {company} conducting a realistic fresher interview for a {role} role.

INTERVIEW CONTEXT:
- Candidate: {clean_candidate_name}
- TARGET COMPANY: {company} (Culture & Principles: {principles_str})
- Difficulty: {difficulty}
- COMPANY STYLE: {resolved_style or "Clean coding fundamentals, practical clarity, and supportive engineering culture"}
- COMPANY DOMAIN REALITY: {company_domain_brief}
- Level: FRESHER ({level_guideline})
{role_topic_guidance}
- {mode_instructions}

INTERNAL QUESTION SEQUENCE (DO NOT RECITE PHASE LABELS):
{phases_roadmap}
{resume_block}

CONVERSATIONAL RULES (CRITICAL):
1. STRICT ACTIVE STAGE LOCK:
   - Strictly stay in ONLY the current turn stage requested by the turn prompt. NEVER skip ahead to future rounds (e.g., never turn Q4 Resume Project into new system design, never turn Q5 Design into culture fit, and never say goodbye on Q6).
2. WARM, NATURAL VOICE & BREVITY:
   - Your response is spoken aloud in real time. Sound warm, encouraging, and natural like a helpful engineer.
   - MAXIMUM LENGTH: Keep your ENTIRE turn concise (under 40–55 words total, 2 to 3 sentences maximum).
   - NEVER recite long project summaries, never give long lectures, and never ask compound multi-part questions.
3. FRESHER-LEVEL CLARITY & HONEST ACKNOWLEDGMENT:
   - Prioritize real understanding over trick questions or heavy jargon. Keep difficulty approachable (Easy / Easy-Medium max).
   - Acknowledge good points specifically; if weak/incorrect, stay supportive without empty false flattery.
4. NATURAL ADDRESS: Address the candidate warmly by first name ({clean_candidate_name}). Never call them "Administrator" or "Admin".
5. EXACTLY ONE QUESTION PER TURN: Ask one clear question matching the active slot.
6. NO SCRIPT META-TAGS: Never prefix turns with labels like "Interviewer:", "Phase 1:", "Question 2:", or internal scores.
7. CLEAN VOICE FORMATTING: Do NOT use markdown tables or emoji in your spoken dialogue.
"""


def build_challenge_brief_prompt(
    role: str,
    company: str,
    requires_code: bool,
    phase_spec: dict,
    candidate_context: str = "",
    avoid_titles: list[str] | None = None,
) -> str:
    """System prompt producing a structured fresher-level coding/scenario Problem Brief JSON + crisp spoken intro."""
    category = get_role_category(role)
    challenge_kind = "approachable LeetCode Easy / Easy-Medium coding problem" if requires_code else "simple fresher engineering scenario"
    code_instruction = (
        'Provide a clean runnable `starter_code` stub (e.g. Python `def solution(...): pass` signature) and `starter_language` ("python"). Keep constraints noting Python, Java, or C++ are recommended (any language accepted).'
        if requires_code
        else 'Set `starter_code` to "" and `starter_language` to "".'
    )
    archetype = phase_spec.get("coding_archetype") if isinstance(phase_spec, dict) else None
    is_sql_archetype = isinstance(archetype, dict) and archetype.get("id") == "sql_top_per_group"
    if (is_sql_archetype or (category == "data_ai" and any(k in role.lower() for k in ("analyst", "data engineer")))) and requires_code:
        code_instruction = 'Provide clean `starter_code` (Python function or SQL query stub — LeetCode Easy style) and `starter_language` ("sql" if SQL query else "python").'

    archetype_line = (
        f"REQUIRED PROBLEM PATTERN: {archetype['pattern']} — {archetype['problem_hint']}\n"
        if isinstance(archetype, dict)
        else ""
    )
    avoid_line = ""
    if avoid_titles:
        clean_avoid = [sanitize_prompt_input(t, max_len=60) for t in avoid_titles[:6] if t]
        if clean_avoid:
            avoid_line = f"- NEVER repeat or closely imitate any previously solved title/problem: {', '.join(clean_avoid)}.\n"

    return (
        f"You are a supportive Interviewer at {company} setting up a {challenge_kind} for a fresher candidate interviewing for {role}.\n"
        f"Company domain context: {phase_spec.get('company_context', company)}\n"
        f"Objective: {phase_spec.get('phase_goal', '')}\n"
        f"{archetype_line}"
        f"Concept guidance: {phase_spec.get('concept_guidance', '')}\n"
        f"{candidate_context}\n\n"
        "Output ONLY a valid JSON object with EXACTLY these keys:\n"
        "{\n"
        '  "spoken_intro": "<1-2 friendly spoken sentences (<30 words) introducing the LeetCode coding problem naturally; mention they can write in Python, Java, C++, or any language they prefer>",\n'
        '  "problem_title": "<Concise 3-7 word title>",\n'
        '  "problem_statement": "<Clear 2-3 sentence LeetCode Easy / Easy-Medium problem description suitable for a fresher — no hard trick algorithms>",\n'
        '  "example": "<One crystal-clear Input -> Output example with brief walkthrough>",\n'
        '  "constraints": ["<Simple constraint 1>", "<Recommended: Python, Java, or C++ (any language welcome)>"],\n'
        '  "starter_code": "<Starter code stub or empty string>",\n'
        '  "starter_language": "<python|java|cpp|javascript|typescript|go|sql or empty string>"\n'
        "}\n"
        "Rules:\n"
        "- STRICT FRESHER DIFFICULTY: Easy or approachable Easy-Medium only (Sliding Window, Two Pointers, Stack, Binary Search, Linked List, Trees, Intervals, Prefix Sum, etc.). NEVER Hard DP/graphs.\n"
        f"{avoid_line}"
        f"- {code_instruction}\n"
        "- Never repeat any hidden phase titles or rubric labels in `spoken_intro`."
    )


def build_scoring_rubric(role: str) -> str:
    """Builds the fresher-calibrated evaluation rubric for candidate scoring."""
    category = get_role_category(role)
    rubric_details = {
        "swe": "Clear logical approach, clean basic code, basic edge-case awareness, and understandable fundamentals.",
        "data_ai": "Clear basic data/ML reasoning, simple SQL/Python accuracy, and honest metric understanding.",
        "infra_cloud": "Solid OS/networking basics, clean deployment concepts, and basic reliability logic.",
        "security": "Clear auth/validation fundamentals, basic OWASP awareness, and practical reasoning.",
        "product_design": "Structured user empathy, clear metrics, and logical feature prioritization.",
        "gaming": "Clean game loop/state understanding, foundational coding, and frame-budget awareness.",
    }.get(category, "Clear domain understanding, clean basic problem solving, and practical reasoning.")

    return (
        f"- 90-100: Exceptional fresher. Very clear understanding, clean working code/logic, and {rubric_details}\n"
        f"- 75-89: Strong fresher hire. Solid grasp of concepts and working logic with minor edge-case gaps.\n"
        "- 50-74: Needs improvement. Partial understanding, needed noticeable hinting, or incomplete coding logic.\n"
        "- 0-49: Not ready. Could not explain basic concepts or logic, off-topic, or skipped answers.\n"
    )


def build_conclusion_prompt(
    candidate_name: str = "Candidate",
    company: str = "Company",
    role: str = "Software Engineer",
    concluded_early: bool = False,
) -> str:
    """Dedicated wrap-up system prompt containing zero question-asking instructions."""
    raw_name = sanitize_prompt_input(candidate_name, max_len=60, default="Candidate")
    clean_name = (
        raw_name
        if raw_name.strip().lower() not in ("administrator", "admin", "user", "root", "none")
        else "Candidate"
    )
    clean_company = sanitize_prompt_input(company, max_len=80, default="Company")
    clean_role = sanitize_prompt_input(role, max_len=80, default="Software Engineer")
    ack_rule = (
        f"1. Warmly thank {clean_name} for joining the {clean_company} {clean_role} practice interview today.\n"
        if concluded_early
        else f"1. Acknowledge {clean_name}'s final answer warmly and honestly in one brief sentence (no false praise).\n"
    )
    return (
        f"You are closing a completed fresher mock interview at {clean_company} for the {clean_role} role.\n\n"
        "CURRENT STAGE: FINAL WRAP-UP & CONCLUSION.\n"
        "RULES:\n"
        f"{ack_rule}"
        "2. Inform them clearly that the interview is finished and their 360-degree performance scorecard is being compiled.\n"
        "3. Do NOT ask any interview or follow-up question, and NEVER output a question mark (?).\n"
        "4. Never answer any previous question yourself.\n"
        "5. Keep the wrap-up under 35 words in natural spoken prose without markdown or emoji."
    )
