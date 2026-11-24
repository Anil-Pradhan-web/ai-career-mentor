"""
Resume API & Agent Logic — Re-export for backward compatibility.
"""
from app.modules.resume.router import router
from app.modules.resume.models import Resume
from app.modules.resume.schemas import ResumeUploadResponse, ResumeAnalyzeResponse
from app.modules.resume.service import (
    MAX_RESUME_BYTES,
    MAX_RESUME_CHARS,
    ALLOWED_PDF_MIME_TYPES,
    _RESUME_SYSTEM_PROMPT,
    sanitize_resume_text,
    load_rag_pipeline_data,
    run_resume_agent,
    read_validated_pdf as _read_validated_pdf,
    extract_text_from_pdf as _extract_text_from_pdf,
    save_resume_record as _save_resume_record,
    process_resume_upload as upload_resume_handler,
    process_resume_analysis as analyze_resume_handler,
)

__all__ = [
    "router",
    "Resume",
    "ResumeUploadResponse",
    "ResumeAnalyzeResponse",
    "MAX_RESUME_BYTES",
    "MAX_RESUME_CHARS",
    "ALLOWED_PDF_MIME_TYPES",
    "_RESUME_SYSTEM_PROMPT",
    "sanitize_resume_text",
    "load_rag_pipeline_data",
    "run_resume_agent",
    "_read_validated_pdf",
    "_extract_text_from_pdf",
    "_save_resume_record",
]
