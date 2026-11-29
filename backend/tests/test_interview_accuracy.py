"""
Regression tests for curated 100 famous companies, focused 2-mode interview prompts,
per-turn accuracy evaluation, candidate memory, and proportional/blended scoring.
"""

from app.core.interview.constants import (
    COMPANY_CULTURAL_PRINCIPLES,
    COMPANY_PROFILES,
    COMPANY_PROFILE_BY_NAME,
    INTERVIEW_MODES,
    TOPIC_FOCUS_OPTIONS,
    get_role_category,
)
from app.core.interview.evaluator import _rule_based_evaluation
from app.core.interview.feedback import combine_final_score, verdict_from_score
from app.core.interview.guardrails import strip_markdown
from app.core.interview.memory import reset_profile, update_candidate_profile
from app.core.interview.prompts import get_company_domain_context, get_interview_phase_spec
from app.core.interview.schemas import AnswerEvaluation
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

    def test_only_two_modes_exist_without_quick_drill(self):
        assert set(INTERVIEW_MODES.keys()) == {"full_mock", "topic_drill"}
        assert "quick_drill" not in INTERVIEW_MODES
        assert INTERVIEW_MODES["full_mock"]["default_questions"] == 6
        assert INTERVIEW_MODES["topic_drill"]["default_questions"] == 5
        assert {opt["id"] for opt in TOPIC_FOCUS_OPTIONS} == {
            "dsa",
            "system_design",
            "behavioral",
            "resume_deep_dive",
        }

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

    def test_topic_drill_not_overridden_by_behavioral_type(self):
        spec = get_interview_phase_spec(
            question_num=2,
            total_questions=5,
            mode="topic_drill",
            topic_focus="dsa",
            interview_type="behavioral",
            role="Backend Developer",
            company="Razorpay",
            role_level="fresher",
        )
        assert "Step 2" in spec["phase_title"]
        assert spec["requires_code"] is True
        assert "Razorpay" in spec["company_context"]

    def test_full_mock_calibrates_by_role_and_seniority(self):
        ml_fresher = get_interview_phase_spec(
            question_num=4,
            total_questions=6,
            mode="full_mock",
            topic_focus="",
            interview_type="technical",
            role="Machine Learning Engineer",
            company="OpenAI",
            role_level="fresher",
        )
        backend_senior = get_interview_phase_spec(
            question_num=4,
            total_questions=6,
            mode="full_mock",
            topic_focus="",
            interview_type="technical",
            role="Backend Developer",
            company="Stripe",
            role_level="senior",
        )
        assert "LLD" in ml_fresher["phase_title"]
        assert ml_fresher["requires_code"] is False
        assert "HLD" in backend_senior["phase_title"]
        assert ml_fresher["phase_title"] != backend_senior["phase_title"]


class TestEvaluationMemoryAndScoring:
    def test_rule_based_evaluation_penalizes_stub_skip_and_blank(self):
        for bad in ("", "   ", "def solution(): pass", "# Write your solution code here\ndef solution():\n    pass", "i dont know skip"):
            ev = _rule_based_evaluation("Implement an LRU cache", bad)
            assert ev.score <= 25.0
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
        capped = combine_final_score(report_score=95.0, phase_scores=[90.0, 90.0], answered_count=2, total_questions=6)
        assert capped <= round(25.0 + 75.0 * (2 / 6), 1)
        blended = combine_final_score(report_score=80.0, phase_scores=[60.0, 60.0], answered_count=6, total_questions=6)
        assert blended == 70.0
        assert verdict_from_score(40.0, is_incomplete=True) == "Incomplete"
        assert verdict_from_score(40.0, is_incomplete=False) == "No Hire"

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
