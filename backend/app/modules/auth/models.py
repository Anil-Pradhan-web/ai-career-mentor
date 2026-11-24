import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, String
from sqlalchemy.orm import relationship

from app.core.database import Base


def _now():
    return datetime.now(timezone.utc)


def _uuid():
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=_uuid)
    email = Column(String, unique=True, nullable=False, index=True)
    name = Column(String, nullable=False)
    hashed_pw = Column(String, nullable=True)  # Null for OAuth users
    created_at = Column(DateTime(timezone=True), default=_now)

    # Relationships
    resumes = relationship("Resume", back_populates="user", cascade="all, delete")
    roadmaps = relationship("CareerRoadmap", back_populates="user", cascade="all, delete")
    market_analyses = relationship("MarketAnalysis", back_populates="user", cascade="all, delete")
    interview_sessions = relationship("InterviewSession", back_populates="user", cascade="all, delete")
    activity_logs = relationship("ActivityLog", back_populates="user", cascade="all, delete")
    career_analyses = relationship("CareerAnalysis", back_populates="user", cascade="all, delete")

    def __repr__(self):
        return f"<User id={self.id} email={self.email}>"

