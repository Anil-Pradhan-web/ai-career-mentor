"""
Resume vertical slice module.
"""
from app.modules.resume.models import Resume
from app.modules.resume.schemas import ResumeUploadResponse, ResumeAnalyzeResponse

__all__ = [
    "Resume",
    "ResumeUploadResponse",
    "ResumeAnalyzeResponse",
]

