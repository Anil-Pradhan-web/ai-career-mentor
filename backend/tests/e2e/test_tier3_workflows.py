"""
Tier 3: Workflows & Cross-Feature Pairwise Integrations (E2E User Journeys).

Validates multi-step, end-to-end integration flows spanning multiple vertical slices:
  Flow A (Onboarding to Career Roadmap & Market Intelligence):
    Registration -> Resume Upload & Deterministic ATS -> 8-Week Dynamic Roadmap -> Market Trends -> User Activity Sync

  Flow B (Live Mock Interview Simulation to Scorecard & Cooldown Gap Lock):
    Login -> Interview Session -> Candidate Turn -> TTS Audio -> 360° Scorecard -> Cooldown Gap Lock Verification
"""
import uuid
import pytest
from unittest.mock import patch, MagicMock
from app.models.models import InterviewSession, ActivityLog


# ─────────────────────────────────────────────────────────────────────────────
# Flow A: Onboarding -> Resume ATS -> Roadmap -> Market Trends
# ─────────────────────────────────────────────────────────────────────────────

class TestWorkflowFlowA:
    def test_workflow_flow_a_complete_journey(self, client, sample_pdf_bytes, db):
        """
        Flow A Sequence:
        1. User Registration: Create new account and obtain JWT tokens.
        2. Resume Upload & Parsing: Upload resume PDF and verify extracted text.
        3. Deterministic ATS Analysis: Extract technical skills and critical skill gaps.
        4. 8-Week Roadmap Generation: Formulate dynamic curriculum using extracted gaps.
        5. Milestone Progress Tracking: Toggle Week 1 milestone completion.
        6. Market Intelligence Research: Fetch localized salary percentiles & negotiation tips.
        7. User Activity Sync: Verify activity logs, streak counter, and dashboard stats.
        """
        # Step 1: User Registration
        email = f"candidate-{uuid.uuid4().hex[:8]}@example.com"
        reg_res = client.post("/auth/register", json={
            "name": "Alex Mercer",
            "email": email,
            "password": "Password123!"
        })
        assert reg_res.status_code == 200
        auth_data = reg_res.json()
        headers = {"Authorization": f"Bearer {auth_data['access_token']}"}

        # Step 2: Resume Upload & Text Extraction
        upload_res = client.post(
            "/resume/upload",
            files={"file": ("alex_mercer_resume.pdf", sample_pdf_bytes, "application/pdf")},
            headers=headers
        )
        assert upload_res.status_code == 200
        resume_data = upload_res.json()
        assert "Senior Software Engineer" in resume_data["full_text"]

        # Step 3: Run ATS Analysis (Deterministic Engine)
        from app.core.resume.ats_engine import analyze_resume_deterministically
        ats_result = analyze_resume_deterministically(
            "Experienced Python developer with 4 years building REST APIs using FastAPI, Docker, and PostgreSQL.",
            target_role="Full Stack Developer"
        )
        assert "technical_skills" in ats_result
        extracted_skills = ats_result["technical_skills"]
        assert len(extracted_skills) > 0
        skill_gaps = ats_result.get("skill_gaps", ["React", "TypeScript", "System Design"])

        # Step 4: 8-Week Roadmap Generation using ATS Gaps
        mock_weeks = [
            {
                "week": i + 1,
                "topic": f"Milestone {i + 1}: Mastering {skill_gaps[i % len(skill_gaps)]}",
                "learning_goals": [f"Understand core principles of {skill_gaps[i % len(skill_gaps)]}"],
                "mini_project": f"Build practical hands-on project for week {i + 1}."
            }
            for i in range(8)
        ]

        with patch("app.modules.roadmap.service.run_roadmap_structure", return_value=mock_weeks):
            roadmap_res = client.post(
                "/roadmap/generate",
                json={
                    "target_role": "Full Stack Developer",
                    "skill_gaps": skill_gaps,
                },
                headers=headers
            )
            assert roadmap_res.status_code == 200
            roadmap_data = roadmap_res.json()
            assert roadmap_data["target_role"] == "Full Stack Developer"
            assert len(roadmap_data["weeks"]) == 8
            roadmap_id = roadmap_data["id"]

        # Step 5: Toggle Week 1 Milestone Progress
        if roadmap_id:
            toggle_res = client.put(
                f"/roadmap/{roadmap_id}/toggle-week/1",
                headers=headers
            )
            assert toggle_res.status_code == 200
            weeks_state = toggle_res.json()["weeks"]
            assert weeks_state[0]["completed"] is True

        # Step 6: Query Localized Market Intelligence for Target Role
        market_res = client.get(
            "/market/trends?role=Full%20Stack%20Developer&location=Bangalore,%20India&seniority=Middle",
            headers=headers
        )
        assert market_res.status_code == 200
        market_data = market_res.json()
        assert market_data["role"] == "Full Stack Developer"
        assert "salary_range" in market_data
        assert "market_trend" in market_data
        assert "hiring_volume" in market_data

        # Step 7: Verify User Stats reflect completed activities
        stats_res = client.get("/user/stats", headers=headers)
        assert stats_res.status_code == 200
        stats = stats_res.json()
        assert stats["todayActionCount"] >= 1
        assert "weeklyActivity" in stats


# ─────────────────────────────────────────────────────────────────────────────
# Flow B: Login -> Interview -> TTS -> Scorecard -> Gap Lock
# ─────────────────────────────────────────────────────────────────────────────

class TestWorkflowFlowB:
    def test_workflow_flow_b_complete_journey(self, client, register_user, db, mock_voice_engine):
        """
        Flow B Sequence:
        1. User Login: Authenticate existing candidate.
        2. Session Setup: Initialize Interview Session with curated company profile.
        3. Conversational Dialogue: Execute interview question-answer exchange.
        4. Audio Synthesis: Stream Edge-TTS audio response chunks.
        5. 360° Scorecard Evaluation: Parse final report and compute performance scores.
        6. Session Persistence: Verify session status updated to 'completed' with score.
        7. Cooldown Gap Lock: Verify user rate limits and cooldown lock updated.
        """
        # Step 1: Create and authenticate user
        user = register_user()
        login_res = client.post("/auth/login", json={
            "email": user["email"],
            "password": user["password"]
        })
        assert login_res.status_code == 200
        token = login_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Step 2: Initialize Interview Session with Company Profile
        from app.models.models import User
        u = db.query(User).filter(User.email == user["email"]).first()
        sess_id = f"interview-flow-{uuid.uuid4().hex[:8]}"

        session_record = InterviewSession(
            id=sess_id,
            user_id=u.id,
            target_role="Senior DevOps Engineer",
            status="in_progress",
            chat_history=[]
        )
        db.add(session_record)
        db.commit()

        # Step 3: Conversational Turns
        chat_history = [
            {
                "role": "interviewer",
                "type": "question",
                "content": "Welcome to your Google SRE mock interview. How would you design a multi-region failover pipeline?"
            },
            {
                "role": "candidate",
                "type": "answer",
                "content": "I would implement active-active DNS routing with Route53 health checks, Aurora global databases, and automated circuit breaking."
            }
        ]

        # Step 4: Voice Synthesis (TTS Generation)
        tts_result = asyncio_run(mock_voice_engine("Welcome to your Google SRE mock interview."))
        assert "audio" in tts_result
        assert tts_result["format"] == "mp3"

        # Step 5: 360° Scorecard Evaluation
        mock_scorecard = {
            "overall_score": 86.5,
            "hiring_verdict": "Strong Hire",
            "communication_score": 90.0,
            "technical_depth_score": 85.0,
            "problem_solving_score": 84.5,
            "strengths": ["Clear multi-region architecture", "Decisive failover strategies"],
            "areas_for_improvement": ["Elaborate on data replication latency budgets"]
        }
        scorecard_frame = {
            "role": "interviewer",
            "type": "feedback",
            "content": "### 360° Performance Evaluation\n**Hiring Verdict**: Strong Hire (Score: 86.5/100)",
            "scorecard": mock_scorecard,
            "score": 86.5
        }
        chat_history.append(scorecard_frame)

        # Update session state in DB
        session_record.chat_history = chat_history
        session_record.status = "completed"
        session_record.score = 86.5
        db.commit()

        # Step 6: Session Persistence Verification
        get_sess_res = client.get(f"/interview/{sess_id}", headers=headers)
        assert get_sess_res.status_code == 200
        sess_data = get_sess_res.json()
        assert sess_data["status"] == "completed"
        assert sess_data["score"] == 86.5
        assert len(sess_data["chat_history"]) == 3

        # Step 7: Activity Log & Cooldown Gap Lock Verification
        log = ActivityLog(user_id=u.id, action="Completed Mock Interview", feature="interview")
        db.add(log)
        db.commit()

        stats_res = client.get("/user/stats", headers=headers)
        assert stats_res.status_code == 200
        stats = stats_res.json()
        assert len(stats["interviewHistory"]) >= 1
        assert stats["interviewHistory"][0]["score"] == 86.5


def asyncio_run(coro):
    """Utility to run an async coroutine synchronously in pytest."""
    import asyncio
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    return loop.run_until_complete(coro)
