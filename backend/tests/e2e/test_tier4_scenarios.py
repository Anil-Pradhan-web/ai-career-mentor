"""
Tier 4: Real-World Scenarios, Health Smoke Checks & Resource Integrity.

Tests deployment readiness and smoke health checks:
  1. Root endpoint (`/`) and Render keep-alive cron (`/ping`)
  2. Health check endpoint (`/health`) with deep diagnostic payload verification
  3. Curated resources integrity validation script (`backend/scripts/validate_resources.py`)
  4. Real-world multi-feature lifecycle and rate limit boundary scenario
"""
import json
import subprocess
import sys
from pathlib import Path
import pytest
from unittest.mock import patch


# ─────────────────────────────────────────────────────────────────────────────
# 1. Health & Keep-Alive Diagnostics
# ─────────────────────────────────────────────────────────────────────────────

class TestHealthAndDiagnostics:
    def test_root_welcome_endpoint(self, client):
        """GET / returns 200 with welcome message and docs URL."""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert "Welcome to AI Career Mentor API" in data["message"]
        assert data["docs"] == "/docs"
        assert data["health"] == "/health"

    def test_ping_keepalive_endpoint(self, client):
        """GET /ping returns lightweight 200 {'pong': True} for cron keep-alive."""
        response = client.get("/ping")
        assert response.status_code == 200
        assert response.json() == {"pong": True}

    def test_health_check_payload_structure(self, client):
        """GET /health verifies database, redis fallback, llm configuration, and sentry status."""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["service"] == "AI Career Mentor API"
        assert "version" in data
        assert "database" in data
        assert data["database"]["status"] == "connected"
        assert "latency_ms" in data["database"]
        assert "cache_redis" in data
        assert "llm_service" in data
        assert "sentry" in data
        assert "timestamp" in data


# ─────────────────────────────────────────────────────────────────────────────
# 2. Resource Validation Script & Data Files
# ─────────────────────────────────────────────────────────────────────────────

class TestResourceIntegrity:
    def test_curated_resources_file_exists_and_valid(self):
        """curated_resources.json exists and contains 102 validated resources."""
        backend_dir = Path(__file__).resolve().parent.parent.parent
        data_file = backend_dir / "app" / "data" / "curated_resources.json"
        assert data_file.exists(), f"Missing resource file at {data_file}"

        with open(data_file, "r", encoding="utf-8") as f:
            resources = json.load(f)

        assert isinstance(resources, list)
        assert len(resources) == 102

        required_keys = {"topic", "title", "article_url", "github_url", "doc_url"}
        for idx, item in enumerate(resources):
            missing = required_keys - set(item.keys())
            assert not missing, f"Item {idx} missing fields: {missing}"
            for k in required_keys:
                assert item[k], f"Item {idx} has empty field '{k}'"

    def test_resume_rag_pipeline_file_exists_and_valid(self):
        """resume_rag_pipeline.json exists and contains gold-standard role benchmarks."""
        backend_dir = Path(__file__).resolve().parent.parent.parent
        rag_file = backend_dir / "app" / "data" / "resume_rag_pipeline.json"
        assert rag_file.exists(), f"Missing RAG pipeline file at {rag_file}"

        with open(rag_file, "r", encoding="utf-8") as f:
            pipeline_data = json.load(f)

        assert isinstance(pipeline_data, list)
        assert len(pipeline_data) > 0
        roles = [item["role"] for item in pipeline_data if "role" in item]
        assert "Full Stack Developer" in roles or "Backend Developer" in roles or len(roles) >= 5

    def test_validate_resources_script_via_cli(self):
        """Executes validate_resources.py --skip-network and asserts clean exit code 0."""
        backend_dir = Path(__file__).resolve().parent.parent.parent
        script_path = backend_dir / "scripts" / "validate_resources.py"
        assert script_path.exists(), f"Missing validation script at {script_path}"

        result = subprocess.run(
            [sys.executable, str(script_path), "--skip-network"],
            capture_output=True,
            text=True,
            cwd=str(backend_dir.parent)
        )
        assert result.returncode == 0, f"Script failed with output:\n{result.stderr}\n{result.stdout}"
        assert "Schema / local validation: OK" in result.stdout
        assert "Total resources: 102" in result.stdout


# ─────────────────────────────────────────────────────────────────────────────
# 3. Real-World Multi-Feature Lifecycle Scenario
# ─────────────────────────────────────────────────────────────────────────────

class TestUserLifecycleScenario:
    def test_candidate_registration_to_rate_limit_encounter(self, client, register_user, monkeypatch):
        """
        Simulates candidate user journey:
        1. Register user.
        2. Query market configurations for wizard dropdowns.
        3. Optimize LinkedIn profile.
        4. Exceed LinkedIn daily limit to trigger rate limit protection.
        """
        user = register_user()

        # Step 1: Query dynamic wizard configuration
        config_res = client.get("/market/config", headers=user["headers"])
        assert config_res.status_code == 200
        assert "Software Engineer" in config_res.json()["roles"]

        # Step 2: Generate LinkedIn Strategy
        mock_strategy = {
            "headlines": ["Headline 1", "Headline 2", "Headline 3"],
            "about_section": "About section text",
            "demanding_skills": ["Python", "FastAPI"],
            "ats_keywords_to_inject": ["REST"],
            "recruiter_search_trends": ["High demand"],
            "profile_density_advice": "Focus on metrics",
            "certifications": [],
            "outreach_templates": [],
            "featured_post_draft": "Draft post"
        }

        # First request consumes usage
        with patch("app.api.linkedin.run_linkedin_agent", return_value=mock_strategy):
            res1 = client.post(
                "/linkedin/optimize",
                json={"target_role": "Backend Architect"},
                headers=user["headers"]
            )
            assert res1.status_code == 200

        # Enforce strict daily limit of 1
        monkeypatch.setattr("app.core.config.settings.DEBUG", False)
        from app.core import rate_limit
        monkeypatch.setitem(rate_limit.DAILY_LIMITS, "linkedin", 1)

        # Second request should now encounter rate limit
        res_blocked = client.post(
            "/linkedin/optimize",
            json={"target_role": "Frontend Architect"},
            headers=user["headers"]
        )
        assert res_blocked.status_code == 429
        assert "limit" in res_blocked.json()["detail"].lower()
