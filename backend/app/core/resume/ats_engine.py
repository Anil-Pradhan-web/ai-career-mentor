# backend/app/core/ats_engine.py

"""
Production-Grade Deterministic ATS Engine

Features:
- Fast deterministic ATS scoring
- Experience extraction with overlap merging
- Skill alias support
- OCR garbage protection
- Resume spam prevention
- Metric detection
- Action verb scoring
- Cloud/DevOps gap analysis
- Production-safe parsing
"""

import re
from datetime import datetime
from typing import Optional


# ─────────────────────────────────────────────────────────────────────────────
# Limits
# ─────────────────────────────────────────────────────────────────────────────

MAX_TEXT_LENGTH = 15000

# ─────────────────────────────────────────────────────────────────────────────
# Skill Database
# ─────────────────────────────────────────────────────────────────────────────

SKILL_ALIASES = {
    "python": "Python",
    "java": "Java",
    "javascript": "JavaScript",
    "typescript": "TypeScript",
    "node": "Node.js",
    "nodejs": "Node.js",
    "node.js": "Node.js",
    "react": "React",
    "reactjs": "React",
    "react.js": "React",
    "next": "Next.js",
    "nextjs": "Next.js",
    "next.js": "Next.js",
    "vue": "Vue.js",
    "vuejs": "Vue.js",
    "vue.js": "Vue.js",
    "angular": "Angular",
    "express": "Express.js",
    "expressjs": "Express.js",
    "express.js": "Express.js",
    "mongodb": "MongoDB",
    "postgres": "PostgreSQL",
    "postgresql": "PostgreSQL",
    "mysql": "MySQL",
    "redis": "Redis",
    "nosql": "NoSQL",
    "docker": "Docker",
    "kubernetes": "Kubernetes",
    "k8s": "Kubernetes",
    "aws": "AWS",
    "azure": "Azure",
    "gcp": "GCP",
    "fastapi": "FastAPI",
    "django": "Django",
    "flask": "Flask",
    "spring": "Spring Boot",
    "spring boot": "Spring Boot",
    "tensorflow": "TensorFlow",
    "pytorch": "PyTorch",
    "machine learning": "Machine Learning",
    "deep learning": "Deep Learning",
    "nlp": "NLP",
    "rag": "RAG",
    "retrieval-augmented generation": "RAG",
    "retrieval augmented generation": "RAG",
    "llm": "LLM Integration",
    "llms": "LLM Integration",
    "llm integration": "LLM Integration",
    "prompt engineering": "Prompt Engineering",
    "multi-agent": "Multi-Agent Systems",
    "multi-agent systems": "Multi-Agent Systems",
    "multi agent systems": "Multi-Agent Systems",
    "yolo": "YOLO",
    "yolov8": "YOLO",
    "yolo11": "YOLO",
    "yolo11n": "YOLO",
    "computer vision": "Computer Vision",
    "object detection": "Object Detection",
    "anomaly detection": "Anomaly Detection",
    "model fine-tuning": "Model Fine-Tuning",
    "fine-tuning": "Model Fine-Tuning",
    "mcp": "MCP",
    "model context protocol": "MCP",
    "tool calling": "Tool Calling",
    "websockets": "WebSockets",
    "websocket": "WebSockets",
    "server-sent events": "Server-Sent Events (SSE)",
    "sse": "Server-Sent Events (SSE)",
    "operating systems": "Operating Systems",
    "computer networks": "Computer Networks",
    "faiss": "FAISS",
    "sql": "SQL",
    "rest api": "REST API",
    "rest apis": "REST API",
    "restful api": "REST API",
    "restful apis": "REST API",
    "graphql": "GraphQL",
    "grpc": "gRPC",
    "ci/cd": "CI/CD",
    "cicd": "CI/CD",
    "ci cd": "CI/CD",
    "github actions": "GitHub Actions",
    "gitlab ci": "GitLab CI/CD",
    "gitlab ci/cd": "GitLab CI/CD",
    "jenkins": "Jenkins",
    "linux": "Linux",
    "linux cli": "Linux",
    "linux commands": "Linux",
    "git": "Git",
    "github": "Git",
    "gitlab": "Git",
    "system design": "System Design",
    "dsa": "Data Structures & Algorithms",
    "data structures": "Data Structures & Algorithms",
    "data structures & algorithms": "Data Structures & Algorithms",
    "data structures and algorithms": "Data Structures & Algorithms",
    "oop": "Object-Oriented Programming",
    "object-oriented programming": "Object-Oriented Programming",
    "object oriented programming": "Object-Oriented Programming",
    "solid principles": "SOLID Principles",
    "design patterns": "Design Patterns",
    "asynchronous programming": "Asynchronous Programming",
    "asyncio": "Asynchronous Programming",
    "concurrency": "Concurrency & Multithreading",
    "multithreading": "Concurrency & Multithreading",
    "concurrency & multithreading": "Concurrency & Multithreading",
    "memory management": "Memory Management",
    "mvc": "MVC Architecture",
    "mvc architecture": "MVC Architecture",
    "distributed systems": "Distributed Systems",
    "microservices": "Microservices Architecture",
    "microservices architecture": "Microservices Architecture",
    "jwt": "JWT Authentication",
    "jwt authentication": "JWT Authentication",
    "oauth 2.0": "OAuth 2.0",
    "oauth2": "OAuth 2.0",
    "c++": "C++",
    "cpp": "C++",
    "rust": "Rust",
    "golang": "Go",
    "nest.js": "NestJS",
    "nestjs": "NestJS",
    "tailwind": "TailwindCSS",
    "tailwindcss": "TailwindCSS",
    "tailwind css": "TailwindCSS",
    "sass": "Sass",
    "less": "Less",
    "vite": "Vite",
    "redux": "Redux",
    "zustand": "Zustand",
    "jest": "Jest",
    "playwright": "Playwright",
    "playwright cli": "Playwright",
    "selenium": "Selenium",
    "cypress": "Cypress",
    "storybook": "Storybook",
    "eslint": "ESLint",
    "figma": "Figma",
    "adobe xd": "Adobe XD",
    "vercel": "Vercel",
    "postman": "Postman",
    "jupyter notebook": "Jupyter Notebook",
    "jupyter notebooks": "Jupyter Notebook",
    "jupyter lab": "Jupyter Notebook",
    "google colab": "Google Colab",
    "langchain": "LangChain",
    "langgraph": "LangGraph",
    "llamaindex": "LlamaIndex",
    "hugging face": "Hugging Face",
    "huggingface": "Hugging Face",
    "hugging face transformers": "Hugging Face",
    "weights & biases": "Weights & Biases",
    "wandb": "Weights & Biases",
    "langsmith": "LangSmith",
    "vllm": "vLLM",
    "ollama": "Ollama",
    "openai api": "OpenAI API",
    "llmops": "LLMOps",
    "aws sagemaker": "AWS SageMaker",
    "dvc": "DVC",
    "triton inference server": "Triton Inference Server",
    "tensorrt": "TensorRT",
    "onnx": "ONNX",
    "cuda": "CUDA",
    "mlflow": "MLflow",
    "kubeflow": "Kubeflow",
    "airflow": "Airflow",
    "apache airflow": "Airflow",
    "apache spark": "Apache Spark",
    "pyspark": "Apache Spark",
    "snowflake": "Snowflake",
    "bigquery": "BigQuery",
    "dbt": "dbt",
    "hadoop": "Hadoop",
    "scala": "Scala",
    "xgboost": "XGBoost",
    "tableau": "Tableau",
    "power bi": "Power BI",
    "microsoft excel": "Excel",
    "ms excel": "Excel",
    "spacy": "spaCy",
    "nltk": "NLTK",
    "bert": "BERT",
    "autogen": "AutoGen",
    "ag2": "AutoGen",
    "pydantic": "Pydantic",
    "sqlalchemy": "SQLAlchemy",
    "alembic": "Alembic",
    "sqlite": "SQLite",
    "mariadb": "MariaDB",
    "firebase": "Firebase",
    "supabase": "Supabase",
    "prisma": "Prisma",
    "apollo": "Apollo GraphQL",
    "kafka": "Apache Kafka",
    "apache kafka": "Apache Kafka",
    "rabbitmq": "RabbitMQ",
    "prometheus": "Prometheus",
    "grafana": "Grafana",
    "sentry": "Sentry",
    "datadog": "Datadog",
    "elastic": "Elasticsearch",
    "elasticsearch": "Elasticsearch",
    "nginx": "Nginx",
    "apache": "Apache",
    "terraform": "Terraform",
    "terraform cli": "Terraform",
    "terraform cloud": "Terraform",
    "ansible": "Ansible",
    "helm": "Helm",
    "istio": "Istio",
    "argocd": "ArgoCD",
    "hashicorp vault": "HashiCorp Vault",
    "trivy": "Trivy",
    "owasp": "OWASP Top 10",
    "owasp top 10": "OWASP Top 10",
    "burp suite": "Burp Suite",
    "metasploit": "Metasploit",
    "nmap": "Nmap",
    "wireshark": "Wireshark",
    "kali linux": "Kali Linux",
    "splunk": "Splunk",
    "sonarqube": "SonarQube",
    "snyk": "Snyk",
    "jira": "Jira",
    "confluence": "Confluence",
    "jmeter": "JMeter",
    "cucumber": "Cucumber (BDD)",
    "pandas": "Pandas",
    "numpy": "NumPy",
    "scikit-learn": "Scikit-Learn",
    "scikit learn": "Scikit-Learn",
    "sklearn": "Scikit-Learn",
    "opencv": "OpenCV",
    "opencv library": "OpenCV",
    "pytest": "Pytest",
    "html5": "HTML5 & CSS3",
    "css3": "HTML5 & CSS3",
    "html5 & css3": "HTML5 & CSS3",
    "swift": "Swift",
    "swiftui": "SwiftUI",
    "uikit": "UIKit",
    "xcode": "Xcode",
    "core data": "Core Data",
    "swiftdata": "SwiftData",
    "kotlin": "Kotlin",
    "jetpack compose": "Jetpack Compose",
    "android sdk": "Android SDK",
    "dagger hilt": "Dagger Hilt",
    "retrofit": "Retrofit",
    "room db": "Room DB",
    "gradle": "Gradle",
    "dart": "Dart",
    "flutter": "Flutter",
    "react native": "React Native",
    "xamarin": "Xamarin",
    "c#": "C#",
    "csharp": "C#",
    "unity3d": "Unity",
    "unity engine": "Unity",
    "unreal engine": "Unreal Engine",
    "blender": "Blender",
    "arkit": "ARKit",
    "arcore": "ARCore",
    "openxr": "OpenXR",
    "webxr": "WebXR",
    "solidity": "Solidity",
    "hardhat": "Hardhat",
    "foundry cli": "Foundry",
    "web3.js": "Web3.js",
    "ethers.js": "Ethers.js",
    "freertos": "RTOS (FreeRTOS)",
    "rtos": "RTOS (FreeRTOS)",
    "mqtt": "MQTT",
    "arm cortex": "ARM Cortex",
    "esp32": "ESP32",
    "ros": "ROS / ROS2",
    "ros2": "ROS / ROS2",
    "gazebo": "Gazebo",
}

TRIVIAL_IDE_TOOLS = {
    "vs code",
    "visual studio code",
    "intellij idea",
    "intellij",
    "pycharm",
    "webstorm",
    "sublime text",
    "eclipse",
    "notepad++",
}

BENCHMARK_EQUIVALENTS: dict[str, set[str]] = {
    "rest api": {"rest api", "rest apis", "restful api", "restful apis", "fastapi", "django", "flask", "spring boot", "express.js"},
    "restful apis": {"rest api", "rest apis", "restful api", "restful apis", "fastapi", "django", "flask", "spring boot", "express.js"},
    "tailwind css": {"tailwindcss", "tailwind css"},
    "javascript (es6+)": {"javascript", "javascript (es6+)"},
    "linux": {"linux", "linux cli", "linux commands", "linux terminal", "linux systems", "bash", "unix"},
    "linux cli": {"linux", "linux cli", "linux commands", "linux terminal", "linux systems", "bash", "unix"},
    "linux systems": {"linux", "linux cli", "linux commands", "linux terminal", "linux systems", "bash", "unix"},
    "ci/cd": {"ci/cd", "cicd", "github actions", "gitlab ci/cd", "gitlab ci", "jenkins"},
    "gitlab ci/cd": {"ci/cd", "cicd", "github actions", "gitlab ci/cd", "gitlab ci", "jenkins"},
    "github actions": {"github actions", "ci/cd", "cicd"},
    "sql": {"sql", "postgresql", "mysql", "sqlite", "mariadb"},
    "nosql": {"nosql", "nosql databases", "mongodb", "redis", "dynamodb", "cassandra", "elasticsearch", "firebase"},
    "nosql databases": {"nosql", "nosql databases", "mongodb", "redis", "dynamodb", "cassandra", "elasticsearch", "firebase"},
    "git": {"git", "github", "gitlab"},
    "data structures & algorithms": {"data structures & algorithms", "dsa", "algorithms"},
    "object-oriented programming": {"object-oriented programming", "oop", "java", "c++"},
    "asynchronous programming": {"asynchronous programming", "asyncio", "fastapi", "node.js", "multi-agent systems", "langgraph"},
    "concurrency & multithreading": {"concurrency & multithreading", "multithreading", "concurrency", "asynchronous programming", "asyncio", "goroutines"},
    "distributed systems": {"distributed systems", "microservices architecture", "apache kafka", "rabbitmq", "kubernetes"},
    "system design": {"system design", "distributed systems", "microservices architecture", "scalable"},
    "automated testing": {"pytest", "jest", "playwright", "selenium", "cypress", "unit testing", "automated testing", "test automation", "ci/cd"},
    "test automation": {"pytest", "jest", "playwright", "selenium", "cypress", "unit testing", "automated testing", "test automation", "ci/cd"},
    "rag systems": {"rag", "rag systems"},
    "fine-tuning (peft/lora)": {"model fine-tuning", "fine-tuning", "lora", "peft"},
    "vector databases (pinecone/milvus/chroma)": {"vector databases", "faiss", "pinecone", "milvus", "chroma", "chromadb", "qdrant"},
    "vector embeddings": {"faiss", "rag", "vector embeddings"},
    "prometheus & grafana": {"prometheus", "grafana"},
    "pandas & numpy": {"pandas", "numpy"},
    "big data (spark)": {"apache spark", "pyspark"},
    "state management": {"state management", "redux", "zustand"},
    "aws sagemaker": {"aws sagemaker"},
    "python (pandas/matplotlib)": {"python", "pandas"},
    "scientific computing (numpy/scipy)": {"numpy", "scipy", "python"},
    "computer vision basics": {"computer vision", "opencv"},
    "kubernetes": {"kubernetes", "k8s", "kubectl"},
    "kubernetes cli (kubectl)": {"kubernetes", "k8s", "kubectl"},
    "docker": {"docker", "docker desktop"},
}

# ─────────────────────────────────────────────────────────────────────────────
# Action Verbs
# ─────────────────────────────────────────────────────────────────────────────

ACTION_VERBS = {
    "developed",
    "engineered",
    "built",
    "designed",
    "led",
    "managed",
    "created",
    "implemented",
    "optimized",
    "improved",
    "architected",
    "spearheaded",
    "launched",
    "scaled",
    "deployed",
    "automated",
    "delivered",
    "reduced",
    "accelerated",
    "streamlined",
    "refactored",
    "migrated",
    "integrated",
    "collaborated",
    "mentored",
    "modernized",
    "transformed",
    "resolved",
    "pioneered",
}

# ─────────────────────────────────────────────────────────────────────────────
# Experience Keywords
# ─────────────────────────────────────────────────────────────────────────────

EXPERIENCE_CONTEXT = {
    "experience",
    "employment",
    "work",
    "career",
    "intern",
    "internship",
    "engineer",
    "developer",
    "analyst",
    "manager",
    "lead",
    "architect",
    "company",
    "organization",
    "full-time",
    "part-time",
}

# ─────────────────────────────────────────────────────────────────────────────
# Text Cleaning
# ─────────────────────────────────────────────────────────────────────────────

def clean_text(text: str) -> str:

    if not text:
        return ""

    text = text[:MAX_TEXT_LENGTH]

    text = text.replace("\x00", " ")
    text = text.replace("\uf0b7", " ")

    text = " ".join(text.split())

    return text.strip()

# ─────────────────────────────────────────────────────────────────────────────
# OCR Garbage Detection
# ─────────────────────────────────────────────────────────────────────────────

def is_garbage_text(text: str) -> bool:

    if not text:
        return True

    weird_chars = sum(
        1
        for c in text
        if not c.isprintable()
    )

    ratio = weird_chars / max(len(text), 1)

    return ratio > 0.2

# ─────────────────────────────────────────────────────────────────────────────
# Skill Extraction
# ─────────────────────────────────────────────────────────────────────────────

def _contains_token(text_lower: str, token: str) -> bool:
    """Boundary-aware case-insensitive match avoiding partial word false positives."""
    if not token:
        return False
    pattern = rf"(?<![a-z0-9_]){re.escape(token.lower())}(?![a-z0-9_])"
    return bool(re.search(pattern, text_lower))


def canonicalize_skills(skills: list[str]) -> list[str]:
    """Normalize aliases and deduplicate extracted skill labels while preserving order."""
    seen: set[str] = set()
    cleaned: list[str] = []
    for raw in skills or []:
        if not isinstance(raw, str):
            continue
        item = " ".join(raw.split()).strip()
        if not item:
            continue
        lower = item.lower()
        canonical = SKILL_ALIASES.get(lower)
        if not canonical and lower.endswith("s") and lower[:-1] in SKILL_ALIASES:
            canonical = SKILL_ALIASES[lower[:-1]]
        label = canonical or item
        key = label.lower()
        if key not in seen:
            seen.add(key)
            cleaned.append(label)
    return cleaned


_BENCHMARK_QUALIFIER_NOISE = {
    "es6+",
    "basics",
    "advanced",
    "expert",
    "localization",
    "testing",
    "scripting",
}

_WRAPPER_SUFFIXES = (
    " cli",
    " library",
    " desktop",
    " editor",
    " console",
    " terminal",
    " environment",
    " suite",
    " dashboard",
    " hub",
    " integration",
    " basics",
    " systems",
    " databases",
    " expert",
)


def _direct_benchmark_match(
    term_lower: str,
    skills_lower: set[str],
    resume_text_lower: str,
) -> bool:
    """Match a single concrete term against canonical candidate skills, equivalents, or resume text."""
    term = " ".join((term_lower or "").split()).strip()
    if not term:
        return False

    canonical = SKILL_ALIASES.get(term, term).lower()
    if term in skills_lower or canonical in skills_lower:
        return True

    equivalents = BENCHMARK_EQUIVALENTS.get(term) or BENCHMARK_EQUIVALENTS.get(canonical) or set()
    for eq in equivalents:
        if eq in skills_lower:
            return True
        if eq != "go" and resume_text_lower and _contains_token(resume_text_lower, eq):
            return True

    # Guard bare "go" against false-matching everyday English verb "go" in prose
    if term != "go" and resume_text_lower and _contains_token(resume_text_lower, term):
        return True

    return False


def _benchmark_variants(benchmark_item: str, skills_lower: set[str]) -> list[str]:
    """Expand parenthetical options, protected slashes, and tool wrapper suffixes uniformly."""
    low = " ".join((benchmark_item or "").strip().lower().split())
    if not low:
        return []

    variants: list[str] = [low]
    if low in BENCHMARK_EQUIVALENTS:
        return variants

    # Extract concrete options inside parentheses (e.g., "Kubernetes CLI (kubectl)", "Vector DBs (Pinecone/Milvus/Chroma)")
    for paren in re.findall(r"\(([^)]+)\)", low):
        for part in re.split(r"[,/]", paren):
            clean_part = " ".join(part.split()).strip(" .:-")
            if len(clean_part) >= 2 and clean_part not in _BENCHMARK_QUALIFIER_NOISE:
                variants.append(clean_part)

    base = " ".join(re.sub(r"\([^)]*\)", " ", low).split()).strip(" .:-")
    if base and base != low:
        variants.append(base)

    # Strip known wrapper suffixes only when the resulting stem is a known skill or benchmark
    for cand in list(variants):
        for suffix in _WRAPPER_SUFFIXES:
            if cand.endswith(suffix):
                stem = cand[: -len(suffix)].strip(" .:-")
                if stem and (stem in SKILL_ALIASES or stem in BENCHMARK_EQUIVALENTS or stem in skills_lower):
                    variants.append(stem)

    if base.startswith("ci/cd ") or " ci/cd" in base:
        variants.append("ci/cd")

    # Protect compound tokens with intentional slashes before splitting alternatives like "AWS/GCP" or "Python / Go"
    protected_tokens = {"ci/cd": "__cicd__", "ui/ux": "__uiux__", "tcp/ip": "__tcpip__", "etl/elt": "__etlelt__", "ar/vr": "__arvr__"}
    protected = base
    for orig, token in protected_tokens.items():
        protected = protected.replace(orig, token)

    if "/" in protected:
        for seg in protected.split("/"):
            restored = seg
            for orig, token in protected_tokens.items():
                restored = restored.replace(token, orig)
            clean_seg = " ".join(restored.split()).strip(" .:-")
            for suffix in _WRAPPER_SUFFIXES + (" scripting", " api design", " infrastructure"):
                if clean_seg.endswith(suffix):
                    clean_seg = clean_seg[: -len(suffix)].strip(" .:-")
            if len(clean_seg) >= 2 and clean_seg not in _BENCHMARK_QUALIFIER_NOISE:
                variants.append(clean_seg)

    # Preserve order while deduplicating
    seen: set[str] = set()
    ordered: list[str] = []
    for v in variants:
        if v not in seen:
            seen.add(v)
            ordered.append(v)
    return ordered


def skill_matches_benchmark(
    benchmark_item: str,
    candidate_skills: list[str],
    resume_text_lower: str = "",
) -> bool:
    """True if a target role benchmark item is satisfied by candidate skills, equivalents, or resume text."""
    target_lower = (benchmark_item or "").strip().lower()
    if not target_lower:
        return False

    canonical_skills = canonicalize_skills(candidate_skills)
    skills_lower = {s.lower() for s in canonical_skills}

    for candidate in _benchmark_variants(target_lower, skills_lower):
        if _direct_benchmark_match(candidate, skills_lower, resume_text_lower):
            return True

    return False


def evaluate_rag_alignment(
    candidate_skills: list[str],
    role_data: Optional[dict],
    resume_text: str = "",
) -> Optional[dict]:
    """Compute alias-aware target role alignment against RAG benchmark criteria."""
    if not role_data:
        return None

    resume_lower = (resume_text or "").lower()
    gold_skills = role_data.get("gold_standard_skills", [])
    toolchain = [
        t for t in role_data.get("common_toolchain", [])
        if t.strip().lower() not in TRIVIAL_IDE_TOOLS
    ]
    concepts = role_data.get("core_concepts", [])

    matched_gold = [s for s in gold_skills if skill_matches_benchmark(s, candidate_skills, resume_lower)]
    matched_tools = [t for t in toolchain if skill_matches_benchmark(t, candidate_skills, resume_lower)]
    matched_concepts = [c for c in concepts if skill_matches_benchmark(c, candidate_skills, resume_lower)]

    match_rate = round((len(matched_gold) / len(gold_skills)) * 100) if gold_skills else 0
    return {
        "gold_standard_skills": gold_skills,
        "common_toolchain": toolchain,
        "action_verbs": role_data.get("action_verbs", []),
        "core_concepts": concepts,
        "experience_benchmarks": role_data.get("experience_benchmarks", {}),
        "matched_gold_skills": matched_gold,
        "matched_toolchain": matched_tools,
        "matched_core_concepts": matched_concepts,
        "skills_match_rate": match_rate,
    }


def extract_skills(text: str) -> list:
    if not text:
        return []
    text_lower = text.lower()
    found: list[str] = []

    for alias, canonical in SKILL_ALIASES.items():
        if _contains_token(text_lower, alias):
            found.append(canonical)

    # Match uppercase 'Go' separately so everyday lowercase 'go' does not false-trigger
    if re.search(r"(?<![A-Za-z0-9_])Go(?![A-Za-z0-9_])", text):
        found.append("Go")

    return sorted(canonicalize_skills(found))

# ─────────────────────────────────────────────────────────────────────────────
# Experience Estimation
# ─────────────────────────────────────────────────────────────────────────────

_EXCLUDED_SECTION_PATTERN = (
    r"EDUCATION|ACADEMIC\s+BACKGROUND|ACADEMIC\s+QUALIFICATIONS|QUALIFICATIONS|"
    r"TECHNICAL\s+PROJECTS|PERSONAL\s+PROJECTS|ACADEMIC\s+PROJECTS|KEY\s+PROJECTS|CAPSTONE\s+PROJECTS|PROJECTS|"
    r"TRAINING\s*(?:&|AND)?\s*CERTIFICATIONS?|TRAINING|CERTIFICATIONS|"
    r"ACHIEVEMENTS\s*(?:&|AND)?\s*CERTIFICATIONS?|ACHIEVEMENTS|AWARDS|HONORS|COURSEWORK|HACKATHONS|EXTRACURRICULAR|VOLUNTEER"
)
_EMPLOYMENT_SECTION_PATTERN = (
    r"WORK\s+EXPERIENCE|PROFESSIONAL\s+EXPERIENCE|EMPLOYMENT\s+HISTORY|WORK\s+HISTORY|"
    r"CAREER\s+HISTORY|INTERNSHIP\s+EXPERIENCE|INTERNSHIPS|EMPLOYMENT|EXPERIENCE"
)
_EXCLUDED_SECTION_RE = re.compile(rf"^(?:{_EXCLUDED_SECTION_PATTERN})$", re.IGNORECASE)
_EMPLOYMENT_SECTION_RE = re.compile(rf"^(?:{_EMPLOYMENT_SECTION_PATTERN})$", re.IGNORECASE)
_INLINE_SECTION_RE = re.compile(
    rf"(?<![A-Za-z])(?:(?P<emp_upper>{_EMPLOYMENT_SECTION_PATTERN})|(?P<exc_upper>{_EXCLUDED_SECTION_PATTERN}))(?:\s*:)?(?=\s|$)"
    rf"|(?<![A-Za-z])(?:(?P<emp_colon>{_EMPLOYMENT_SECTION_PATTERN})|(?P<exc_colon>{_EXCLUDED_SECTION_PATTERN}))\s*:",
    re.MULTILINE,
)


def _extract_section_spans(text: str) -> list[tuple[int, str]]:
    """Return sorted (char_offset, section_type) markers across multiline or collapsed resume text."""
    spans: dict[int, str] = {}

    if "\n" in text:
        offset = 0
        for line in text.splitlines(keepends=True):
            heading = re.sub(r"^[#*\-•\d.\s]+", "", line).strip().rstrip(":").strip()
            if 3 <= len(heading) <= 48:
                if _EMPLOYMENT_SECTION_RE.fullmatch(heading):
                    spans[offset] = "employment"
                elif _EXCLUDED_SECTION_RE.fullmatch(heading):
                    spans[offset] = "excluded"
            offset += len(line)

    for m in _INLINE_SECTION_RE.finditer(text):
        matched_text = m.group(0)
        is_colon = matched_text.rstrip().endswith(":")
        is_upper = matched_text.rstrip(": ").isupper()
        if not (is_colon or is_upper):
            continue
        sec_type = "employment" if (m.group("emp_upper") or m.group("emp_colon")) else "excluded"
        spans.setdefault(m.start(), sec_type)

    return sorted(spans.items(), key=lambda item: item[0])


def _section_at(spans: list[tuple[int, str]], pos: int) -> tuple[str, int]:
    active = ("unknown", 0)
    for offset, sec_type in spans:
        if offset > pos:
            break
        active = (sec_type, offset)
    return active


def is_education_or_project_context(context_before: str, context_after: str = "") -> bool:
    """Detect whether text surrounding a date range reflects schooling, training, or standalone projects."""
    before_low = (context_before or "").lower()
    combined_low = f"{before_low} {(context_after or '').lower()}"

    edu_indicators = (
        "education", "college", "university", "school", "vidyalaya", "mandir",
        "cbse", "icse", "class x", "class xii", "class 10", "class 12",
        "higher secondary", "secondary school", "b.tech", "btech",
        "m.tech", "mtech", "b.e.", "b.sc", "m.sc", "bachelor", "master",
        "phd", "academic", "hsc", "ssc", "coursework", "degree", "cgpa", "gpa",
    )
    if any(kw in combined_low for kw in edu_indicators):
        return True

    if any(marker in combined_low for marker in ("solo developer", "training program", "hackathon")):
        return True

    if "project" in before_low:
        if any(p_cue in combined_low for p_cue in ("github", "live demo", "team:")):
            return True
        job_keywords = ("manager", "lead", "engineer", "director", "coordinator", "professional", "intern")
        if any(j in before_low for j in job_keywords):
            return False
        return True

    return False


def estimate_experience(text: str) -> float:
    """
    Estimate cumulative work/internship experience in years by parsing date ranges
    outside education, project, training, and achievement sections and merging overlaps.
    """
    if not text:
        return 0.0

    now = datetime.now()
    current_year = now.year
    current_month = now.month

    section_spans = _extract_section_spans(text)
    intervals: list[tuple[int, int]] = []

    def _should_skip(match_start: int, match_end: int) -> bool:
        section, section_start = _section_at(section_spans, match_start)
        if section == "excluded":
            return True
        lower_bound = max(section_start, match_start - 260) if section == "employment" else max(0, match_start - 260)
        context_before = text[lower_bound:match_start]
        context_after = text[match_end:match_end + 110]
        if section == "employment":
            local_window = f"{context_before[-120:]} {context_after[:80]}".lower()
            degree_cues = ("b.tech", "btech", "m.tech", "mtech", "bachelor", "master", "cgpa", "cbse", "icse", "class x", "class xii")
            return any(cue in local_window for cue in degree_cues)
        return is_education_or_project_context(context_before, context_after)

    month_map = {
        "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
        "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
    }
    months_regex = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*"

    # 1. Text Month-Year ranges (e.g., "Jan 2020 - Mar 2022", "January 2020 to Present")
    month_year_pattern = rf"\b({months_regex})\s*((?:19|20)\d{{2}})\s*(?:-|to|–)\s*([pP]resent|[cC]urrent|[nN]ow|{months_regex}\s*(?:19|20)\d{{2}})\b"
    for match in re.finditer(month_year_pattern, text, re.IGNORECASE):
        if _should_skip(match.start(), match.end()):
            continue
        start_m_str, start_y_str, end_str = match.groups()
        try:
            start_year = int(start_y_str)
            if start_year > current_year:
                continue
            start_month = month_map.get(start_m_str[:3].lower(), 1)

            if any(kw in end_str.lower() for kw in ["present", "current", "now"]):
                end_year = current_year
                end_month = current_month
            else:
                end_m_match = re.search(rf"({months_regex})", end_str, re.IGNORECASE)
                end_y_match = re.search(r"((?:19|20)\d{2})", end_str)
                if end_m_match and end_y_match:
                    end_year = int(end_y_match.group(1))
                    end_month = month_map.get(end_m_match.group(1)[:3].lower(), 12)
                else:
                    continue

            start_idx = start_year * 12 + start_month
            end_idx = end_year * 12 + end_month
            if start_idx <= end_idx:
                intervals.append((start_idx, end_idx))
        except Exception:
            continue

    # 2. Numeric Month-Year ranges (e.g., "06/2018 - 12/2022", "5-2019 to Present")
    numeric_month_year_pattern = r"\b(0?[1-9]|1[0-2])\s*[\/-]\s*((?:19|20)\d{2})\s*(?:-|to|–)\s*([pP]resent|[cC]urrent|[nN]ow|(?:0?[1-9]|1[0-2])\s*[\/-]\s*(?:19|20)\d{2})\b"
    for match in re.finditer(numeric_month_year_pattern, text, re.IGNORECASE):
        if _should_skip(match.start(), match.end()):
            continue
        start_m_str, start_y_str, end_str = match.groups()
        try:
            start_year = int(start_y_str)
            if start_year > current_year:
                continue
            start_month = int(start_m_str)

            if any(kw in end_str.lower() for kw in ["present", "current", "now"]):
                end_year = current_year
                end_month = current_month
            else:
                end_parts = re.findall(r"\d+", end_str)
                if len(end_parts) == 2:
                    end_month = int(end_parts[0])
                    end_year = int(end_parts[1])
                else:
                    continue

            start_idx = start_year * 12 + start_month
            end_idx = end_year * 12 + end_month
            if start_idx <= end_idx:
                intervals.append((start_idx, end_idx))
        except Exception:
            continue

    # 3. Year-only ranges (e.g., "2018 - 2022", "2019 to Present")
    year_only_pattern = r"\b((?:19|20)\d{2})\s*(?:-|to|–)\s*([pP]resent|[cC]urrent|[nN]ow|(?:19|20)\d{2})\b"
    for match in re.finditer(year_only_pattern, text, re.IGNORECASE):
        if _should_skip(match.start(), match.end()):
            continue
        s_y, e_y = match.groups()
        try:
            start_year = int(s_y)
            if start_year > current_year:
                continue
            if any(kw in e_y.lower() for kw in ["present", "current", "now"]):
                end_year = current_year
                end_month = current_month
            else:
                end_year = int(e_y)
                end_month = 12

            start_idx = start_year * 12 + 1
            end_idx = end_year * 12 + end_month
            if start_idx <= end_idx:
                intervals.append((start_idx, end_idx))
        except Exception:
            continue

    if not intervals:
        return 0.0

    # ── Merge overlapping intervals ───────────────────────────────────────────
    intervals.sort(key=lambda x: x[0])
    merged = [intervals[0]]
    for curr_start, curr_end in intervals[1:]:
        prev_start, prev_end = merged[-1]
        if curr_start <= prev_end + 1:
            merged[-1] = (prev_start, max(prev_end, curr_end))
        else:
            merged.append((curr_start, curr_end))

    total_months = sum(max(0, end - start + 1) for start, end in merged)
    years = round(total_months / 12, 1)
    if years == 0 and total_months > 0:
        years = 0.1
    return min(years, 25.0)

# ─────────────────────────────────────────────────────────────────────────────
# ATS Score
# ─────────────────────────────────────────────────────────────────────────────

def load_rag_pipeline_data() -> list:
    import json
    import os
    from loguru import logger
    try:
        current_dir = os.path.dirname(os.path.abspath(__file__))
        pipeline_path = os.path.join(current_dir, "..", "..", "data", "resume_rag_pipeline.json")
        if os.path.exists(pipeline_path):
            with open(pipeline_path, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception as e:
        logger.error(f"Failed to load resume_rag_pipeline.json in ATS Engine: {e}")
    return []

def calculate_ats_score(
    text: str,
    skills: list,
    role_data: Optional[dict] = None,
) -> dict:

    text_lower = text.lower()

    # ── Keywords ─────────────────────────────────────

    if role_data:
        gold_skills = role_data.get("gold_standard_skills", [])
        common_tools = [
            t for t in role_data.get("common_toolchain", [])
            if t.strip().lower() not in TRIVIAL_IDE_TOOLS
        ]
        core_concepts = role_data.get("core_concepts", [])
        required_keywords = list(dict.fromkeys(gold_skills + common_tools + core_concepts))

        matched_count = sum(
            1 for kw in required_keywords
            if skill_matches_benchmark(kw, skills, text_lower)
        )
        keyword_score = min(max(len(canonicalize_skills(skills)), matched_count * 3), 35)
    else:
        keyword_score = min(
            len(canonicalize_skills(skills)) * 2,
            35,
        )

    # ── Metrics ──────────────────────────────────────

    metric_patterns = [
        r"\b\d+(?:\.\d+)?%",
        r"\b\d+(?:\.\d+)?x\b",
        r"\$\d+(?:,\d+)*(?:\.\d+)?",
        r"\b\d+(?:\.\d+)?[kKmMbB]\b",
        r"<\s*\d+(?:\.\d+)?\s*(?:ms|s|sec)\b",
        r"\b\d+\s*[–-]\s*\d+\s*(?:ms|s|sec|seconds?|minutes?|hours?|days?)\b",
        r"\b\d+\s*[×x]\s*\d+\s*(?:px|ms)?\b",
        r"\b\d+(?:,\d+)*\+",
        r"\b\d+(?:\.\d+)?\s*(?:percentile|cgpa)\b",
        r"\b\d+(?:,\d+)*\+?\s*(?:[a-z]+\s+)?(?:tests?|images?|users?|requests?|req/s|sources?|stages?|tracks?|problems?|participants?|milestones?|apis?|pipelines?|endpoints?|ms|sec|seconds?|minutes?|hours?)\b",
    ]

    raw_spans: list[tuple[int, int]] = []
    for pattern in metric_patterns:
        for match in re.finditer(pattern, text, flags=re.IGNORECASE):
            raw_spans.append((match.start(), match.end()))

    unique_metric_count = 0
    if raw_spans:
        raw_spans.sort()
        merged_spans = [raw_spans[0]]
        for s_pos, e_pos in raw_spans[1:]:
            if s_pos <= merged_spans[-1][1]:
                merged_spans[-1] = (merged_spans[-1][0], max(merged_spans[-1][1], e_pos))
            else:
                merged_spans.append((s_pos, e_pos))
        unique_metric_count = len(merged_spans)

    achievement_score = min(
        unique_metric_count * 3,
        30,
    )

    # ── Action Verbs ─────────────────────────────────

    found_verbs = {
        verb
        for verb in ACTION_VERBS
        if _contains_token(text_lower, verb)
    }

    action_score = min(
        len(found_verbs) * 2,
        20,
    )

    # ── Length Score ─────────────────────────────────

    length = len(text)

    if 1500 <= length <= 5000:
        format_score = 15

    elif length > 5000:
        format_score = 10

    else:
        format_score = 5

    total = (
        keyword_score
        + achievement_score
        + action_score
        + format_score
    )

    return {
        "total_score": total,
        "breakdown": {
            "keywords": keyword_score,
            "achievements": achievement_score,
            "action_verbs": action_score,
            "formatting_and_length": format_score,
        },
    }

# ─────────────────────────────────────────────────────────────────────────────
# Strength Detection
# ─────────────────────────────────────────────────────────────────────────────

def detect_strengths(
    skills: list,
    experience: float,
    ats_breakdown: dict,
    role_data: Optional[dict] = None,
    resume_text: str = "",
):

    strengths = []
    text_lower = (resume_text or "").lower()

    if role_data:
        matched = [
            gs for gs in role_data.get("gold_standard_skills", [])
            if skill_matches_benchmark(gs, skills, text_lower)
        ]
        if matched:
            strengths.append(f"Strong alignment in core skills: {', '.join(matched[:4])}")
            
        matched_tools = [
            ct for ct in role_data.get("common_toolchain", [])
            if ct.strip().lower() not in TRIVIAL_IDE_TOOLS and skill_matches_benchmark(ct, skills, text_lower)
        ]
        if matched_tools:
            strengths.append(f"Hands-on tooling & infra: {', '.join(matched_tools[:4])}")
    else:
        if len(skills) >= 10:
            strengths.append(
                f"Strong technical breadth across {len(skills)} technologies"
            )

    if experience >= 2:

        strengths.append(
            f"Professional experience of {experience} years"
        )

    if ats_breakdown["achievements"] >= 15:

        strengths.append(
            "Strong quantified engineering achievements"
        )

    if ats_breakdown["action_verbs"] >= 15:

        strengths.append(
            "Strong action-oriented resume writing"
        )

    if not strengths:

        strengths = [
            "Good technical foundation",
            "Clear resume structure",
            "Demonstrates learning mindset",
        ]

    return strengths[:5]

# ─────────────────────────────────────────────────────────────────────────────
# Gap Detection
# ─────────────────────────────────────────────────────────────────────────────

def detect_skill_gaps(skills: list, role_data: Optional[dict] = None, resume_text: str = ""):

    gaps = []
    text_lower = (resume_text or "").lower()

    if role_data:
        for gs in role_data.get("gold_standard_skills", []):
            if not skill_matches_benchmark(gs, skills, text_lower):
                gaps.append(gs)

        for cc in role_data.get("core_concepts", []):
            if not skill_matches_benchmark(cc, skills, text_lower):
                gaps.append(cc)

        for ct in role_data.get("common_toolchain", []):
            if ct.strip().lower() in TRIVIAL_IDE_TOOLS:
                continue
            if not skill_matches_benchmark(ct, skills, text_lower):
                gaps.append(ct)
                
        if not gaps:
            gaps.append("Strong target role alignment")
    else:
        cloud_stack = {
            "AWS",
            "Azure",
            "GCP",
            "Docker",
            "Kubernetes",
        }

        if not any(s in skills for s in cloud_stack):

            gaps.append(
                "Missing Cloud/DevOps stack exposure"
            )

        if not skill_matches_benchmark("CI/CD", skills, text_lower):

            gaps.append(
                "CI/CD pipeline automation"
            )

        if not any(
            s in skills
            for s in [
                "SQL",
                "MongoDB",
                "PostgreSQL",
                "MySQL",
            ]
        ):

            gaps.append(
                "Relational or NoSQL database technologies"
            )

        if not skill_matches_benchmark("System Design", skills, text_lower):

            gaps.append(
                "System Design & scalability patterns"
            )

        if not gaps:

            gaps.append(
                "Strong modern engineering stack"
            )

    return gaps[:5]

_CANDIDATE_NAME_PLACEHOLDERS = {
    "candidate",
    "administrator",
    "admin",
    "user",
    "root",
    "none",
    "null",
    "n/a",
    "na",
    "unknown",
    "applicant",
}

_NON_NAME_HEADER_TOKENS = {
    "resume",
    "curriculum",
    "vitae",
    "cv",
    "biodata",
    "bio",
    "profile",
    "summary",
    "objective",
    "education",
    "experience",
    "work",
    "employment",
    "projects",
    "project",
    "skills",
    "technical",
    "achievements",
    "certifications",
    "training",
    "contact",
    "details",
    "address",
    "phone",
    "email",
    "mobile",
    "github",
    "linkedin",
    "portfolio",
    "website",
    "engineer",
    "developer",
    "programmer",
    "scientist",
    "analyst",
    "architect",
    "manager",
    "designer",
    "consultant",
    "specialist",
    "intern",
    "fresher",
    "student",
    "lead",
    "senior",
    "junior",
    "software",
    "backend",
    "frontend",
    "fullstack",
    "full-stack",
    "data",
    "cloud",
    "devops",
    "ai",
    "ml",
    "cybersecurity",
    "security",
    "university",
    "college",
    "institute",
    "school",
    "technology",
    "engineering",
    "btech",
    "mtech",
    "bachelor",
    "master",
    "india",
    "bangalore",
    "bengaluru",
    "hyderabad",
    "pune",
    "mumbai",
    "delhi",
    "noida",
    "gurgaon",
    "chennai",
    "kolkata",
    "bhubaneswar",
    "odisha",
    "built",
    "engineered",
    "developed",
    "designed",
    "implemented",
    "automated",
    "architected",
    "managed",
    "experienced",
    "rest",
    "api",
    "apis",
    "web",
    "app",
    "apps",
    "system",
    "systems",
    "service",
    "services",
    "database",
    "databases",
    "stack",
    "pipeline",
    "pipelines",
}


def sanitize_candidate_name(name: Optional[str]) -> str:
    """Validate and normalize a candidate name while rejecting placeholders and noisy tokens."""
    if not name or not isinstance(name, str):
        return ""
    cleaned = re.sub(r"^(?:candidate\s*name|name)\s*[:\-]\s*", "", name.strip(), flags=re.IGNORECASE)
    cleaned = " ".join(cleaned.replace("\x00", " ").split()).strip(" .,-|•·")
    if not cleaned or len(cleaned) < 2 or len(cleaned) > 80:
        return ""
    low = cleaned.lower()
    if low in _CANDIDATE_NAME_PLACEHOLDERS:
        return ""
    if any(tok in low for tok in ("@", "http", "www.", ".com", ".in", ".org")):
        return ""
    if re.search(r"\d", cleaned):
        return ""
    words = cleaned.split()
    if len(words) > 4:
        return ""
    if any(w.strip(".").lower() in _NON_NAME_HEADER_TOKENS or w.lower() in SKILL_ALIASES for w in words):
        return ""
    if not cleaned.isupper() and any(re.fullmatch(r"[A-Z]{2,}s?", w) for w in words):
        return ""
    return cleaned.title() if cleaned.isupper() else cleaned


def extract_candidate_name_from_resume_text(text: str) -> str:
    """Extract the candidate's name from the top lines of plain resume text when reliably present."""
    if not text or not isinstance(text, str):
        return ""
    head = text[:800].replace("\x00", " ").replace("\uf0b7", "\n")
    raw_lines = [line.strip() for line in head.splitlines() if line.strip()][:8]
    for line in raw_lines:
        for segment in re.split(r"\s*[|•·]\s*|\s{3,}", line):
            seg = segment.strip()
            if not seg:
                continue
            has_label = bool(re.match(r"^(?:candidate\s*name|name)\s*[:\-]\s*", seg, re.IGNORECASE))
            cand = sanitize_candidate_name(seg)
            if not cand:
                continue
            words = cand.split()
            if len(words) == 1 and not has_label:
                continue
            if all(
                re.fullmatch(r"[A-Za-z][A-Za-z'.-]*", w)
                and (w[0].isupper() or seg.isupper())
                for w in words
            ):
                return cand
    return ""


# ─────────────────────────────────────────────────────────────────────────────
# Main ATS Pipeline
# ─────────────────────────────────────────────────────────────────────────────

def analyze_resume_deterministically(
    text: str,
    target_role: Optional[str] = None,
) -> dict:

    raw_text = (text or "")[:MAX_TEXT_LENGTH].replace("\x00", " ").replace("\uf0b7", " ")
    text = clean_text(text)

    if is_garbage_text(text):

        return {
            "candidate_name": "",
            "technical_skills": [],
            "soft_skills": [],
            "years_of_experience": 0.0,
            "experience_breakdown": [],
            "ats_score": 0,
            "ats_score_breakdown": {
                "keywords": 0,
                "achievements": 0,
                "action_verbs": 0,
                "formatting_and_length": 0,
            },
            "top_strengths": [],
            "skill_gaps": [
                "Resume text extraction failed"
            ],
            "rag_benchmarks": None,
        }

    skills = extract_skills(text)

    experience = estimate_experience(raw_text)

    role_data = None
    if target_role:
        role_lower = target_role.strip().lower()
        for item in load_rag_pipeline_data():
            if item.get("role", "").strip().lower() == role_lower:
                role_data = item
                break

    ats = calculate_ats_score(
        text,
        skills,
        role_data=role_data,
    )

    strengths = detect_strengths(
        skills,
        experience,
        ats["breakdown"],
        role_data=role_data,
        resume_text=text,
    )

    gaps = detect_skill_gaps(skills, role_data=role_data, resume_text=text)
    rag_benchmarks = evaluate_rag_alignment(skills, role_data, text) if (target_role and role_data) else None

    return {
        "candidate_name": extract_candidate_name_from_resume_text(raw_text),
        "technical_skills": skills,
        "soft_skills": [],
        "years_of_experience": experience,
        "experience_breakdown": [],
        "ats_score": ats["total_score"],
        "ats_score_breakdown": ats["breakdown"],
        "top_strengths": strengths,
        "skill_gaps": gaps,
        "rag_benchmarks": rag_benchmarks,
    }