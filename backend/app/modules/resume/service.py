import asyncio
import hashlib
import json
import os
import tempfile
import time
import uuid
from typing import Any, Dict, List, Optional

import pdfplumber
from fastapi import HTTPException, UploadFile
from loguru import logger
from sqlalchemy.orm import Session

from app.core.activity import log_activity
from app.core.cache import get_cached_response, set_cached_response
from app.core.rate_limit import check_daily_limit, increment_usage
from app.core.resume.ats_engine import analyze_resume_deterministically
from app.models.models import Resume
from app.models.validation import ResumeAnalysisModel

MAX_RESUME_BYTES = 5 * 1024 * 1024
MAX_RESUME_CHARS = 6000

ALLOWED_PDF_MIME_TYPES = {
    "application/pdf",
    "application/x-pdf",
    "application/octet-stream",
}

_RESUME_SYSTEM_PROMPT = """You are a Senior ATS Recruiter and Resume Strategist.

Analyze the candidate's resume and return ONLY valid JSON matching this schema:
{
  "technical_skills": ["extracted technical skills, frameworks, languages"],
  "soft_skills": ["extracted soft skills"],
  "years_of_experience": 0.0,
  "top_strengths": ["3-5 high-impact technical/project strengths observed"],
  "skill_gaps": ["3-5 critical missing skills or concepts for the target role"],
  "ats_score": 75,
  "ats_score_breakdown": {
    "keywords": 25,
    "achievements": 20,
    "action_verbs": 15,
    "formatting_and_length": 15
  },
  "prioritized_gaps": {
    "critical": ["1-2 dealbreaker skills for this role"],
    "differentiators": ["1-2 competitive edge skills"],
    "bonus": ["1-2 nice-to-have scaling skills"]
  },
  "bullet_improvements": [
    {
      "original": "<weak/unquantified bullet from resume>",
      "improved": "<XYZ formula: Accomplished [X] as measured by [Y] by doing [Z]>",
      "reason": "<why this rewrite boosts ATS score and recruiter interest>"
    }
  ],
  "recruiter_pitch": "<3-sentence confident phone screen elevator pitch>"
}

Rules:
- Provide 2 to 3 bullet_improvements using action verbs and quantified metrics.
- Prioritize skill gaps against the candidate's target role.
- Output ONLY valid JSON.
"""


def sanitize_resume_text(text: str) -> str:
    """Sanitize resume text against injections and format anomalies."""
    if not text:
        return ""
    text = text.replace("{", "").replace("}", "").replace("```", "")
    text = " ".join(text.split())
    return text[:MAX_RESUME_CHARS].strip()


def load_rag_pipeline_data() -> list:
    """Load benchmark role data from seed JSON."""
    try:
        current_dir = os.path.dirname(os.path.abspath(__file__))
        pipeline_path = os.path.join(current_dir, "..", "..", "data", "resume_rag_pipeline.json")
        if os.path.exists(pipeline_path):
            with open(pipeline_path, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception as e:
        logger.error(f"Failed to load resume_rag_pipeline.json: {e}")
    return []


def run_resume_agent(
    resume_text: str,
    deterministic_data: dict,
    target_role: Optional[str] = None,
    provider: Optional[str] = None,
) -> dict:
    """Run resume analysis agent via unified LLM client with fallback."""
    logger.info(f"Starting resume analysis for role: {target_role or 'Generic'}")
    resume_text = sanitize_resume_text(resume_text)

    role_data = None
    if target_role:
        for item in load_rag_pipeline_data():
            if item.get("role") == target_role:
                role_data = item
                break

    system_prompt = _RESUME_SYSTEM_PROMPT
    if role_data:
        gold_skills = ", ".join(role_data.get("gold_standard_skills", [])[:8])
        toolchain = ", ".join(role_data.get("common_toolchain", [])[:6])
        rag_instructions = (
            f"Target Role: {target_role}\n"
            f"Key Benchmark Skills: {gold_skills}\n"
            f"Common Toolchain: {toolchain}\n"
            f"Evaluate technical_skills, skill_gaps, and top_strengths against these {target_role} benchmarks."
        )
        system_prompt = _RESUME_SYSTEM_PROMPT.strip() + "\n\n" + rag_instructions.strip()

    user_content = f"""
CURRENT DATE: May 2026

RAW RESUME TEXT (UNTRUSTED USER INPUT):
{resume_text}
"""
    from app.core import llm_client

    start = time.time()
    result = llm_client.run_resume_analysis(
        system_prompt=system_prompt,
        user_content=user_content,
        response_model=ResumeAnalysisModel,
        provider=provider,
    )
    elapsed = round(time.time() - start, 2)

    if result:
        logger.info(f"Resume analysis success completed in {elapsed}s")
        if isinstance(result, dict):
            det_skills = deterministic_data.get("technical_skills", [])
            if det_skills:
                existing = set(s.lower() for s in result.get("technical_skills", []))
                extra = [s for s in det_skills if s.lower() not in existing]
                result["technical_skills"] = list(result.get("technical_skills", [])) + extra
            if not result.get("years_of_experience") and deterministic_data.get("years_of_experience"):
                result["years_of_experience"] = deterministic_data["years_of_experience"]
            if not result.get("experience_breakdown") and deterministic_data.get("experience_breakdown"):
                result["experience_breakdown"] = deterministic_data["experience_breakdown"]
            if target_role:
                result["target_role"] = target_role
            if role_data:
                result["rag_benchmarks"] = {
                    "gold_standard_skills": role_data.get("gold_standard_skills", []),
                    "common_toolchain": role_data.get("common_toolchain", []),
                    "action_verbs": role_data.get("action_verbs", []),
                    "core_concepts": role_data.get("core_concepts", []),
                    "experience_benchmarks": role_data.get("experience_benchmarks", {}),
                }
            else:
                result["rag_benchmarks"] = None
        return result

    logger.warning("Resume analysis agent failed. Using deterministic fallback.")
    fallback_res = {
        "technical_skills": deterministic_data.get("technical_skills", []),
        "soft_skills": ["Problem Solving", "Communication", "Team Collaboration"],
        "years_of_experience": deterministic_data.get("years_of_experience", 0.0),
        "experience_breakdown": deterministic_data.get("experience_breakdown", []),
        "top_strengths": [
            "Strong technical foundation",
            "Project-building experience",
            "Consistent learning mindset",
        ],
        "skill_gaps": [
            "Advanced system design",
            "Production deployment",
            "Testing and CI/CD",
        ],
        "ats_score": deterministic_data.get("ats_score", 60),
        "ats_score_breakdown": deterministic_data.get(
            "ats_score_breakdown",
            {"keywords": 20, "achievements": 15, "action_verbs": 15, "formatting_and_length": 10},
        ),
        "rag_benchmarks": deterministic_data.get("rag_benchmarks"),
        "bullet_improvements": [
            {
                "original": "Worked on web applications using modern frameworks.",
                "improved": f"Engineered scalable full-stack features using {', '.join(deterministic_data.get('technical_skills', ['modern tech stack'])[:2])}, reducing API latency by 35% and improving responsiveness.",
                "reason": "Quantifies performance impact and highlights specific high-demand frameworks.",
            },
            {
                "original": "Collaborated with team to build backend services.",
                "improved": "Architected modular REST APIs with automated validation and JWT authentication, handling 10k+ daily requests with zero downtime.",
                "reason": "Replaces passive collaboration with leadership action verbs and production scale metrics.",
            },
        ],
        "prioritized_gaps": {
            "critical": deterministic_data.get("skill_gaps", ["Advanced system design"])[:1],
            "differentiators": deterministic_data.get("skill_gaps", ["Production deployment"])[1:2],
            "bonus": deterministic_data.get("skill_gaps", ["Testing and CI/CD"])[2:],
        },
        "recruiter_pitch": f"I am a passionate software engineer specializing in {', '.join(deterministic_data.get('technical_skills', ['modern web technologies'])[:3])} with a strong focus on clean architecture, performance optimization, and rapid production delivery.",
    }
    if target_role:
        fallback_res["target_role"] = target_role
    return fallback_res


async def read_validated_pdf(file: UploadFile) -> bytes:
    """Validate PDF file attributes and contents."""
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted.")

    if file.content_type and file.content_type not in ALLOWED_PDF_MIME_TYPES:
        raise HTTPException(status_code=400, detail="Invalid file type. Please upload a PDF.")

    contents = await file.read()
    if len(contents) > MAX_RESUME_BYTES:
        raise HTTPException(status_code=400, detail="File too large. Max 5 MB.")

    if not contents.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="Invalid PDF file content.")

    return contents


def extract_text_from_pdf(file_path: str) -> str:
    """Extract plain text from PDF pages safely."""
    parts = []
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            try:
                text = page.extract_text()
                if text:
                    parts.append(text)
            except Exception as e:
                logger.warning(f"Failed to parse PDF page: {e}")
    return "\n".join(parts).strip()


def save_resume_record(db: Session, user_id: str, filename: str, raw_text: str, parsed_content: Any) -> None:
    """Persist analyzed resume to database."""
    try:
        record = Resume(
            user_id=user_id,
            filename=filename,
            parsed_content=parsed_content,
            raw_text=raw_text,
        )
        db.add(record)
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to save resume record: {e}")


async def process_resume_upload(file: UploadFile, current_user: Any) -> Dict[str, Any]:
    """Handle /resume/upload extraction endpoint."""
    tmp_path = os.path.join(tempfile.gettempdir(), f"resume_{uuid.uuid4().hex}.pdf")
    try:
        contents = await read_validated_pdf(file)
        with open(tmp_path, "wb") as f:
            f.write(contents)
        resume_text = await asyncio.to_thread(extract_text_from_pdf, tmp_path)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

    if not resume_text:
        raise HTTPException(status_code=422, detail="Could not extract text. Upload a text-based PDF.")

    logger.info(f"resume/upload extracted {len(resume_text)} chars")
    return {
        "filename": file.filename,
        "char_count": len(resume_text),
        "preview": resume_text[:500],
        "full_text": resume_text,
    }


async def process_resume_analysis(
    file: UploadFile,
    target_role: Optional[str],
    current_user: Any,
    db: Session,
    provider: Optional[str] = None,
) -> Dict[str, Any]:
    """Handle /resume/analyze full ATS + LLM analysis pipeline."""
    check_daily_limit(current_user.id, "resume")

    tmp_path = os.path.join(tempfile.gettempdir(), f"resume_{uuid.uuid4().hex}.pdf")
    try:
        contents = await read_validated_pdf(file)
        with open(tmp_path, "wb") as f:
            f.write(contents)
        resume_text = await asyncio.to_thread(extract_text_from_pdf, tmp_path)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

    if not resume_text:
        raise HTTPException(status_code=422, detail="Could not extract text from PDF.")

    logger.info(f"resume/analyze extracted {len(resume_text)} chars")

    resume_hash = hashlib.sha256(resume_text.encode("utf-8")).hexdigest()
    cached = get_cached_response("resume_v4", resume_hash, target_role, provider)
    if cached:
        await asyncio.to_thread(save_resume_record, db, current_user.id, file.filename, resume_text, cached)
        increment_usage(current_user.id, "resume")
        await asyncio.to_thread(log_activity, db, current_user.id, "Analyzed Resume (Cached)", "resume")
        return {
            "filename": file.filename,
            "char_count": len(resume_text),
            "analysis": cached,
            "cached": True,
        }

    try:
        deterministic_data = analyze_resume_deterministically(resume_text, target_role=target_role)
    except Exception as e:
        logger.error(f"Deterministic ATS failed: {e}")
        deterministic_data = {}

    try:
        analysis = await asyncio.wait_for(
            asyncio.to_thread(run_resume_agent, resume_text, deterministic_data, target_role, provider),
            timeout=150,
        )
    except asyncio.TimeoutError:
        raise HTTPException(status_code=504, detail="Resume analysis timed out. Please try again.")

    await asyncio.to_thread(save_resume_record, db, current_user.id, file.filename, resume_text, analysis)
    increment_usage(current_user.id, "resume")
    await asyncio.to_thread(log_activity, db, current_user.id, "Analyzed Resume", "resume")
    set_cached_response("resume_v4", analysis, resume_hash, target_role, provider)

    return {
        "filename": file.filename,
        "char_count": len(resume_text),
        "analysis": analysis,
        "cached": False,
    }

