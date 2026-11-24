"""
SQLAlchemy ORM Models — All database tables defined here.

Tables:
  - users           → User accounts
  - resumes         → Uploaded + parsed resumes
  - career_roadmaps → AI-generated learning roadmaps
  - interview_sessions → Mock interview history + scores
"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, Column, DateTime, Float, ForeignKey, String, Text, Integer, Date
from sqlalchemy.orm import relationship

from app.core.database import Base
from app.modules.auth.models import User
from app.modules.user.models import ActivityLog


def _now():
    return datetime.now(timezone.utc)


def _uuid():
    return str(uuid.uuid4())





# ── Resume ────────────────────────────────────────────────────────────────────
class Resume(Base):
    __tablename__ = "resumes"

    id              = Column(String, primary_key=True, default=_uuid)
    user_id         = Column(String, ForeignKey("users.id"), nullable=False)
    filename        = Column(String, nullable=False)
    parsed_content  = Column(JSON, nullable=True)   # AI analysis result stored as JSON
    raw_text        = Column(Text, nullable=True)    # extracted plain text from PDF
    uploaded_at     = Column(DateTime(timezone=True), default=_now)

    user = relationship("User", back_populates="resumes")

    def __repr__(self):
        return f"<Resume id={self.id} user_id={self.user_id}>"


# ── CareerRoadmap ─────────────────────────────────────────────────────────────
class CareerRoadmap(Base):
    __tablename__ = "career_roadmaps"

    id          = Column(String, primary_key=True, default=_uuid)
    user_id     = Column(String, ForeignKey("users.id"), nullable=False)
    target_role = Column(String, nullable=False)
    steps       = Column(JSON, nullable=True)    # list of weekly plan steps
    created_at  = Column(DateTime(timezone=True), default=_now)

    user = relationship("User", back_populates="roadmaps")

    def __repr__(self):
        return f"<CareerRoadmap id={self.id} role={self.target_role}>"


# ── InterviewSession ──────────────────────────────────────────────────────────
# MarketAnalysis
class MarketAnalysis(Base):
    __tablename__ = "market_analyses"

    id          = Column(String, primary_key=True, default=_uuid)
    user_id     = Column(String, ForeignKey("users.id"), nullable=False)
    target_role = Column(String, nullable=False)
    location    = Column(String, nullable=False)
    analysis    = Column(JSON, nullable=True)
    created_at  = Column(DateTime(timezone=True), default=_now)

    user = relationship("User", back_populates="market_analyses")

    def __repr__(self):
        return f"<MarketAnalysis id={self.id} role={self.target_role} location={self.location}>"


# InterviewSession
class InterviewSession(Base):
    __tablename__ = "interview_sessions"

    id           = Column(String, primary_key=True, default=_uuid)
    user_id      = Column(String, ForeignKey("users.id"), nullable=False)
    target_role  = Column(String, nullable=False)
    chat_history = Column(JSON, nullable=True)    # list of {role, content} dicts
    score        = Column(Float, nullable=True)   # final score out of 100
    status       = Column(String, default="in_progress")  # in_progress | completed
    created_at   = Column(DateTime(timezone=True), default=_now)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", back_populates="interview_sessions")

    def __repr__(self):
        return f"<InterviewSession id={self.id} role={self.target_role} score={self.score}>"





# ── DailyAnalytics ────────────────────────────────────────────────────────────
class DailyAnalytics(Base):
    __tablename__ = "daily_analytics"

    id             = Column(String, primary_key=True, default=_uuid)
    date           = Column(Date, unique=True, nullable=False, index=True)
    total_requests = Column(Integer, default=0)
    total_tokens   = Column(Integer, default=0)
    estimated_cost = Column(Float, default=0.0)
    fallback_count = Column(Integer, default=0)
    error_count    = Column(Integer, default=0)
    groq_cost      = Column(Float, default=0.0)
    nvidia_cost    = Column(Float, default=0.0)
    google_cost    = Column(Float, default=0.0)
    openrouter_cost = Column(Float, default=0.0)

    def __repr__(self):
        return f"<DailyAnalytics date={self.date} cost={self.estimated_cost}>"


# ── CareerAnalysis ────────────────────────────────────────────────────────────
class CareerAnalysis(Base):
    __tablename__ = "career_analyses"

    id              = Column(String, primary_key=True, default=_uuid)
    user_id         = Column(String, ForeignKey("users.id"), nullable=False)
    target_role     = Column(String, nullable=False)
    location        = Column(String, nullable=False)
    resume_analysis = Column(JSON, nullable=True)
    market_analysis = Column(JSON, nullable=True)
    roadmap         = Column(JSON, nullable=True)
    linkedin_strategy = Column(JSON, nullable=True)
    executive_summary = Column(JSON, nullable=True)
    created_at      = Column(DateTime(timezone=True), default=_now)

    user = relationship("User", back_populates="career_analyses")

    def __repr__(self):
        return f"<CareerAnalysis id={self.id} role={self.target_role}>"
