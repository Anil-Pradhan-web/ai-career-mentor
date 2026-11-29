"""
Interview Prompts — Dynamic, context-aware prompt architecture for realistic mock interviews.
Tailors questions to candidate resume, company domain/culture, role category, seniority, and focused practice mode.
"""
from typing import Optional
from app.core.interview.constants import (
    COMPANY_CULTURAL_PRINCIPLES,
    COMPANY_PROFILE_BY_NAME,
    ROLE_CATEGORY_CONFIG,
    get_role_category,
)


def get_company_domain_context(company: str, company_tier: str = "other", role: str = "Software Engineer") -> str:
    """Returns company-specific engineering domain, architecture profile, and standards."""
    c_clean = (company or "").strip()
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


def _domain_challenge_guidance(category: str, company: str) -> dict[str, str]:
    """Role-category tailored technical guidance for applied coding, fundamentals, and design."""
    mapping = {
        "data_ai": {
            "fundamentals": "bias-variance trade-offs, SQL window functions, vector indexing, loss functions, or evaluation metrics",
            "applied": f"a data/ML modeling or complex SQL aggregation problem grounded in {company}'s data domain",
            "applied_focus": "data preprocessing, leakage prevention, vectorized/SQL efficiency, and evaluation metric selection",
            "lld": "feature pipeline schema, data validation contracts, and modular model training/inference interfaces",
            "hld": "end-to-end ML feature store, batch/real-time inference serving, and drift monitoring at scale",
            "resiliency": "training-serving skew, noisy/corrupt upstream feeds, or p99 inference latency degradation",
        },
        "infra_cloud": {
            "fundamentals": "Linux processes/namespaces, TCP/DNS resolution, container networking, and TLS handshakes",
            "applied": f"an infrastructure automation, CI/CD deployment, or troubleshooting scenario for {company}",
            "applied_focus": "idempotent IaC orchestration, zero-downtime rollouts, and health probe thresholds",
            "lld": "service deployment manifests, ingress rate limiting, secret rotation, and probe specifications",
            "hld": "multi-region active-active architecture, autoscaling policies, failover routing, and RTO/RPO trade-offs",
            "resiliency": "cascading node eviction, split-brain cluster state, or region-wide traffic spike mitigation",
        },
        "security": {
            "fundamentals": "OAuth2/OIDC flows, cryptographic primitives, OWASP Top 10 defenses, and least-privilege IAM",
            "applied": f"a vulnerability triage, auth bypass fix, or secure code review scenario relevant to {company}",
            "applied_focus": "input validation boundaries, safe session management, and defense-in-depth mitigations",
            "lld": "secure token validation middleware, key rotation schemas, and multi-tenant authorization checks",
            "hld": "Zero Trust perimeter, mTLS service mesh, SIEM telemetry ingestion, and DDoS rate limiting",
            "resiliency": "compromised secret containment, credential stuffing mitigation, and incident forensics isolation",
        },
        "product_design": {
            "fundamentals": "North Star metric decomposition, funnel conversion diagnostics, and UX accessibility principles",
            "applied": f"a product execution or feature prioritization trade-off scenario for {company}",
            "applied_focus": "user segmentation, success/guardrail metrics, and RICE/impact trade-off reasoning",
            "lld": "user workflow states, edge-case error UX, and API/UX contract alignment",
            "hld": "end-to-end experimentation (A/B test) framework, telemetry instrumentation, and growth loop design",
            "resiliency": "feature launch metric regression triage, rollback criteria, and conflicting stakeholder constraints",
        },
        "gaming": {
            "fundamentals": "frame-rate budgets, memory pooling/GC pauses, vector math, and spatial collision structures",
            "applied": f"a real-time game mechanics, spatial query, or rendering loop challenge for {company}",
            "applied_focus": "deterministic tick updates, memory-cache locality, and algorithmic frame-budget safety",
            "lld": "Entity-Component-System (ECS) contracts, player state machines, and asset lifecycle cleanup",
            "hld": "authoritative multiplayer game servers, client prediction/lag compensation, and matchmaking scale",
            "resiliency": "packet jitter spikes, state desynchronization, and match-day concurrency surges",
        },
        "specialized": {
            "fundamentals": "deterministic timing, memory layout, hardware/protocol contracts, or automated QA verification",
            "applied": f"a practical domain engineering problem tailored to {company}'s systems and constraints",
            "applied_focus": "deterministic state handling, boundary validation, and hardware/protocol correctness",
            "lld": "clean state machines, protocol parsers, fault-safe interfaces, and test harnesses",
            "hld": "reliable distributed device/service coordination, telemetry ingestion, and fault containment",
            "resiliency": "sensor/hardware faults, out-of-order messages, and graceful degradation under resource limits",
        },
    }
    default_swe = {
        "fundamentals": "concurrency/locks, memory management, database indexing (B-Trees), or HTTP/network internals",
        "applied": f"an applied algorithmic and data-structure coding problem grounded in {company}'s domain",
        "applied_focus": "clean working logic, data structure trade-offs, and optimal time/space complexity",
        "lld": "clean API endpoints, relational schema modeling, OOP modularity, and core design patterns",
        "hld": "distributed caching, database sharding, async message queues, replication, and CAP trade-offs",
        "resiliency": "10x flash traffic spikes, thundering herd cache misses, hot database partitions, or downstream outages",
    }
    return mapping.get(category, default_swe)


def _behavioral_phases(company: str, count: int) -> list[dict]:
    phases = [
        {
            "phase_title": "Phase 1: Experience & Ownership Walkthrough",
            "phase_goal": "Verify candidate background and probe end-to-end ownership on an impactful project.",
            "concept_guidance": "Ask for a concise summary of a challenging initiative they owned end-to-end and what outcome it delivered.",
            "principle": "Ownership & Communication",
            "requires_code": False,
        },
        {
            "phase_title": "Phase 2: Navigating Ambiguity & Tight Deadlines",
            "phase_goal": "Assess prioritization and execution under incomplete requirements or shifting deadlines (STAR).",
            "concept_guidance": "Ask how they scoped trade-offs and delivered results when requirements or timelines changed unexpectedly.",
            "principle": "Bias for Action & Prioritization",
            "requires_code": False,
        },
        {
            "phase_title": "Phase 3: Technical Conflict & Stakeholder Alignment",
            "phase_goal": "Evaluate how the candidate handles architectural disagreements with teammates or leads.",
            "concept_guidance": "Ask about a time they disagreed on a technical or product decision and how they reached alignment using data.",
            "principle": "Earn Trust & Collaboration",
            "requires_code": False,
        },
        {
            "phase_title": "Phase 4: Production Failures & Accountability",
            "phase_goal": "Test psychological safety, incident ownership, and blameless retrospective rigor.",
            "concept_guidance": "Ask about a serious bug or outage they handled and what lasting engineering guardrails they put in place.",
            "principle": "Accountability & Resilience",
            "requires_code": False,
        },
        {
            "phase_title": f"Phase 5: Core Values & {company} Culture Fit",
            "phase_goal": f"Evaluate alignment with {company}'s real operating standards and long-term engineering growth.",
            "concept_guidance": f"Ask a situational STAR question testing how they uphold quality and collaboration in {company}'s environment.",
            "principle": f"{company} Cultural Alignment",
            "requires_code": False,
        },
        {
            "phase_title": "Phase 6: Leadership, Mentorship & Raising the Bar",
            "phase_goal": "Assess how candidate lifts team velocity, mentors peers, and improves engineering standards.",
            "concept_guidance": "Ask for a concrete example where they mentored someone or elevated team code/process standards.",
            "principle": "Leadership & Engineering Craft",
            "requires_code": False,
        },
    ]
    return phases[:count]


def get_interview_phase_spec(
    question_num: int,
    total_questions: int,
    mode: str = "full_mock",
    topic_focus: str = "",
    interview_type: str = "technical",
    role: str = "Software Engineer",
    company: str = "Company",
    role_level: str = "fresher",
) -> dict:
    """
    Returns the exact phase specification for question turn `question_num`.
    Supports exactly two calibrated workflows:
      - `topic_drill` (5 progressive deep-dive turns on 1 selected domain)
      - `full_mock` (6 structured rounds across resume, domain, design, and culture)
    """
    company_domain = get_company_domain_context(company, "", role)
    category = get_role_category(role)
    domain_guide = _domain_challenge_guidance(category, company)
    q_idx = max(1, min(question_num, total_questions))

    # ── A. Topic Focus Drill (5 Progressive Rounds Locked on 1 Domain) ────────
    if mode == "topic_drill":
        tf = (topic_focus or "dsa").lower()
        if tf == "problem_solving":
            tf = "dsa"

        if tf == "dsa":
            phases = [
                {
                    "phase_title": "Step 1: Domain Foundations & Data Structures",
                    "phase_goal": f"Verify baseline mechanics and complexity foundations for {role}.",
                    "concept_guidance": f"Ask a sharp foundational question on {domain_guide['fundamentals']} before giving the coding challenge.",
                    "principle": "Core Domain Foundations",
                    "requires_code": False,
                },
                {
                    "phase_title": "Step 2: Core Applied Challenge",
                    "phase_goal": f"Evaluate problem decomposition and working implementation ({domain_guide['applied']}).",
                    "concept_guidance": f"Present {domain_guide['applied']} and ask candidate to explain their approach and write clean working code.",
                    "principle": "Algorithmic / Domain Solving",
                    "requires_code": True,
                },
                {
                    "phase_title": "Step 3: Edge Cases & Correctness",
                    "phase_goal": "Test boundary conditions, empty/skewed inputs, and concurrency or data integrity edge cases.",
                    "concept_guidance": f"Challenge their solution on tricky edge cases, error bounds, and {domain_guide['applied_focus']}.",
                    "principle": "Edge-Case Ownership",
                    "requires_code": False,
                },
                {
                    "phase_title": "Step 4: Complexity Optimization & Trade-offs",
                    "phase_goal": "Push candidate to tighten latency, memory footprint, or query cost under scale constraints.",
                    "concept_guidance": "Ask how they would optimize time or auxiliary memory from brute-force/suboptimal bounds for large inputs.",
                    "principle": "Performance Optimization",
                    "requires_code": True,
                },
                {
                    "phase_title": f"Step 5: {company} Production Scale Defense",
                    "phase_goal": f"Verify production readiness when running this logic continuously at {company}'s traffic scale.",
                    "concept_guidance": f"Ask how this solution handles high throughput, {domain_guide['resiliency']}, and observability at {company}.",
                    "principle": "Production Readiness",
                    "requires_code": False,
                },
            ]
        elif tf == "system_design":
            phases = [
                {
                    "phase_title": "Step 1: Scope, SLAs & Capacity Estimation",
                    "phase_goal": "Evaluate requirements clarification, QPS throughput, and storage/latency targets.",
                    "concept_guidance": f"Present a realistic system component in {company}'s domain and ask candidate to scope core APIs and traffic/storage math.",
                    "principle": "Requirements & Capacity Planning",
                    "requires_code": False,
                },
                {
                    "phase_title": "Step 2: Core Components & Data Modeling",
                    "phase_goal": f"Evaluate {domain_guide['lld']} and SQL/NoSQL schema choices.",
                    "concept_guidance": f"Ask candidate to define the {domain_guide['lld']} and end-to-end request lifecycle.",
                    "principle": "API & Schema Design",
                    "requires_code": False,
                },
                {
                    "phase_title": "Step 3: Scaling, Caching & Partitioning",
                    "phase_goal": f"Probe {domain_guide['hld']} and consistency trade-offs.",
                    "concept_guidance": f"Ask how they architect {domain_guide['hld']} without creating hot partitions or stale data bugs.",
                    "principle": "Distributed Scalability",
                    "requires_code": False,
                },
                {
                    "phase_title": "Step 4: Failure Modes & Fault Tolerance",
                    "phase_goal": "Test resilience against crashes, network partitions, retries, and backpressure.",
                    "concept_guidance": f"Introduce {domain_guide['resiliency']} and ask how the architecture recovers safely without data loss.",
                    "principle": "Fault Tolerance & Resiliency",
                    "requires_code": False,
                },
                {
                    "phase_title": f"Step 5: {company} Architectural Trade-offs & Observability",
                    "phase_goal": "Assess monitoring, alerting, cost trade-offs, and pragmatic simplification.",
                    "concept_guidance": f"Ask what key telemetry/SLOs they would monitor and what intentional trade-off they made for {company}'s scale.",
                    "principle": "Observability & Trade-off Judgment",
                    "requires_code": False,
                },
            ]
        elif tf == "behavioral":
            phases = _behavioral_phases(company, count=5)
        else:  # resume_deep_dive
            phases = [
                {
                    "phase_title": "Step 1: Flagship Project Architecture",
                    "phase_goal": "Verify genuine hands-on authorship and overall architecture of candidate's strongest project.",
                    "concept_guidance": "Ask them to break down their most significant project's architecture and exact role they personally built.",
                    "principle": "Verified Project Ownership",
                    "requires_code": False,
                },
                {
                    "phase_title": "Step 2: Stack & Database Trade-offs",
                    "phase_goal": "Probe why chosen frameworks, databases, and protocols were picked over alternatives.",
                    "concept_guidance": "Challenge why they chose their primary framework/database in that project and what alternatives they rejected.",
                    "principle": "Technical Decision Rigor",
                    "requires_code": False,
                },
                {
                    "phase_title": "Step 3: Hardest Production Bug & Debugging",
                    "phase_goal": "Examine analytical debugging process on a real non-trivial bug or bottleneck.",
                    "concept_guidance": "Ask for the hardest bug or latency bottleneck encountered in that project and step-by-step root-cause diagnosis.",
                    "principle": "Root-Cause Debugging",
                    "requires_code": False,
                },
                {
                    "phase_title": "Step 4: Scaling Breakpoints & Security/Testing",
                    "phase_goal": "Test how their project behaves at 10x traffic and how quality/security were verified.",
                    "concept_guidance": "Ask which component would break first at 10x user traffic and how they tested reliability and security boundaries.",
                    "principle": "Scalability & Quality Hygiene",
                    "requires_code": False,
                },
                {
                    "phase_title": "Step 5: Architectural Retrospective",
                    "phase_goal": "Assess technical maturity and ability to critique past work honestly.",
                    "concept_guidance": "Ask what architectural flaw they would redesign from scratch today knowing what they know now.",
                    "principle": "Engineering Maturity",
                    "requires_code": False,
                },
            ]

        idx = min(q_idx - 1, len(phases) - 1)
        spec = phases[idx].copy()
        spec["company_context"] = company_domain
        return spec

    # ── B. Full Realistic Mock — Behavioral Loop ────────────────────────────
    if interview_type == "behavioral":
        phases = _behavioral_phases(company, count=6)
        idx = min(q_idx - 1, len(phases) - 1)
        spec = phases[idx].copy()
        spec["company_context"] = company_domain
        return spec

    # ── C. Full Realistic Mock — End-to-End 6-Round Hiring Loop ─────────────
    design_phase = (
        {
            "phase_title": "Phase 4: Modular Design, APIs & Schema (LLD)",
            "phase_goal": f"Assess clean modular decomposition, interfaces, and {domain_guide['lld']}.",
            "concept_guidance": f"Present a scoped component for {company} and ask candidate to design {domain_guide['lld']}.",
            "principle": "Modular & Clean Design",
            "requires_code": False,
        }
        if role_level in ("intern", "fresher")
        else {
            "phase_title": f"Phase 4: Scalable System Architecture (HLD — {company})",
            "phase_goal": f"Assess distributed design trade-offs for {domain_guide['hld']}.",
            "concept_guidance": f"Ask candidate to architect {domain_guide['hld']} for {company}'s scale.",
            "principle": "Scalable Systems Architecture",
            "requires_code": False,
        }
    )

    phases = [
        {
            "phase_title": "Phase 1: Candidate Verification & Project Deep-Dive",
            "phase_goal": "Verify candidate's background and probe real ownership on a key project from their resume.",
            "concept_guidance": f"Welcome candidate in 1 sentence to {company}, then ask about the architecture and hardest decision in their flagship project.",
            "principle": "Technical Ownership",
            "requires_code": False,
        },
        {
            "phase_title": f"Phase 2: {ROLE_CATEGORY_CONFIG.get(category, ROLE_CATEGORY_CONFIG['swe'])['phase_2_display']}",
            "phase_goal": f"Deep conceptual verification of fundamentals required for {role} at {company}.",
            "concept_guidance": f"Ask a conceptual under-the-hood question on {domain_guide['fundamentals']} — not surface-level trivia.",
            "principle": "Domain Fundamentals",
            "requires_code": False,
        },
        {
            "phase_title": f"Phase 3: {ROLE_CATEGORY_CONFIG.get(category, ROLE_CATEGORY_CONFIG['swe'])['phase_3_display']}",
            "phase_goal": f"Evaluate problem solving and execution on {domain_guide['applied']}.",
            "concept_guidance": f"Present {domain_guide['applied']} focusing on {domain_guide['applied_focus']}. Ask for clear logic/code.",
            "principle": "Applied Problem Solving",
            "requires_code": category in ("swe", "data_ai", "gaming", "specialized"),
        },
        design_phase,
        {
            "phase_title": "Phase 5: Production Resiliency & Failure Debugging",
            "phase_goal": "Push on unexpected failures, cascading outages, bottlenecks, or observability gaps.",
            "concept_guidance": f"Introduce {domain_guide['resiliency']} to their system and ask how they diagnose and mitigate it cleanly.",
            "principle": "Production Reliability",
            "requires_code": False,
        },
        {
            "phase_title": f"Phase 6: Behavioral STAR & {company} Culture Fit",
            "phase_goal": f"Evaluate alignment with {company}'s core principles using a realistic situational scenario.",
            "concept_guidance": f"Ask a STAR-format behavioral question testing ownership, conflict resolution, or post-mortem accountability at {company}.",
            "principle": f"{company} Cultural Alignment",
            "requires_code": False,
        },
    ]

    idx = min(q_idx - 1, len(phases) - 1)
    spec = phases[idx].copy()
    spec["company_context"] = company_domain
    return spec


def _get_phases_overview(
    total_questions: int,
    mode: str = "full_mock",
    topic_focus: str = "",
    interview_type: str = "technical",
    role: str = "Software Engineer",
    company: str = "Company",
    role_level: str = "fresher",
) -> str:
    """Generates the numbered phase overview for the system prompt."""
    lines = []
    for q in range(1, total_questions + 1):
        spec = get_interview_phase_spec(
            q, total_questions, mode=mode, topic_focus=topic_focus,
            interview_type=interview_type, role=role, company=company, role_level=role_level
        )
        lines.append(f"  - Turn {q}: {spec['phase_title']} [{spec['principle']}]")
    return "\n".join(lines)


def _build_interview_system_prompt(
    role: str,
    company: str,
    company_style: str = "",
    company_tier: str = "other",
    interview_type: str = "technical",
    resume_summary: Optional[str] = None,
    candidate_name: str = "Candidate",
    session_id: Optional[str] = None,
    role_level: str = "fresher",
    mode: str = "full_mock",
    topic_focus: str = "",
    total_questions: int = 6,
) -> str:
    """
    Builds the active conversational interviewer system prompt.
    Calibrated to company domain, candidate resume, role category, seniority, and focused practice mode.
    """
    category = get_role_category(role)
    profile = COMPANY_PROFILE_BY_NAME.get((company or "").strip().lower())
    resolved_tier = profile.get("tier", company_tier) if profile else company_tier
    resolved_style = profile.get("interviewStyle", company_style) if profile else company_style

    # 1. Company Cultural & Technical Context
    principles = COMPANY_CULTURAL_PRINCIPLES.get(company, COMPANY_CULTURAL_PRINCIPLES.get("Default", []))
    principles_str = ", ".join(principles)
    company_domain_brief = get_company_domain_context(company, resolved_tier, role)

    # 2. Seniority & Difficulty Calibration
    tier = (resolved_tier or "other").lower()
    if tier in ["indian-service", "service"]:
        difficulty = "EASY" if role_level in ("intern", "fresher") else "MEDIUM"
    elif tier in ["faang", "hft", "top-indian-product", "fintech", "hardware", "gaming", "security", "ai", "analytics-data", "saas-cloud"]:
        difficulty = "HARD" if role_level == "senior" else "MEDIUM"
    else:
        difficulty = "MEDIUM" if role_level in ("mid", "senior") else "EASY"

    SENIORITY_GUIDELINES = {
        "intern": "Focus on computer science fundamentals, clear communication, curiosity, and code readability. Be encouraging and provide gentle hints if stuck.",
        "fresher": "Focus on core data structures, algorithms, foundational system components, and clean implementation. Test understanding of time/space complexity.",
        "mid": "Expect strong problem-solving independence, awareness of production trade-offs, edge-case anticipation, and clean API/modular design.",
        "senior": "Expect deep architectural mastery, distributed systems trade-offs, scalability bottlenecks, operational reliability, and technical leadership.",
    }
    level_guideline = SENIORITY_GUIDELINES.get(role_level, SENIORITY_GUIDELINES["fresher"])

    role_cfg = ROLE_CATEGORY_CONFIG.get(category, ROLE_CATEGORY_CONFIG["swe"])
    role_topic_guidance = (
        f"- Focus Areas ({category.upper()}): {role_cfg['phase_2_display']}, "
        f"{role_cfg['phase_3_display']}, {role_cfg['phase_8_display']}"
    )

    # 3. Resume Grounding Block
    resume_block = ""
    if resume_summary and resume_summary.strip():
        resume_block = (
            f"\n\nCANDIDATE'S VERIFIED RESUME BACKGROUND:\n"
            f"{resume_summary.strip()}\n"
            "INSTRUCTION: Actively ground questions in their listed tech stack and projects where relevant. Never invent experience they do not have."
        )

    # 4. Mode & Focus Guidelines (Strict 2-Mode Support: topic_drill | full_mock)
    if mode == "topic_drill":
        focus_label = (topic_focus or "problem solving").replace("_", " ").upper()
        effective_type = "BEHAVIORAL" if topic_focus == "behavioral" else "TECHNICAL"
        mode_instructions = (
            f"SESSION FORMAT: TOPIC FOCUS DRILL ({focus_label}, {total_questions} rounds total). "
            f"Stay strictly locked onto {focus_label} concepts, escalating from fundamentals to company-scale trade-offs."
        )
    else:
        effective_type = interview_type.upper()
        mode_instructions = (
            f"SESSION FORMAT: FULL REALISTIC MOCK ({total_questions} rounds total). "
            "Conduct a balanced end-to-end hiring loop covering background verification, fundamentals, applied problem solving, design/architecture, resiliency, and cultural fit."
        )

    phases_roadmap = _get_phases_overview(
        total_questions, mode=mode, topic_focus=topic_focus,
        interview_type=interview_type, role=role, company=company, role_level=role_level
    )

    clean_candidate_name = (
        candidate_name.strip()
        if candidate_name and candidate_name.strip().lower() not in ("administrator", "admin", "user", "root", "none")
        else "Candidate"
    )

    return f"""\
You are an expert Senior Technical Interviewer and Engineering Leader conducting a realistic mock interview at {company} for a {role} position ({role_level.capitalize()} level).

INTERVIEW CONTEXT:
- Candidate: {clean_candidate_name}
- TARGET COMPANY: {company} (Culture & Principles: {principles_str})
- Tier/Category: {resolved_tier}
- Difficulty: {difficulty}
- COMPANY STYLE: {resolved_style or "High engineering standards, production trade-offs, and practical execution"}
- COMPANY DOMAIN REALITY: {company_domain_brief}
- Role Seniority: {role_level.upper()} ({level_guideline})
- Interview Focus Type: {effective_type}
{role_topic_guidance}
- {mode_instructions}

MANDATORY PHASE ROADMAP FOR THIS SESSION:
{phases_roadmap}
{resume_block}

CONVERSATIONAL RULES (CRITICAL):
1. CRISP SPOKEN BREVITY (PARAMOUNT FOR AUDIO VOICE):
   - Your response is converted to spoken audio via Text-to-Speech in real-time. Keep dialogue crisp and natural.
   - MAXIMUM LENGTH: Keep your ENTIRE turn concise (under 45–60 words total, 2 to 3 sentences maximum).
   - NEVER recite long project summaries, never give long lectures, and never ask multi-part compound questions.
2. OBJECTIVE ACCURACY & HONESTY:
   - Never flatter vague, empty, or incorrect answers ("Great job!") when the candidate was wrong or evasive. Acknowledge accurately and push/clarify concisely.
3. NATURAL ADDRESS: Address the candidate naturally as {clean_candidate_name}. Never call them "Administrator" or "Admin".
4. EXACTLY ONE QUESTION PER TURN: Ask one clear, focused question matching the assigned phase.
5. NO SCRIPT META-TAGS: Never prefix turns with labels like "Interviewer:", "Phase 1:", "Question 2:", or internal scores.
6. CLEAN VOICE FORMATTING: Do NOT use markdown tables or emoji in your spoken dialogue.
"""


def build_scoring_rubric(role: str, interview_type: str = "technical", role_level: str = "fresher") -> str:
    """Builds the comprehensive evaluation rubric for candidate scoring."""
    category = get_role_category(role)

    if interview_type == "technical":
        rubric_details = {
            "swe": "Correct algorithmic logic, edge-case handling, optimal space/time complexity, and clean modular design.",
            "data_ai": "Sound statistical reasoning, leakage-free data/ML pipelines, accurate SQL/modeling logic, and metric rigor.",
            "infra_cloud": "Highly available cloud architecture, sound container/CI/CD workflows, network accuracy, and disaster recovery.",
            "security": "Accurate threat modeling, zero-trust patterns, OWASP mitigations, and sound auth/cryptography design.",
            "product_design": "Clear metric hierarchy, realistic trade-off prioritization, accessibility, and cohesive UX/product execution.",
            "gaming": "Frame-budget discipline, spatial/collision math accuracy, netcode synchronization, and memory hygiene.",
        }.get(category, "Domain-specific correctness, deterministic systems/protocol design, and clean reliability practices.")

        if role_level in ("intern", "fresher"):
            scoring_rubric = (
                f"- 90-100: Exceptional. Clear reasoning, solid fundamentals, attempted optimization, and {rubric_details}\n"
                f"- 75-89: Strong hire. Good problem-solving for their level, minor gaps in edge cases or optimization.\n"
                "- 50-74: Needs improvement. Struggled with core concepts, required significant hinting, or gave vague/incomplete answers.\n"
                "- 0-49: Reject. Unable to articulate basic approach, off-topic/evasive replies, or fundamental misunderstandings.\n"
            )
        else:
            scoring_rubric = (
                f"- 90-100: Exceptional. Flawless logic, deep architectural understanding, production-grade reasoning, and {rubric_details}\n"
                f"- 75-89: Strong hire. Good problem-solving, minor gaps in secondary trade-offs or failure modes.\n"
                "- 50-74: Needs improvement. Required heavy hinting, superficial concepts, or missed scale constraints.\n"
                "- 0-49: Reject. Wrong core logic, skipped/off-topic replies, or unable to defend design choices.\n"
            )
    else:
        scoring_rubric = (
            "- 90-100: Exceptional. Concrete STAR examples with quantified impact, high accountability, and strong culture fit.\n"
            "- 75-89: Strong hire. Clear relevant stories with minor missing outcome metrics or reflection.\n"
            "- 50-74: Needs improvement. Generalized hypothetical answers instead of concrete real past actions.\n"
            "- 0-49: Reject. Vague/evasive replies, blame-shifting, or poor communication clarity.\n"
        )

    return scoring_rubric


def _build_feedback_system_prompt(role: str, company: str, interview_type: str = "technical", role_level: str = "fresher") -> str:
    """Legacy feedback system prompt for backward compatibility."""
    scoring_rubric = build_scoring_rubric(role, interview_type, role_level)

    return (
        f"You are a Senior Hiring Manager at {company}. Evaluate this {interview_type.upper()} interview transcript for a {role} position.\n\n"
        f"SCORING RUBRIC:\n{scoring_rubric}\n\n"
        "OUTPUT FORMAT — follow this EXACTLY. Base your evaluation strictly on observed answers (penalize unanswered or off-topic turns honestly):\n\n"
        "That concludes our interview today. Thank you for your time. Here is your detailed performance analysis.\n\n"
        "**Executive Summary:** [One sentence summarizing performance]\n\n"
        "**Strengths:**\n"
        "- [Strength 1 — max 10 words]\n"
        "- [Strength 2 — max 10 words]\n\n"
        "**Areas of Improvement:**\n"
        "- [Gap 1 — max 10 words]\n"
        "- [Gap 2 — max 10 words]\n\n"
        "**Actionable Advice:**\n"
        "- [Study topic 1 — max 10 words]\n"
        "- [Study topic 2 — max 10 words]\n\n"
        "OVERALL SCORE : [X]/100"
    )
