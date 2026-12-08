"""
Regression tests for resume analysis accuracy: boundary-safe skill extraction,
canonical synonym deduplication, alias-aware RAG alignment, false-gap filtering,
honest metric fallbacks, and service post-processing.
"""

from unittest.mock import patch

from app.core.resume.ats_engine import (
    TRIVIAL_IDE_TOOLS,
    analyze_resume_deterministically,
    canonicalize_skills,
    evaluate_rag_alignment,
    extract_candidate_name_from_resume_text,
    extract_skills,
    skill_matches_benchmark,
)
from app.models.validation import ResumeAnalysisModel
from app.modules.resume.service import (
    _RESUME_SYSTEM_PROMPT,
    _filter_false_gaps,
    run_resume_agent,
)


SAMPLE_SWE_RESUME = """
Anil Pradhan
Software Engineer | 1.8 Years Experience
Email: anil@example.com

Experience:
- Engineered a production-ready FastAPI backend with REST APIs, JWT authentication, validation, and rate limiting.
- Automated deployment via Docker and GitHub Actions CI/CD with 113 automated tests, Prometheus, and Sentry monitoring on Linux.
- Built an autonomous inspection pipeline with LangGraph state machines running OCR and YOLO11n in parallel; processed 4,448 images and delivered verdicts in <5s.
- Designed object-oriented data models in Python, Java, and SQL with PostgreSQL; managed code with Git and tested endpoints in Postman.
"""


class TestCanonicalizationAndBoundaries:
    def test_canonicalize_skills_merges_synonyms_without_duplicates(self):
        cleaned = canonicalize_skills(
            [
                "REST APIs",
                "REST API",
                "FastAPI",
                "Linux Commands",
                "Linux",
                "Git",
                "GitHub",
                "github actions",
                "PyTest",
            ]
        )
        assert cleaned.count("REST API") == 1
        assert "REST APIs" not in cleaned
        assert cleaned.count("Linux") == 1
        assert "Linux Commands" not in cleaned
        assert cleaned.count("Git") == 1
        assert "GitHub" not in cleaned
        assert "FastAPI" in cleaned
        assert "GitHub Actions" in cleaned
        assert "Pytest" in cleaned

    def test_extract_skills_respects_word_boundaries_and_go_case(self):
        prose = (
            "Designed robust infrastructure in JavaScript and plan to go to production "
            "with trust and safety checks."
        )
        extracted = extract_skills(prose)
        assert "JavaScript" in extracted
        assert "Rust" not in extracted
        assert "Java" not in extracted
        assert "Go" not in extracted

    def test_extract_skills_detects_uppercase_go_and_golang_once(self):
        extracted = extract_skills("Built concurrent microservices using Go, Python, and Golang.")
        assert extracted.count("Go") == 1
        assert "Python" in extracted


class TestRagAlignmentAndBenchmarks:
    def test_skill_matches_benchmark_equivalents_and_faiss_boundary(self):
        assert skill_matches_benchmark("RESTful APIs", ["FastAPI", "REST API"], "") is True
        assert skill_matches_benchmark("Linux CLI", ["Linux"], "") is True
        assert skill_matches_benchmark("GitLab CI/CD", ["GitHub Actions"], "") is True
        assert skill_matches_benchmark("NoSQL", ["Python", "FAISS", "PostgreSQL"], "") is False

    def test_evaluate_rag_alignment_software_engineer_calibrated(self):
        det = analyze_resume_deterministically(SAMPLE_SWE_RESUME, target_role="software engineer")
        rag = det["rag_benchmarks"]
        assert rag is not None

        toolchain = rag["common_toolchain"]
        for ide_tool in TRIVIAL_IDE_TOOLS:
            assert ide_tool not in toolchain
            assert ide_tool not in det["skill_gaps"]

        assert "RESTful APIs" in rag["matched_gold_skills"]
        assert "Linux" in rag["matched_toolchain"]
        assert "CI/CD" in rag["matched_toolchain"]
        assert rag["skills_match_rate"] >= 40
        assert det["ats_score_breakdown"]["achievements"] > 0

        alignment = evaluate_rag_alignment(det["technical_skills"], rag, SAMPLE_SWE_RESUME)
        assert alignment is not None
        assert alignment["skills_match_rate"] == rag["skills_match_rate"]


class TestServicePostProcessingAndPrompt:
    def test_prompt_enforces_no_fabricated_numbers_or_ide_gaps(self):
        prompt_lower = _RESUME_SYSTEM_PROMPT.lower()
        assert "never hallucinate" in prompt_lower
        assert "no invented numbers" in prompt_lower
        assert "bullet_improvements" not in prompt_lower
        assert "vs code" in prompt_lower or "ide" in prompt_lower

    def test_filter_false_gaps_removes_ide_tools_and_satisfied_skills(self):
        candidate_skills = ["Python", "FastAPI", "REST API", "Linux", "GitHub Actions", "JWT"]
        raw_gaps = [
            "VS Code",
            "IntelliJ IDEA",
            "RESTful APIs",
            "Linux CLI",
            "GitLab CI/CD pipeline knowledge",
            "FastAPI + JWT production backend experience",
            "Python / Go backend familiarity",
            "Kubernetes orchestration",
            "Kubernetes orchestration",
            "Redis caching",
        ]
        filtered = _filter_false_gaps(raw_gaps, candidate_skills, SAMPLE_SWE_RESUME)
        assert "VS Code" not in filtered
        assert "IntelliJ IDEA" not in filtered
        assert "RESTful APIs" not in filtered
        assert "Linux CLI" not in filtered
        assert "GitLab CI/CD pipeline knowledge" not in filtered
        assert "FastAPI + JWT production backend experience" not in filtered
        assert "Python / Go backend familiarity" not in filtered
        assert filtered == ["Kubernetes orchestration", "Redis caching"]

    def test_run_resume_agent_post_processes_llm_output(self):
        det = analyze_resume_deterministically(SAMPLE_SWE_RESUME, target_role="Software Engineer")
        mock_response = ResumeAnalysisModel(
            technical_skills=["REST APIs", "REST API", "Linux Commands", "Linux", "Python"],
            soft_skills=["Communication", "communication", "Problem Solving"],
            years_of_experience=1.8,
            experience_breakdown=["Backend Engineer - 1.8 yrs"],
            top_strengths=["FastAPI REST API design", "Automated testing with pytest"],
            skill_gaps=["VS Code", "RESTful APIs", "Kubernetes", "Redis"],
            ats_score=78,
            ats_score_breakdown={
                "keywords": 28,
                "achievements": 22,
                "action_verbs": 16,
                "formatting_and_length": 12,
            },
            rag_benchmarks=None,
            prioritized_gaps={
                "critical": ["System Design", "RESTful APIs"],
                "differentiators": [
                    "FastAPI + JWT authentication",
                    "Kubernetes orchestration",
                ],
                "bonus": ["VS Code shortcuts", "Redis caching"],
            },
            recruiter_pitch="Backend and AI engineer with 1.8 years of Python and FastAPI experience.",
        )

        with patch("app.core.llm_client.run_resume_analysis", return_value=mock_response):
            result = run_resume_agent(
                SAMPLE_SWE_RESUME,
                det,
                target_role="Software Engineer",
                provider="groq",
            )

        assert "_is_fallback" not in result
        assert result["technical_skills"].count("REST API") == 1
        assert "REST APIs" not in result["technical_skills"]
        assert result["technical_skills"].count("Linux") == 1
        assert "Linux Commands" not in result["technical_skills"]
        assert result["soft_skills"] == ["Communication", "Problem Solving"]
        assert "VS Code" not in result["skill_gaps"]
        assert "RESTful APIs" not in result["skill_gaps"]
        assert "Kubernetes" in result["skill_gaps"]
        assert "FastAPI + JWT authentication" not in result["prioritized_gaps"]["differentiators"]
        assert "Kubernetes orchestration" in result["prioritized_gaps"]["differentiators"]
        assert "VS Code shortcuts" not in result["prioritized_gaps"]["bonus"]
        assert result["rag_benchmarks"]["matched_gold_skills"]
        assert result["rag_benchmarks"]["skills_match_rate"] >= 40

    def test_run_resume_agent_fallback_avoids_hallucinated_metrics(self):
        det = analyze_resume_deterministically(SAMPLE_SWE_RESUME, target_role="Software Engineer")

        with patch("app.core.llm_client.run_resume_analysis", return_value=None):
            result = run_resume_agent(
                SAMPLE_SWE_RESUME,
                det,
                target_role="Software Engineer",
                provider="groq",
            )

        assert result["_is_fallback"] is True
        assert "bullet_improvements" not in result
        pitch = result.get("recruiter_pitch", "")
        assert "35%" not in pitch
        assert "10k+" not in pitch


STUDENT_FRESHER_RESUME = """
Anil Pradhan
AI & Backend Engineer
EDUCATION
Institute of Technical Education & Research (ITER), SOA University 2024 – 2028
Bachelor of Technology (B.Tech), Computer Science & Engineering • CGPA: 8.93 Bhubaneswar, Odisha
Nalanda Vidya Mandir Higher Secondary School 2022 – 2024
Class XII (Higher Secondary) — Physics, Chemistry, Mathematics with IT • Score: 85% Berhampur, Odisha
Odisha Adarsha Vidyalaya (OAV), Digapahandi 2017 – 2022
Class X (CBSE Board) • Score: 78.8% Ganjam, Odisha
TECHNICAL PROJECTS
VisionForge AI — AI Hardware Forensic Inspector for Electronics QA GitHub Aug 2026 – Present
AI/ML & Pipeline Engineer | Team: Disha & Anil
Built an autonomous inspection pipeline with LangGraph state machines running OCR, seal-matching, and YOLO11n in parallel; Groq and Gemini Vision deliver final verdicts in <5s.
Fine-tuned custom YOLO11n on 4,448 hardware images, accurately detecting micro-components down to 12×12 px.
Developed Anomaly Max-Pooling with OCR and FAISS for defect localization, validated by 203 automated tests.
Streamed live inspection status to operators via Server-Sent Events (SSE) for real-time progress and instant alerts.
TaskPilot AI — AI Chief of Staff for Software Engineers GitHub Live Demo Jul 2026 – Present
Integration Lead | Team IdeaForg-E
Orchestrated a 6-stage AI pipeline executing in 14–18 seconds across 5 data sources.
AI Career Mentor — AI Career Coach & Mock Interviewer for Developers Feb 2026 – Aug 2026
Solo Developer
Automated deployment via Docker and GitHub Actions CI/CD with 113 automated tests, PostgreSQL, WebSockets, Prometheus, and Sentry monitoring.
TRAINING
Agentic AI Training Program — CogniForce.AI & ITER Jul 2026 – Present
Hands-on training in Agentic AI, RAG, tool calling, MCP, and multi-agent orchestration.
TECHNICAL SKILLS
Python, Java, JavaScript, SQL, Computer Vision, Object Detection, Anomaly Detection, Model Fine-Tuning, Operating Systems, Computer Networks
ACHIEVEMENTS
Dell FutureMinds Hackathon 2026 — Ranked 3rd out of 8,000+ participants. Naukri Young Turks: 96.57 percentile. 218+ LeetCode.
"""


class TestExperienceAndGapAccuracyRegressions:
    def test_student_fresher_resume_reports_zero_years_and_extracts_new_aliases(self):
        det = analyze_resume_deterministically(STUDENT_FRESHER_RESUME, target_role="Software Engineer")
        assert det["years_of_experience"] == 0.0

        collapsed = " ".join(STUDENT_FRESHER_RESUME.split())
        det_collapsed = analyze_resume_deterministically(collapsed, target_role="Software Engineer")
        assert det_collapsed["years_of_experience"] == 0.0

        for expected in (
            "Computer Vision",
            "Object Detection",
            "Anomaly Detection",
            "Model Fine-Tuning",
            "MCP",
            "WebSockets",
            "Operating Systems",
            "Computer Networks",
        ):
            assert expected in det["technical_skills"]

        rag = det["rag_benchmarks"]
        assert "Concurrency & Multithreading" not in rag["matched_gold_skills"]
        assert "Distributed Systems" not in rag["matched_core_concepts"]
        assert det["ats_score_breakdown"]["achievements"] >= 20

    def test_real_employment_dates_still_count_while_education_excluded(self):
        real_worker_resume = """
EDUCATION
ITER, SOA University 2017 - 2021
Bachelor of Technology in Computer Science
WORK EXPERIENCE
Software Engineer, Acme Cloud Systems Jan 2022 - Dec 2023
Built FastAPI microservices and PostgreSQL pipelines.
"""
        det = analyze_resume_deterministically(real_worker_resume, target_role="Software Engineer")
        assert det["years_of_experience"] == 2.0

    def test_run_resume_agent_preserves_zero_yoe_dedupes_tiers_and_anchors_ats_prompt(self):
        det = analyze_resume_deterministically(STUDENT_FRESHER_RESUME, target_role="Software Engineer")
        captured = {}

        def _fake_llm(*, system_prompt, user_content, response_model, provider=None):
            captured["system_prompt"] = system_prompt
            captured["user_content"] = user_content
            return ResumeAnalysisModel(
                technical_skills=["Python", "Java", "FastAPI"],
                soft_skills=["Leadership"],
                years_of_experience=0.0,
                experience_breakdown=[],
                top_strengths=["Built VisionForge AI with 203 automated tests"],
                skill_gaps=[
                    "NoSQL",
                    "System design experience",
                    "Concurrency & Multithreading",
                ],
                ats_score=84,
                ats_score_breakdown={
                    "keywords": 30,
                    "achievements": 24,
                    "action_verbs": 16,
                    "formatting_and_length": 14,
                },
                prioritized_gaps={
                    "critical": ["System design experience"],
                    "differentiators": ["NoSQL database proficiency", "System design experience (large-scale architecture)"],
                    "bonus": ["Kubernetes orchestration", "NoSQL"],
                },
                recruiter_pitch="I am an engineering student building multi-agent AI backends.",
            )

        with patch("app.core.llm_client.run_resume_analysis", side_effect=_fake_llm):
            result = run_resume_agent(
                STUDENT_FRESHER_RESUME,
                det,
                target_role="Software Engineer",
                provider="groq",
            )

        assert '"ats_score": 75' not in captured["system_prompt"]
        assert "bullet_improvements" not in captured["system_prompt"]
        assert "Deterministic ATS Baseline:" in captured["user_content"]
        assert result["years_of_experience"] == 0.0
        assert result["prioritized_gaps"]["critical"] == ["System design experience"]
        assert result["prioritized_gaps"]["differentiators"] == ["NoSQL database proficiency"]
        assert result["prioritized_gaps"]["bonus"] == ["Kubernetes orchestration"]


class TestBenchmarkRolesAndCrossDomainMatching:
    def test_resume_rag_pipeline_matches_all_target_roles_without_known_typos(self):
        import json
        from pathlib import Path
        from app.core.interview.constants import TARGET_ROLES
        from app.modules.resume.service import load_rag_pipeline_data

        data = load_rag_pipeline_data()
        rag_roles = [r["role"] for r in data]
        assert set(rag_roles) == set(TARGET_ROLES)

        raw_text = (Path(__file__).resolve().parents[1] / "app" / "data" / "resume_rag_pipeline.json").read_text(encoding="utf-8")
        assert "Trition Inference Server" not in raw_text
        assert "Triton Inference Server" in raw_text

    def test_compound_parenthetical_and_slash_benchmarks_match_canonical_skills(self):
        # Frontend Developer
        assert skill_matches_benchmark("JavaScript (ES6+)", ["JavaScript"], "") is True
        assert skill_matches_benchmark("Tailwind CSS", ["TailwindCSS"], "") is True
        assert skill_matches_benchmark("State Management", ["Redux"], "") is True

        # GenAI / LLM Engineer
        assert skill_matches_benchmark("RAG Systems", ["RAG"], "") is True
        assert skill_matches_benchmark("Fine-tuning (PEFT/LoRA)", ["Model Fine-Tuning"], "") is True
        assert skill_matches_benchmark("Vector Databases (Pinecone/Milvus/Chroma)", ["FAISS"], "") is True

        # Cloud / DevOps / Data / QA
        assert skill_matches_benchmark("AWS/GCP", ["AWS"], "") is True
        assert skill_matches_benchmark("Cloud Platforms (AWS/GCP/Azure)", ["GCP"], "") is True
        assert skill_matches_benchmark("CI/CD (Jenkins, GitLab CI, GitHub Actions)", ["GitHub Actions"], "") is True
        assert skill_matches_benchmark("Prometheus & Grafana", ["Prometheus"], "") is True
        assert skill_matches_benchmark("NoSQL Databases", ["MongoDB"], "") is True
        assert skill_matches_benchmark("Kubernetes CLI (kubectl)", ["Kubernetes"], "") is True
        assert skill_matches_benchmark("Big Data (Spark)", ["Apache Spark"], "") is True

        # Protect "Go" from lowercase prose false-positives while allowing canonical "Go" skill
        assert skill_matches_benchmark("Python / Go", [], "we plan to go live tomorrow") is False
        assert skill_matches_benchmark("Python / Go", ["Go"], "") is True

    def test_evaluate_rag_alignment_works_for_specialized_roles(self):
        from app.modules.resume.service import load_rag_pipeline_data

        genai_role = next(r for r in load_rag_pipeline_data() if r["role"] == "Generative AI / LLM Engineer")
        genai_skills = extract_skills(
            "Built RAG systems with Hugging Face, LangChain, vLLM, and Triton Inference Server in Python."
        )
        alignment = evaluate_rag_alignment(genai_skills, genai_role, "")
        assert alignment is not None
        for expected in ("Python", "Hugging Face", "LangChain", "RAG Systems", "vLLM", "Triton Inference Server"):
            assert expected in alignment["matched_gold_skills"]

        qa_role = next(r for r in load_rag_pipeline_data() if r["role"] == "QA / Test Engineer")
        qa_skills = extract_skills("Automated UI and API tests with Playwright, Selenium, Postman, Python, and SQL.")
        qa_alignment = evaluate_rag_alignment(qa_skills, qa_role, "")
        assert qa_alignment is not None
        assert "Playwright" in qa_alignment["matched_gold_skills"]
        assert "Selenium" in qa_alignment["matched_gold_skills"]
        assert "Postman" in qa_alignment["matched_toolchain"]

    def test_extracts_candidate_name_from_resume_header_and_service_fallback(self):
        assert extract_candidate_name_from_resume_text(STUDENT_FRESHER_RESUME) == "Anil Pradhan"
        assert (
            extract_candidate_name_from_resume_text(
                "ROHIT KUMAR VERMA | rohit@example.com | +91 9876543210\nSoftware Engineer"
            )
            == "Rohit Kumar Verma"
        )
        assert (
            extract_candidate_name_from_resume_text(
                "CURRICULUM VITAE\nSoftware Engineer\nPriya Nair\npriya@example.com"
            )
            == "Priya Nair"
        )
        assert extract_candidate_name_from_resume_text("Candidate Name: Sneha Patel\nPython, SQL") == "Sneha Patel"
        assert extract_candidate_name_from_resume_text("Python React FastAPI Developer\nBuilt REST APIs") == ""

        friend_resume = "Rohit Kumar\nBackend Developer\nrohit@example.com\nSkills: Python, FastAPI, PostgreSQL"
        det = analyze_resume_deterministically(friend_resume, target_role="Backend Developer")
        assert det["candidate_name"] == "Rohit Kumar"

        with patch("app.core.llm_client.run_resume_analysis", return_value=None):
            fallback_res = run_resume_agent(friend_resume, det, target_role="Backend Developer", provider="groq")
        assert fallback_res["candidate_name"] == "Rohit Kumar"

        llm_without_name = ResumeAnalysisModel(
            candidate_name="",
            technical_skills=["Python", "FastAPI", "PostgreSQL"],
            soft_skills=["Communication"],
            years_of_experience=0.0,
            top_strengths=["FastAPI backend"],
            skill_gaps=["Kubernetes"],
            ats_score=74,
            ats_score_breakdown={"keywords": 26, "achievements": 20, "action_verbs": 16, "formatting_and_length": 12},
            recruiter_pitch="I am a backend developer building Python APIs.",
        )
        with patch("app.core.llm_client.run_resume_analysis", return_value=llm_without_name):
            llm_res = run_resume_agent(friend_resume, det, target_role="Backend Developer", provider="groq")
        assert llm_res["candidate_name"] == "Rohit Kumar"
