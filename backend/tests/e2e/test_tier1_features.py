"""
Tier 1: Feature Coverage & API Contracts (Opaque-Box E2E Tests).

Verifies the primary behavior (happy paths and core isolated functionality)
across all 7 vertical feature slices:
  1. Auth Slice (≥6 tests)
  2. Resume Slice (≥5 tests)
  3. Roadmap Slice (≥6 tests)
  4. Market Slice (≥5 tests)
  5. LinkedIn Slice (≥5 tests)
  6. Interview Slice (≥5 tests)
  7. User Slice (≥5 tests)

Total: ≥37 tests.
"""
import uuid
import pytest
from unittest.mock import patch, MagicMock
from app.models.models import Resume, CareerRoadmap, MarketAnalysis, InterviewSession, ActivityLog
from app.core.config import settings


# ─────────────────────────────────────────────────────────────────────────────
# 1. Auth Slice Tests (≥6 tests)
# ─────────────────────────────────────────────────────────────────────────────

class TestAuthSlice:
    def test_auth_register_success(self, client):
        email = f"user-{uuid.uuid4().hex[:8]}@example.com"
        response = client.post("/auth/register", json={
            "name": "Jane Developer",
            "email": email,
            "password": "SecurePassword123!"
        })
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"].lower() == "bearer"
        assert data["email"] == email.lower()
        assert data["name"] == "Jane Developer"

    def test_auth_register_duplicate_email_rejected(self, client, register_user):
        user = register_user(email="duplicate@example.com")
        response = client.post("/auth/register", json={
            "name": "Another User",
            "email": "duplicate@example.com",
            "password": "Password456!"
        })
        assert response.status_code == 400
        assert "Email already registered" in response.json()["detail"]

    def test_auth_login_success(self, client, register_user):
        user = register_user()
        response = client.post("/auth/login", json={
            "email": user["email"],
            "password": user["password"]
        })
        assert response.status_code == 200
        data = response.json()
        assert data["access_token"]
        assert data["refresh_token"]

    def test_auth_login_invalid_credentials_rejected(self, client, register_user):
        user = register_user()
        # Wrong password
        res_wrong_pw = client.post("/auth/login", json={
            "email": user["email"],
            "password": "WrongPassword!"
        })
        assert res_wrong_pw.status_code == 401
        assert "Invalid credentials" in res_wrong_pw.json()["detail"]

        # Non-existent user
        res_no_user = client.post("/auth/login", json={
            "email": "doesnotexist@example.com",
            "password": "Password123!"
        })
        assert res_no_user.status_code == 401

    def test_auth_refresh_token_rotation(self, client, register_user):
        user = register_user()
        response = client.post("/auth/refresh", json={
            "refresh_token": user["refresh_token"]
        })
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"].lower() == "bearer"

    def test_auth_google_login_flow(self, client):
        mock_idinfo = {
            "email": f"google-user-{uuid.uuid4().hex[:6]}@gmail.com",
            "email_verified": True,
            "name": "Google Tester",
            "sub": "google-oauth-12345"
        }
        with patch("google.oauth2.id_token.verify_oauth2_token", return_value=mock_idinfo):
            response = client.post("/auth/google", json={
                "credential": "mock-google-id-token.part1.part2"
            })
            assert response.status_code == 200
            data = response.json()
            assert data["access_token"]
            assert data["email"] == mock_idinfo["email"]


# ─────────────────────────────────────────────────────────────────────────────
# 2. Resume Slice Tests (≥5 tests)
# ─────────────────────────────────────────────────────────────────────────────

class TestResumeSlice:
    def test_resume_upload_valid_pdf_extracts_text(self, client, register_user, sample_pdf_bytes):
        user = register_user()
        response = client.post(
            "/resume/upload",
            files={"file": ("resume.pdf", sample_pdf_bytes, "application/pdf")},
            headers=user["headers"]
        )
        assert response.status_code == 200
        data = response.json()
        assert data["filename"] == "resume.pdf"
        assert data["char_count"] > 0
        assert "preview" in data
        assert "Senior Software Engineer" in data["full_text"]

    def test_resume_upload_rejects_non_pdf_extension(self, client, register_user):
        user = register_user()
        response = client.post(
            "/resume/upload",
            files={"file": ("resume.docx", b"word doc contents", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
            headers=user["headers"]
        )
        assert response.status_code == 400
        assert "Only PDF files are accepted" in response.json()["detail"]

    def test_resume_upload_rejects_corrupted_pdf_header(self, client, register_user):
        user = register_user()
        response = client.post(
            "/resume/upload",
            files={"file": ("fake.pdf", b"This is not a real PDF file header", "application/pdf")},
            headers=user["headers"]
        )
        assert response.status_code == 400
        assert "Invalid PDF file content" in response.json()["detail"]

    def test_resume_upload_unauthenticated_rejected(self, client, sample_pdf_bytes):
        response = client.post(
            "/resume/upload",
            files={"file": ("resume.pdf", sample_pdf_bytes, "application/pdf")},
        )
        assert response.status_code == 401

    def test_resume_analyze_deterministic_ats_engine(self, client, register_user, sample_pdf_bytes):
        user = register_user()
        from app.core.resume.ats_engine import analyze_resume_deterministically
        result = analyze_resume_deterministically(
            "Senior Backend Engineer with 5 years experience in Python, FastAPI, Docker, and PostgreSQL. Built REST APIs.",
            target_role="Backend Developer"
        )
        assert "technical_skills" in result
        assert "ats_score" in result
        assert result["ats_score"] > 0
        assert "ats_score_breakdown" in result
        assert "experience_breakdown" in result


# ─────────────────────────────────────────────────────────────────────────────
# 3. Roadmap Slice Tests (≥6 tests)
# ─────────────────────────────────────────────────────────────────────────────

class TestRoadmapSlice:
    def test_roadmap_generate_success(self, client, register_user):
        user = register_user()
        mock_roadmap_structure = [
            {"week": i + 1, "topic": f"Topic for Week {i + 1}", "learning_goals": ["Goal 1", "Goal 2"], "mini_project": f"Build project for week {i + 1}."}
            for i in range(8)
        ]
        with patch("app.modules.roadmap.service.run_roadmap_structure", return_value=mock_roadmap_structure):
            response = client.post(
                "/roadmap/generate",
                json={
                    "target_role": "Full Stack Engineer",
                    "skill_gaps": ["React", "FastAPI", "Docker", "PostgreSQL"],
                },
                headers=user["headers"]
            )
            assert response.status_code == 200
            data = response.json()
            assert data["target_role"] == "Full Stack Engineer"
            assert len(data["weeks"]) == 8
            assert data["weeks"][0]["week"] == 1
            assert "mini_project" in data["weeks"][0]

    def test_roadmap_generate_empty_role_rejected(self, client, register_user):
        user = register_user()
        response = client.post(
            "/roadmap/generate",
            json={"target_role": "   ", "skill_gaps": ["React"]},
            headers=user["headers"]
        )
        assert response.status_code == 400
        assert "target_role must not be empty" in response.json()["detail"]

    def test_roadmap_generate_empty_gaps_rejected(self, client, register_user):
        user = register_user()
        response = client.post(
            "/roadmap/generate",
            json={"target_role": "Data Engineer", "skill_gaps": []},
            headers=user["headers"]
        )
        assert response.status_code == 400
        assert "skill_gaps list must not be empty" in response.json()["detail"]

    def test_roadmap_history_retrieval(self, client, register_user, db):
        user = register_user()
        # Insert a saved roadmap record
        rm = CareerRoadmap(
            user_id=user["name"], # or id
            target_role="DevOps Specialist",
            steps=[{"week": 1, "topic": "Linux & Bash", "completed": False}]
        )
        # Fetch current user from DB to get actual ID
        db_user = db.query(Resume).first()
        from app.models.models import User
        u = db.query(User).filter(User.email == user["email"]).first()
        rm.user_id = u.id
        db.add(rm)
        db.commit()

        response = client.get("/roadmap/history", headers=user["headers"])
        assert response.status_code == 200
        data = response.json()
        assert "history" in data
        assert len(data["history"]) >= 1
        assert data["history"][0]["target_role"] == "DevOps Specialist"

    def test_roadmap_toggle_week_progress(self, client, register_user, db):
        user = register_user()
        from app.models.models import User
        u = db.query(User).filter(User.email == user["email"]).first()
        rm = CareerRoadmap(
            user_id=u.id,
            target_role="Cloud Architect",
            steps=[
                {"week": 1, "topic": "Networking", "completed": False},
                {"week": 2, "topic": "Kubernetes", "completed": False}
            ]
        )
        db.add(rm)
        db.commit()
        db.refresh(rm)

        toggle_res = client.put(
            f"/roadmap/{rm.id}/toggle-week/1",
            headers=user["headers"]
        )
        assert toggle_res.status_code == 200
        updated = toggle_res.json()
        assert updated["weeks"][0]["completed"] is True

    def test_roadmap_delete_success(self, client, register_user, db):
        user = register_user()
        from app.models.models import User
        u = db.query(User).filter(User.email == user["email"]).first()
        rm = CareerRoadmap(
            user_id=u.id,
            target_role="Mobile Developer",
            steps=[{"week": 1, "topic": "Flutter Basics", "completed": True}]
        )
        db.add(rm)
        db.commit()
        db.refresh(rm)

        del_res = client.delete(f"/roadmap/{rm.id}", headers=user["headers"])
        assert del_res.status_code == 200
        assert del_res.json()["message"] == "Roadmap deleted successfully"


# ─────────────────────────────────────────────────────────────────────────────
# 4. Market Slice Tests (≥5 tests)
# ─────────────────────────────────────────────────────────────────────────────

class TestMarketSlice:
    def test_market_config_endpoint(self, client, register_user):
        user = register_user()
        response = client.get("/market/config", headers=user["headers"])
        assert response.status_code == 200
        data = response.json()
        assert "locations" in data
        assert "roles" in data
        assert "companies" in data
        assert "seniorities" in data
        assert len(data["locations"]) > 0
        assert len(data["roles"]) > 0

    def test_market_trends_success(self, client, register_user):
        user = register_user()
        response = client.get(
            "/market/trends?role=Backend%20Engineer&location=Bangalore,%20India&seniority=Senior",
            headers=user["headers"]
        )
        assert response.status_code == 200
        data = response.json()
        assert data["role"] == "Backend Engineer"
        assert data["location"] == "Bangalore, India"
        assert "market_trend" in data
        assert "salary_range" in data
        assert "hiring_volume" in data
        assert "summary" in data

    def test_market_trends_unauthenticated_rejected(self, client):
        response = client.get("/market/trends?role=Frontend%20Developer&location=Remote")
        assert response.status_code == 401

    def test_market_history_retrieval(self, client, register_user, db):
        user = register_user()
        from app.models.models import User
        u = db.query(User).filter(User.email == user["email"]).first()
        ma = MarketAnalysis(
            user_id=u.id,
            target_role="AI Engineer",
            location="San Francisco, CA",
            analysis={
                "role": "AI Engineer",
                "location": "San Francisco, CA",
                "market_trend": "High demand",
                "salary_range": {"formatted": "$140k - $210k"}
            }
        )
        db.add(ma)
        db.commit()

        history_res = client.get("/market/history", headers=user["headers"])
        assert history_res.status_code == 200
        records = history_res.json()
        assert len(records) >= 1
        assert records[0]["target_role"] == "AI Engineer"

    def test_market_delete_analysis(self, client, register_user, db):
        user = register_user()
        from app.models.models import User
        u = db.query(User).filter(User.email == user["email"]).first()
        ma = MarketAnalysis(
            user_id=u.id,
            target_role="Security Engineer",
            location="London, UK",
            analysis={"role": "Security Engineer"}
        )
        db.add(ma)
        db.commit()
        db.refresh(ma)

        del_res = client.delete(f"/market/{ma.id}", headers=user["headers"])
        assert del_res.status_code == 200
        assert del_res.json()["message"] == "Market analysis deleted successfully"


# ─────────────────────────────────────────────────────────────────────────────
# 5. LinkedIn Slice Tests (≥5 tests)
# ─────────────────────────────────────────────────────────────────────────────

class TestLinkedInSlice:
    def test_linkedin_optimize_success(self, client, register_user):
        user = register_user()
        mock_strategy = {
            "headlines": [
                "Software Engineer | React, Next.js, Node.js 💻",
                "Full Stack Developer | Building Scalable Systems 🚀",
                "Backend Specialist | Python, FastAPI & Distributed Systems 🛠️"
            ],
            "about_section": "👋 Hi there! I am a passionate engineer.\n\n🎯 Core Focus:\n• Clean APIs\n• Database optimization\n\n📫 Let's connect!",
            "demanding_skills": ["Python", "FastAPI", "Docker", "PostgreSQL"],
            "ats_keywords_to_inject": ["Scalability", "Microservices", "REST APIs"],
            "recruiter_search_trends": ["Increasing demand for high-performance Python services"],
            "profile_density_advice": "Highlight quantified outcomes and system scale.",
            "certifications": ["AWS Certified Solutions Architect"],
            "outreach_templates": [
                {"target": "Technical Recruiter", "subject": "Inquiry", "message": "Hi, interested in backend roles."},
                {"target": "Engineering Manager", "subject": "Architecture note", "message": "Loved your engineering blog post."},
                {"target": "Alumni", "subject": "Quick question", "message": "Would love 5 minutes of advice."}
            ],
            "featured_post_draft": "🚀 Just deployed a modular backend with sub-10ms response times!"
        }
        with patch("app.modules.linkedin.service.run_linkedin_agent", return_value=mock_strategy):
            response = client.post(
                "/linkedin/optimize",
                json={"target_role": "Backend Engineer"},
                headers=user["headers"]
            )
            assert response.status_code == 200
            data = response.json()
            assert "strategy" in data
            strat = data["strategy"]
            assert len(strat["headlines"]) == 3
            assert len(strat["outreach_templates"]) == 3
            assert "featured_post_draft" in strat

    def test_linkedin_optimize_empty_role_rejected(self, client, register_user):
        user = register_user()
        response = client.post(
            "/linkedin/optimize",
            json={"target_role": " "},
            headers=user["headers"]
        )
        assert response.status_code == 400
        assert "Target role is required" in response.json()["detail"]

    def test_linkedin_optimize_unauthenticated_rejected(self, client):
        response = client.post("/linkedin/optimize", json={"target_role": "Data Analyst"})
        assert response.status_code == 401

    def test_linkedin_fallback_strategy_structure(self):
        from app.modules.linkedin.service import _get_fallback_linkedin_strategy
        fallback = _get_fallback_linkedin_strategy(
            "Cloud Engineer",
            strengths=["Terraform", "Kubernetes"],
            gaps=["Golang"]
        )
        assert len(fallback["headlines"]) == 3
        assert len(fallback["outreach_templates"]) == 3
        assert "Cloud Engineer" in fallback["about_section"]
        assert len(fallback["demanding_skills"]) > 0

    def test_linkedin_cached_response_behavior(self, client, register_user):
        user1 = register_user()
        user2 = register_user()
        mock_strategy = {
            "headlines": ["Headline 1", "Headline 2", "Headline 3"],
            "about_section": "About section",
            "demanding_skills": ["Skill"],
            "ats_keywords_to_inject": ["Key"],
            "recruiter_search_trends": ["Trend"],
            "profile_density_advice": "Advice",
            "certifications": ["Cert"],
            "outreach_templates": [],
            "featured_post_draft": "Draft"
        }
        with patch("app.modules.linkedin.service.run_linkedin_agent", return_value=mock_strategy) as mock_agent:
            res1 = client.post(
                "/linkedin/optimize",
                json={"target_role": "QA Engineer"},
                headers=user1["headers"]
            )
            assert res1.status_code == 200
            assert res1.json()["cached"] is False
            assert mock_agent.call_count == 1

            # Same user cannot bypass the strict 1/day limit on a repeat run
            res_repeat = client.post(
                "/linkedin/optimize",
                json={"target_role": "QA Engineer"},
                headers=user1["headers"]
            )
            assert res_repeat.status_code == 429

            # Another user with matching inputs receives the cached strategy cleanly
            res2 = client.post(
                "/linkedin/optimize",
                json={"target_role": "QA Engineer"},
                headers=user2["headers"]
            )
            assert res2.status_code == 200
            assert res2.json()["cached"] is True
            assert mock_agent.call_count == 1


# ─────────────────────────────────────────────────────────────────────────────
# 6. Interview Slice Tests (≥5 tests)
# ─────────────────────────────────────────────────────────────────────────────

class TestInterviewSlice:
    def test_interview_history_empty_initially(self, client, register_user):
        user = register_user()
        response = client.get("/interview/history", headers=user["headers"])
        assert response.status_code == 200
        assert response.json()["history"] == []

    def test_interview_get_session_not_found(self, client, register_user):
        user = register_user()
        response = client.get("/interview/non-existent-session-id", headers=user["headers"])
        assert response.status_code == 404
        assert "Interview not found" in response.json()["detail"]

    def test_interview_delete_session_not_found(self, client, register_user):
        user = register_user()
        response = client.delete("/interview/non-existent-session-id", headers=user["headers"])
        assert response.status_code == 404
        assert "Interview not found" in response.json()["detail"]

    def test_interview_curated_company_profiles_and_constants(self):
        from app.core.interview.constants import COMPANY_PROFILES, COMPANY_PROFILE_BY_NAME, INTERVIEW_MODES
        assert len(COMPANY_PROFILES) == 100
        assert len(COMPANY_PROFILE_BY_NAME) == 100
        assert all(c.get("domain") and c.get("interviewStyle") for c in COMPANY_PROFILES)
        assert any(c["name"] == "Google" for c in COMPANY_PROFILES)
        assert any(c["name"] == "Amazon" for c in COMPANY_PROFILES)
        assert "quick_drill" not in INTERVIEW_MODES
        assert "topic_drill" not in INTERVIEW_MODES
        assert "full_mock" in INTERVIEW_MODES
        assert INTERVIEW_MODES["full_mock"]["default_questions"] == 6

    def test_interview_session_persistence_and_retrieval(self, client, register_user, db):
        user = register_user()
        from app.models.models import User
        u = db.query(User).filter(User.email == user["email"]).first()
        sess_id = f"mock-sess-{uuid.uuid4().hex[:8]}"
        session_record = InterviewSession(
            id=sess_id,
            user_id=u.id,
            target_role="Site Reliability Engineer",
            score=88.5,
            status="completed",
            chat_history=[
                {"role": "interviewer", "content": "How do you manage incident response?"},
                {"role": "candidate", "content": "Using blameless post-mortems and automated alerts."}
            ]
        )
        db.add(session_record)
        db.commit()

        # Retrieve details
        detail_res = client.get(f"/interview/{sess_id}", headers=user["headers"])
        assert detail_res.status_code == 200
        detail = detail_res.json()
        assert detail["id"] == sess_id
        assert detail["score"] == 88.5
        assert detail["status"] == "completed"
        assert len(detail["chat_history"]) == 2

        # Verify appears in history
        hist_res = client.get("/interview/history", headers=user["headers"])
        assert hist_res.status_code == 200
        assert any(item["id"] == sess_id for item in hist_res.json()["history"])

        # Delete session
        del_res = client.delete(f"/interview/{sess_id}", headers=user["headers"])
        assert del_res.status_code == 200
        assert del_res.json()["message"] == "Interview deleted successfully"


# ─────────────────────────────────────────────────────────────────────────────
# 7. User Slice Tests (≥5 tests)
# ─────────────────────────────────────────────────────────────────────────────

class TestUserSlice:
    def test_user_stats_new_user_baseline(self, client, register_user):
        user = register_user()
        response = client.get("/user/stats", headers=user["headers"])
        assert response.status_code == 200
        data = response.json()
        assert "usageToday" in data
        assert "dailyLimits" in data
        assert "gapBlockDays" in data
        assert "weeklyActivity" in data
        assert "monthlyActivity" in data
        assert "streak" in data
        assert data["streak"] == 0
        assert len(data["weeklyActivity"]) == 7
        assert len(data["monthlyActivity"]) == 4

    def test_user_stats_unauthenticated_rejected(self, client):
        response = client.get("/user/stats")
        assert response.status_code == 401

    def test_user_stats_streak_calculation_with_activity(self, client, register_user, db):
        user = register_user()
        from app.models.models import User
        from datetime import datetime, timezone
        u = db.query(User).filter(User.email == user["email"]).first()
        
        # Add today's activity log
        log = ActivityLog(
            user_id=u.id,
            action="Completed Interview Drill",
            feature="interview",
            created_at=datetime.now(timezone.utc)
        )
        db.add(log)
        db.commit()

        response = client.get("/user/stats", headers=user["headers"])
        assert response.status_code == 200
        assert response.json()["streak"] >= 1

    def test_user_stats_activity_log_populated(self, client, register_user, db):
        user = register_user()
        from app.models.models import User
        u = db.query(User).filter(User.email == user["email"]).first()
        log1 = ActivityLog(user_id=u.id, action="Uploaded Resume", feature="resume")
        log2 = ActivityLog(user_id=u.id, action="Generated Roadmap", feature="roadmap")
        db.add_all([log1, log2])
        db.commit()

        response = client.get("/user/stats", headers=user["headers"])
        assert response.status_code == 200
        data = response.json()
        assert len(data["activityLog"]) >= 2
        actions = [item["label"] for item in data["activityLog"]]
        assert "Uploaded Resume" in actions
        assert "Generated Roadmap" in actions

    def test_user_stats_gap_blocks_exposure(self, client, register_user):
        user = register_user()
        response = client.get("/user/stats", headers=user["headers"])
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data["gapBlocks"], dict)
        assert "gapBlockDays" in data
        assert data["gapBlockDays"]["interview"] >= 1

    def test_user_stats_today_action_count_persists_from_activity_log(self, client, register_user, db):
        user = register_user()
        from datetime import datetime, timezone
        from app.models.models import User
        from app.core.rate_limit import reset_in_memory_fallbacks

        u = db.query(User).filter(User.email == user["email"]).first()
        db.add(ActivityLog(
            user_id=u.id,
            action="Started Mock Interview for Software Engineer",
            feature="interview",
            created_at=datetime.now(timezone.utc),
        ))
        db.commit()

        # Simulate server restart wiping volatile in-memory rate-limit counters
        reset_in_memory_fallbacks()

        response = client.get("/user/stats", headers=user["headers"])
        assert response.status_code == 200
        data = response.json()
        assert data["todayActionCount"] >= 1
        assert data["weeklyActivity"][-1]["actions"] >= 1
        assert data["activityLog"][0]["time"].endswith("Z")

    def test_user_stats_quotas_and_cooldowns_persist_from_activity_log(self, client, register_user, db):
        user = register_user()
        from datetime import datetime, timedelta, timezone
        from app.models.models import User, Resume
        from app.core.rate_limit import reset_in_memory_fallbacks

        u = db.query(User).filter(User.email == user["email"]).first()
        now = datetime.now(timezone.utc)
        db.add(Resume(
            user_id=u.id,
            filename="candidate_cv.pdf",
            parsed_content={"target_role": "Backend Developer", "ats_score": 82},
        ))
        db.add_all([
            ActivityLog(
                user_id=u.id,
                action="Researched Market for Backend Developer",
                feature="market",
                created_at=now,
            ),
            ActivityLog(
                user_id=u.id,
                action="Analyzed Resume",
                feature="resume",
                created_at=now - timedelta(days=2),
            ),
            ActivityLog(
                user_id=u.id,
                action="Generated Roadmap for Backend Developer (Fallback)",
                feature="roadmap",
                created_at=now,
            ),
        ])
        db.commit()

        reset_in_memory_fallbacks()

        response = client.get("/user/stats", headers=user["headers"])
        assert response.status_code == 200
        data = response.json()
        assert data["lastResumeFilename"] == "candidate_cv.pdf"
        assert data["usageToday"]["market"] >= 1
        assert data["usageToday"]["roadmap"] == 0  # Fallback run does not consume quota
        assert data["usageToday"]["resume"] >= 1
        assert data["gapBlocks"].get("resume", 0) > 2 * 86400
        market_logs = [entry for entry in data["activityLog"] if "Market" in entry["label"]]
        assert market_logs and market_logs[0]["color"] == "#10b981"

    def test_user_stats_tz_offset_day_bucketing(self, client, register_user, db):
        user = register_user()
        from datetime import datetime, timedelta, timezone
        from app.models.models import User

        u = db.query(User).filter(User.email == user["email"]).first()
        now_utc = datetime.now(timezone.utc)
        ist_today_start_utc = (now_utc + timedelta(minutes=330)).replace(
            hour=0, minute=0, second=0, microsecond=0
        ) - timedelta(minutes=330)
        # 00:10 AM IST today == 18:40 UTC previous UTC day when IST date == UTC date,
        # or test when UTC date differs by logging inside the 00:00..05:30 IST window.
        early_ist_utc = ist_today_start_utc + timedelta(minutes=10)
        db.add(ActivityLog(
            user_id=u.id,
            action="Started Mock Interview for Software Engineer",
            feature="interview",
            created_at=early_ist_utc,
        ))
        db.commit()

        res_ist = client.get("/user/stats", params={"tz_offset": -330}, headers=user["headers"])
        assert res_ist.status_code == 200
        ist_data = res_ist.json()
        assert ist_data["weeklyActivity"][-1]["actions"] >= 1
        assert ist_data["todayActionCount"] >= 1
        assert ist_data["streak"] >= 1
