"""
Resume API Routes
Handles upload, parsing, optimization, editing, and download endpoints.
"""
import os
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from pydantic import BaseModel, HttpUrl
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.schemas.resume import (
    ResumeUploadResponse,
    OptimizationRequest,
    OptimizationStatusResponse,
    OptimizationResultResponse,
    ResumeEditRequest,
    InterviewQuestionsResponse,
    CandidateProfile,
    JDAnalysis,
    MatchResults,
)
from app.services.resume_service import resume_service

router = APIRouter(prefix="/api/resumes", tags=["Resumes"])

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".doc"}
MAX_FILE_SIZE = settings.max_upload_size_mb * 1024 * 1024


# ─── URL Import ──────────────────────────────────────────────────────────────

class UrlImportRequest(BaseModel):
    url: str


@router.post("/import-url", response_model=ResumeUploadResponse, status_code=201)
async def import_resume_from_url(
    request: UrlImportRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Fetch a resume PDF or DOCX from a public URL and import it.
    The URL must point directly to a .pdf or .docx file.
    """
    import httpx

    url = request.url.strip()

    # Determine extension from URL
    url_path = url.split("?")[0].lower()
    if url_path.endswith(".pdf"):
        ext = ".pdf"
    elif url_path.endswith(".docx"):
        ext = ".docx"
    else:
        # Try fetching headers to detect content type
        try:
            async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
                head = await client.head(url)
                ct = head.headers.get("content-type", "")
                if "pdf" in ct:
                    ext = ".pdf"
                elif "wordprocessingml" in ct or "docx" in ct:
                    ext = ".docx"
                else:
                    raise HTTPException(
                        status_code=400,
                        detail="URL does not point to a PDF or DOCX file. "
                               f"Content-Type received: {ct or 'unknown'}"
                    )
        except httpx.RequestError as e:
            raise HTTPException(status_code=400, detail=f"Could not reach URL: {e}")

    # Download the file
    try:
        async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
            response = await client.get(url)
            response.raise_for_status()
            content = response.content
    except httpx.HTTPStatusError as e:
        raise HTTPException(status_code=400, detail=f"Failed to download: HTTP {e.response.status_code}")
    except httpx.RequestError as e:
        raise HTTPException(status_code=400, detail=f"Network error: {e}")

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail=f"File too large (max {settings.max_upload_size_mb} MB)")
    if len(content) < 500:
        raise HTTPException(status_code=400, detail="Downloaded file is too small to be a valid resume")

    # Derive a filename from the URL
    raw_name = url.split("/")[-1].split("?")[0] or f"imported_resume{ext}"
    if not raw_name.endswith(ext):
        raw_name = f"imported_resume{ext}"

    resume = await resume_service.save_uploaded_resume(db, raw_name, content, ext)
    return ResumeUploadResponse(
        id=resume.id,
        filename=resume.filename,
        file_type=resume.file_type,
        status=resume.status,
        created_at=resume.created_at,
    )


# ─── Upload ──────────────────────────────────────────────────────────────────

@router.post("/upload", response_model=ResumeUploadResponse, status_code=201)
async def upload_resume(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    """Upload a resume PDF or DOCX for processing."""
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(ALLOWED_EXTENSIONS)}",
        )

    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum size is {settings.max_upload_size_mb} MB.",
        )

    resume = await resume_service.save_uploaded_resume(
        db, file.filename, content, ext
    )
    return ResumeUploadResponse(
        id=resume.id,
        filename=resume.filename,
        file_type=resume.file_type,
        status=resume.status,
        created_at=resume.created_at,
    )


# ─── Parse ───────────────────────────────────────────────────────────────────

@router.post("/{resume_id}/parse", response_model=dict)
async def parse_resume(
    resume_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Extract and structure data from an uploaded resume."""
    resume = await resume_service.parse_resume(db, resume_id)
    return {
        "id": resume.id,
        "status": resume.status,
        "parsed_data": resume.parsed_data,
    }


# ─── List & Get ──────────────────────────────────────────────────────────────

@router.get("/", response_model=List[ResumeUploadResponse])
async def list_resumes(db: AsyncSession = Depends(get_db)):
    """List all uploaded resumes."""
    resumes = await resume_service.list_resumes(db)
    return [
        ResumeUploadResponse(
            id=r.id,
            filename=r.filename,
            file_type=r.file_type,
            status=r.status,
            created_at=r.created_at,
        )
        for r in resumes
    ]


@router.get("/{resume_id}/raw-text")
async def get_raw_text(resume_id: str, db: AsyncSession = Depends(get_db)):
    """Return the raw extracted text for debugging parser issues."""
    resume = await resume_service.get_resume(db, resume_id)
    return {"raw_text": resume.raw_text or ""}


@router.get("/{resume_id}", response_model=dict)
async def get_resume(resume_id: str, db: AsyncSession = Depends(get_db)):
    """Get a resume by ID including its parsed data."""
    resume = await resume_service.get_resume(db, resume_id)
    return {
        "id": resume.id,
        "filename": resume.filename,
        "file_type": resume.file_type,
        "status": resume.status,
        "parsed_data": resume.parsed_data,
        "created_at": resume.created_at,
    }


# ─── Optimization ────────────────────────────────────────────────────────────

@router.post("/optimize", response_model=OptimizationStatusResponse, status_code=201)
async def optimize_resume(
    request: OptimizationRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Start the full optimization pipeline for a resume + job description pair.
    Pipeline runs in background, returns immediately with session ID.
    """
    session = await resume_service.start_optimization(db, request)
    # Read all values NOW before the background task detaches the ORM object
    response = OptimizationStatusResponse(
        id=session.id,
        resume_id=session.resume_id,
        status=session.status,
        overall_match_score=session.overall_match_score,
        created_at=session.created_at,
        updated_at=session.updated_at,
    )
    return response


@router.get("/sessions/{session_id}", response_model=OptimizationResultResponse)
async def get_optimization_result(
    session_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get the full result of an optimization session."""
    session = await resume_service.get_session(db, session_id)

    return OptimizationResultResponse(
        id=session.id,
        resume_id=session.resume_id,
        status=session.status,
        jd_analysis=JDAnalysis(**session.jd_analysis) if session.jd_analysis else None,
        match_results=MatchResults(**session.match_results) if session.match_results else None,
        skill_gaps=session.skill_gaps.get("critical_gaps") if session.skill_gaps else None,
        optimized_resume=session.optimized_resume,
        integrity_report=session.integrity_report,
        overall_match_score=session.overall_match_score,
    )


@router.get("/{resume_id}/sessions", response_model=List[OptimizationStatusResponse])
async def list_sessions(resume_id: str, db: AsyncSession = Depends(get_db)):
    """List all optimization sessions for a resume."""
    sessions = await resume_service.list_sessions(db, resume_id)
    return [
        OptimizationStatusResponse(
            id=s.id,
            resume_id=s.resume_id,
            status=s.status,
            overall_match_score=s.overall_match_score,
            created_at=s.created_at,
            updated_at=s.updated_at,
        )
        for s in sessions
    ]


# ─── Editing ─────────────────────────────────────────────────────────────────

@router.put("/sessions/{session_id}/edit", response_model=dict)
async def apply_edits(
    session_id: str,
    edit_request: ResumeEditRequest,
    db: AsyncSession = Depends(get_db),
):
    """Accept/reject individual modifications and save the final resume."""
    session = await resume_service.apply_user_edits(
        db, session_id, edit_request.edits
    )
    return {
        "id": session.id,
        "status": session.status,
        "final_resume": session.final_resume,
    }


# ─── Interview Questions ──────────────────────────────────────────────────────

@router.get("/sessions/{session_id}/interview-questions", response_model=InterviewQuestionsResponse)
async def get_interview_questions(
    session_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Generate interview questions tailored to the resume + JD."""
    result = await resume_service.get_interview_questions(db, session_id)
    return InterviewQuestionsResponse(**result)


# ─── Download ────────────────────────────────────────────────────────────────

@router.get("/sessions/{session_id}/download/docx")
async def download_docx(session_id: str, db: AsyncSession = Depends(get_db)):
    """Download the optimized resume as DOCX."""
    session = await resume_service.get_session(db, session_id)
    if not session.output_docx_path or not os.path.exists(session.output_docx_path):
        raise HTTPException(status_code=404, detail="DOCX file not yet generated.")
    return FileResponse(
        path=session.output_docx_path,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename="optimized_resume.docx",
    )


@router.get("/sessions/{session_id}/download/pdf")
async def download_pdf(
    session_id: str,
    template: str = "modern",
    db: AsyncSession = Depends(get_db)
):
    """Download the optimized resume as PDF."""
    from app.ml.document_generator import generate_pdf, TEMPLATES, TEMPLATE_ALIASES
    session = await resume_service.get_session(db, session_id)
    if not session.optimized_resume:
        raise HTTPException(status_code=404, detail="Resume not yet optimized.")

    from app.schemas.resume import OptimizedResume
    optimized = OptimizedResume(**session.optimized_resume)
    template = TEMPLATE_ALIASES.get(template, template)
    template = template if template in TEMPLATES else "jake"
    pdf_path = generate_pdf(optimized, session.id, template)
    return FileResponse(
        path=pdf_path,
        media_type="application/pdf",
        filename=f"resume_{template}.pdf",
    )
