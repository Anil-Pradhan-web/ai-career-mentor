from typing import Optional
from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.deps import get_current_user
from app.modules.auth.models import User
from app.modules.resume.schemas import ResumeUploadResponse, ResumeAnalyzeResponse
from app.modules.resume import service

router = APIRouter()


@router.post(
    "/upload",
    response_model=ResumeUploadResponse,
    summary="Upload PDF resume — extract text only",
)
async def upload_resume(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    return await service.process_resume_upload(file, current_user)


@router.post(
    "/analyze",
    response_model=ResumeAnalyzeResponse,
    summary="Upload PDF resume and run AI analysis",
)
async def analyze_resume(
    file: UploadFile = File(...),
    target_role: Optional[str] = Form(None),
    provider: Optional[str] = Query(None, description="LLM provider: 'groq' or 'openrouter'"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return await service.process_resume_analysis(file, target_role, current_user, db, provider=provider)

