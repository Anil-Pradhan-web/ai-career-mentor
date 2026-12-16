import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, ForeignKey, Index, String
from sqlalchemy.orm import relationship

from app.core.database import Base


def _now():
    return datetime.now(timezone.utc)


def _uuid():
    return str(uuid.uuid4())


class ActivityLog(Base):
    __tablename__ = "activity_logs"
    __table_args__ = (
        Index("ix_activity_user_created", "user_id", "created_at"),
    )

    id = Column(String, primary_key=True, default=_uuid)
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    action = Column(String, nullable=False)  # e.g., "Generated Roadmap", "Analyzed Resume"
    feature = Column(String, nullable=False)  # e.g., "roadmap", "resume", "interview"
    created_at = Column(DateTime(timezone=True), default=_now)

    user = relationship("User", back_populates="activity_logs")

    def __repr__(self):
        return f"<ActivityLog id={self.id} action='{self.action}'>"

