"""
Roadmap Helpers — JSON parsing, week normalisation, and fallback generation.

Pure utility functions with no LLM calls or API dependencies.
"""
import json
import re
from loguru import logger


def parse_agent_json(raw: str) -> list[dict]:
    """
    Robustly extract a JSON array from the agent reply using regex if needed.
    """
    cleaned = raw.strip()

    # Try regular parsing first
    if "```json" in cleaned:
        cleaned = cleaned.split("```json")[1].split("```")[0].strip()
    elif "```" in cleaned:
        cleaned = cleaned.split("```")[1].split("```")[0].strip()

    # Remove trailing commas (common LLM JSON issue)
    cleaned = re.sub(r',\s*([\]}])', r'\1', cleaned)

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        # REGEX FALLBACK: find the first '[' and last ']'
        match = re.search(r"\[\s*\{.*\}\s*\]", cleaned, re.DOTALL)
        if not match:
            # Try on raw string as well
            raw_cleaned = re.sub(r',\s*([\]}])', r'\1', raw)
            match = re.search(r"\[\s*\{.*\}\s*\]", raw_cleaned, re.DOTALL)

        if match:
            try:
                parsed = json.loads(match.group(0))
            except Exception:
                raise ValueError("Could not repair JSON array from agent response.")
        else:
            # Recovery for truncated arrays: find first '[' and last '}'
            first_bracket = cleaned.find("[")
            last_brace = cleaned.rfind("}")
            if first_bracket != -1 and last_brace > first_bracket:
                reconstructed = cleaned[first_bracket : last_brace + 1] + "\n]"
                repaired = re.sub(r',\s*([\]}])', r'\1', reconstructed)
                try:
                    parsed = json.loads(repaired)
                except Exception:
                    raise ValueError("Agent response contained no valid JSON array.")
            else:
                raise ValueError("Agent response contained no valid JSON array.")

    # Agent might return {"weeks": [...]} instead of a bare array
    if isinstance(parsed, dict):
        for key in ("weeks", "roadmap", "plan", "learning_plan"):
            if key in parsed and isinstance(parsed[key], list):
                return parsed[key]
        raise ValueError(f"Agent returned a dict but no expected list key.")

    if not isinstance(parsed, list):
        raise ValueError("Agent output is not a list.")

    return parsed


def normalise_week(raw_week: dict, idx: int) -> dict:
    """
    Coerce a raw dict from the agent into a validated dict matching RoadmapWeek.
    Handles alternate key names the agent sometimes uses.
    """
    # week number
    week_num = int(raw_week.get("week", idx + 1))

    # topic — also called 'title', 'subject'
    topic = (
        raw_week.get("topic")
        or raw_week.get("title")
        or raw_week.get("subject")
        or f"Week {week_num}"
    )

    # Extract resource_search_queries
    queries = raw_week.get("resource_search_queries", [])
    if not isinstance(queries, list):
        queries = [str(queries)]

    # Extract explore_more_questions
    explore = raw_week.get("explore_more_questions", [])
    if not isinstance(explore, list):
        explore = [str(explore)]

    # estimated_hours — also called 'hours', 'time', 'duration'
    hours_raw = (
        raw_week.get("estimated_hours")
        or raw_week.get("hours")
        or raw_week.get("time")
        or raw_week.get("duration")
        or 8
    )
    try:
        estimated_hours = int(float(str(hours_raw).split()[0]))
    except (ValueError, TypeError):
        estimated_hours = 8

    # mini_project — also called 'project', 'task', 'assignment', 'practice'
    mini_project = (
        raw_week.get("mini_project")
        or raw_week.get("project")
        or raw_week.get("task")
        or raw_week.get("assignment")
        or raw_week.get("practice")
        or "Build a small hands-on project using the week's skill."
    )

    raw_week["week"] = week_num
    raw_week["topic"] = str(topic)
    raw_week["estimated_hours"] = estimated_hours
    raw_week["mini_project"] = str(mini_project)
    raw_week["resource_search_queries"] = queries
    raw_week["explore_more_questions"] = [str(q) for q in explore if q]
    raw_week["skill_gap_addressed"] = raw_week.get("skill_gap_addressed", "General Knowledge")
    sc = raw_week.get("success_criteria", "Complete the project successfully")
    if isinstance(sc, dict):
        # LLM sometimes returns {"can_do_x": True, "can_do_y": True} format
        parts = []
        for k, v in sc.items():
            key_readable = k.replace("_", " ").capitalize()
            if isinstance(v, bool):
                if v:
                    parts.append(key_readable)
            elif v:
                parts.append(f"{key_readable}: {v}")
        sc = ". ".join(parts) if parts else "Complete the project successfully"
    elif isinstance(sc, list):
        # LLM sometimes returns ["criteria1", "criteria2"] format
        sc = ". ".join(str(item) for item in sc if item)
    raw_week["success_criteria"] = str(sc).strip() if sc else "Complete the project successfully"
    raw_week["why_it_matters"] = str(raw_week.get("why_it_matters") or raw_week.get("explanation") or f"Developing deep competency in {topic} is highly relevant for building production-grade systems.")

    # prerequisites — normalize to a clean list of strings
    prereqs = raw_week.get("prerequisites", [])
    if isinstance(prereqs, str):
        prereqs = [prereqs] if prereqs.strip() else []
    elif not isinstance(prereqs, list):
        prereqs = []
    raw_week["prerequisites"] = [str(p).strip() for p in prereqs if p]

    # project_milestones — normalize or generate 3 concrete milestones
    milestones = raw_week.get("project_milestones", [])
    if isinstance(milestones, list) and milestones:
        raw_week["project_milestones"] = [str(m) for m in milestones if m]
    else:
        raw_week["project_milestones"] = [
            f"Milestone 1: Architecture & Data Modeling for {topic}",
            f"Milestone 2: Implement core functionality and logic for {topic}",
            f"Milestone 3: Automated tests, edge-case validation, and documentation"
        ]

    # interview_prep_questions — normalize or generate default interview prep
    prep_q = raw_week.get("interview_prep_questions", [])
    if isinstance(prep_q, list) and prep_q:
        raw_week["interview_prep_questions"] = prep_q
    else:
        raw_week["interview_prep_questions"] = [
            {
                "question": f"How do you design and structure a production-grade implementation of {topic}?",
                "answer_hint": f"Discuss trade-offs, modularity, error recovery, and how {topic} integrates with the broader system architecture."
            },
            {
                "question": f"What are common performance bottlenecks when scaling {topic} and how do you mitigate them?",
                "answer_hint": f"Mention caching, database indexing/connection pooling, asynchronous processing, and profiling bottlenecks."
            }
        ]

    for query_field in ("youtube_query", "article_query", "github_keywords", "practice_query"):
        val = raw_week.get(query_field)
        if val is not None and str(val).strip():
            raw_week[query_field] = " ".join(str(val).split()).strip()

    prac = raw_week.get("practice_resources", [])
    raw_week["practice_resources"] = [str(p) for p in prac if p] if isinstance(prac, list) else []
    raw_week["completed"] = raw_week.get("completed", False)
    return raw_week
# ─────────────────────────────────────────────────────────────────────────────
# Skill Gap ↔ Topic Relevance Utilities
# ─────────────────────────────────────────────────────────────────────────────

_STOPWORDS = {
    "and", "the", "for", "with", "of", "to", "in", "a", "an", "on", "using",
    "basics", "fundamentals", "skills", "skill", "learning", "advanced",
    "introduction", "intro", "tooling", "tools",
}

_GAP_TOPIC_ALIASES: dict[str, set[str]] = {
    "hugging face": {"nlp", "transformers", "llm"},
    "huggingface": {"nlp", "transformers", "llm"},
    "langchain": {"llm", "agents", "orchestration", "prompt"},
    "langgraph": {"llm", "agents", "orchestration"},
    "pinecone": {"vector", "databases"},
    "milvus": {"vector", "databases"},
    "chroma": {"vector", "databases"},
    "chromadb": {"vector", "databases"},
    "faiss": {"vector", "databases"},
    "qdrant": {"vector", "databases"},
    "llmops": {"mlops", "registry", "model"},
    "weights": {"mlops", "registry", "model"},
    "langsmith": {"mlops", "agents", "llm"},
    "lora": {"fine-tuning", "peft", "llm"},
    "peft": {"fine-tuning", "adapters", "llm"},
    "fine-tuning": {"lora", "peft", "llm"},
    "fine tuning": {"lora", "peft", "llm"},
    "rag": {"vector", "databases", "llm"},
    "fastapi": {"restful", "apis", "python"},
    "kubernetes": {"containers", "docker", "devops"},
    "k8s": {"kubernetes", "containers", "docker"},
    "ci/cd": {"deployment", "devops", "github"},
    "cicd": {"deployment", "devops", "github"},
    # Role & domain mappings
    "cybersecurity": {"owasp", "threat", "siem", "security", "kali", "nmap", "firewall", "devsecops", "cryptography", "iam"},
    "security engineer": {"owasp", "threat", "siem", "security", "kali", "devsecops", "cryptography", "firewall"},
    "penetration tester": {"kali", "nmap", "burp", "owasp", "pentesting"},
    "infosec": {"owasp", "threat", "siem", "security", "cryptography"},
    "generative ai": {"llm", "lora", "peft", "prompt", "rag", "agents", "transformers"},
    "genai": {"llm", "lora", "peft", "prompt", "rag", "agents"},
    "data scientist": {"pandas", "statistics", "sql", "xgboost", "scikit-learn", "analytics"},
    "data analyst": {"pandas", "statistics", "sql", "analytics", "kpis"},
    "data engineer": {"airflow", "etl", "spark", "dbt", "warehousing", "sql"},
    "deep learning": {"pytorch", "tensorflow", "cnns", "transformers"},
    "computer vision": {"opencv", "cnns", "yolo"},
    "nlp engineer": {"nlp", "transformers", "tokenization", "attention"},
    "mlops": {"mlops", "mlflow", "dvc", "registry", "docker", "kubernetes"},
    "site reliability": {"availability", "prometheus", "grafana", "chaos", "monitoring", "kubernetes"},
    "sre": {"availability", "prometheus", "grafana", "chaos", "monitoring", "kubernetes"},
    "cloud engineer": {"aws", "terraform", "docker", "kubernetes", "migrations"},
    "cloud architect": {"aws", "terraform", "system", "availability", "microservices"},
    "devops": {"docker", "kubernetes", "terraform", "ci-cd", "aws", "prometheus", "grafana"},
    "solutions architect": {"system", "design", "microservices", "aws", "availability"},
    "product manager": {"product", "prds", "agile", "kpis", "research", "competitive"},
    "ui/ux": {"wireframing", "flows", "figma", "research"},
    "blockchain": {"ethereum", "solidity", "web3", "solana", "tokenomics", "rollups"},
    "game developer": {"unity", "unreal", "scripting"},
    "ar/vr": {"webxr", "arcore", "arkit", "spatial"},
    "embedded": {"embedded", "rtos"},
    "robotics": {"ros", "kinematics", "robotics"},
    "qa": {"selenium", "jest", "load", "automation", "testing"},
    "test engineer": {"selenium", "jest", "load", "automation", "testing"},
}


def _normalize_unicode_hyphens(text: str) -> str:
    return re.sub(r"[\u2010-\u2015\u2212]", "-", text or "")


def _tokenize(text: str, expand_aliases: bool = False) -> set[str]:
    """Lowercase, normalize dashes, drop common filler words, optionally expand semantic aliases."""
    normalized = _normalize_unicode_hyphens(text).lower()
    words = re.findall(r"[a-z0-9+#./-]+", normalized)
    tokens: set[str] = set()
    for w in words:
        w = w.strip(".-/")
        if w and w not in _STOPWORDS and len(w) > 1:
            tokens.add(w)
            if "/" in w:
                tokens.update(p for p in w.split("/") if len(p) > 1 and p not in _STOPWORDS)

    if expand_aliases:
        expanded = set(tokens)
        for key, extras in _GAP_TOPIC_ALIASES.items():
            if key in normalized or key in tokens:
                expanded.update(extras)
        return expanded
    return tokens


def score_gap_topic_relevance(skill_gap: str, topic: str) -> float:
    """
    Score how relevant a curated topic is to a skill gap (0.0 - 1.0).
    Uses semantic alias expansion for the gap plus partial (prefix) matching.
    """
    base_gap_tokens = _tokenize(skill_gap, expand_aliases=False)
    gap_tokens = _tokenize(skill_gap, expand_aliases=True)
    topic_tokens = _tokenize(topic, expand_aliases=False)
    if not base_gap_tokens or not topic_tokens:
        return 0.0

    score = 0.0
    for g in gap_tokens:
        for t in topic_tokens:
            if g == t:
                score += 1.0
            elif len(g) >= 4 and (g.startswith(t) or t.startswith(g)):
                # Partial match, e.g. "authentication" ~ "auth"
                score += 0.6
    return min(score / len(base_gap_tokens), 1.0)


def find_closest_skill_gap(skill_gap_field: str, skill_gaps: list[str]) -> str | None:
    """
    Find the input skill gap closest to whatever the LLM produced for
    `skill_gap_addressed`. Returns None if nothing is reasonably close.
    """
    if not skill_gaps:
        return None
    scored = sorted(
        skill_gaps,
        key=lambda g: score_gap_topic_relevance(g, skill_gap_field or ""),
        reverse=True,
    )
    best = scored[0]
    return best if score_gap_topic_relevance(best, skill_gap_field or "") > 0.0 else None


def validate_skill_gap_coverage(weeks: list[dict], skill_gaps: list[str]) -> tuple[list[dict], list[int]]:
    """
    Ensure every week's `skill_gap_addressed` references one of the user's
    input skill gaps. Repairs mismatches in-place by re-mapping to the closest
    gap (cycling through gaps for weeks that match nothing).

    Returns (repaired_weeks, indices_repaired).
    """
    if not skill_gaps:
        return weeks, []

    normalized_gaps = {g.lower().strip(): g for g in skill_gaps}
    repaired: list[int] = []

    for i, week in enumerate(weeks):
        raw = str(week.get("skill_gap_addressed", "") or "").strip()
        if raw.lower() in normalized_gaps:
            week["skill_gap_addressed"] = normalized_gaps[raw.lower()]
            continue

        closest = find_closest_skill_gap(raw, skill_gaps)
        if closest is None:
            # Cycle deterministically through the gaps for unmatched weeks
            closest = skill_gaps[i % len(skill_gaps)]
        week["skill_gap_addressed"] = closest
        repaired.append(i)
        logger.debug(
            f"Week {week.get('week', i + 1)}: skill gap '{raw or '(empty)'} "
            f"did not match input gaps — repaired to '{closest}'"
        )

    if repaired:
        logger.info(f"Skill gap coverage repair applied to {len(repaired)} week(s): {repaired}")
    return weeks, repaired



def generate_fallback_roadmap(target_role: str, skill_gaps: list[str]) -> list[dict]:
    """
    Generate a generic, structured 8-week roadmap as a fail-safe backup.
    """
    logger.info(f"Generating fallback roadmap programmatically for '{target_role}'")
    weeks = []

    # Filter out meta/filler phrases if any slip through
    cleaned_gaps = []
    for g in (skill_gaps or []):
        if not any(bad in g.lower() for bad in ["comprehensive", "progression", "beginner to advanced"]):
            cleaned_gaps.append(g)

    gaps = cleaned_gaps if cleaned_gaps else ["Core Concepts"]

    for i in range(8):
        week_num = i + 1

        gap_index = min((i * len(gaps)) // 8, len(gaps) - 1)
        current_gap = gaps[gap_index]

        if week_num == 1:
            topic = f"{current_gap} Foundations"
            mini_project = f"Setup project environment and implement a working prototype for {current_gap}."
            success_criteria = "Successfully compile, run, and test the initial prototype."
            hours = 10
        elif week_num == 2:
            topic = f"{current_gap} Core Implementation & Architecture"
            mini_project = f"Build out core data models and service layers focusing on {current_gap}."
            success_criteria = "Verify modular codebase structure and validate unit tests."
            hours = 11
        elif week_num == 3:
            topic = f"Practical Engineering & Systems Integration for {current_gap}"
            mini_project = f"Develop functional integration features incorporating {current_gap}."
            success_criteria = "Application builds cleanly and passes end-to-end integration checks."
            hours = 12
        elif week_num == 4:
            topic = f"Resilience, Error Handling & Testing for {current_gap}"
            mini_project = f"Add automated tests, error recovery, and structured logging to the {current_gap} component."
            success_criteria = "Verify system handles edge-case failures gracefully."
            hours = 13
        elif week_num == 5:
            topic = f"Scalability & Performance Optimization in {current_gap}"
            mini_project = f"Implement caching or asynchronous processing to optimize {current_gap} throughput."
            success_criteria = "Demonstrate measurably lower latency and resilient task handling."
            hours = 14
        elif week_num == 6:
            topic = f"Production Hardening & Security for {current_gap}"
            mini_project = f"Implement authentication, secure configurations, and defensive validations for {current_gap}."
            success_criteria = "Security validations pass and sensitive assets are protected."
            hours = 15
        elif week_num == 7:
            topic = f"Advanced System Patterns for {target_role}"
            mini_project = f"Build production-grade capstone features connecting {current_gap} into end-to-end flow."
            success_criteria = "Feature complete, passing all automated regressions."
            hours = 16
        else:
            topic = f"{target_role} Capstone Deployment & CI/CD Pipeline"
            mini_project = f"Package application with Docker and set up automated deployment for the {target_role} project."
            success_criteria = "Application containerized and deployed with automated health checks."
            hours = 18

        weeks.append({
            "week": week_num,
            "topic": topic,
            "skill_gap_addressed": current_gap,
            "estimated_hours": hours,
            "why_it_matters": f"Mastering {current_gap} is critical for qualifying as a professional {target_role}.",
            "mini_project": mini_project,
            "success_criteria": success_criteria,
            "resource_search_queries": [
                f"{current_gap} best practices",
                f"{current_gap} tutorial",
                f"{target_role} {current_gap} project"
            ],
            "explore_more_questions": [
                f"How does {current_gap} apply to high-traffic {target_role} scenarios?",
                f"What are the top 3 best practices for {current_gap}?",
                f"How can I test or debug a {current_gap} implementation?"
            ],
            "project_milestones": [
                f"Milestone 1: Design schema and architecture for {current_gap}",
                f"Milestone 2: Implement core logic and endpoints for {current_gap}",
                f"Milestone 3: Write tests, handle edge cases, and containerize"
            ],
            "interview_prep_questions": [
                {
                    "question": f"How do you approach scaling and optimizing {current_gap} in production?",
                    "answer_hint": f"Discuss caching, profiling bottlenecks, modular abstraction, and system reliability."
                }
            ],
            "youtube_query": f"{topic} {target_role} full tutorial",
            "article_query": f"{topic} {current_gap} official documentation architecture guide",
            "github_keywords": f"{_short_gap_label(current_gap)} {target_role}",
            "practice_query": f"{topic} {current_gap}",
        })

    return weeks


def _short_gap_label(gap: str) -> str:
    """Compact label for synthetic stage titles when a gap has parenthetical examples."""
    clean = " ".join(_normalize_unicode_hyphens(gap).split()).strip()
    core = clean.split(" (")[0].strip()
    return core if len(core) >= 3 else clean


def build_validated_weeks(
    raw_content: str,
    target_role: str = "Target Role",
    skill_gaps: list[str] | None = None,
) -> list[dict]:
    """
    Parse raw JSON content and normalise into exactly 8 validated, distinct weeks.
    When an LLM returns fewer than 8 weeks, missing slots prioritize uncovered skill gaps
    and curated topics instead of duplicating the last week repeatedly.
    """
    raw_weeks = parse_agent_json(raw_content)
    if not raw_weeks:
        raise ValueError("Agent returned an empty roadmap.")

    weeks = [normalise_week(w, idx) for idx, w in enumerate(raw_weeks)]

    if len(weeks) < 8:
        logger.warning(f"Agent returned {len(weeks)} weeks instead of 8. Completing remaining weeks cleanly...")
        used_topics = {str(w.get("topic", "")).strip().lower() for w in weeks if w.get("topic")}
        role_label = (target_role or "Target Role").strip()

        clean_gaps = [
            " ".join(str(g).split()).strip()
            for g in (skill_gaps or [])
            if str(g).strip()
        ]
        if not clean_gaps:
            clean_gaps = [
                str(w.get("skill_gap_addressed")).strip()
                for w in weeks
                if str(w.get("skill_gap_addressed", "")).strip()
            ] or [role_label]

        # Prioritize gaps not yet covered by existing LLM weeks
        covered_gap_keys = set()
        for w in weeks:
            sg = str(w.get("skill_gap_addressed", "")).strip().lower()
            matched_gap = find_closest_skill_gap(sg, clean_gaps) if clean_gaps else None
            if sg in {g.lower() for g in clean_gaps}:
                covered_gap_keys.add(sg)
            elif matched_gap:
                covered_gap_keys.add(matched_gap.lower())

        uncovered_gaps = [g for g in clean_gaps if g.lower() not in covered_gap_keys]
        filler_queue: list[str] = list(uncovered_gaps)
        for g in clean_gaps:
            if len(filler_queue) + len(weeks) >= 8:
                break
            if g not in filler_queue:
                filler_queue.append(g)

        fallback_templates = generate_fallback_roadmap(role_label, filler_queue or clean_gaps)

        slot = 0
        while len(weeks) < 8:
            week_num = len(weeks) + 1
            gap = filler_queue[slot] if slot < len(filler_queue) else clean_gaps[slot % len(clean_gaps)]
            gap_short = _short_gap_label(gap)
            template = fallback_templates[(week_num - 1) % len(fallback_templates)]

            stage_candidates = [
                f"{gap_short} Core Implementation",
                f"Production Integration for {gap_short}",
                f"Testing & Hardening {gap_short}",
                f"Scalability & Optimization in {gap_short}",
                f"{role_label} End-to-End Capstone",
                f"{gap_short} Architecture & Deployment",
            ]
            chosen_topic = None
            for cand in stage_candidates:
                if cand.lower() not in used_topics:
                    chosen_topic = cand
                    break
            if not chosen_topic:
                chosen_topic = f"{gap_short} Practice Module (Week {week_num})"

            used_topics.add(chosen_topic.lower())
            new_week = normalise_week(
                {
                    "week": week_num,
                    "topic": chosen_topic,
                    "skill_gap_addressed": gap,
                    "estimated_hours": template.get("estimated_hours", 12),
                    "mini_project": (
                        f"Build a practical {gap_short} module applying {chosen_topic} "
                        f"toward {role_label} workflows."
                    ),
                    "success_criteria": template.get(
                        "success_criteria",
                        f"Working {gap_short} implementation verified with automated checks.",
                    ),
                    "why_it_matters": (
                        f"Closing the {gap} gap with hands-on {chosen_topic} experience "
                        f"directly strengthens {role_label} readiness."
                    ),
                },
                len(weeks),
            )
            weeks.append(new_week)
            slot += 1
    elif len(weeks) > 8:
        weeks = weeks[:8]

    for i, week in enumerate(weeks):
        week["week"] = i + 1
        if not str(week.get("topic", "")).strip():
            week["topic"] = f"Specialized Training in {target_role} (Week {i + 1})"
        if not str(week.get("mini_project", "")).strip():
            week["mini_project"] = "Build a hands-on implementation project using the week's technology."

    return weeks
