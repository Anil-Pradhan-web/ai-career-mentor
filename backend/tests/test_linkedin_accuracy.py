"""
Regression tests for LinkedIn Profile Optimizer:
string and structured featured_post_draft handling, skill merging across
resume + market data, provider pass-through, and clean outreach prompt guardrails.
"""

from types import SimpleNamespace
from unittest.mock import patch

from app.models.validation import LinkedInStrategyModel
from app.modules.linkedin.service import _LINKEDIN_SYSTEM_PROMPT, run_linkedin_agent


class TestLinkedInStrategyModelAndPrompt:
    def test_model_preserves_both_string_and_dict_featured_post_draft(self):
        as_str = LinkedInStrategyModel.model_validate({
            "headlines": ["GenAI Engineer | Python ⚡"],
            "featured_post_draft": "Built a real-time inspection pipeline processing 4,448 images in <5s.",
        })
        assert isinstance(as_str.featured_post_draft, str)
        assert "4,448 images" in as_str.featured_post_draft

        as_dict = LinkedInStrategyModel.model_validate({
            "headlines": ["GenAI Engineer | Python ⚡"],
            "featured_post_draft": {
                "hook": "Why wait 30s when computer vision can decide in <5s?",
                "problem": "Manual PCB checks bottleneck throughput.",
                "stack_and_architecture": "LangGraph + FastAPI + YOLO11n",
                "results_and_metrics": "4,448 images processed in <5s with 113 tests.",
                "call_to_action": "Try the repo [Link]",
            },
        })
        assert isinstance(as_dict.featured_post_draft, dict)
        assert as_dict.featured_post_draft["stack_and_architecture"] == "LangGraph + FastAPI + YOLO11n"

    def test_prompt_enforces_no_invented_employers_and_rich_skills(self):
        assert "[Target Company]" in _LINKEDIN_SYSTEM_PROMPT
        assert "6 to 10" in _LINKEDIN_SYSTEM_PROMPT


class TestLinkedInAgentEnrichment:
    def test_run_linkedin_agent_merges_skills_forwards_provider_and_populates_post_draft(self):
        captured = {}

        def fake_llm_strategy(system_prompt, user_content, response_model, provider=None):
            captured["user_content"] = user_content
            captured["provider"] = provider
            return {
                "headlines": ["Generative AI Engineer | LangGraph & FastAPI ⚡"],
                "about_section": "GenAI Engineer focused on multi-agent systems.",
                "demanding_skills": ["System design"],  # intentionally sparse LLM list (1 item)
                "ats_keywords_to_inject": ["LangGraph", "RAG"],
                "recruiter_search_trends": ["Agentic AI orchestration"],
                "profile_density_advice": "Highlight production inference latency.",
                "certifications": ["AWS Solutions Architect"],
                "outreach_templates": [],
                "featured_post_draft": "",  # intentionally empty to test fallback fill
            }

        resume_analysis = {
            "technical_skills": ["Python", "FastAPI", "LangGraph", "PyTorch", "Docker", "PostgreSQL"],
            "top_strengths": ["Multi-agent orchestration in LangGraph"],
            "skill_gaps": ["Kubernetes"],
        }
        market_analysis = {
            "market_trend": "High demand",
            "hiring_companies": [{"name": "Cognizant", "hiring_volume": "Active openings"}],
            "top_skills_freq": [
                {"skill": "LLMs", "frequency": 90},
                {"skill": "RAG", "frequency": 80},
                {"skill": "System design", "frequency": 70},
            ],
        }

        with patch("app.core.llm_client.run_linkedin_strategy", side_effect=fake_llm_strategy):
            out = run_linkedin_agent(
                "Generative AI / LLM Engineer",
                resume_analysis=resume_analysis,
                market_analysis=market_analysis,
                provider="google",
            )

        assert captured["provider"] == "google"
        assert "VERIFIED CANDIDATE TECH SKILLS" in captured["user_content"]
        assert "LangGraph" in captured["user_content"]

        # Sparse 1-item LLM output is enriched without case duplicates
        skills_lower = [s.lower() for s in out["demanding_skills"]]
        assert skills_lower.count("system design") == 1
        assert len(out["demanding_skills"]) >= 6
        assert "LLMs" in out["demanding_skills"]
        assert "RAG" in out["demanding_skills"]
        assert "Python" in out["demanding_skills"]

        # Blank post draft cleanly populated
        assert isinstance(out["featured_post_draft"], str) and len(out["featured_post_draft"]) > 30
