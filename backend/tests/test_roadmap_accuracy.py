"""
Regression tests for the roadmap generation and 4-channel resource pipeline:
- Candidate technical skills and provider forwarding into run_roadmap_structure
- URL builders for YouTube, merged Articles & Docs, Option G1 GitHub star-filtered search, and Choice P1 MCQ quiz
- Non-duplicate 8-week roadmap completion and skill-gap repair
- End-to-end roadmap service generation
"""

import json
import uuid
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from app.core import cache, rate_limit
from app.core.roadmap.agents import run_roadmap_structure
from app.core.roadmap.helpers import (
    build_validated_weeks,
    generate_fallback_roadmap,
    validate_skill_gap_coverage,
)
from app.core.search_engine import enrich_weeks_with_resources, fetch_resources_for_topic
from app.modules.roadmap.schemas import RoadmapRequest
from app.modules.roadmap.service import generate_roadmap


class TestRoadmapPromptAndFourResourceBuilders:
    def test_run_roadmap_structure_includes_technical_skills_and_forwards_provider(self):
        captured = {}

        def _fake_structure(system_prompt, user_content, max_tokens=None, provider=None):
            captured["system_prompt"] = system_prompt
            captured["user_content"] = user_content
            captured["provider"] = provider
            return json.dumps([
                {
                    "week": i + 1,
                    "topic": f"Distributed Systems Module {i + 1}",
                    "skill_gap_addressed": "System Design" if i < 4 else "Docker",
                    "estimated_hours": 10,
                    "mini_project": "Build module.",
                }
                for i in range(8)
            ])

        resume_profile = {
            "years_of_experience": 0.0,
            "technical_skills": ["Python", "FastAPI", "PostgreSQL", "PyTorch"],
            "top_strengths": ["Built sub-5s inference pipeline"],
        }
        with patch("app.core.llm_client.run_roadmap_structure", side_effect=_fake_structure):
            weeks = run_roadmap_structure(
                "Backend Developer",
                ["System Design", "Docker"],
                provider="google",
                resume_analysis=resume_profile,
                experience_level="beginner_to_intermediate",
            )

        assert len(weeks) == 8
        assert captured["provider"] == "google"
        assert "Verified Technical Skills" in captured["user_content"]
        assert "Python, FastAPI, PostgreSQL, PyTorch" in captured["user_content"]
        assert "STRICTLY FORBIDDEN" not in captured["user_content"]
        assert "RAG ALIGNMENT RULE" not in captured["user_content"]
        assert '"github_keywords"' in captured["system_prompt"]
        assert '"youtube_query"' in captured["user_content"]
        assert '"practice_query"' in captured["user_content"]

    def test_fetch_resources_builds_g1_github_p1_practice_and_url_encodes_symbols(self):
        resources = fetch_resources_for_topic(
            "Building C++ & CI/CD Pipelines",
            [],
            youtube_query="C++ CMake GitHub Actions CI/CD full tutorial",
            article_query="C++ CMake CI/CD GitHub Actions official documentation guide",
            github_keywords="C++ CMake CI/CD",
            practice_query="C++ build systems and CI/CD pipelines",
        )

        yt = resources["youtube_resources"][0]
        art = resources["article_resources"][0]
        gh = resources["github_resources"][0]
        prac = resources["practice_resources"][0]

        assert yt.startswith("https://www.youtube.com/results?search_query=")
        assert "C%2B%2B" in yt
        assert art.startswith("https://www.google.com/search?q=")
        assert "official+documentation+guide" in art
        assert resources["official_docs"] == []
        assert gh.startswith("https://github.com/search?q=")
        assert "stars%3A%3E100" in gh
        assert "&type=repositories&s=stars&o=desc" in gh
        assert "C%2B%2B" in gh
        assert prac.startswith("https://www.google.com/search?q=top+10+interview+MCQ+quiz+with+answers+and+explanations+on+")

    def test_enrich_weeks_populates_four_buckets_without_rag_even_when_hints_absent(self):
        weeks = [{"week": i + 1, "topic": f"Implementing Redis Caching Part {i + 1}", "skill_gap_addressed": "Redis"} for i in range(8)]
        enriched = enrich_weeks_with_resources(weeks)

        assert len(enriched) == 8
        for week in enriched:
            assert week["youtube_resources"][0].startswith("https://www.youtube.com/results?search_query=")
            assert week["article_resources"][0].startswith("https://www.google.com/search?q=")
            assert week["github_resources"][0].startswith("https://github.com/search?q=")
            assert "stars%3A%3E100" in week["github_resources"][0]
            assert "&s=stars&o=desc" in week["github_resources"][0]
            assert week["official_docs"] == []
            assert week["practice_resources"][0].startswith("https://www.google.com/search?q=top+10+interview+MCQ+quiz")
            assert "curated_resources" not in week


class TestRoadmapCompletionAndAliases:
    def test_validate_skill_gap_coverage_maps_aliases_and_unicode_hyphens(self):
        weeks = [
            {"week": 1, "topic": "NLP Transformers", "skill_gap_addressed": "transformers"},
            {"week": 2, "topic": "Agent Workflows", "skill_gap_addressed": "agent orchestration"},
            {"week": 3, "topic": "Vector Search", "skill_gap_addressed": "vector db"},
            {"week": 4, "topic": "Adapter Tuning", "skill_gap_addressed": "lora tuning"},
            {"week": 5, "topic": "Model Registry", "skill_gap_addressed": "mlops registry"},
        ]
        gaps = [
            "Hugging Face",
            "LangChain",
            "Vector Database (Pinecone/Milvus/Chroma)",
            "Fine\u2011tuning with PEFT/LoRA",
            "LLMOps tooling (Weights & Biases, LangSmith)",
        ]
        repaired_weeks, repaired_indices = validate_skill_gap_coverage(weeks, gaps)

        assert repaired_indices == [0, 1, 2, 3, 4]
        assert repaired_weeks[0]["skill_gap_addressed"] == "Hugging Face"
        assert repaired_weeks[1]["skill_gap_addressed"] == "LangChain"
        assert repaired_weeks[2]["skill_gap_addressed"] == "Vector Database (Pinecone/Milvus/Chroma)"
        assert repaired_weeks[3]["skill_gap_addressed"] == "Fine\u2011tuning with PEFT/LoRA"
        assert repaired_weeks[4]["skill_gap_addressed"] == "LLMOps tooling (Weights & Biases, LangSmith)"

    def test_build_validated_weeks_completes_partial_output_without_clone_spam(self):
        partial_3 = [
            {
                "week": 1,
                "topic": "NLP Transformers",
                "skill_gap_addressed": "Hugging Face",
                "estimated_hours": 10,
                "mini_project": "Fine-tune a Hugging Face classifier.",
            },
            {
                "week": 2,
                "topic": "LLM Agents Orchestration",
                "skill_gap_addressed": "LangChain",
                "estimated_hours": 12,
                "mini_project": "Build a LangChain tool-calling agent.",
            },
            {
                "week": 3,
                "topic": "Vector Databases Integration",
                "skill_gap_addressed": "Vector Database (Pinecone/Milvus/Chroma)",
                "estimated_hours": 12,
                "mini_project": "Build a semantic retrieval service.",
            },
        ]
        gaps = [
            "Hugging Face",
            "LangChain",
            "Vector Database (Pinecone/Milvus/Chroma)",
            "Fine\u2011tuning with PEFT/LoRA",
            "LLMOps tooling (Weights & Biases, LangSmith)",
        ]

        weeks = build_validated_weeks(
            json.dumps(partial_3),
            target_role="Generative AI / LLM Engineer",
            skill_gaps=gaps,
        )

        assert len(weeks) == 8
        assert [w["week"] for w in weeks] == list(range(1, 9))
        topics = [w["topic"] for w in weeks]
        assert len(set(t.lower() for t in topics)) == 8
        assert not any(t.startswith("Advanced Deep Dive in Vector Databases") for t in topics)
        assert all("curated_resources" not in w for w in weeks)
        covered_gaps = {w["skill_gap_addressed"] for w in weeks}
        assert "Fine\u2011tuning with PEFT/LoRA" in covered_gaps
        assert "LLMOps tooling (Weights & Biases, LangSmith)" in covered_gaps

    def test_build_validated_weeks_single_arg_backwards_compatible(self):
        partial_2 = [
            {"week": 1, "topic": "React Framework", "skill_gap_addressed": "React", "mini_project": "Build component lib."},
            {"week": 2, "topic": "TypeScript Basics", "skill_gap_addressed": "TypeScript", "mini_project": "Type state store."},
        ]
        weeks = build_validated_weeks(json.dumps(partial_2))
        assert len(weeks) == 8
        topics = [w["topic"] for w in weeks]
        assert len(set(t.lower() for t in topics)) == 8

    def test_fallback_roadmap_covers_five_or_more_gaps(self):
        gaps = ["Hugging Face", "LangChain", "Vector DB", "PEFT/LoRA", "LLMOps"]
        weeks = generate_fallback_roadmap("Generative AI / LLM Engineer", gaps)
        assert len(weeks) == 8
        assert all("curated_resources" not in w for w in weeks)
        assert all(w.get("youtube_query") and w.get("github_keywords") for w in weeks)
        covered = {w["skill_gap_addressed"] for w in weeks}
        assert covered == set(gaps)


class TestRoadmapServiceEndToEnd:
    @pytest.mark.asyncio
    async def test_generate_roadmap_completes_partial_llm_output_with_unique_weeks_and_four_resources(self, db_session):
        cache.clear_cache_fallback()
        rate_limit.reset_in_memory_fallbacks()

        user = SimpleNamespace(id=f"rm-acc-{uuid.uuid4().hex[:8]}")
        gaps = [
            "Hugging Face",
            "LangChain",
            "Vector Database (Pinecone/Milvus/Chroma)",
            "Fine\u2011tuning with PEFT/LoRA",
            "LLMOps tooling (Weights & Biases, LangSmith)",
        ]
        partial_llm_weeks = [
            {
                "week": 1,
                "topic": "NLP Transformers",
                "skill_gap_addressed": "Hugging Face",
                "estimated_hours": 10,
                "mini_project": "Load and evaluate Hugging Face models.",
                "youtube_query": "Hugging Face Transformers fine tuning full tutorial",
                "article_query": "Hugging Face Transformers Trainer official documentation guide",
                "github_keywords": "huggingface transformers pytorch",
                "practice_query": "Hugging Face Transformers tokenization and Trainer",
            },
            {
                "week": 2,
                "topic": "LLM Agents Orchestration",
                "skill_gap_addressed": "LangChain",
                "estimated_hours": 12,
                "mini_project": "Build multi-step LangChain workflow.",
            },
            {
                "week": 3,
                "topic": "Vector Search Architecture",
                "skill_gap_addressed": "Vector Database (Pinecone/Milvus/Chroma)",
                "estimated_hours": 12,
                "mini_project": "Benchmark semantic retrieval latency.",
            },
        ]

        seen_kwargs = {}

        def _fake_runner(**kwargs):
            seen_kwargs.update(kwargs)
            return partial_llm_weeks

        req = RoadmapRequest(target_role="Generative AI / LLM Engineer", skill_gaps=gaps, provider="google")
        with patch("app.modules.roadmap.service._resolve_runner_structure", return_value=_fake_runner):
            res = await generate_roadmap(req, user, db_session)

        assert seen_kwargs.get("provider") == "google"
        assert res.target_role == "Generative AI / LLM Engineer"
        assert len(res.weeks) == 8
        topics = [w.topic for w in res.weeks]
        assert len(set(t.lower() for t in topics)) == 8
        assert not any("Advanced Deep Dive in" in t for t in topics)
        assert res.weeks[0].github_resources[0].startswith("https://github.com/search?q=huggingface+transformers+pytorch+stars%3A%3E100")
        assert res.weeks[0].practice_resources[0].startswith("https://www.google.com/search?q=top+10+interview+MCQ+quiz")
        assert res.weeks[0].official_docs == []
        covered = {w.skill_gap_addressed for w in res.weeks}
        assert "Fine\u2011tuning with PEFT/LoRA" in covered
        assert "LLMOps tooling (Weights & Biases, LangSmith)" in covered
