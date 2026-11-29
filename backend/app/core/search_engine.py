import warnings
warnings.filterwarnings("ignore", category=RuntimeWarning, message=".*duckduckgo_search.*")

from duckduckgo_search import DDGS

import re
import requests
import concurrent.futures
from datetime import datetime
from difflib import SequenceMatcher
from urllib.parse import quote_plus
from loguru import logger
from app.core.config import settings

# ── High-Quality Domain Weights ──────────────────────────────────────────────
HIGH_QUALITY_DOMAINS = {
    "roadmap.sh": 40,
    "developer.mozilla.org": 40,
    "react.dev": 40,
    "nextjs.org": 40,
    "fastapi.tiangolo.com": 40,
    "kubernetes.io": 40,
    "postgresql.org": 40,
    "redis.io": 40,
    "docs.aws.amazon.com": 40,
    "docs.docker.com": 40,
    "docs.github.com": 40,
    "docs.python.org": 40,
    "django_project.com": 40,
    "mongodb.com": 40,
    "spring.io": 40,
    "learn.microsoft.com": 30,
    "github.com": 25,
    "freecodecamp.org": 20,
    "geeksforgeeks.org": 10,
    "medium.com": 5,
    "dev.to": 5,
    "hashnode.dev": 5
}

def clean_str(s: str) -> str:
    """Normalize string for strict comparison."""
    return "".join(c for c in s.lower() if c.isalnum() or c.isspace()).strip()

# ── 1. URL Reachability Verification (URL Validation Engine) ──────────────────
def test_url_http(url: str, timeout: float = 1.5) -> bool:
    """Verify link is live and returns 200 OK (HEAD request with GET fallback)."""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36"
    }
    try:
        # Avoid checking duckduckgo search page loops or root page parking
        if "duckduckgo.com" in url or "github.com/search" in url or "google.com/search" in url:
            return True
            
        resp = requests.head(url, headers=headers, timeout=timeout, allow_redirects=True)
        if resp.status_code in [200, 301, 302]:
            return True
            
        # Fallback to GET for sites blocking HEAD requests
        resp_get = requests.get(url, headers=headers, timeout=timeout, stream=True)
        return resp_get.status_code == 200
    except Exception:
        return False

def validate_urls_parallel(urls: list[str]) -> dict[str, bool]:
    """Validate multiple URLs concurrently using a ThreadPoolExecutor."""
    results = {}
    if not urls:
        return results
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        future_to_url = {executor.submit(test_url_http, url): url for url in urls}
        for future in concurrent.futures.as_completed(future_to_url):
            url = future_to_url[future]
            try:
                results[url] = future.result()
            except Exception:
                results[url] = False
    return results

import time

_GITHUB_RATE_LIMITED_UNTIL = 0.0

# ── 2. GitHub Star & Recency Quality Filter ──────────────────────────────────
def check_github_repo_quality(url: str) -> int:
    """Verify GitHub repository stars and recency to demote old/dead repos."""
    global _GITHUB_RATE_LIMITED_UNTIL
    if time.time() < _GITHUB_RATE_LIMITED_UNTIL:
        return 0

    match = re.match(r"https?://github\.com/([^/]+)/([^/]+)", url)
    if not match:
        return 0
    owner, repo = match.group(1), match.group(2)
    # Ignore search queries or general pages
    if owner in ["search", "features", "pricing", "trending", "orgs", "topics"]:
        return -30
        
    try:
        api_url = f"https://api.github.com/repos/{owner}/{repo}"
        headers = {
            "User-Agent": "Mozilla/5.0",
            "Accept": "application/vnd.github.v3+json"
        }
        resp = requests.get(api_url, headers=headers, timeout=1.0)
        if resp.status_code == 403:
            logger.warning("GitHub API unauthenticated rate limit hit. Suspending checks for 5 mins.")
            _GITHUB_RATE_LIMITED_UNTIL = time.time() + 300
            return 0

        if resp.status_code == 200:
            data = resp.json()
            stars = data.get("stargazers_count", 0)
            archived = data.get("archived", False)
            pushed_at = data.get("pushed_at", "")
            
            penalty = 0
            if stars < 100:
                penalty -= 25
            if archived:
                penalty -= 50
                
            if pushed_at:
                try:
                    last_push = datetime.strptime(pushed_at[:10], "%Y-%m-%d")
                    delta_years = (datetime.now() - last_push).days / 365.25
                    if delta_years > 2:  # No commits for 2+ years
                        penalty -= 30
                except Exception:
                    pass
            return penalty
    except Exception:
        pass
    return 0

# ── 3. Heuristic Scoring Engine ──────────────────────────────────────────────
def score_resource(url: str, topic: str) -> int:
    """Applies ranking scores based on domain authority, path matching, freshness, and spam checks."""
    score = 0
    url_lower = url.lower()
    topic_words = set(clean_str(topic).split())
    
    # Domain Authority
    for domain, weight in HIGH_QUALITY_DOMAINS.items():
        if domain in url_lower:
            score += weight
            break
            
    # Topic/Keyword Match in URL path
    path_words = set(re.split(r'[^a-zA-Z0-9]', url_lower))
    matching_words = topic_words.intersection(path_words)
    if matching_words:
        score += len(matching_words) * 5
        
    # Freshness / Outdated Technology Penalty
    outdated_keywords = ["class-components", "angularjs", "pages-router", "deprecated", "outdated", "legacy"]
    if any(keyword in url_lower for keyword in outdated_keywords):
        if not ("angular" in topic.lower() and "angularjs" in url_lower):
            score -= 40
            
    # Spam / Ads Heavy Domain Penalization
    spam_domains = ["blogspot.com", "wordpress.com", "parked-domain", "ads", "clickbait"]
    if any(domain in url_lower for domain in spam_domains):
        score -= 30
        
    # GitHub Specific Deep Filter
    if "github.com" in url_lower:
        score += check_github_repo_quality(url)
        
    return score

# ── 4. Semantic Deduplication Engine (Title/URL overlap) ─────────────────────
def deduplicate_resources(resources: list[dict], threshold: float = 0.75) -> list[dict]:
    """Deduplicates search results using normalized URLs and string similarity metrics."""
    seen_normalized_urls = set()
    unique_results = []
    
    for res in resources:
        url = res.get("href")
        if not url:
            continue
            
        norm_url = url.split("?")[0].rstrip("/").lower()
        if norm_url in seen_normalized_urls:
            continue
            
        title = res.get("title", "")
        is_duplicate_title = False
        if title:
            cleaned_title = clean_str(title)
            for u_res in unique_results:
                u_title = u_res.get("title", "")
                if u_title:
                    ratio = SequenceMatcher(None, cleaned_title, clean_str(u_title)).ratio()
                    if ratio >= threshold:
                        is_duplicate_title = True
                        break
                        
        if not is_duplicate_title:
            seen_normalized_urls.add(norm_url)
            unique_results.append(res)
            
    return unique_results

# ── 5. Multi-Source Concurrent Search Engine ─────────────────────────────────
def fetch_raw_search_results(topic: str) -> list[dict]:
    """Concurrently fetches raw resources using Serper Google API or DDG/Dev.to with tight timeouts."""
    # Fast path: Serper API (returns in ~250ms)
    if settings.SERPER_API_KEY:
        try:
            resp = requests.post(
                "https://google.serper.dev/search",
                headers={"X-API-KEY": settings.SERPER_API_KEY, "Content-Type": "application/json"},
                json={"q": f"{topic} tutorial documentation", "num": 5},
                timeout=1.8,
            )
            if resp.status_code == 200:
                data = resp.json()
                results = []
                for item in data.get("organic", []):
                    results.append({"title": item.get("title", ""), "href": item.get("link", "")})
                if results:
                    return results
        except Exception as e:
            logger.debug(f"Serper search skipped/failed: {e}")

    raw_results = []
    
    def search_ddg():
        try:
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", category=RuntimeWarning)
                with DDGS(timeout=2) as ddgs:
                    combined_query = f"{topic} official documentation OR tutorial OR github -site:quora.com -site:pinterest.com"
                    return list(ddgs.text(combined_query, max_results=6))
        except Exception as e:
            logger.debug(f"DuckDuckGo search failed: {e}")
            return []

    def search_dev_to():
        try:
            url = f"https://dev.to/api/articles?tag={topic.lower().replace(' ', '')}&per_page=3"
            resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=1.5)
            if resp.status_code == 200:
                return [{"title": a.get("title"), "href": a.get("url")} for a in resp.json()]
        except Exception as e:
            logger.debug(f"Dev.to search failed: {e}")
        return []

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(search_ddg), executor.submit(search_dev_to)]
        for f in concurrent.futures.as_completed(futures):
            try:
                raw_results.extend(f.result())
            except Exception:
                pass
            
    return raw_results

# ── 6. Main Pipeline Entry ───────────────────────────────────────────────────
def is_valid_url(url: str) -> bool:
    """Basic structural validation of a URL."""
    return url.startswith("http") and "duckduckgo.com" not in url and "youtube.com" not in url and "youtu.be" not in url

_GITHUB_STOPWORDS = {
    "a", "an", "and", "architecture", "basics", "build", "building", "concepts",
    "core", "designing", "deep", "dive", "engineering", "essential", "for",
    "foundations", "from", "guide", "hands-on", "high-traffic", "implement",
    "implementing", "in", "intermediate", "intro", "introduction", "learn",
    "learning", "mastering", "modern", "of", "on", "part", "patterns", "practical",
    "practice", "production", "real-world", "scalable", "the", "to", "tutorial",
    "using", "week", "with", "workflows",
}


def _extract_core_github_keywords(raw_text: str) -> str:
    """Keep 2-4 crisp technical tokens for high-signal GitHub star-filtered queries."""
    tokens = re.findall(r"[A-Za-z0-9+#._-]+", raw_text or "")
    selected: list[str] = []
    seen: set[str] = set()
    for tok in tokens:
        cleaned = tok.strip(".,:;()[]{}")
        low = cleaned.lower()
        if not cleaned or len(cleaned) <= 1 or low.isdigit() or low in _GITHUB_STOPWORDS:
            continue
        if low not in seen:
            seen.add(low)
            selected.append(cleaned)
        if len(selected) >= 4:
            break
    if not selected:
        fallback_tokens = [t for t in tokens if len(t) > 1][:3]
        return " ".join(fallback_tokens) or "software engineering"
    return " ".join(selected)


def fetch_resources_for_topic(
    topic: str,
    queries: list[str] | None = None,
    used_urls: set = None,
    *,
    youtube_query: str | None = None,
    article_query: str | None = None,
    github_keywords: str | None = None,
    practice_query: str | None = None,
    skill_gap: str | None = None,
) -> dict:
    """
    Build clean search links for the 4 roadmap resource buckets:
      1. YouTube Tutorials (LLM title/query -> YouTube Search)
      2. Articles & Docs merged (enriched topic + context -> Google Search)
      3. GitHub Repos (core keywords + stars:>100 sorted by stars descending)
      4. Practice Assessment (top 10 interview MCQ quiz prompt -> Google Search)
    """
    clean_topic = " ".join((topic or "Coding").split()).strip()
    if ":" in clean_topic:
        clean_topic = clean_topic.split(":", 1)[0].strip() or clean_topic
    topic_words = clean_topic.split()
    short_topic = " ".join(topic_words[:7]) if len(topic_words) > 7 else clean_topic

    gap_clean = " ".join((skill_gap or "").split()).strip()
    if gap_clean.lower() in ("general knowledge", short_topic.lower()):
        gap_clean = ""

    yt_q = " ".join((youtube_query or "").split()).strip()
    if not yt_q:
        yt_q = f"{short_topic} tutorial"

    art_q = " ".join((article_query or "").split()).strip()
    if not art_q:
        extra_ctx = f" {gap_clean}" if gap_clean else ""
        art_q = f"{short_topic}{extra_ctx} official documentation engineering guide"

    gh_kw = _extract_core_github_keywords(github_keywords or f"{short_topic} {gap_clean}")
    gh_q = f"{gh_kw} stars:>100"

    prac_subject = " ".join((practice_query or "").split()).strip()
    if not prac_subject:
        prac_subject = f"{short_topic} {gap_clean}".strip()
    prac_q = f"top 10 interview MCQ quiz with answers and explanations on {prac_subject}"

    return {
        "youtube_resources": [f"https://www.youtube.com/results?search_query={quote_plus(yt_q)}"],
        "article_resources": [f"https://www.google.com/search?q={quote_plus(art_q)}"],
        "github_resources": [
            f"https://github.com/search?q={quote_plus(gh_q)}&type=repositories&s=stars&o=desc"
        ],
        "official_docs": [],
        "practice_resources": [f"https://www.google.com/search?q={quote_plus(prac_q)}"],
    }


def enrich_weeks_with_resources(weeks: list[dict]) -> list[dict]:
    """
    Enrich all roadmap weeks with the 4 categorized resource links concurrently.
    """
    import concurrent.futures
    import threading

    used_urls = set()
    lock = threading.Lock()

    def process_week(w):
        topic = w.get("topic", "Coding")
        queries = w.get("resource_search_queries", [])
        try:
            with lock:
                urls_snapshot = set(used_urls)

            resources = fetch_resources_for_topic(
                topic,
                queries,
                urls_snapshot,
                youtube_query=w.get("youtube_query"),
                article_query=w.get("article_query"),
                github_keywords=w.get("github_keywords"),
                practice_query=w.get("practice_query"),
                skill_gap=w.get("skill_gap_addressed"),
            )

            with lock:
                for category in ("youtube_resources", "article_resources", "github_resources", "practice_resources"):
                    for url in resources.get(category, []):
                        if url:
                            used_urls.add(url)

            w["youtube_resources"] = resources["youtube_resources"]
            w["article_resources"] = resources["article_resources"]
            w["github_resources"] = resources["github_resources"]
            w["official_docs"] = resources["official_docs"]
            w["practice_resources"] = resources["practice_resources"]
        except Exception as e:
            logger.error(f"Failed to enrich week {w.get('week')} with resources: {e}")
            encoded = quote_plus(topic or "Coding")
            w["youtube_resources"] = [f"https://www.youtube.com/results?search_query={encoded}+tutorial"]
            w["article_resources"] = [f"https://www.google.com/search?q={encoded}+official+documentation+guide"]
            w["github_resources"] = [f"https://github.com/search?q={encoded}+stars%3A%3E100&type=repositories&s=stars&o=desc"]
            w["official_docs"] = []
            w["practice_resources"] = [
                f"https://www.google.com/search?q={quote_plus(f'top 10 interview MCQ quiz with answers and explanations on {topic}')}"
            ]

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        futures = [executor.submit(process_week, w) for w in weeks]
        concurrent.futures.wait(futures)

    return weeks
