from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ResumeUploadResponse(BaseModel):
    filename: str
    char_count: int
    preview: str
    full_text: str


class ResumeAnalyzeResponse(BaseModel):
    filename: str
    char_count: int
    analysis: Dict[str, Any]
    cached: bool = False

