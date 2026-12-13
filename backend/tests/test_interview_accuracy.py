"""
Regression tests for curated 100 famous companies, 6-question fresher interview prompts,
per-turn accuracy evaluation, candidate memory, and proportional/blended scoring.
"""

import pytest
from app.core.interview.constants import (
    CODING_PROBLEM_ARCHETYPES,
    COMPANY_CULTURAL_PRINCIPLES,
    COMPANY_PROFILES,
    COMPANY_PROFILE_BY_NAME,
    CORE_CS_QUESTION_TOPICS,
    INTERVIEW_MODES,
    get_role_category,
)
from app.core.interview.evaluator import _build_evaluator_user_prompt, _rule_based_evaluation
from app.core.interview.feedback import (
    build_structured_feedback_prompt,
    combine_final_score,
    parse_feedback_report,
    reconcile_scorecard_with_evidence,
    render_feedback_markdown,
    verdict_from_score,
)
from app.core.interview.guardrails import (
    looks_like_hypothetical_design,
    looks_like_premature_goodbye,
    strip_markdown,
    validate_clean_spoken_turn,
)
from app.core.interview.llm import (
    _extra_body_for_model,
    _get_openai_client,
    _is_rate_limit_error,
    _is_retryable_model_error,
)
from app.core.interview.memory import reset_profile, update_candidate_profile
from app.core.interview.prompts import (
    _build_interview_system_prompt,
    build_challenge_brief_prompt,
    build_conclusion_prompt,
    get_company_domain_context,
    get_interview_phase_spec,
    select_session_topics,
)
from app.core.interview.schemas import AnswerEvaluation, ProblemCard
from app.core.interview.websocket_manager import _record_phase_evaluation


class TestCuratedCompaniesAndModes:
    def test_exactly_100_unique_famous_companies_with_domains(self):
        assert len(COMPANY_PROFILES) == 100
        names = [c["name"] for c in COMPANY_PROFILES]
        assert len(set(names)) == 100
        assert len(COMPANY_PROFILE_BY_NAME) == 100

        for company in COMPANY_PROFILES:
            assert company["active"] is True
            assert isinstance(company.get("domain"), str) and len(company["domain"].strip()) >= 3
            assert isinstance(company.get("tier"), str) and len(company["tier"].strip()) >= 2
            assert isinstance(company.get("interviewStyle"), str) and len(company["interviewStyle"].strip()) >= 10

        for must_have in ("google", "amazon", "openai", "anthropic", "nvidia", "razorpay", "zerodha", "flipkart", "crowdstrike", "tcs"):
            assert must_have in COMPANY_PROFILE_BY_NAME

        assert "Google" in COMPANY_CULTURAL_PRINCIPLES
        assert "Amazon" in COMPANY_CULTURAL_PRINCIPLES

    def test_only_full_mock_mode_exists(self):
        assert set(INTERVIEW_MODES.keys()) == {"full_mock"}
        assert "quick_drill" not in INTERVIEW_MODES
        assert "topic_drill" not in INTERVIEW_MODES
        assert INTERVIEW_MODES["full_mock"]["default_questions"] == 6

    def test_role_category_classification(self):
        assert get_role_category("Machine Learning Engineer") == "data_ai"
        assert get_role_category("DevOps Engineer") == "infra_cloud"
        assert get_role_category("Cybersecurity Analyst") == "security"
        assert get_role_category("Product Manager") == "product_design"
        assert get_role_category("Backend Developer") == "swe"


class TestPromptCalibration:
    def test_company_domain_context_uses_domain_and_style(self):
        razorpay = COMPANY_PROFILE_BY_NAME["razorpay"]
        ctx = get_company_domain_context("Razorpay")
        assert "Razorpay" in ctx
        assert razorpay["domain"] in ctx
        assert razorpay["interviewStyle"] in ctx

    def test_universal_6_question_fresher_flow(self):
        # All roles share Q1 Intro -> Q2 Core CS -> Q3 LeetCode Coding -> Q4 Resume Project -> Q5 Domain Design -> Q6 Company Domain
        for role_name in ("Backend Developer", "Machine Learning Engineer", "DevOps Engineer", "Product Manager"):
            q1 = get_interview_phase_spec(question_num=1, total_questions=6, role=role_name, company="OpenAI")
            q2 = get_interview_phase_spec(question_num=2, total_questions=6, role=role_name, company="OpenAI")
            q3 = get_interview_phase_spec(question_num=3, total_questions=6, role=role_name, company="OpenAI")
            q4 = get_interview_phase_spec(question_num=4, total_questions=6, role=role_name, company="OpenAI")
            q5 = get_interview_phase_spec(question_num=5, total_questions=6, role=role_name, company="OpenAI")
            q6 = get_interview_phase_spec(question_num=6, total_questions=6, role=role_name, company="OpenAI")

            assert "Introduction" in q1["phase_title"] and q1["requires_code"] is False
            assert "Core CS" in q2["phase_title"] and q2["requires_code"] is False
            assert q3["requires_brief_card"] is True and q3["requires_code"] is True
            assert "Resume Project" in q4["phase_title"] and q4["requires_code"] is False
            assert "Domain" in q5["phase_title"] and q5["requires_code"] is False
            assert "OpenAI" in q6["phase_title"] and q6["requires_code"] is False

        # Only Q5 adapts lightweight domain design by role while keeping structure fresher-friendly
        swe_q5 = get_interview_phase_spec(question_num=5, total_questions=6, role="Backend Developer", company="Stripe")
        ml_q5 = get_interview_phase_spec(question_num=5, total_questions=6, role="Machine Learning Engineer", company="Stripe")
        assert swe_q5["concept_guidance"] != ml_q5["concept_guidance"]

    def test_q2_q3_diversity_banks_and_anti_repetition(self):
        assert len(CORE_CS_QUESTION_TOPICS) >= 25
        assert len({t["id"] for t in CORE_CS_QUESTION_TOPICS}) == len(CORE_CS_QUESTION_TOPICS)
        assert len(CODING_PROBLEM_ARCHETYPES) >= 24
        assert len({c["id"] for c in CODING_PROBLEM_ARCHETYPES}) == len(CODING_PROBLEM_ARCHETYPES)

        # Excluding previously seen eligible topic/archetype IDs forces selection of remaining fresh items
        eligible_cs = [t for t in CORE_CS_QUESTION_TOPICS if not t.get("prefer_categories")]
        eligible_coding = [c for c in CODING_PROBLEM_ARCHETYPES if not c.get("prefer_categories")]
        seen_ids = [t["id"] for t in eligible_cs[:-1]] + [c["id"] for c in eligible_coding[:-1]]
        picked = select_session_topics(
            role="Software Engineer",
            recent_q2_questions=["What is the difference between a primary key and foreign key?"],
            recent_q3_titles=["Find Unique Elements"],
            recent_topic_ids=seen_ids,
        )
        assert picked["q2_topic"]["id"] == eligible_cs[-1]["id"]
        assert picked["q3_archetype"]["id"] == eligible_coding[-1]["id"]

        q2_spec = get_interview_phase_spec(
            question_num=2,
            total_questions=6,
            role="Software Engineer",
            company="OpenAI",
            q2_topic=picked["q2_topic"],
            avoid_q2=picked["avoid_q2"],
        )
        assert picked["q2_topic"]["topic"] in q2_spec["concept_guidance"]
        assert "DO NOT ask about or repeat" in q2_spec["concept_guidance"]

        q3_spec = get_interview_phase_spec(
            question_num=3,
            total_questions=6,
            role="Software Engineer",
            company="OpenAI",
            q3_archetype=picked["q3_archetype"],
        )
        brief_prompt = build_challenge_brief_prompt(
            role="Software Engineer",
            company="OpenAI",
            requires_code=True,
            phase_spec=q3_spec,
            avoid_titles=["Find Unique Elements"],
        )
        assert picked["q3_archetype"]["pattern"] in brief_prompt
        assert "Find Unique Elements" in brief_prompt

    def test_feedback_prompt_uses_concise_schema(self):
        prompt = build_structured_feedback_prompt("Software Engineer", "Stripe", total_questions=6)
        assert "1-2 concise fresher-friendly sentences" in prompt
        assert "Max 3 concise strengths" in prompt


class TestEvaluationMemoryAndScoring:
    def test_answer_evaluation_reconciles_score_verdict_and_error_helpers(self):
        # Prevents raw 0-100 weak scores (e.g., 5 -> 5*20 = 100 -> 49) from inflating non-answers
        weak_ev = AnswerEvaluation.from_raw({"score": 5, "verdict": "weak", "next_action": "hint"})
        assert weak_ev.verdict == "weak"
        assert weak_ev.score == 5.0

        frac_ev = AnswerEvaluation.from_raw({"score": "2/10", "verdict": "weak", "next_action": "hint"})
        assert frac_ev.score == 20.0

        strong_ev = AnswerEvaluation.from_raw({"score": 40, "verdict": "strong", "next_action": "followup", "follow_up_prompt": "How does sharding behave?"})
        assert strong_ev.verdict == "strong"
        assert strong_ev.score >= 75.0
        assert strong_ev.next_action == "followup"

        card = ProblemCard.from_raw({
            "problem_title": "Design Rate Limiter",
            "problem_statement": "Implement a token bucket limiter.",
            "constraints": ["O(1) time per check"],
            "starter_code": "class RateLimiter:\n    pass",
            "starter_language": "python",
        })
        assert card is not None
        assert card.title == "Design Rate Limiter"
        assert card.starter_language == "python"

        assert _extra_body_for_model("groq", "openai/gpt-oss-120b") == {"reasoning_effort": "low"}
        assert _extra_body_for_model("google", "gemini-2.5-flash") is None
        assert _is_rate_limit_error(ValueError("Failed to generate JSON")) is False
        assert _is_retryable_model_error(ValueError("Error code: 400 - json_validate_failed: max completion tokens reached")) is True

    def test_get_openai_client_constructs_with_compatible_timeout(self, monkeypatch):
        monkeypatch.setattr("app.core.interview.llm._openai_clients", {})
        monkeypatch.setattr("app.core.config.settings.GROQ_API_KEY", "test-groq-key")
        monkeypatch.setattr("app.core.config.settings.GOOGLE_API_KEY", "test-google-key")

        groq_client = _get_openai_client("groq")
        google_client = _get_openai_client("google")
        assert groq_client is _get_openai_client("groq")
        assert google_client is _get_openai_client("gemini")
        assert groq_client.timeout is not None
        assert google_client.timeout is not None
    def test_rule_based_evaluation_penalizes_stub_skip_and_blank(self):
        for bad in ("", "   ", "Anil", "My name is Rahul", "def solution(): pass", "# Write your solution code here\ndef solution():\n    pass", "i dont know skip"):
            ev = _rule_based_evaluation("Introduce yourself, background, and favorite technical skills.", bad)
            assert ev.score <= 15.0
            assert ev.hint_needed is True
            assert ev.next_action == "hint"

    def test_rule_based_evaluation_rewards_reasoned_technical_answer(self):
        good = _rule_based_evaluation(
            "Explain indexing trade-offs",
            "A B-Tree index reduces O(n) full table scans to O(log n) lookups by maintaining sorted keys, "
            "trading extra write latency and storage overhead for faster read throughput.",
        )
        assert good.score >= 70.0
        assert good.hint_needed is False
        assert good.next_action == "advance"

    def test_combine_final_score_caps_incomplete_and_zero_answers(self):
        assert combine_final_score(report_score=90.0, phase_scores=[], answered_count=0, total_questions=6) == 0.0
        assert combine_final_score(report_score=None, phase_scores=[], answered_count=1, total_questions=6) == 0.0
        low_single = combine_final_score(report_score=5.0, phase_scores=[5.0], answered_count=1, total_questions=6)
        assert low_single == 5.0
        capped = combine_final_score(report_score=95.0, phase_scores=[90.0, 90.0], answered_count=2, total_questions=6)
        assert capped <= round(100.0 * (2 / 6), 1)
        blended = combine_final_score(report_score=80.0, phase_scores=[60.0, 60.0], answered_count=6, total_questions=6)
        assert blended == 70.0
        assert verdict_from_score(40.0, is_incomplete=True) == "Incomplete"
        assert verdict_from_score(40.0, is_incomplete=False) == "No Hire"

    def test_reconcile_scorecard_marks_unreached_categories_not_assessed(self):
        parsed = parse_feedback_report({
            "overall_score": 5.0,
            "hiring_verdict": "No Hire",
            "executive_summary": "Candidate gave only a name on Q1 before ending early.",
            "category_scores": {
                "technical_depth": 40.0,
                "problem_solving": 45.0,
                "communication": 50.0,
                "culture_fit": 45.0,
            },
            "strengths": ["Completed intro round"],
            "improvements": ["Provide full introduction"],
            "advice": ["Prepare a 60-second intro"],
            "question_reviews": [
                {"question_number": 1, "question": "Introduce yourself", "score": 49.0, "candidate_takeaway": "Name only."},
                {"question_number": 2, "question": "Core CS", "score": 40.0, "candidate_takeaway": "Not asked."},
            ],
        })
        assert parsed is not None
        reconciled = reconcile_scorecard_with_evidence(
            parsed,
            answered_phases=[1],
            phase_evaluations=[{"phase": 1, "phase_title": "Phase 1: Warm Introduction", "score": 5.0, "strong_areas": []}],
            final_score=5.0,
            total_questions=6,
        )
        assert reconciled.hiring_verdict == "Incomplete"
        assert reconciled.category_scores["technical_depth"] is None
        assert reconciled.category_scores["problem_solving"] is None
        assert reconciled.category_scores["culture_fit"] is None
        assert reconciled.category_scores["communication"] <= 10.0
        assert reconciled.strengths == []
        assert len(reconciled.question_reviews) == 1
        assert reconciled.question_reviews[0].score == 5.0
        md = render_feedback_markdown(reconciled)
        assert "Not Assessed" in md
        assert "Clear communication and structured answers" not in md

    def test_retry_evaluation_blends_phase_score_and_updates_memory(self):
        session_data = {}
        profile = reset_profile()
        ev1 = AnswerEvaluation(
            score=35.0,
            verdict="weak",
            hint_needed=True,
            next_action="hint",
            weak_areas=["cache eviction order"],
            strong_areas=[],
        )
        _record_phase_evaluation(session_data, 2, "Core Coding", "Design LRU", ev1, is_retry=False)
        profile = update_candidate_profile(profile, ev1)
        assert len(session_data["phase_scores"]) == 1
        assert session_data["phase_scores"][0].score == 35.0
        assert "cache eviction order" in profile.weak_areas

        ev2 = AnswerEvaluation(
            score=80.0,
            verdict="strong",
            hint_needed=False,
            next_action="advance",
            weak_areas=[],
            strong_areas=["doubly linked list + hashmap"],
        )
        _record_phase_evaluation(session_data, 2, "Core Coding", "Design LRU", ev2, is_retry=True)
        profile = update_candidate_profile(profile, ev2)
        assert len(session_data["phase_scores"]) == 1
        assert session_data["phase_scores"][0].score == 62.0
        assert "doubly linked list + hashmap" in profile.strong_areas

    def test_strip_markdown_removes_tts_artifacts(self):
        cleaned = strip_markdown("- Think about **O(n)** using `hashmap` and *arrays*.")
        assert "**" not in cleaned
        assert "*" not in cleaned
        assert "`" not in cleaned
        assert not cleaned.startswith("-")


class _FakeDelta:
    def __init__(self, content: str):
        self.content = content


class _FakeChoice:
    def __init__(self, content: str, is_stream: bool = False):
        if is_stream:
            self.delta = _FakeDelta(content)
        else:
            self.message = _FakeDelta(content)


class _FakeChunk:
    def __init__(self, content: str, is_stream: bool = False):
        self.choices = [_FakeChoice(content, is_stream=is_stream)]


class _FakeAsyncStream:
    def __init__(self, parts: list[str]):
        self._parts = parts
        self._idx = 0

    def __aiter__(self):
        return self

    async def __anext__(self):
        if self._idx >= len(self._parts):
            raise StopAsyncIteration
        part = self._parts[self._idx]
        self._idx += 1
        return _FakeChunk(part, is_stream=True)


class _FakeCompletions:
    def __init__(self, stream_parts_fn, json_response_fn):
        self._stream_parts_fn = stream_parts_fn
        self._json_response_fn = json_response_fn

    async def create(self, **kwargs):
        if kwargs.get("stream"):
            return _FakeAsyncStream(self._stream_parts_fn(kwargs))
        return _FakeChunk(self._json_response_fn(kwargs), is_stream=False)


class _FakeChat:
    def __init__(self, stream_parts_fn, json_response_fn):
        self.completions = _FakeCompletions(stream_parts_fn, json_response_fn)


class _FakeOpenAIClient:
    def __init__(self, stream_parts_fn, json_response_fn):
        self.chat = _FakeChat(stream_parts_fn, json_response_fn)


class TestInterviewWebSocketIntegration:
    def _setup_ws_env(
        self,
        monkeypatch,
        tts_calls=None,
        tts_delay=0.0,
        eval_response_fn=None,
        feedback_response_fn=None,
        stream_override_fn=None,
        stream_calls=None,
    ):
        import asyncio
        import json as _json
        from app.core import rate_limit

        monkeypatch.setenv("TESTING", "true")
        monkeypatch.setattr("app.core.config.settings.GROQ_API_KEY", "test-groq-key")
        monkeypatch.setattr("app.core.config.settings.GOOGLE_API_KEY", "")
        monkeypatch.setattr("app.core.rate_limit.redis_client", None)
        rate_limit.reset_in_memory_fallbacks()

        turn_counter = {"q": 0}

        def stream_parts_fn(kwargs):
            if stream_calls is not None:
                stream_calls.append(kwargs)
            if stream_override_fn is not None:
                override = stream_override_fn(kwargs)
                if override is not None:
                    return override
            sys_msg = kwargs["messages"][0]["content"]
            if "FINAL WRAP-UP" in sys_msg:
                return ["Thank you for your time today. ", "Assembling your scorecard now."]
            if "clarifying constraints" in sys_msg.lower():
                return ["Good direction — ", "per-user window keys fit cleanly. Go ahead and code it up."]
            turn_counter["q"] += 1
            return [
                f"Welcome! Question {turn_counter['q']}: ",
                "Explain how you would design this reliable distributed service?",
            ]

        def json_response_fn(kwargs):
            sys_msg = kwargs["messages"][0]["content"]
            if "Hiring Committee" in sys_msg:
                if feedback_response_fn is not None:
                    return _json.dumps(feedback_response_fn(kwargs))
                return _json.dumps({
                    "overall_score": 82.0,
                    "hiring_verdict": "Hire",
                    "executive_summary": "Solid distributed systems reasoning across completed rounds.",
                    "category_scores": {
                        "technical_depth": 84.0,
                        "problem_solving": 80.0,
                        "communication": 85.0,
                        "culture_fit": 80.0,
                    },
                    "strengths": ["Clear trade-off breakdown"],
                    "improvements": ["Add concrete latency SLAs"],
                    "advice": ["Practice capacity estimation drills"],
                    "question_reviews": [
                        {
                            "question_number": 1,
                            "question": "Distributed service design",
                            "score": 82.0,
                            "candidate_takeaway": "Good clarity on core components.",
                            "gold_standard_answer": "Include idempotency keys, partitioning, and health probes.",
                        }
                    ],
                })
            if '"spoken_intro"' in sys_msg and '"problem_title"' in sys_msg:
                return _json.dumps({
                    "spoken_intro": "Let's solve a practical rate-limiting problem next.",
                    "problem_title": "Design Token Bucket Limiter",
                    "problem_statement": "Implement an in-memory per-user token bucket rate limiter.",
                    "example": "allow('u1', ts=1.0) -> True",
                    "constraints": ["O(1) time per check", "Thread-safe refill logic"],
                    "starter_code": "class TokenBucket:\n    def allow(self, user_id: str) -> bool:\n        pass",
                    "starter_language": "python",
                })
            if eval_response_fn is not None:
                return _json.dumps(eval_response_fn(kwargs))
            return _json.dumps({
                "score": 80,
                "verdict": "strong",
                "off_topic": False,
                "hint_needed": False,
                "next_action": "advance",
                "weak_areas": [],
                "strong_areas": ["system clarity"],
                "follow_up_prompt": "",
            })

        fake_client = _FakeOpenAIClient(stream_parts_fn, json_response_fn)
        monkeypatch.setattr("app.core.interview.llm._get_openai_client", lambda provider="groq": fake_client)
        monkeypatch.setattr("app.core.interview.evaluator._get_openai_client", lambda provider="groq": fake_client)

        async def fake_tts(text, voice="en-US-AndrewNeural"):
            if tts_calls is not None:
                tts_calls.append(text)
            if tts_delay:
                await asyncio.sleep(tts_delay)
            return {"audio": "ZmFrZS1tcDMtYXVkaW8=", "voice": voice, "format": "mp3"}

        monkeypatch.setattr("app.core.voice.voice_engine.generate_audio_base64", fake_tts)

    def _register_user(self, client):
        import uuid
        email = f"ws-user-{uuid.uuid4().hex[:8]}@example.com"
        res = client.post("/auth/register", json={
            "name": "WS Candidate",
            "email": email,
            "password": "Password123!",
        })
        assert res.status_code == 200
        data = res.json()
        return data["access_token"], data["refresh_token"]

    def test_ws_rejects_missing_and_refresh_tokens(self, monkeypatch):
        import uuid
        from fastapi.testclient import TestClient
        from app.main import app

        self._setup_ws_env(monkeypatch)
        client = TestClient(app)
        _, refresh_token = self._register_user(client)

        from starlette.websockets import WebSocketDisconnect

        with pytest.raises((WebSocketDisconnect, Exception)):
            with client.websocket_connect(f"/interview/ws/{uuid.uuid4()}") as ws:
                ws.send_json({"type": "not_auth"})
                frame = ws.receive_json()
                assert frame["type"] == "error"
                ws.receive_json()

        with pytest.raises((WebSocketDisconnect, Exception)):
            with client.websocket_connect(
                f"/interview/ws/{uuid.uuid4()}",
                subprotocols=["access_token", refresh_token],
            ) as ws:
                frame = ws.receive_json()
                assert frame["type"] == "error"
                ws.receive_json()

    def test_ws_ignores_post_auth_tts_pref_and_enforces_non_blocking_tts(self, monkeypatch):
        import uuid
        import time
        from fastapi.testclient import TestClient
        from app.main import app

        tts_calls: list[str] = []
        self._setup_ws_env(monkeypatch, tts_calls=tts_calls, tts_delay=0.25)
        client = TestClient(app)
        access_token, _ = self._register_user(client)
        headers = {"Authorization": f"Bearer {access_token}"}
        sid = str(uuid.uuid4())

        t0 = time.monotonic()
        with client.websocket_connect(
            f"/interview/ws/{sid}?company=Stripe&role=Backend%20Developer&tts_enabled=true",
            subprotocols=["access_token", access_token],
        ) as ws:
            conn = ws.receive_json()
            assert conn["role"] == "system"

            frames = []
            while True:
                msg = ws.receive_json()
                frames.append(msg)
                if msg.get("role") == "interviewer" and msg.get("type") == "question":
                    break
            elapsed = time.monotonic() - t0
            assert elapsed < 0.2, "Question delivery must not block on Edge-TTS synthesis"

            # Control frames sent after open must never trigger Q2 or enter DB
            ws.send_json({"type": "auth", "token": access_token})
            ws.send_json({"type": "tts_preference", "enabled": False})
            ws.send_text("__ping__")
            pong = ws.receive_text()
            assert pong == "__pong__"

        details = client.get(f"/interview/{sid}", headers=headers).json()
        assert details["company_name"] == "Stripe"
        assert len(details["chat_history"]) == 1
        assert all(access_token not in str(m) for m in details["chat_history"])

    def test_ws_minimum_engagement_quota_and_session_resume(self, monkeypatch):
        import uuid
        from fastapi.testclient import TestClient
        from app.core import rate_limit
        from app.main import app

        tts_calls: list[str] = []
        self._setup_ws_env(monkeypatch, tts_calls=tts_calls)
        monkeypatch.setattr("app.core.config.settings.DEBUG", False)
        monkeypatch.setitem(rate_limit.DAILY_LIMITS, "interview", 1)
        monkeypatch.setitem(rate_limit.GAP_BLOCK_DAYS, "interview", 5)

        client = TestClient(app)
        access_token, _ = self._register_user(client)
        headers = {"Authorization": f"Bearer {access_token}"}
        sid = str(uuid.uuid4())

        # 1. Start session with tts_enabled=false and disconnect BEFORE answering Q1 -> no quota charge
        with client.websocket_connect(
            f"/interview/ws/{sid}?company=Google&role=Backend%20Developer&role_level=mid&tts_enabled=false",
            subprotocols=["access_token", access_token],
        ) as ws:
            _ = ws.receive_json()  # connected
            while True:
                msg = ws.receive_json()
                if msg.get("type") == "question":
                    assert msg["question_number"] == 1
                    break

        stats_before = client.get("/user/stats", headers=headers).json()
        assert stats_before["usageToday"]["interview"] == 0
        assert "interview" not in stats_before["gapBlocks"]
        assert tts_calls == []

        # 2. Reconnect to same session -> resumes cleanly via session_resume, then submit answer #1
        with client.websocket_connect(
            f"/interview/ws/{sid}?company=Google&role=Backend%20Developer&role_level=mid&tts_enabled=false",
            subprotocols=["access_token", access_token],
        ) as ws:
            _ = ws.receive_json()  # connected
            resume = ws.receive_json()
            assert resume["type"] == "session_resume"
            assert resume["question_number"] == 1
            assert len(resume["messages"]) == 1

            ws.send_text("I partition state by tenant key, add idempotent writes, and monitor p99 latency.")
            while True:
                msg = ws.receive_json()
                if msg.get("role") == "interviewer" and msg.get("type") == "question":
                    assert msg["question_number"] == 2
                    break

        # Turn-1 bounce does not lock the candidate out yet (minimum engagement threshold is >=2 turns)
        stats_after_1 = client.get("/user/stats", headers=headers).json()
        assert stats_after_1["usageToday"]["interview"] == 0
        assert "interview" not in stats_after_1["gapBlocks"]

        # 3. Third reconnect resumes at Q2 cleanly, answers Q2 (>=2 turns charges quota), and concludes with scorecard
        with client.websocket_connect(
            f"/interview/ws/{sid}?tts_enabled=false",
            subprotocols=["access_token", access_token],
        ) as ws:
            _ = ws.receive_json()
            resume2 = ws.receive_json()
            assert resume2["type"] == "session_resume"
            assert resume2["question_number"] == 2
            assert len(resume2["messages"]) == 3  # Q1 + A1 + Q2 (no session_meta)

            ws.send_text("B-Tree indexes keep sorted keys for O(log n) lookups while adding write amplification.")
            while True:
                msg = ws.receive_json()
                if msg.get("role") == "interviewer" and msg.get("type") == "question":
                    assert msg["question_number"] == 3
                    assert msg["requires_code"] is True
                    assert msg["problem_card"]["title"] == "Design Token Bucket Limiter"
                    break

            ws.send_json({"action": "conclude_early"})
            got_feedback = False
            while True:
                msg = ws.receive_json()
                if msg.get("type") == "feedback":
                    got_feedback = True
                    assert msg["scorecard"]["overall_score"] > 0
                if msg.get("role") == "system" and msg.get("content") == "Interview Completed.":
                    break
            assert got_feedback is True

        stats_after = client.get("/user/stats", headers=headers).json()
        assert stats_after["usageToday"]["interview"] == 1
        assert stats_after["gapBlocks"].get("interview", 0) > 4 * 86400

        final_details = client.get(f"/interview/{sid}", headers=headers).json()
        assert final_details["status"] == "completed"
        assert final_details["company_name"] == "Google"
        assert final_details["role_level"] == "fresher"
        assert final_details["scorecard"] is not None

    def test_ws_minimal_q1_conclude_early_marks_unassessed_and_skips_quota(self, monkeypatch):
        import uuid
        from fastapi.testclient import TestClient
        from app.core import rate_limit
        from app.main import app

        def minimal_eval(_kwargs):
            return {
                "score": 5,
                "verdict": "weak",
                "off_topic": False,
                "hint_needed": True,
                "next_action": "hint",
                "weak_areas": ["name-only response"],
                "strong_areas": [],
                "follow_up_prompt": "Could you share your education, background, and technical skills?",
            }

        def minimal_feedback(_kwargs):
            return {
                "overall_score": 5.0,
                "hiring_verdict": "No Hire",
                "executive_summary": "Candidate gave only a name on Q1 before ending early.",
                "category_scores": {
                    "technical_depth": 40.0,
                    "problem_solving": 45.0,
                    "communication": 50.0,
                    "culture_fit": 45.0,
                },
                "strengths": ["Completed session"],
                "improvements": ["Provide full self-introduction"],
                "advice": ["Prepare an introduction covering background and skills"],
                "question_reviews": [
                    {
                        "question_number": 1,
                        "question": "Introduce yourself, background, and favorite technical skills.",
                        "score": 49.0,
                        "candidate_takeaway": "Answered with only a name.",
                        "gold_standard_answer": "Share education, projects, and 2-3 core skills.",
                    }
                ],
            }

        self._setup_ws_env(monkeypatch, eval_response_fn=minimal_eval, feedback_response_fn=minimal_feedback)
        monkeypatch.setattr("app.core.config.settings.DEBUG", False)
        monkeypatch.setitem(rate_limit.DAILY_LIMITS, "interview", 1)
        monkeypatch.setitem(rate_limit.GAP_BLOCK_DAYS, "interview", 5)

        client = TestClient(app)
        access_token, _ = self._register_user(client)
        headers = {"Authorization": f"Bearer {access_token}"}
        sid = str(uuid.uuid4())

        with client.websocket_connect(
            f"/interview/ws/{sid}?company=Google&role=Software%20Engineer&tts_enabled=false",
            subprotocols=["access_token", access_token],
        ) as ws:
            _ = ws.receive_json()  # connected
            while True:
                msg = ws.receive_json()
                if msg.get("role") == "interviewer" and msg.get("type") == "question":
                    assert msg["question_number"] == 1
                    break

            # Candidate types only their name on Q1
            ws.send_text("Anil")
            while True:
                msg = ws.receive_json()
                if msg.get("role") == "interviewer" and msg.get("type") == "question":
                    assert msg["question_number"] == 1
                    assert msg.get("is_follow_up") is True
                    break

            # Conclude immediately after Q1 minimal turn
            ws.send_json({"action": "conclude_early"})
            feedback_frame = None
            while True:
                msg = ws.receive_json()
                if msg.get("type") == "feedback":
                    feedback_frame = msg
                if msg.get("role") == "system" and msg.get("content") == "Interview Completed.":
                    break

        assert feedback_frame is not None
        sc = feedback_frame["scorecard"]
        assert sc["overall_score"] <= 15.0
        assert sc["hiring_verdict"] == "Incomplete"
        assert sc["category_scores"]["technical_depth"] is None
        assert sc["category_scores"]["problem_solving"] is None
        assert sc["category_scores"]["culture_fit"] is None
        assert sc["category_scores"]["communication"] <= 10.0

        # 1-turn minimal exit must not trigger the 5-day interview quota lockout
        stats_after = client.get("/user/stats", headers=headers).json()
        assert stats_after["usageToday"]["interview"] == 0
        assert "interview" not in stats_after["gapBlocks"]

    def test_ws_strong_followup_problem_card_and_coding_clarification(self, monkeypatch):
        import uuid
        from fastapi.testclient import TestClient
        from app.main import app

        tts_calls: list[str] = []
        eval_calls = {"n": 0}

        def custom_eval(_kwargs):
            eval_calls["n"] += 1
            if eval_calls["n"] == 1:
                return {
                    "score": 88,
                    "verdict": "strong",
                    "off_topic": False,
                    "hint_needed": False,
                    "next_action": "followup",
                    "weak_areas": [],
                    "strong_areas": ["mutex granularity"],
                    "follow_up_prompt": "How does lock contention behave under heavy concurrent reads?",
                }
            return {
                "score": 85,
                "verdict": "strong",
                "off_topic": False,
                "hint_needed": False,
                "next_action": "advance",
                "weak_areas": [],
                "strong_areas": ["rwlock optimization"],
                "follow_up_prompt": "",
            }

        self._setup_ws_env(monkeypatch, tts_calls=tts_calls, eval_response_fn=custom_eval)
        client = TestClient(app)
        access_token, _ = self._register_user(client)
        sid = str(uuid.uuid4())

        with client.websocket_connect(
            f"/interview/ws/{sid}?company=Stripe&role=Backend%20Developer&tts_enabled=true",
            subprotocols=["access_token", access_token],
        ) as ws:
            _ = ws.receive_json()  # connected
            while True:
                msg = ws.receive_json()
                if msg.get("role") == "interviewer" and msg.get("type") == "question":
                    assert msg["question_number"] == 1
                    break

            # Strong answer on Q1 -> stays on Q1 with contextual drill-down follow-up
            ws.send_text("I shard locks across 16 buckets so contention drops under parallel request load.")
            while True:
                msg = ws.receive_json()
                if msg.get("role") == "interviewer" and msg.get("type") == "question":
                    assert msg["question_number"] == 1
                    assert msg.get("is_follow_up") is True
                    break

            # Answer follow-up -> advances to Q2 Core CS
            ws.send_text("Read-write locks let shared readers run concurrently while writer acquisitions stay bounded.")
            while True:
                msg = ws.receive_json()
                if msg.get("role") == "interviewer" and msg.get("type") == "question":
                    assert msg["question_number"] == 2
                    break

            # Answer Q2 -> advances to Q3 LeetCode Coding Challenge with ProblemCard & crisp spoken_intro
            tts_calls.clear()
            ws.send_text("B-Tree indexes keep sorted keys on disk pages so range scans avoid full table sequential reads.")
            while True:
                msg = ws.receive_json()
                if msg.get("role") == "interviewer" and msg.get("type") == "question":
                    assert msg["question_number"] == 3
                    assert msg["requires_code"] is True
                    assert msg["problem_card"]["title"] == "Design Token Bucket Limiter"
                    assert "class TokenBucket" in msg["problem_card"]["starter_code"]
                    break

            # Coding turn text clarification -> stays on Q3 cleanly without burning evaluation
            ws.send_text("Should rate limits apply per user key with a sliding token window?")
            while True:
                msg = ws.receive_json()
                if msg.get("role") == "interviewer" and msg.get("type") == "question":
                    assert msg["question_number"] == 3
                    assert msg.get("is_follow_up") is True
                    assert msg.get("is_clarification") is True
                    assert msg["requires_code"] is True
                    break

        # TTS spoke short conversational intro rather than raw starter code stub
        assert all("class TokenBucket" not in t for t in tts_calls)

        # Reconnect preserves active ProblemCard on session_resume
        with client.websocket_connect(
            f"/interview/ws/{sid}?tts_enabled=false",
            subprotocols=["access_token", access_token],
        ) as ws:
            _ = ws.receive_json()
            resume = ws.receive_json()
            assert resume["type"] == "session_resume"
            assert resume["question_number"] == 3
            assert resume["requires_code"] is True
            assert resume["problem_card"]["title"] == "Design Token Bucket Limiter"

    def test_load_initial_interview_data_prefers_resume_name_over_account_name(self, monkeypatch):
        import uuid
        from datetime import datetime, timedelta, timezone
        from app.core import database
        from app.core.interview.websocket_manager import load_initial_interview_data
        from app.models.models import Resume, User

        db = database.SessionLocal()
        try:
            uid = str(uuid.uuid4())
            user = User(id=uid, email=f"anil-{uid[:8]}@example.com", name="Anil Pradhan", hashed_pw=None)
            db.add(user)
            db.commit()

            # 1. No resume yet -> falls back to logged-in account name
            _, _, _, name_no_resume, _, _ = load_initial_interview_data(
                str(uuid.uuid4()), uid, "Anil Pradhan", "Software Engineer"
            )
            assert name_no_resume == "Anil Pradhan"

            # 2. Legacy uploaded resume missing candidate_name in parsed_content -> extracts from raw_text
            t0 = datetime.now(timezone.utc)
            legacy_resume = Resume(
                id=str(uuid.uuid4()),
                user_id=uid,
                filename="friend_legacy.pdf",
                parsed_content={"technical_skills": ["Python", "FastAPI"], "years_of_experience": 0.0},
                raw_text="Priya Nair\npriya@example.com\nProjects:\nBuilt REST APIs with FastAPI.",
                uploaded_at=t0,
            )
            db.add(legacy_resume)
            db.commit()

            _, _, _, name_legacy, summary_legacy, _ = load_initial_interview_data(
                str(uuid.uuid4()), uid, "Anil Pradhan", "Software Engineer"
            )
            assert name_legacy == "Priya Nair"
            assert "Candidate Name: Priya Nair" in (summary_legacy or "")

            # 3. Newer analyzed resume with explicit candidate_name in parsed_content -> uses parsed candidate_name
            newer_resume = Resume(
                id=str(uuid.uuid4()),
                user_id=uid,
                filename="rohit.pdf",
                parsed_content={
                    "candidate_name": "Rohit Sharma",
                    "technical_skills": ["Java", "Spring Boot"],
                    "years_of_experience": 1.0,
                },
                raw_text="Rohit Sharma\nJava Developer",
                uploaded_at=t0 + timedelta(seconds=10),
            )
            db.add(newer_resume)
            db.commit()

            _, _, _, name_parsed, summary_parsed, _ = load_initial_interview_data(
                str(uuid.uuid4()), uid, "Anil Pradhan", "Software Engineer"
            )
            assert name_parsed == "Rohit Sharma"
            assert "Candidate Name: Rohit Sharma" in (summary_parsed or "")
        finally:
            db.close()

    def test_prompts_enforce_phase_boundaries_and_conclusion_prompt(self):
        sys_prompt = _build_interview_system_prompt(
            role="Software Engineer",
            company="Dell Technologies",
            resume_summary="Built AI Career Mentor with FastAPI and Redis.",
            candidate_name="Anil",
        )
        assert "NEVER skip ahead" in sys_prompt or "strictly stay" in sys_prompt.lower()

        q1 = get_interview_phase_spec(1, 6, role="Software Engineer", company="Dell Technologies")
        q4 = get_interview_phase_spec(4, 6, role="Software Engineer", company="Dell Technologies")
        q5 = get_interview_phase_spec(5, 6, role="Software Engineer", company="Dell Technologies")
        q6 = get_interview_phase_spec(6, 6, role="Software Engineer", company="Dell Technologies")

        assert "do not" in q1["concept_guidance"].lower() or "intro" in q1["concept_guidance"].lower()
        assert "already built" in q4["concept_guidance"].lower() or "existing" in q4["concept_guidance"].lower()
        assert "do not" in q4["concept_guidance"].lower() or "never" in q4["concept_guidance"].lower()
        assert ("do not" in q5["concept_guidance"].lower() or "never" in q5["concept_guidance"].lower()) and "culture" in q5["concept_guidance"].lower()
        assert "do not say goodbye" in q6["concept_guidance"].lower() or "never conclude" in q6["concept_guidance"].lower()

        conclude = build_conclusion_prompt(candidate_name="Anil", company="Dell Technologies", role="Software Engineer")
        assert "FINAL WRAP-UP" in conclude
        assert "EXACTLY ONE QUESTION PER TURN" not in conclude
        assert "SESSION FORMAT:" not in conclude
        assert "do not ask" in conclude.lower()

    def test_guardrails_catch_premature_goodbye_and_concluding_question(self):
        assert looks_like_premature_goodbye("Thank you, we'll be in touch soon. Have a great day!") is True
        assert looks_like_premature_goodbye("What matters most when designing resilient storage APIs?") is False

        ok_goodbye, reasons = validate_clean_spoken_turn(
            "Thank you, Anil. We'll be in touch soon. Have a great day!",
            require_question=True,
        )
        assert ok_goodbye is False
        assert any("goodbye" in r.lower() or "question" in r.lower() for r in reasons)

        ok_conclude, c_reasons = validate_clean_spoken_turn(
            "Thanks for sharing! Could you explain how your database index works?",
            forbid_question=True,
        )
        assert ok_conclude is False
        assert any("question" in r.lower() for r in c_reasons)

    def test_ws_conclude_early_and_6phase_guards(self, monkeypatch):
        import uuid
        from fastapi.testclient import TestClient
        from app.main import app

        stream_calls: list[dict] = []

        def custom_stream(kwargs):
            sys_msg = kwargs["messages"][0]["content"]
            if "FINAL WRAP-UP" in sys_msg:
                return ["Thanks for wrapping up today. ", "Could you tell me about B-Trees?"]
            if "NEXT INTERVIEW TURN (6 of 6" in sys_msg:
                return ["Thank you, I appreciate your thoughtful approach. We'll be in touch soon. Have a great day!"]
            return None

        self._setup_ws_env(monkeypatch, stream_override_fn=custom_stream, stream_calls=stream_calls)
        client = TestClient(app)
        access_token, _ = self._register_user(client)

        # Case A: Candidate ends early right after Q2 question arrives -> no unanswered assistant LLM turn, no '?'
        sid_early = str(uuid.uuid4())
        with client.websocket_connect(
            f"/interview/ws/{sid_early}?company=Meta&role=Software%20Engineer&tts_enabled=false",
            subprotocols=["access_token", access_token],
        ) as ws:
            _ = ws.receive_json()
            while True:
                m = ws.receive_json()
                if m.get("type") == "question" and m["question_number"] == 1:
                    break
            ws.send_text("I am a final year CS student specializing in Python backend systems and FastAPI.")
            while True:
                m = ws.receive_json()
                if m.get("type") == "question" and m["question_number"] == 2:
                    break

            calls_before_conclude = len(stream_calls)
            ws.send_json({"action": "conclude_early"})
            concluding_msg = None
            while True:
                m = ws.receive_json()
                if m.get("type") == "concluding":
                    concluding_msg = m
                if m.get("role") == "system" and m.get("content") == "Interview Completed.":
                    break

        assert concluding_msg is not None
        assert "?" not in concluding_msg["content"]
        assert "scorecard" in concluding_msg["content"].lower() or "thank" in concluding_msg["content"].lower()
        assert len(stream_calls) == calls_before_conclude  # Zero risky LLM call on empty conclude_early

        # Case B: Full 6-phase session verifies Q4 doesn't steer into company design, Q6 blocks goodbye, and conclusion has no '?'
        stream_calls.clear()
        sid_full = str(uuid.uuid4())
        with client.websocket_connect(
            f"/interview/ws/{sid_full}?company=Dell%20Technologies&role=Software%20Engineer&tts_enabled=false",
            subprotocols=["access_token", access_token],
        ) as ws:
            _ = ws.receive_json()
            while True:
                m = ws.receive_json()
                if m.get("type") == "question":
                    assert m["question_number"] == 1
                    break

            for expected_q in (2, 3, 4, 5, 6):
                answer_payload = (
                    "def allow(user_id):\n    return True\n# O(1) time token bucket refill and check"
                    if expected_q == 4
                    else f"Structured engineering answer for round {expected_q - 1} covering design and complexity."
                )
                ws.send_text(answer_payload)
                while True:
                    m = ws.receive_json()
                    if m.get("type") == "question":
                        assert m["question_number"] == expected_q
                        if expected_q == 6:
                            # Premature goodbye from LLM must be replaced with an actual closing question ending in '?'
                            assert looks_like_premature_goodbye(m["content"]) is False
                            assert "?" in m["content"]
                        break

            # Answer Q6 -> Final wrap-up uses clean conclusion prompt with trailing user turn and emits no '?'
            ws.send_text("I focus on automated tests, input validation, and structured monitoring alerts for reliability.")
            concluding_full = None
            while True:
                m = ws.receive_json()
                if m.get("type") == "concluding":
                    concluding_full = m
                if m.get("role") == "system" and m.get("content") == "Interview Completed.":
                    break

        assert concluding_full is not None
        assert "?" not in concluding_full["content"]

        q4_call = next(c for c in stream_calls if "4 of 6" in c["messages"][0]["content"])
        assert "COMPANY CONTEXT (Dell Technologies):" not in q4_call["messages"][0]["content"]

        conclude_call = next(c for c in stream_calls if "FINAL WRAP-UP" in c["messages"][0]["content"])
        assert "EXACTLY ONE QUESTION PER TURN" not in conclude_call["messages"][0]["content"]
        assert conclude_call["messages"][-1]["role"] == "user"

    def test_prompts_and_evaluator_enforce_q4_built_project_and_q5_lld(self):
        p1_eval = _build_evaluator_user_prompt(
            phase=1,
            question="Introduce yourself",
            answer="I am Anil, 3rd year CS student who built AI Career Mentor.",
            experience_level="fresher",
        )
        assert "advance" in p1_eval.lower()
        assert "phase 4" in p1_eval.lower() or "project" in p1_eval.lower()

        q4 = get_interview_phase_spec(4, 6, role="Software Engineer", company="Dell Technologies")
        q5 = get_interview_phase_spec(5, 6, role="Software Engineer", company="Dell Technologies")
        assert "past tense" in q4["concept_guidance"].lower() or "already built" in q4["concept_guidance"].lower()
        assert "imagine" in q4["concept_guidance"].lower()
        assert "concrete" in q5["concept_guidance"].lower() and "experience fit" in q5["concept_guidance"].lower()

    def test_guardrails_catch_hypothetical_q4_design(self):
        assert looks_like_hypothetical_design(
            "Thanks, Anil. Imagine you need to design a lightweight REST API for the VisionForge AI inspection service."
        ) is True
        assert looks_like_hypothetical_design(
            "Suppose you were tasked with building an architecture from scratch for your app. How would it work?"
        ) is True
        assert looks_like_hypothetical_design(
            "In your VisionForge AI project, how did you connect the YOLO detection pipeline with FastAPI?"
        ) is False

    def test_ws_q4_blocks_hypothetical_design_and_falls_back_to_built_resume_project(self, monkeypatch):
        import uuid
        from fastapi.testclient import TestClient
        from app.core import database
        from app.main import app
        from app.models.models import Resume

        def custom_stream(kwargs):
            sys_msg = kwargs["messages"][0]["content"]
            if "NEXT INTERVIEW TURN (4 of 6" in sys_msg:
                return ["Thanks for the clear explanation. Imagine you need to design a lightweight REST API for VisionForge AI?"]
            return None

        self._setup_ws_env(monkeypatch, stream_override_fn=custom_stream)
        client = TestClient(app)
        access_token, _ = self._register_user(client)

        # Attach a resume mentioning VisionForge AI directly to this registered user
        db = database.SessionLocal()
        try:
            me_res = client.get("/auth/me", headers={"Authorization": f"Bearer {access_token}"})
            user_id = me_res.json()["id"] if me_res.status_code == 200 else None
            if not user_id:
                from app.models.models import User
                user_id = db.query(User).order_by(User.created_at.desc()).first().id
            db.add(Resume(
                id=str(uuid.uuid4()),
                user_id=user_id,
                filename="anil_resume.pdf",
                parsed_content={"candidate_name": "Anil", "technical_skills": ["Python", "FastAPI"], "years_of_experience": 0.0},
                raw_text="Anil Pradhan\nProjects:\nVisionForge AI — FastAPI + YOLO11n defect detection & OCR pipeline.\nAI Career Mentor — LangGraph coach.",
            ))
            db.commit()
        finally:
            db.close()

        sid = str(uuid.uuid4())
        with client.websocket_connect(
            f"/interview/ws/{sid}?company=Dell%20Technologies&role=Software%20Engineer&tts_enabled=false",
            subprotocols=["access_token", access_token],
        ) as ws:
            _ = ws.receive_json()
            while True:
                m = ws.receive_json()
                if m.get("type") == "question":
                    assert m["question_number"] == 1
                    break

            for expected_q in (2, 3, 4):
                ans = (
                    "def reverseList(head):\n    return head"
                    if expected_q == 4
                    else f"Structured engineering answer for round {expected_q - 1}."
                )
                ws.send_text(ans)
                while True:
                    m = ws.receive_json()
                    if m.get("type") == "question":
                        assert m["question_number"] == expected_q
                        if expected_q == 4:
                            assert looks_like_hypothetical_design(m["content"]) is False
                            assert "how did you" in m["content"].lower() or "already built" in m["content"].lower() or "visionforge ai" in m["content"].lower()
                            assert "?" in m["content"]
                        break
