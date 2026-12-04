"""
Regression tests for live Tavily market aggregation, seniority-calibrated
salary filtering, context-verified skill mention frequencies, employer verification,
and zero mock/boilerplate guarantees.
"""

from unittest.mock import patch

import pytest

from app.core.market.service import (
    MarketIntelligenceModel,
    _compact_llm_context,
    _region_for_location,
    extract_metrics_deterministic,
    get_live_context,
    get_market_intelligence,
)
from app.modules.market.service import run_market_agent


class TestLiveSearchAndRegionGrounding:
    def test_region_resolves_country_when_city_not_explicitly_listed(self):
        assert _region_for_location("Montreal, Canada")["currency"] == "CAD"
        assert _region_for_location("Dallas, USA")["currency"] == "USD"
        assert _region_for_location("Leeds, UK")["currency"] == "GBP"

    def test_extract_metrics_ignores_hourly_rates_and_trims_junior_outliers(self):
        context = (
            "SOURCE: https://ca.indeed.com/job1\nTITLE: Junior CV\nCONTENT: CA$72K - CA$95K per year, $38/hr internship rate, hiring at LoopX.\n"
            "--- LIVE SEARCH RESULT ---\n\n"
            "SOURCE: https://orbytlabs.ai/toronto\nTITLE: All Levels\nCONTENT: Ranges from $75k up to $260k including Staff/Principal.\n"
        )
        metrics = extract_metrics_deterministic(context, "Computer Vision Engineer", "Toronto, Canada", seniority="junior")
        sr = metrics["salary_range"]
        assert sr["currency"] == "CAD"
        assert sr["min"] is not None and sr["max"] is not None
        assert sr["min"] >= 70000
        # Staff outlier $260k trimmed out for junior spread guard
        assert sr["max"] < 200000

    @pytest.mark.asyncio
    async def test_get_live_context_runs_tavily_with_seniority(self, monkeypatch):
        monkeypatch.setattr("app.core.market.service.settings.TAVILY_API_KEY", "mock-tavily")

        tavily_queries = []

        async def fake_tavily(client, q):
            tavily_queries.append(q)
            return [
                {
                    "url": "https://ca.indeed.com/cv-junior-toronto",
                    "title": "Junior Computer Vision Engineer Jobs",
                    "content": "Python OpenCV CA$75k - CA$95k at Qualcomm",
                    "raw_content": "Qualcomm hiring Junior Computer Vision Engineer in Toronto. Skills: Python, C++, OpenCV.",
                },
                {
                    "url": "https://www.ziprecruiter.com/c/LoopX/Job/CV",
                    "title": "Junior Computer Vision at LoopX",
                    "content": "LoopX is hiring Junior Computer Vision Developer in Toronto ($72K - $88K). Python & PyTorch required.",
                },
            ]

        async def fake_scrape(client, url):
            return "Scraped LoopX Toronto Computer Vision posting: Python, PyTorch, CUDA."

        with (
            patch("app.core.market.service._tavily_query", side_effect=fake_tavily),
            patch("app.core.market.service._scrape_url_content", side_effect=fake_scrape),
        ):
            ctx = await get_live_context("Computer Vision Engineer", "Toronto, Canada", seniority="junior")

        assert len(tavily_queries) == 2
        assert all("Junior" in q for q in tavily_queries)
        assert "ca.indeed.com/cv-junior-toronto" in ctx
        assert "ziprecruiter.com/c/LoopX/Job/CV" in ctx
        assert "Scraped LoopX Toronto" in ctx


class TestZeroMockAndSourceGrounding:
    @pytest.mark.asyncio
    async def test_no_search_keys_returns_honest_unavailable_without_mock_boilerplate(self, monkeypatch):
        monkeypatch.setattr("app.core.market.service.settings.TAVILY_API_KEY", "")

        out = await get_market_intelligence("Computer Vision Engineer", "Toronto, Canada", seniority="Junior")
        assert out["is_live"] is False
        assert out["top_skills_freq"] == []
        assert out["hiring_companies"] == []
        assert out["negotiation_tactics"] is None
        assert out["emerging_signals"] == []

    @pytest.mark.asyncio
    async def test_live_market_intelligence_verifies_skills_companies_and_rejects_salary_outliers(self):
        fake_context = (
            "SOURCE: https://ca.indeed.com/job-1\nTITLE: Junior CV Engineer\n"
            "CONTENT: Qualcomm is hiring Junior Computer Vision Engineer in Toronto. Python, Computer Vision, C++, $75K - $92K.\n\n"
            "--- LIVE SEARCH RESULT ---\n\n"
            "SOURCE: https://www.ziprecruiter.com/job-2\nTITLE: Entry CV\n"
            "CONTENT: LoopX hiring Computer Vision Engineer in Toronto. Python, Computer Vision, PyTorch, $72K - $88K.\n\n"
            "--- LIVE SEARCH RESULT ---\n\n"
            "SOURCE: https://ca.indeed.com/job-3\nTITLE: Junior Vision Dev\n"
            "CONTENT: Sinn Studio Inc. looking for Python and OpenCV talent in Toronto ($70K - $90K).\n\n"
            "--- LIVE SEARCH RESULT ---\n\n"
            "SOURCE: https://ca.indeed.com/job-4\nTITLE: Toronto CV Overview\n"
            "CONTENT: Computer Vision roles in Toronto use Python and C++ across startups ($80K - $95K).\n"
        )
        llm_mock = {
            "salary_range": {"min": 66500, "max": 225000, "currency": "CAD", "formatted": "C$66,500 – C$225,000"},
            "market_trend": "High demand",
            "hiring_volume": "4+ active hiring companies",
            "top_skills_freq": [
                {"skill": "Python", "frequency": 99},
                {"skill": "Computer Vision", "frequency": 90},
                {"skill": "C++", "frequency": 60},
                {"skill": "Quantum Computing", "frequency": 88},  # hallucinated, 0 mentions in context
            ],
            "hiring_companies": [
                {"name": "Indeed", "hiring_volume": "Active openings"},        # job portal -> strip
                {"name": "FakeHallucinatedCorp", "hiring_volume": "Active"},  # not in context -> strip
                {"name": "Qualcomm", "hiring_volume": "Active openings"},
                {"name": "LoopX", "hiring_volume": "recently hired"},         # noisy status -> clean
            ],
            "summary": "Entry-level computer vision hiring in Toronto focuses on Python and C++.",
            "negotiation_tactics": {
                "base_salary_leverage": "Leverage PyTorch and C++ deployment experience within C$70K–C$95K junior bands.",
            },
            "emerging_signals": [
                {"domain": "Edge CV & PyTorch", "growth_factor": None, "recommended_focus": "PyTorch and C++ inference"},
            ],
        }

        with (
            patch("app.core.market.service.get_live_context", return_value=fake_context),
            patch("app.core.market.service._llm_summary", return_value=llm_mock),
        ):
            out = await get_market_intelligence("Computer Vision Engineer", "Toronto, Canada", seniority="Junior")

        assert out["is_live"] is True
        assert out["seniority"] == "junior"

        # Junior salary band outlier (66.5k-225k -> 3.38x > 2.6x) replaced with context deterministic band
        assert out["salary_range"]["max"] < 150000
        assert out["salary_range"]["currency"] == "CAD"

        # Hallucinated skill stripped; percentages match real source mention share (4/4=100, 2/4=50)
        skill_map = {s["skill"]: s["frequency"] for s in out["top_skills_freq"]}
        assert "Quantum Computing" not in skill_map
        assert skill_map["Python"] == 100
        assert skill_map["C++"] == 50

        # Job portals & hallucinated employers removed; noisy status cleaned
        company_map = {c["name"]: c["hiring_volume"] for c in out["hiring_companies"]}
        assert "Indeed" not in company_map
        assert "FakeHallucinatedCorp" not in company_map
        assert company_map["Qualcomm"] == "Active openings"
        assert company_map["LoopX"] == "Active openings"

    def test_run_market_agent_never_injects_canned_yoy_boilerplate(self):
        det = {
            "role": "Computer Vision Engineer",
            "location": "Toronto, Canada",
            "seniority": "junior",
            "salary_range": {"min": 72000, "max": 95000, "currency": "CAD", "formatted": "C$72,000 – C$95,000 per annum"},
            "market_trend": "High demand",
            "hiring_companies": [{"name": "LoopX", "hiring_volume": "Active openings"}],
            "top_skills_freq": [{"skill": "Python", "frequency": 100}],
            "sources": ["https://ca.indeed.com/job-1"],
            "is_live": True,
        }
        out = run_market_agent("Computer Vision Engineer", "Toronto, Canada", det)
        assert out["negotiation_tactics"] is None
        assert out["emerging_signals"] == []
        assert "Distributed Tracing" not in str(out)
        assert "+45% YoY" not in str(out)


class TestMarketSchemaResilienceAndTokenBudget:
    def test_market_intelligence_model_coerces_variant_llm_outputs(self):
        # Reproduces the exact variant shapes returned by gpt-oss-120b, gpt-oss-20b, and gemini-2.5-flash
        payload_list_and_str = {
            "salary_range": {"min": 140000, "max": 210000, "currency": "USD", "formatted": "$140K - $210K"},
            "hiring_volume": 1000,
            "top_skills_freq": [{"skill": "Python", "frequency": 90}],
            "hiring_companies": [{"name": "Stripe", "hiring_volume": "Active openings"}],
            "negotiation_tactics": [
                "Reference the median base salary.",
                "Negotiate equity refreshers.",
            ],
            "emerging_signals": [
                "AI/ML integration with large language models",
                "Real-time WebSocket applications",
            ],
        }
        parsed_1 = MarketIntelligenceModel.model_validate(payload_list_and_str)
        assert parsed_1.market_trend == "Stable demand"
        assert parsed_1.hiring_volume == "1000+ open roles"
        assert parsed_1.negotiation_tactics.base_salary_leverage == "Reference the median base salary."
        assert len(parsed_1.emerging_signals) == 2
        assert parsed_1.emerging_signals[0].domain == "AI/ML integration with large language models"

        payload_skill_dicts = {
            "salary_range": {"min": 150000, "max": 200000, "currency": "USD"},
            "hiring_volume": 68,
            "top_skills_freq": [{"skill": "Go", "frequency": 75}],
            "hiring_companies": [],
            "emerging_signals": [
                {"skill": "AI agents", "growth_factor": None},
                {"skill": "UI/UX for AI-powered tools", "growth_factor": None},
            ],
        }
        parsed_2 = MarketIntelligenceModel.model_validate(payload_skill_dicts)
        assert parsed_2.hiring_volume == "68+ open roles"
        assert parsed_2.emerging_signals[0].domain == "AI agents"
        assert "AI agents" in parsed_2.emerging_signals[0].recommended_focus

    def test_compact_llm_context_stays_within_budget_while_preserving_sources(self):
        long_sources = "\n\n--- LIVE SEARCH RESULT ---\n\n".join(
            f"SOURCE: https://example.com/{i}\nCONTENT: " + ("Python FastAPI distributed systems " * 200)
            for i in range(6)
        )
        compacted = _compact_llm_context(long_sources, max_chars=7500)
        assert len(compacted) <= 7500
        for i in range(6):
            assert f"https://example.com/{i}" in compacted

    def test_company_subset_dedup_and_skill_bearing_denominator(self):
        from app.core.market.service import _ground_skills_in_sources, _verify_hiring_companies

        context = (
            "SOURCE: https://careers.cognizant.com/genai\nTITLE: GenAI Job\n"
            "CONTENT: Cognizant hiring GenAI engineers with Python, RAG, LLMs, Docker.\n\n"
            "--- LIVE SEARCH RESULT ---\n\n"
            "SOURCE: https://www.foundit.in/llm\nTITLE: LLM Job\n"
            "CONTENT: Fractal Analytics (Fractal) hiring GenAI Lead with Python, RAG, AWS.\n\n"
            "--- LIVE SEARCH RESULT ---\n\n"
            "SOURCE: https://www.naukri.com/ai-jobs\nTITLE: 774+ AI Jobs in Hyderabad\nCONTENT: View openings.\n\n"
            "--- LIVE SEARCH RESULT ---\n\n"
            "SOURCE: https://www.ambitionbox.com/jobs\nTITLE: 120 Open Roles\nCONTENT: Check salaries.\n"
        )
        # Only 2 of 4 sources list technical skills; Python & RAG appear in both -> 100%, not 50%
        skills = _ground_skills_in_sources(
            [{"skill": "Python", "frequency": 90}, {"skill": "RAG", "frequency": 80}, {"skill": "Docker", "frequency": 60}],
            context,
        )
        s_map = {s["skill"]: s["frequency"] for s in skills}
        assert s_map["Python"] == 100
        assert s_map["RAG"] == 100
        assert s_map["Docker"] == 50

        companies = _verify_hiring_companies(
            [{"name": "Fractal", "hiring_volume": "Active"}, {"name": "Fractal Analytics", "hiring_volume": "Active"}, {"name": "Cognizant", "hiring_volume": "Active"}],
            [],
            context,
            "Hyderabad, India",
        )
        names = [c["name"] for c in companies]
        assert names == ["Fractal Analytics", "Cognizant"]


class TestCrawlSpeedAndGroundedSynthesis:
    def test_remote_india_resolves_to_inr_and_high_signal_domains_rank_first(self):
        from app.core.market.service import _score_source_url

        assert _region_for_location("Remote (India Only)")["currency"] == "INR"
        assert _region_for_location("Gurgaon / Delhi NCR, India")["currency"] == "INR"
        assert _region_for_location("Remote (US Only)")["currency"] == "USD"
        assert _score_source_url("https://www.levels.fyi/t/software-engineer", "", "₹24 LPA salary") > _score_source_url(
            "https://jobschat.ai/jobs/se", "", "view jobs"
        )

    @pytest.mark.asyncio
    async def test_tavily_query_retries_once_on_timeout(self, monkeypatch):
        import httpx
        from unittest.mock import AsyncMock, MagicMock
        from app.core.market.service import _tavily_query

        monkeypatch.setattr("app.core.market.service.settings.TAVILY_API_KEY", "mock-tavily")

        ok_resp = MagicMock()
        ok_resp.status_code = 200
        ok_resp.json.return_value = {"results": [{"url": "https://www.ambitionbox.com/salaries", "title": "ML Salaries", "content": "₹25 LPA"}]}

        mock_client = MagicMock()
        mock_client.post = AsyncMock(side_effect=[httpx.ReadTimeout("timed out"), ok_resp])

        res = await _tavily_query(mock_client, "Machine Learning Engineer Bengaluru")
        assert mock_client.post.call_count == 2
        assert len(res) == 1 and res[0]["url"] == "https://www.ambitionbox.com/salaries"

    @pytest.mark.asyncio
    async def test_get_live_context_skips_bot_blocked_scrapes(self, monkeypatch):
        monkeypatch.setattr("app.core.market.service.settings.TAVILY_API_KEY", "mock-tavily")
        scraped_urls = []

        async def fake_tavily(client, q):
            return [
                {"url": "https://www.linkedin.com/jobs/view/123", "title": "LinkedIn Job", "content": "Python ML job"},
                {"url": "https://www.builtin.com/jobs/ml", "title": "BuiltIn ML", "content": "Short snippet"},
            ]

        async def fake_scrape(client, url):
            scraped_urls.append(url)
            return "Scraped BuiltIn content with PyTorch and Kubernetes"

        with (
            patch("app.core.market.service._tavily_query", side_effect=fake_tavily),
            patch("app.core.market.service._scrape_url_content", side_effect=fake_scrape),
        ):
            ctx = await get_live_context("Machine Learning Engineer", "Remote (India Only)", seniority="mid")

        assert "https://www.linkedin.com/jobs/view/123" not in scraped_urls
        assert "https://www.builtin.com/jobs/ml" in scraped_urls
        assert "Scraped BuiltIn content" in ctx

    @pytest.mark.asyncio
    async def test_market_intelligence_populates_grounded_tactics_and_signals_when_llm_omits_them(self):
        fake_context = (
            "SOURCE: https://www.ambitionbox.com/ml\nTITLE: ML Engineer\n"
            "CONTENT: Mid-level Machine Learning Engineer in Bengaluru earns ₹24L - ₹38L per annum. Skills: Python, PyTorch.\n\n"
            "--- LIVE SEARCH RESULT ---\n\n"
            "SOURCE: https://www.builtin.com/ml\nTITLE: ML Roles\n"
            "CONTENT: Flipkart hiring ML Engineer with Python, PyTorch, RAG, Kubernetes.\n"
        )
        llm_mock = {
            "salary_range": {"min": 2400000, "max": 3800000, "currency": "INR", "formatted": "₹24.0L – ₹38.0L per annum"},
            "market_trend": "High demand",
            "hiring_volume": "50+ open roles",
            "top_skills_freq": [{"skill": "Python", "frequency": 100}, {"skill": "PyTorch", "frequency": 100}],
            "hiring_companies": [{"name": "Flipkart", "hiring_volume": "ML platform team"}],
            "summary": "Strong ML hiring in Bengaluru with ₹24L–₹38L bands.",
            "negotiation_tactics": None,
            "emerging_signals": [],
        }
        with (
            patch("app.core.market.service.get_live_context", return_value=fake_context),
            patch("app.core.market.service._llm_summary", return_value=llm_mock),
        ):
            out = await get_market_intelligence("Machine Learning Engineer", "Bengaluru, India", seniority="Mid")

        assert out["negotiation_tactics"] is not None
        assert "24.0L" in out["negotiation_tactics"]["base_salary_leverage"]
        assert "CTC" in out["negotiation_tactics"]["equity_and_bonuses"]
        assert len(out["emerging_signals"]) >= 2
        assert all(sig["growth_factor"] is None for sig in out["emerging_signals"])
        assert all(sig["domain"] in ("Python", "PyTorch", "RAG", "Kubernetes") for sig in out["emerging_signals"])

    def test_extract_and_verify_returns_at_least_10_companies_when_present(self):
        fake_context = (
            "SOURCE: https://www.ambitionbox.com/jobs\nTITLE: Companies hiring SE\n"
            "CONTENT: Active hiring across Google, Microsoft, Amazon, Flipkart, Swiggy, Razorpay, "
            "Uber, Adobe, Atlassian, PhonePe, Zomato, and Cred in Bengaluru.\n"
        )
        metrics = extract_metrics_deterministic(fake_context, "Software Engineer", "Bengaluru, India", seniority="mid")
        names = [c["name"] for c in metrics["hiring_companies"]]
        assert len(names) >= 10
        assert len(names) <= 12
        for expected in ("Google", "Microsoft", "Amazon", "Flipkart", "Swiggy", "Razorpay"):
            assert expected in names
