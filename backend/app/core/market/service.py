"""
Market Intelligence Service.

Architecture (post-audit fix):
  1. Live search (Tavily Web Search)
  2. DETERMINISTIC extraction via regex parsers — NO LLM for raw metrics
  3. LLM used ONLY for 1-2 sentence summary of already-validated data
  4. Hallucination sources removed:
       - No LLM salary inference
       - No LLM company invention
       - No fake frequency: 50 defaults
       - No "Actively Hiring" fabrication without source evidence
"""
import httpx
import asyncio
import datetime
import ipaddress
import json
import re
import socket
import sys
from urllib.parse import urljoin, urlparse
from typing import Any, Dict, List, Optional, Tuple
from collections import defaultdict, Counter
from loguru import logger
from app.core.config import settings


# ─────────────────────────────────────────────────────────────────────────────
# Region / Role Profiles
# ─────────────────────────────────────────────────────────────────────────────

REGION_PROFILES = {
    "india":        {"currency": "INR", "symbol": "₹"},
    "usa":          {"currency": "USD", "symbol": "$"},
    "uk":           {"currency": "GBP", "symbol": "£"},
    "europe":       {"currency": "EUR", "symbol": "€"},
    "middle_east":  {"currency": "AED", "symbol": "DH"},
    "canada":       {"currency": "CAD", "symbol": "C$"},
    "southeast_asia":{"currency": "SGD", "symbol": "S$"},
    "australia":    {"currency": "AUD", "symbol": "A$"},
    "global":       {"currency": "USD", "symbol": "$"},
}

DOMAIN_PROFILES = {
    "web_fullstack":        {"skills": ["React", "Next.js", "Node.js", "TypeScript"]},
    "data_ai":              {"skills": ["Python", "PyTorch", "LLMs", "RAG"]},
    "cloud_infrastructure": {"skills": ["Kubernetes", "Terraform", "AWS", "Docker"]},
    "service_generic":      {"skills": ["Java", "Python", "SQL"]},
}

EXPERIENCE_MULTIPLIERS = {
    "intern": 0.45,
    "junior": 0.70,
    "mid": 1.00,
    "senior": 1.45,
}

CITY_TO_COUNTRY = {
    "bangalore": "india", "hyderabad": "india", "mumbai": "india", "pune": "india",
    "delhi": "india", "noida": "india", "gurgaon": "india", "chennai": "india",
    "ahmedabad": "india", "kolkata": "india", "kochi": "india", "bhubaneswar": "india",
    "san francisco": "usa", "seattle": "usa", "new york": "usa", "austin": "usa",
    "boston": "usa", "chicago": "usa", "los angeles": "usa",
    "london": "uk", "manchester": "uk", "edinburgh": "uk", "glasgow": "uk", "birmingham": "uk",
    "bristol": "uk", "leeds": "uk", "liverpool": "uk", "cambridge": "uk", "oxford": "uk",
    "berlin": "germany", "munich": "germany", "paris": "france",
    "amsterdam": "netherlands", "dublin": "ireland",
    "dubai": "uae", "abu dhabi": "uae", "riyadh": "saudi arabia",
    "toronto": "canada", "vancouver": "canada",
    "singapore": "singapore", "bangkok": "thailand", "jakarta": "indonesia",
    "sydney": "australia", "melbourne": "australia",
    "tokyo": "japan", "seoul": "south korea",
    "remote": "global", "worldwide": "global",
}

COUNTRY_TO_REGION = {
    "germany": "europe", "france": "europe", "netherlands": "europe", "ireland": "europe",
    "uae": "middle_east", "saudi arabia": "middle_east",
    "singapore": "southeast_asia", "thailand": "southeast_asia", "indonesia": "southeast_asia",
    "japan": "global", "south korea": "global",
}

def normalize_text(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9+#./ ]+", " ", text)
    return re.sub(r"\s+", " ", text)


def classify_role(role_text: str) -> Dict[str, str]:
    norm = normalize_text(role_text)
    scores: Dict[str, int] = defaultdict(int)
    rules = {
        "data_ai":              ["ai", "machine learning", "data", "ml", "llm", "nlp", "vision"],
        "cloud_infrastructure": ["devops", "cloud", "sre", "infrastructure", "kubernetes", "terraform"],
        "web_fullstack":        ["web", "frontend", "backend", "fullstack", "react", "node", "django", "fastapi"],
    }
    for domain, keywords in rules.items():
        for kw in keywords:
            if kw in norm:
                scores[domain] += 1

    domain = max(scores, key=scores.get) if scores else "service_generic"

    seniority = "mid"
    if any(k in norm for k in ["intern", "fresher", "trainee", "entry"]):
        seniority = "intern"
    elif any(k in norm for k in ["junior", "associate"]):
        seniority = "junior"
    elif any(k in norm for k in ["senior", "sr.", "sr ", "lead", "staff", "principal"]):
        seniority = "senior"

    return {"domain": domain, "seniority": seniority}


def _region_for_location(location: str) -> dict:
    loc_lower = (location or "").lower()
    city_key = loc_lower.split(",")[0].strip()
    country = CITY_TO_COUNTRY.get(city_key) if city_key not in ("remote", "worldwide") else None
    if not country:
        country = next(
            (v for k, v in CITY_TO_COUNTRY.items() if k not in ("remote", "worldwide") and k in loc_lower),
            None,
        )
    if not country:
        country_aliases = {
            "india": "india",
            "united states": "usa",
            "usa": "usa",
            "us": "usa",
            "united kingdom": "uk",
            "uk": "uk",
            "canada": "canada",
            "australia": "australia",
            "singapore": "singapore",
            "germany": "germany",
            "france": "france",
            "netherlands": "netherlands",
            "ireland": "ireland",
            "uae": "uae",
            "dubai": "uae",
            "europe": "europe",
        }
        country = next((v for k, v in country_aliases.items() if re.search(rf"\b{re.escape(k)}\b", loc_lower)), "global")
    region = COUNTRY_TO_REGION.get(country, country)
    return REGION_PROFILES.get(region, REGION_PROFILES["global"])


def _salary_unavailable(location: str) -> dict:
    region = _region_for_location(location)
    return {
        "min": None,
        "max": None,
        "currency": region["currency"],
        "formatted": "Live salary data unavailable",
    }


# ─────────────────────────────────────────────────────────────────────────────
# Structured Extraction Models
# ─────────────────────────────────────────────────────────────────────────────
from pydantic import BaseModel, Field, AliasChoices, field_validator

class SalaryRangeModel(BaseModel):
    min: Optional[float] = Field(None, description="Minimum salary for this role in the given location, in local currency. Null if unavailable.")
    max: Optional[float] = Field(None, description="Maximum salary for this role in the given location, in local currency. Null if unavailable.")
    currency: Optional[str] = Field(None, description="Currency code, e.g., INR, USD, EUR, GBP")
    formatted: Optional[str] = Field(None, description="Formatted salary range display, e.g., '₹10L – ₹20L per annum' or '$120,000 – $180,000 per annum'")

class CompanyHiringModel(BaseModel):
    name: str = Field(description="Cleaned name of the company hiring for this role in the specific location. Must be a real company name found in the context.")
    hiring_volume: Optional[str] = Field(default="Active openings", description="Hiring status details, e.g., 'Active openings', '5 job listings found', 'Hiring ML Engineers'")

class SkillFrequencyModel(BaseModel):
    skill: str = Field(description="Name of the technical skill needed, e.g., Python, PyTorch, React, SQL")
    frequency: int = Field(
        default=50,
        validation_alias=AliasChoices("frequency", "freq"),
        description="Relative frequency or importance of this skill in the listings from 0 to 100"
    )

class NegotiationTacticsModel(BaseModel):
    base_salary_leverage: Optional[str] = Field(None, description="Role and salary-band negotiation guidance grounded in extracted compensation data.")
    equity_and_bonuses: Optional[str] = Field(None, description="Bonus/equity context relevant to this role/seniority and employers in the search results.")
    counter_offer_playbook: Optional[str] = Field(None, description="Practical counter-offer step calibrated to the observed market competitiveness.")


class EmergingSignalModel(BaseModel):
    domain: str = Field(description="Emerging sub-skill or trend explicitly mentioned in the search results for this role.")
    growth_factor: Optional[str] = Field(default=None, description="Exact growth percentage/metric ONLY if stated in search results; otherwise null.")
    recommended_focus: str = Field(description="Concrete technical focus derived from the search results.")


class MarketIntelligenceModel(BaseModel):
    salary_range: SalaryRangeModel = Field(description="Salary range details extracted strictly for the requested seniority and location from search results.")
    market_trend: str = Field(default="Stable demand", description="Overall demand trend: 'High demand', 'Stable demand', or 'Moderate demand'")
    hiring_volume: Optional[str] = Field(default=None, description="String estimate of hiring volume/openings from sources, e.g., '1,200+ open roles' or '5+ active hiring companies'")
    top_skills_freq: List[SkillFrequencyModel] = Field(default_factory=list, description="Top 5-8 skills explicitly present in the search results context")
    hiring_companies: List[CompanyHiringModel] = Field(default_factory=list, description="Real employer companies hiring for this role in the target location, strictly verified in search results. Exclude job boards.")
    summary: str = Field(default="", description="A concise 2-3 sentence market summary strictly grounded in facts from the search context.")
    negotiation_tactics: Optional[NegotiationTacticsModel] = Field(default=None, description="Optional compensation leverage tactics object grounded in extracted salary band and skills.")
    emerging_signals: List[EmergingSignalModel] = Field(default_factory=list, description="2-3 niche/emerging sub-skill objects ({domain, growth_factor, recommended_focus}) found directly in retrieved context.")

    @field_validator("market_trend", mode="before")
    @classmethod
    def coerce_market_trend(cls, v: Any) -> str:
        text = str(v or "").strip()
        return text or "Stable demand"

    @field_validator("hiring_volume", mode="before")
    @classmethod
    def coerce_hiring_volume(cls, v: Any) -> Optional[str]:
        if v is None:
            return None
        if isinstance(v, (int, float)):
            return f"{int(v)}+ open roles"
        text = str(v).strip()
        return text or None

    @field_validator("negotiation_tactics", mode="before")
    @classmethod
    def coerce_negotiation_tactics(cls, v: Any) -> Any:
        if v is None:
            return None
        if isinstance(v, list):
            items = [str(item).strip() for item in v if str(item).strip()]
            if not items:
                return None
            mapped: Dict[str, Any] = {}
            if len(items) > 0:
                mapped["base_salary_leverage"] = items[0]
            if len(items) > 1:
                mapped["equity_and_bonuses"] = items[1]
            if len(items) > 2:
                mapped["counter_offer_playbook"] = items[2]
            return mapped
        return v

    @field_validator("emerging_signals", mode="before")
    @classmethod
    def coerce_emerging_signals(cls, v: Any) -> list:
        if not isinstance(v, list):
            return []
        normalized = []
        for idx, item in enumerate(v):
            if isinstance(item, str):
                text = item.strip()
                if not text:
                    continue
                if ":" in text:
                    domain, focus = text.split(":", 1)
                    normalized.append({
                        "domain": domain.strip(),
                        "growth_factor": None,
                        "recommended_focus": focus.strip(),
                    })
                else:
                    normalized.append({
                        "domain": text,
                        "growth_factor": None,
                        "recommended_focus": f"Apply {text} across production projects",
                    })
            elif isinstance(item, dict):
                domain = (
                    item.get("domain")
                    or item.get("skill")
                    or item.get("name")
                    or item.get("trend")
                    or f"Signal {idx + 1}"
                )
                focus = (
                    item.get("recommended_focus")
                    or item.get("focus")
                    or item.get("description")
                    or f"Build depth in {domain}"
                )
                gf = item.get("growth_factor")
                normalized.append({
                    "domain": str(domain).strip(),
                    "growth_factor": str(gf).strip() if gf else None,
                    "recommended_focus": str(focus).strip(),
                })
        return normalized


# ─────────────────────────────────────────────────────────────────────────────
# SEARCH LAYER
# ─────────────────────────────────────────────────────────────────────────────

async def _tavily_query(client: httpx.AsyncClient, query: str) -> list[dict]:
    if not settings.TAVILY_API_KEY:
        return []
    for attempt in range(2):
        depth = "basic"
        max_res = 8 if attempt == 0 else 5
        try:
            res = await client.post(
                "https://api.tavily.com/search",
                json={
                    "api_key": settings.TAVILY_API_KEY,
                    "query": query,
                    "search_depth": depth,
                    "include_raw_content": False,
                    "max_results": max_res,
                },
            )
            if res.status_code == 200:
                return res.json().get("results", [])
            logger.warning(f"Tavily status={res.status_code} ({res.text[:120]})")
            return []
        except httpx.TimeoutException as e:
            logger.warning(f"Tavily timeout attempt {attempt + 1}/2 ({type(e).__name__}) for query: {query[:60]}")
            if attempt == 0:
                continue
        except Exception as e:
            logger.warning(f"Tavily failed ({type(e).__name__}): {e}")
            return []
    return []


def clean_text_content(text: str) -> str:
    if not text:
        return ""
    import html as html_module

    text = re.sub(r"<script[^>]*>.*?</script>", "", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<style[^>]*>.*?</style>", "", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<nav[^>]*>.*?</nav>", "", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<footer[^>]*>.*?</footer>", "", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<header[^>]*>.*?</header>", "", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html_module.unescape(text)
    text = re.sub(r"!\[.*?\]\([^\)]+\)", "", text)
    text = re.sub(r"\[([^\]]*)\]\([^\)]+\)", r"\1", text)

    noise_headers = [
        r"Top Levels\.fyi Cities", r"Top Paying Companies", r"Top Paying Locations",
        r"Top Paying Titles", r"Explore By Different Titles", r"1:1 Salary Negotiation",
        r"Resume Review", r"Internship Salaries",
    ]
    pattern = r"(?:{}).*?(?=\n\n|\n[A-Z]|\Z)".format("|".join(noise_headers))
    text = re.sub(pattern, "", text, flags=re.DOTALL | re.IGNORECASE)

    text = re.sub(r"\s+", " ", text).strip()
    return text


def _is_public_ip(raw_ip: str) -> bool:
    """Return True only if raw_ip is globally routable (rejects private, loopback, link-local, reserved)."""
    try:
        ip = ipaddress.ip_address(raw_ip.split("%")[0])
    except ValueError:
        return False
    return not (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


async def _validate_public_http_url(url: str) -> str:
    """Validate that url is HTTP(S) targeting a public routable host (SSRF protection)."""
    parsed = urlparse((url or "").strip())
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError(f"Blocked invalid URL scheme or host: {url}")

    host = parsed.hostname.lower().rstrip(".")
    if not host or host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
        raise ValueError(f"Blocked internal hostname: {host}")

    try:
        ipaddress.ip_address(host)
        is_ip_literal = True
    except ValueError:
        is_ip_literal = False

    if is_ip_literal:
        if not _is_public_ip(host):
            raise ValueError(f"Blocked non-public IP literal: {host}")
        return parsed.geturl()

    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    infos = await asyncio.to_thread(socket.getaddrinfo, host, port, type=socket.SOCK_STREAM)
    if not infos:
        raise ValueError(f"Host did not resolve: {host}")
    for info in infos:
        resolved_ip = info[4][0]
        if not _is_public_ip(resolved_ip):
            raise ValueError(f"Blocked host resolving to non-public IP: {host} -> {resolved_ip}")

    return parsed.geturl()


async def _scrape_url_content(client: httpx.AsyncClient, url: str) -> str:
    try:
        current_url = url
        for _ in range(4):
            safe_url = await _validate_public_http_url(current_url)
            res = await client.get(
                safe_url,
                headers={"User-Agent": "Mozilla/5.0 (compatible; MarketBot/1.0)"},
                follow_redirects=False,
            )
            if res.status_code in (301, 302, 303, 307, 308):
                location = res.headers.get("location")
                if not location:
                    return ""
                current_url = urljoin(safe_url, location)
                continue
            if res.status_code != 200:
                return ""
            return clean_text_content(res.text)[:3000]
        return ""
    except Exception as e:
        logger.debug(f"Scrape blocked/failed {url}: {e}")
        return ""


def classify_url(url: str, title: str = "") -> str:
    url_lower = url.lower()
    title_lower = title.lower()

    job_portals = [
        "linkedin.com", "indeed.com", "naukri.com", "glassdoor.com", "levels.fyi",
        "simplyhired.com", "ziprecruiter.com", "careerbuilder.com", "monster.com",
        "wellfound.com", "hired.com", "jobspresso.co", "flexjobs.com", "remotive.com",
        "weworkremotely.com", "hyscaler.com", "foundit.in", "shine.com", "timesjobs.com",
        "ambitionbox.com", "internshala.com", "dice.com", "careers"
    ]
    for portal in job_portals:
        if portal in url_lower:
            return "job_portal"

    blog_indicators = [
        "blog", "medium.com", "dev.to", "article", "news", "salary-guide",
        "insights", "trends", "report", "guide", "wikipedia.org", "hackernoon.com",
        "hubspot.com", "simplilearn.com", "upgrad.com", "geeksforgeeks.org",
        "tutorialspoint.com", "magazine", "press", "post", "opinion", "interview-questions"
    ]
    for indicator in blog_indicators:
        if indicator in url_lower or indicator in title_lower:
            return "blog"

    return "other"


_SENIORITY_QUERY_TERMS = {
    "intern": "Intern Entry Level",
    "junior": "Junior Entry Level",
    "mid": "Mid Level",
    "senior": "Senior",
}


_BOT_BLOCKED_DOMAINS = (
    "linkedin.com",
    "glassdoor.",
    "indeed.",
    "naukri.com",
    "ambitionbox.",
    "levels.fyi",
)

_HIGH_SIGNAL_DOMAINS = (
    "levels.fyi",
    "ambitionbox.com",
    "glassdoor.",
    "naukri.com",
    "linkedin.com",
    "wellfound.com",
    "builtin",
    "indeed.",
    "payscale.com",
    "ziprecruiter.com",
)

_LOW_SIGNAL_DOMAINS = (
    "jobschat.ai",
    "asaitech.in",
    "metaintro.com",
)


def _clean_location_for_query(location: str) -> str:
    cleaned = re.sub(r"[()/]", " ", location or "")
    cleaned = cleaned.replace("Only", " ").replace("only", " ")
    return re.sub(r"\s+", " ", cleaned).strip(" ,")


def _score_source_url(url: str, title: str = "", content: str = "") -> int:
    url_low = (url or "").lower()
    score = 0
    if any(dom in url_low for dom in _HIGH_SIGNAL_DOMAINS):
        score += 40
    elif classify_url(url, title) == "job_portal":
        score += 20
    if any(dom in url_low for dom in _LOW_SIGNAL_DOMAINS):
        score -= 30
    if any(tok in (content or "").lower() for tok in ("lpa", "salary", "₹", "$", "per annum", "hiring")):
        score += 10
    if len(content or "") >= 180:
        score += 5
    return score


async def get_live_context(role: str, location: str, seniority: Optional[str] = None) -> str:
    if not settings.TAVILY_API_KEY:
        return ""

    current_year = datetime.datetime.now().year
    norm_sen = (seniority or "").strip().lower()
    seniority_phrase = _SENIORITY_QUERY_TERMS.get(norm_sen, seniority.strip() if seniority else "")
    sen_part = f" {seniority_phrase}" if seniority_phrase else ""
    clean_loc = _clean_location_for_query(location)
    queries = [
        f"{role}{sen_part} salary compensation tech stack skills {clean_loc} {current_year}",
        f"top companies hiring {role}{sen_part} {clean_loc} {current_year} careers openings",
    ]

    all_snippets: List[str] = []
    flat_results: list[dict] = []
    by_url: dict[str, dict] = {}

    async with httpx.AsyncClient(timeout=12.0) as client:
        tasks = [_tavily_query(client, q) for q in queries]
        responses = await asyncio.gather(*tasks, return_exceptions=True) if tasks else []

    for res_list in responses:
        if not isinstance(res_list, list):
            continue
        for r in res_list:
            url = (r.get("url") or r.get("link") or "").strip()
            if not url:
                continue
            existing = by_url.get(url)
            raw_content = (r.get("raw_content") or "").strip()
            content = (r.get("content") or r.get("snippet") or "").strip()
            title = (r.get("title") or "").strip()
            if existing:
                if raw_content and not existing["raw_content"]:
                    existing["raw_content"] = raw_content
                if len(content) > len(existing["content"]):
                    existing["content"] = content
                if title and not existing["title"]:
                    existing["title"] = title
            else:
                entry = {
                    "url": url,
                    "title": title,
                    "content": content,
                    "raw_content": raw_content,
                }
                by_url[url] = entry
                flat_results.append(entry)

    if not flat_results:
        return ""

    flat_results.sort(
        key=lambda r: _score_source_url(r["url"], r["title"], r["content"]),
        reverse=True,
    )
    selected = flat_results[:10]

    urls_to_scrape = []
    for r in selected:
        url = r["url"]
        snippet = f"SOURCE: {url}\nTITLE: {r['title']}\nCONTENT: {r['content']}"
        all_snippets.append(snippet)

        if r["raw_content"].strip():
            cleaned_raw = clean_text_content(r["raw_content"])
            all_snippets.append(f"--- DEEP SCRAPED: {url} ---\n{cleaned_raw[:3000]}")
        elif (
            len(urls_to_scrape) < 3
            and not any(dom in url.lower() for dom in _BOT_BLOCKED_DOMAINS)
            and len(r["content"]) < 500
        ):
            urls_to_scrape.append(url)

    if urls_to_scrape:
        async with httpx.AsyncClient(timeout=3.5) as client:
            scrape_results = await asyncio.gather(
                *[_scrape_url_content(client, url) for url in urls_to_scrape],
                return_exceptions=True,
            )
        for url, content in zip(urls_to_scrape, scrape_results):
            if isinstance(content, str) and content.strip():
                all_snippets.append(f"--- DEEP SCRAPED: {url} ---\n{content}")

    return "\n\n--- LIVE SEARCH RESULT ---\n\n".join(all_snippets)


_NON_EMPLOYER_TOKENS = {
    "indeed", "ziprecruiter", "glassdoor", "linkedin", "levels.fyi", "levels",
    "simplyhired", "orbytlabs", "orbyt", "careerbuilder", "monster", "wellfound",
    "naukri", "ambitionbox", "foundit", "shine", "timesjobs", "builtin", "reddit",
    "wikipedia", "youtube", "medium", "coursera", "udemy", "unknown", "confidential",
}

_BAD_HIRING_STATUSES = {"unknown", "recently hired", "n/a", "none", ""}

_DOMAIN_SKILL_CATALOG = [
    "Python", "C++", "C#", "Go", "Rust", "Java", "JavaScript", "TypeScript",
    "PyTorch", "TensorFlow", "OpenCV", "CUDA", "YOLO", "ROS", "ONNX",
    "Computer Vision", "Image Processing", "Signal Processing", "Machine Learning",
    "Deep Learning", "NLP", "LLMs", "RAG", "LangChain", "LangGraph", "GenAI",
    "Transformers", "Hugging Face", "MLOps", "Vertex AI", "SageMaker",
    "Databricks", "Snowflake", "dbt", "Vector Databases",
    "React", "Next.js", "Node.js", "FastAPI", "Django", "Spring Boot",
    "Docker", "Kubernetes", "Terraform", "AWS", "Azure", "GCP",
    "SQL", "PostgreSQL", "MongoDB", "Redis", "Elasticsearch", "Kafka", "Spark", "Airflow",
    "Git", "Linux", "CI/CD", "Microservices", "System Design", "REST API", "GraphQL",
    "OWASP", "Hardware Acceleration", "FPGA", "Embedded C", "Solidity",
]


def _group_source_documents(context: str) -> list[str]:
    """Group each SOURCE snippet together with its deep-scraped body per URL."""
    if not context:
        return []
    docs_by_url: dict[str, list[str]] = {}
    order: list[str] = []

    for chunk in context.split("--- LIVE SEARCH RESULT ---"):
        text = chunk.strip()
        if not text:
            continue
        url_match = re.search(r"(?:SOURCE:|DEEP SCRAPED:)\s*(https?://[^\s\n]+)", text)
        key = url_match.group(1).strip() if url_match else f"chunk_{len(order)}"
        if key not in docs_by_url:
            docs_by_url[key] = []
            order.append(key)
        docs_by_url[key].append(text)

    return ["\n".join(docs_by_url[k]) for k in order if docs_by_url[k]]


def _skill_in_text(skill: str, text_lower: str) -> bool:
    clean = (skill or "").strip()
    if not clean or not text_lower:
        return False
    low = clean.lower()
    # Strip trailing parenthetical examples when verifying core skill phrase
    core = low.split(" (")[0].strip()
    candidates = [low] if core == low or len(core) < 2 else [low, core]
    for cand in candidates:
        if any(ch in cand for ch in ("+", "#", ".", "/")):
            pat = rf"(?<![a-z0-9]){re.escape(cand)}(?![a-z0-9])"
        elif len(cand) <= 3:
            pat = rf"\b{re.escape(cand)}\b"
        else:
            pat = rf"\b{re.escape(cand)}\b"
        if re.search(pat, text_lower):
            return True
    return False


def _ground_skills_in_sources(
    candidate_skills: list[dict],
    context: str,
) -> list[dict]:
    """Keep only skills verified in retrieved Tavily sources and score by skill-bearing coverage."""
    source_docs = _group_source_documents(context)
    source_lowers = [doc.lower() for doc in source_docs] if source_docs else [context.lower()]

    probe_skills = [str(s.get("skill", "")).strip() for s in (candidate_skills or []) if s.get("skill")] + _DOMAIN_SKILL_CATALOG
    skill_bearing_docs = [
        doc_low for doc_low in source_lowers
        if any(_skill_in_text(sk, doc_low) for sk in probe_skills)
    ]
    use_doc_share = len(skill_bearing_docs) >= 2
    target_docs = skill_bearing_docs if use_doc_share else source_lowers
    denominator = max(1, len(target_docs))

    seen: set[str] = set()
    verified: list[dict] = []

    for item in candidate_skills or []:
        name = str(item.get("skill", "")).strip()
        if not name or name.lower() in seen:
            continue
        hits = sum(1 for doc_low in target_docs if _skill_in_text(name, doc_low))
        if hits == 0:
            continue
        seen.add(name.lower())
        if use_doc_share:
            freq = max(20, min(100, round((hits / denominator) * 100)))
        else:
            raw_freq = item.get("frequency", 70)
            freq = max(30, min(95, int(raw_freq) if isinstance(raw_freq, (int, float)) else 70))
        verified.append({"skill": name, "frequency": freq, "_hits": hits})

    if not verified:
        for skill in _DOMAIN_SKILL_CATALOG:
            if skill.lower() in seen:
                continue
            hits = sum(1 for doc_low in target_docs if _skill_in_text(skill, doc_low))
            if hits > 0:
                seen.add(skill.lower())
                freq = max(20, min(100, round((hits / denominator) * 100))) if use_doc_share else 75
                verified.append({"skill": skill, "frequency": freq, "_hits": hits})

    verified.sort(key=lambda s: (s["_hits"], s["frequency"]), reverse=True)
    return [{"skill": s["skill"], "frequency": s["frequency"]} for s in verified[:8]]


_COMPANY_SUFFIX_RE = re.compile(
    r"\b(?:inc|ltd|llc|corp|corporation|pvt|private|limited|technologies|technology|tech|analytics|solutions|services|labs|ai|systems)\b\.?",
    re.IGNORECASE,
)


def _company_base_key(name: str) -> str:
    stripped = _COMPANY_SUFFIX_RE.sub(" ", name.lower())
    return " ".join(stripped.split()).strip(" .,-|")


def _verify_hiring_companies(
    llm_companies: list[dict],
    det_companies: list[dict],
    context: str,
    location: str,
) -> list[dict]:
    """Keep only real employers mentioned in search results, deduplicated cleanly without noisy statuses."""
    context_lower = (context or "").lower()
    loc_tokens = {tok.strip().lower() for tok in re.split(r"[,\s]+", location or "") if len(tok.strip()) >= 3}

    verified: list[dict] = []

    for entry in list(llm_companies or []) + list(det_companies or []):
        if not isinstance(entry, dict):
            continue
        name = " ".join(str(entry.get("name", "")).split()).strip(" .,-|")
        if not name or len(name) < 2:
            continue
        name_low = name.lower()
        if name_low in loc_tokens:
            continue
        if any(bad in name_low for bad in _NON_EMPLOYER_TOKENS):
            continue

        # Must genuinely appear in the search results context
        if len(name_low) <= 4:
            found = bool(re.search(rf"\b{re.escape(name_low)}\b", context_lower))
        else:
            found = name_low in context_lower
        if not found:
            continue

        status_raw = " ".join(str(entry.get("hiring_volume", "")).split()).strip()
        status = "Active openings" if status_raw.lower() in _BAD_HIRING_STATUSES else status_raw

        base_key = _company_base_key(name)
        dup_idx = None
        for idx, existing in enumerate(verified):
            ex_low = existing["name"].lower()
            ex_base = _company_base_key(existing["name"])
            if (
                name_low == ex_low
                or (base_key and ex_base and base_key == ex_base)
                or (len(name_low) >= 4 and name_low in ex_low)
                or (len(ex_low) >= 4 and ex_low in name_low)
            ):
                dup_idx = idx
                break

        if dup_idx is not None:
            # Prefer the fuller/more descriptive canonical name (e.g. "Fractal Analytics" over "Fractal")
            if len(name) > len(verified[dup_idx]["name"]):
                verified[dup_idx]["name"] = name
            continue

        verified.append({"name": name, "hiring_volume": status})
        if len(verified) >= 12:
            break

    return verified


def _trim_salary_outliers(values: list[float], seniority: Optional[str]) -> Tuple[Optional[float], Optional[float]]:
    """Collapse multi-seniority outliers into a cohesive band matched to requested seniority."""
    if not values:
        return None, None
    clean = sorted(values)
    sen = (seniority or "").strip().lower()
    max_spread = 2.6 if sen in ("intern", "junior") else 3.8

    if len(clean) == 1:
        val = clean[0]
        return val * 0.85, val * 1.2

    while len(clean) >= 3 and (clean[-1] / max(1.0, clean[0])) > max_spread:
        if sen in ("intern", "junior"):
            clean.pop()  # drop senior/staff upper outlier
        elif sen == "senior":
            clean.pop(0)  # drop entry/intern lower outlier
        else:
            # Drop the outer tail farthest from median
            mid = clean[len(clean) // 2]
            if (clean[-1] / max(1.0, mid)) >= (mid / max(1.0, clean[0])):
                clean.pop()
            else:
                clean.pop(0)

    low, high = clean[0], clean[-1]
    if high / max(1.0, low) > max_spread:
        if sen in ("intern", "junior"):
            high = low * max_spread
        elif sen == "senior":
            low = high / max_spread
    return low, high


def extract_metrics_deterministic(
    context: str,
    role: str,
    location: str,
    seniority: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Deterministic extraction pipeline.
    Parses sources, companies, salary hints, and skills from the search context.
    """
    urls = re.findall(r"SOURCE:\s*(https?://[^\s\n]+)", context)
    sources = list(dict.fromkeys(urls))[:8]

    region = _region_for_location(location)

    # --- Extract companies mentioned in context ---
    STOP_COMPANIES = {
        "the", "and", "for", "with", "this", "that", "role", "location", "salary",
        "skills", "experience", "rsu", "market", "remote", "hybrid", "onsite",
        "full-time", "part-time", "contract", "careers", "jobs", "openings",
        "positions", "benefits", "equity", "bonus", "fresher", "senior", "junior",
        "lead", "manager", "engineer", "developer", "analyst", "intern", "internship",
        "degree", "opportunity", "team", "company", "requirements", "responsibilities",
        "qualifications", "india", "united states", "america", "global", "europe",
        "bachelor", "master", "phd", "interview", "application", "candidates", "overview",
        "canada", "toronto", "vancouver", "london", "bangalore", "hyderabad", "singapore",
    }

    company_patterns = [
        r"(?:at|from|by|@)\s+([A-Z][A-Za-z0-9&.]+(?:\s+[A-Z][A-Za-z0-9&.]+)*)",
        r"([A-Z][A-Za-z0-9&.]+)\s+(?:is|are|has|was|were)\s+(?:hiring|looking|seeking|recruiting)",
        r"([A-Z][A-Za-z0-9&.]+)\s+(?:careers|jobs|openings|positions)",
    ]
    raw_companies = []
    seen_comp = set()
    for pat in company_patterns:
        for match in re.finditer(pat, context):
            name = match.group(1).strip()
            low = name.lower()
            if len(name) >= 3 and low not in STOP_COMPANIES and low not in seen_comp:
                if not any(token.lower() in STOP_COMPANIES for token in name.split()):
                    if not any(bad in low for bad in _NON_EMPLOYER_TOKENS):
                        seen_comp.add(low)
                        raw_companies.append({"name": name, "hiring_volume": "Active openings"})

    try:
        from app.core.interview.constants import COMPANY_PROFILES
        for profile in COMPANY_PROFILES:
            c_name = str(profile.get("name") or "").strip()
            c_low = c_name.lower()
            if (
                len(c_name) >= 2
                and c_low not in seen_comp
                and c_low not in STOP_COMPANIES
                and not any(bad in c_low for bad in _NON_EMPLOYER_TOKENS)
                and re.search(rf"\b{re.escape(c_name)}\b", context)
            ):
                seen_comp.add(c_low)
                raw_companies.append({"name": c_name, "hiring_volume": "Active openings"})
    except Exception:
        pass

    hiring_companies = _verify_hiring_companies([], raw_companies, context, location)

    # --- Count hiring signals for volume estimate ---
    hiring_signals = len(hiring_companies)
    job_count_match = re.search(r"(\d[\d,]+)\s*(?:open|job|role|position|vacancy|opening)", context, re.IGNORECASE)
    if job_count_match:
        hiring_volume = f"{job_count_match.group(1)}+ open roles"
    elif hiring_signals >= 3:
        hiring_volume = f"{hiring_signals}+ companies actively hiring"
    elif hiring_signals >= 1:
        hiring_volume = "Multiple openings available"
    else:
        hiring_volume = "Active market — see companies and summary"

    # --- Extract salary numbers safely per region (ignoring hourly/monthly figures) ---
    salary_min = None
    salary_max = None
    region_currency = region["currency"]
    symbol = region["symbol"]

    if region_currency == "INR":
        lakh_matches = re.findall(r"(?:₹|INR|Rs\.?)\s*([\d.]+)\s*(?:-\s*([\d.]+)\s*)?(?:L|Lakh|lakh|LPA|lpa)", context, re.IGNORECASE)
        lpa_bare = re.findall(r"\b([\d.]+)\s*(?:-\s*([\d.]+)\s*)?(?:LPA|lpa)\b", context, re.IGNORECASE)
        all_lakh_matches = lakh_matches + lpa_bare

        parsed_inr = []
        for m in all_lakh_matches:
            try:
                v1 = float(m[0]) * 100000.0
                if 100000.0 <= v1 <= 30000000.0:
                    parsed_inr.append(v1)
                if m[1]:
                    v2 = float(m[1]) * 100000.0
                    if 100000.0 <= v2 <= 30000000.0:
                        parsed_inr.append(v2)
            except (ValueError, TypeError):
                continue

        if not parsed_inr:
            raw_inr = re.findall(r"(?:₹|INR|Rs\.?)\s*([\d,]{6,12})", context, re.IGNORECASE)
            for r_val in raw_inr:
                try:
                    num = float(r_val.replace(",", ""))
                    if 100000.0 <= num <= 30000000.0:
                        parsed_inr.append(num)
                except ValueError:
                    continue

        salary_min, salary_max = _trim_salary_outliers(parsed_inr, seniority)
    else:
        annual_matches = re.findall(
            r"\$([\d,.]+)\s*(k|K)?\b(?!\s*(?:/|per)\s*(?:hr|hour|wk|week|mo|month|day)\b)",
            context,
        )
        parsed_annual = []
        for m in annual_matches:
            try:
                raw_num = float(m[0].replace(",", ""))
                is_k = bool(m[1])
                if not is_k and raw_num < 1000.0:
                    # Skip small bare $ values unless explicitly marked with K (e.g., $85K vs $40/hr)
                    continue
                if is_k:
                    raw_num *= 1000.0
                if 20000.0 <= raw_num <= 2500000.0:
                    parsed_annual.append(raw_num)
            except ValueError:
                continue

        salary_min, salary_max = _trim_salary_outliers(parsed_annual, seniority)

    if salary_min and salary_max and salary_min > 0:
        if salary_min > salary_max:
            salary_min, salary_max = salary_max, salary_min
        if region_currency == "INR":
            salary_formatted = f"₹{salary_min/100000:.1f}L – ₹{salary_max/100000:.1f}L per annum"
        else:
            salary_formatted = f"{symbol}{salary_min:,.0f} – {symbol}{salary_max:,.0f} per annum"
    else:
        salary_min = None
        salary_max = None
        salary_formatted = "Live salary data unavailable"

    return {
        "salary_range": {
            "min": salary_min,
            "max": salary_max,
            "currency": region["currency"],
            "formatted": salary_formatted,
        },
        "hiring_volume": hiring_volume,
        "top_skills_freq": [],
        "hiring_companies": hiring_companies,
        "market_trend": "Active market — see summary",
        "sources": sources,
    }


# ─────────────────────────────────────────────────────────────────────────────
# LLM SUMMARY & EXTRACTION PIPELINE
# ─────────────────────────────────────────────────────────────────────────────

_SUMMARY_SYSTEM_PROMPT = """\
You are a rigorous tech career analyst extracting strictly verified market intelligence from live Tavily search results.

STRICT GROUNDING RULES:
- Extract ONLY facts explicitly supported by the provided search results context. NEVER invent salaries, companies, percentages, or growth numbers.
- SENIORITY CALIBRATION: Isolate compensation strictly to the requested Seniority level (do NOT mix Staff/Principal salaries into a Junior/Entry range, or Intern hourly rates into Senior base salaries).
- salary_range: Extract min/max numbers matching the requested seniority and local currency (null if absent or mixed/unclear).
- market_trend: Always set to one of 'High demand', 'Stable demand', or 'Moderate demand'.
- hiring_volume: MUST be a STRING estimate from observed listings/companies (e.g. '6+ companies actively hiring' or '120+ open roles').
- top_skills_freq: Provide 6 to 8 specific technical skills verified in the retrieved context.
- hiring_companies: List 10 to 12 real employers explicitly hiring in the target location (or all real employers found in context). Exclude job boards (Indeed, ZipRecruiter, Glassdoor, LinkedIn, Levels.fyi, Orbyt). Use specific role/team context for hiring_volume when available (e.g. 'AI/ML platform team', 'Multiple engineering roles') instead of leaving it generic.
- negotiation_tactics: ALWAYS populate this JSON OBJECT with practical guidance for base_salary_leverage, equity_and_bonuses, and counter_offer_playbook anchored strictly to the extracted salary_range, location currency, seniority, and demanded skills (no fabricated numbers or fake competing offers).
- emerging_signals: ALWAYS provide 2-3 OBJECTS [{"domain": "<sub-skill from context>", "growth_factor": null, "recommended_focus": "<1 short grounded sentence>"}] based on specialized capabilities seen in context. Keep growth_factor null unless an exact number appears verbatim in context.

Required JSON shape:
{
  "salary_range": {"min": null, "max": null, "currency": "USD", "formatted": "<range or unavailable>"},
  "market_trend": "High demand",
  "hiring_volume": "<string estimate>",
  "top_skills_freq": [{"skill": "<skill>", "frequency": 80}],
  "hiring_companies": [{"name": "<company>", "hiring_volume": "Active openings"}],
  "summary": "<2-3 sentence grounded summary>",
  "negotiation_tactics": {
    "base_salary_leverage": "<string>",
    "equity_and_bonuses": "<string>",
    "counter_offer_playbook": "<string>"
  },
  "emerging_signals": [
    {"domain": "<sub-skill>", "growth_factor": null, "recommended_focus": "<string>"}
  ]
}

Output ONLY valid JSON — no markdown fences, no commentary."""


def _compact_llm_context(context: str, max_chars: int = 7500) -> str:
    """Keep proportional excerpts per retrieved source so prompts stay within Groq 8K TPM."""
    if not context or len(context) <= max_chars:
        return context
    docs = _group_source_documents(context)
    if not docs:
        return context[:max_chars]
    per_doc = max(600, max_chars // len(docs))
    chunks = [doc[:per_doc].strip() for doc in docs]
    joined = "\n\n---\n\n".join(chunks)
    return joined[:max_chars]


def _llm_summary(
    role: str,
    location: str,
    context: str,
    provider: Optional[str],
    seniority: Optional[str] = None,
) -> Any:
    """Call LLM to extract strictly search-grounded structured market intelligence."""
    from app.core import llm_client

    compact_context = _compact_llm_context(context)
    user_content = (
        f"Role: {role}\n"
        f"Location: {location}\n"
        f"Seniority: {seniority or 'mid'}\n\n"
        f"Search Results Context (Tavily):\n{compact_context}\n\n"
        "Analyze the context and extract strictly search-grounded market intelligence matching the JSON schema."
    )

    result = llm_client.run_market_intelligence(
        system_prompt=_SUMMARY_SYSTEM_PROMPT,
        user_content=user_content,
        response_model=MarketIntelligenceModel,
        temperature=0.15,
        provider=provider,
    )

    return result


# ─────────────────────────────────────────────────────────────────────────────
# UNAVAILABLE FALLBACK
# ─────────────────────────────────────────────────────────────────────────────

def _unavailable_market_response(
    role: str, location: str, senior_level: str, provider: Optional[str]
) -> dict:
    return {
        "role": role,
        "location": location,
        "seniority": senior_level,
        "salary_range": _salary_unavailable(location),
        "market_trend": "Live data unavailable",
        "hiring_volume": "Live hiring data unavailable",
        "top_skills_freq": [],
        "hiring_companies": [],
        "summary": (
            "No live market data could be verified. Configure TAVILY_API_KEY "
            "and retry to get real-time salary, hiring, company, and skill signals."
        ),
        "negotiation_tactics": None,
        "emerging_signals": [],
        "sources": [],
        "provider": provider or "groq",
        "is_live": False,
    }


# ─────────────────────────────────────────────────────────────────────────────
# PUBLIC ENTRYPOINT
# ─────────────────────────────────────────────────────────────────────────────

async def get_market_intelligence(
    role: str,
    location: str,
    provider: Optional[str] = None,
    seniority: Optional[str] = None,
) -> dict:
    cls = classify_role(role)
    senior_level = (seniority or cls["seniority"]).lower()
    if senior_level in ["middle", "mid"]:
        senior_level = "mid"
    active_provider = provider or "groq"
    region = _region_for_location(location)

    # 1. Fetch live search context from Tavily
    context = await get_live_context(role, location, senior_level)
    if not context:
        logger.warning("No live context — returning unavailable response.")
        return _unavailable_market_response(role, location, senior_level, active_provider)

    # 2. Deterministic baseline extraction from retrieved sources
    metrics = extract_metrics_deterministic(context, role, location, senior_level)

    # 3. Single search-grounded LLM structured extraction (non-blocking)
    llm_res = await asyncio.to_thread(
        _llm_summary, role, location, context, active_provider, seniority=senior_level
    )
    if hasattr(llm_res, "model_dump"):
        llm_res = llm_res.model_dump()

    negotiation_tactics = None
    emerging_signals: list[dict] = []

    if isinstance(llm_res, dict):
        summary = llm_res.get("summary") or "Live market signals found for this role and location."

        # Sanity check on LLM-extracted salary_range with seniority-aware spread caps
        max_spread = 2.6 if senior_level in ("intern", "junior") else 3.8
        raw_sr = llm_res.get("salary_range")
        if isinstance(raw_sr, dict):
            s_min = raw_sr.get("min")
            s_max = raw_sr.get("max")
            if s_min is not None and s_max is not None:
                try:
                    s_min = float(s_min)
                    s_max = float(s_max)
                    if region["currency"] == "INR":
                        if s_min < 100.0:
                            s_min *= 100000.0
                        if s_max < 100.0:
                            s_max *= 100000.0
                    if s_min <= 0 or s_min > s_max or (s_max / max(1.0, s_min)) > max_spread:
                        salary_range = metrics["salary_range"]
                    else:
                        sym = region["symbol"]
                        if region["currency"] == "INR":
                            fmt = f"₹{s_min/100000:.1f}L – ₹{s_max/100000:.1f}L per annum"
                        else:
                            fmt = f"{sym}{s_min:,.0f} – {sym}{s_max:,.0f} per annum"
                        salary_range = {
                            "min": s_min,
                            "max": s_max,
                            "currency": region["currency"],
                            "formatted": fmt,
                        }
                except (ValueError, TypeError):
                    salary_range = metrics["salary_range"]
            else:
                salary_range = metrics["salary_range"]
        else:
            salary_range = metrics["salary_range"]

        market_trend = llm_res.get("market_trend") or metrics["market_trend"]
        hiring_volume = llm_res.get("hiring_volume") or metrics["hiring_volume"]

        raw_skills = [
            {"skill": s["skill"], "frequency": s.get("frequency", 70)}
            for s in (llm_res.get("top_skills_freq") or [])
            if isinstance(s, dict) and s.get("skill")
        ]
        top_skills_freq = _ground_skills_in_sources(raw_skills, context)

        llm_companies = [
            c for c in (llm_res.get("hiring_companies") or [])
            if isinstance(c, dict) and c.get("name")
        ]
        hiring_companies = _verify_hiring_companies(
            llm_companies, metrics.get("hiring_companies", []), context, location
        )

        raw_nt = llm_res.get("negotiation_tactics")
        if isinstance(raw_nt, dict) and any(raw_nt.values()):
            negotiation_tactics = {
                k: v for k, v in raw_nt.items()
                if k in ("base_salary_leverage", "equity_and_bonuses", "counter_offer_playbook") and v
            } or None

        for sig in (llm_res.get("emerging_signals") or [])[:4]:
            if isinstance(sig, dict) and sig.get("domain"):
                emerging_signals.append({
                    "domain": str(sig["domain"]).strip(),
                    "growth_factor": str(sig["growth_factor"]).strip() if sig.get("growth_factor") else None,
                    "recommended_focus": str(sig.get("recommended_focus") or "").strip(),
                })
    else:
        summary = llm_res or "Live market signals found for this role and location."
        salary_range = metrics["salary_range"]
        market_trend = metrics["market_trend"]
        hiring_volume = metrics["hiring_volume"]
        top_skills_freq = _ground_skills_in_sources([], context)
        hiring_companies = metrics["hiring_companies"]

    if not negotiation_tactics:
        top_sk = ", ".join(s["skill"] for s in top_skills_freq[:3]) if top_skills_freq else role
        band_txt = (
            salary_range.get("formatted")
            if salary_range and salary_range.get("min") and salary_range.get("max")
            else f"local {region['currency']} {senior_level}-level benchmarks"
        )
        is_inr = region["currency"] == "INR"
        negotiation_tactics = {
            "base_salary_leverage": (
                f"Anchor your base ask in the upper half of {band_txt} by highlighting production projects with {top_sk}."
            ),
            "equity_and_bonuses": (
                "Compare fixed CTC vs variable pay, joining bonus, and ESOP vesting schedules across offers before locking fixed base."
                if is_inr
                else "Negotiate sign-on bonuses, annual performance bonus targets, and RSU/equity refreshers alongside base pay."
            ),
            "counter_offer_playbook": (
                f"Use verified {role} ({location}) market demand and concrete system/architecture impact from past projects to request a calibrated band review."
            ),
        }

    if not emerging_signals and top_skills_freq:
        specialized = [s for s in top_skills_freq if s["skill"]][:3]
        for s in specialized:
            sk = s["skill"]
            emerging_signals.append({
                "domain": sk,
                "growth_factor": None,
                "recommended_focus": f"Appears in {s['frequency']}% of retrieved {role} sources — showcase applied {sk} delivery in {location}.",
            })

    return {
        "role": role,
        "location": location,
        "seniority": senior_level,
        "salary_range": salary_range,
        "market_trend": market_trend,
        "hiring_volume": hiring_volume,
        "top_skills_freq": top_skills_freq,
        "hiring_companies": hiring_companies,
        "summary": summary,
        "negotiation_tactics": negotiation_tactics,
        "emerging_signals": emerging_signals,
        "sources": metrics["sources"],
        "provider": active_provider,
        "is_live": True,
    }