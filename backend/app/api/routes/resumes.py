"""
Resume API Routes
Handles upload, parsing, optimization, editing, and download endpoints.
"""
import asyncio
import ipaddress
import os
import socket
import zipfile
from io import BytesIO
from pathlib import Path
from typing import List
from urllib.parse import urljoin, urlparse

import httpx
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.workspace import get_workspace_id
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

MAX_FILE_SIZE = settings.max_upload_size_mb * 1024 * 1024


# ─── URL Import ──────────────────────────────────────────────────────────────

class UrlImportRequest(BaseModel):
    url: str


def _is_valid_docx(content: bytes) -> bool:
    try:
        with zipfile.ZipFile(BytesIO(content)) as archive:
            names = set(archive.namelist())
        return "[Content_Types].xml" in names and "word/document.xml" in names
    except zipfile.BadZipFile:
        return False


async def _validate_public_url(url: str) -> None:
    try:
        parsed = urlparse(url)
        port = parsed.port
    except ValueError as error:
        raise HTTPException(status_code=400, detail="Invalid URL.") from error
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or port not in (None, 443)
    ):
        raise HTTPException(status_code=400, detail="Only public HTTPS file URLs are supported.")

    try:
        addresses = {parsed.hostname}
        try:
            ipaddress.ip_address(parsed.hostname)
        except ValueError:
            loop = asyncio.get_running_loop()
            results = await loop.getaddrinfo(
                parsed.hostname, 443, type=socket.SOCK_STREAM
            )
            addresses = {result[4][0] for result in results}
        if not addresses or any(
            not ipaddress.ip_address(address).is_global for address in addresses
        ):
            raise HTTPException(
                status_code=400,
                detail="URLs resolving to private or reserved addresses are not allowed.",
            )
    except (OSError, ValueError) as error:
        raise HTTPException(status_code=400, detail="Could not validate the URL host.") from error


async def _download_public_file(url: str) -> tuple[bytes, str, str]:
    async with httpx.AsyncClient(
        timeout=30.0,
        follow_redirects=False,
        trust_env=False,
    ) as client:
        for _ in range(6):
            await _validate_public_url(url)
            async with client.stream("GET", url) as response:
                if response.is_redirect:
                    location = response.headers.get("location")
                    if not location:
                        raise HTTPException(status_code=400, detail="Invalid redirect.")
                    url = urljoin(url, location)
                    continue
                response.raise_for_status()
                content_length = response.headers.get("content-length")
                if content_length and int(content_length) > MAX_FILE_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail=f"File too large (max {settings.max_upload_size_mb} MB)",
                    )

                content = bytearray()
                async for chunk in response.aiter_bytes():
                    content.extend(chunk)
                    if len(content) > MAX_FILE_SIZE:
                        raise HTTPException(
                            status_code=413,
                            detail=f"File too large (max {settings.max_upload_size_mb} MB)",
                        )
                return bytes(content), url, response.headers.get("content-type", "")

    raise HTTPException(status_code=400, detail="Too many redirects while importing the file.")


@router.post("/import-url", response_model=ResumeUploadResponse, status_code=201)
async def import_resume_from_url(
    request: UrlImportRequest,
    db: AsyncSession = Depends(get_db),
    workspace_id: str = Depends(get_workspace_id),
):
    """
    Fetch a resume PDF or DOCX from a public URL and import it.
    The URL must point directly to a .pdf or .docx file.
    """
    url = request.url.strip()
    try:
        content, final_url, content_type = await _download_public_file(url)
    except HTTPException:
        raise
    except httpx.HTTPStatusError as error:
        raise HTTPException(
            status_code=400,
            detail=f"Resume URL returned HTTP {error.response.status_code}.",
        ) from error
    except httpx.RequestError as error:
        raise HTTPException(status_code=400, detail="Could not reach the resume URL.") from error

    url_path = urlparse(final_url).path.lower()
    if url_path.endswith(".pdf") or "application/pdf" in content_type.lower():
        ext = ".pdf"
        valid_content = content.startswith(b"%PDF-")
    elif (
        url_path.endswith(".docx")
        or "wordprocessingml" in content_type.lower()
        or "application/zip" in content_type.lower()
    ):
        ext = ".docx"
        valid_content = _is_valid_docx(content)
    else:
        raise HTTPException(status_code=400, detail="URL must point to a PDF or DOCX file.")
    if not valid_content:
        raise HTTPException(status_code=400, detail="Downloaded content is not a valid resume file.")
    if len(content) < 500:
        raise HTTPException(status_code=400, detail="Downloaded file is too small to be a valid resume")

    # Derive a filename from the URL
    raw_name = os.path.basename(url_path) or f"imported_resume{ext}"
    if not raw_name.endswith(ext):
        raw_name = f"imported_resume{ext}"

    resume = await resume_service.save_uploaded_resume(
        db, workspace_id, raw_name, content, ext
    )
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
    workspace_id: str = Depends(get_workspace_id),
):
    """Upload a resume PDF or DOCX for processing."""
    ext = Path(file.filename or "").suffix.lower()
    if ext not in {".pdf", ".docx"}:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: .pdf, .docx",
        )

    content = await file.read(MAX_FILE_SIZE + 1)
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum size is {settings.max_upload_size_mb} MB.",
        )

    if ext == ".pdf" and not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="Uploaded file is not a valid PDF.")
    if ext == ".docx" and not _is_valid_docx(content):
        raise HTTPException(status_code=400, detail="Uploaded file is not a valid DOCX.")

    resume = await resume_service.save_uploaded_resume(
        db, workspace_id, file.filename or "resume", content, ext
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
    workspace_id: str = Depends(get_workspace_id),
):
    """Extract and structure data from an uploaded resume."""
    resume = await resume_service.parse_resume(db, resume_id, workspace_id)
    return {
        "id": resume.id,
        "status": resume.status,
        "parsed_data": resume.parsed_data,
    }


# ─── List & Get ──────────────────────────────────────────────────────────────

@router.get("/", response_model=List[ResumeUploadResponse])
async def list_resumes(
    db: AsyncSession = Depends(get_db),
    workspace_id: str = Depends(get_workspace_id),
):
    """List all uploaded resumes."""
    resumes = await resume_service.list_resumes(db, workspace_id)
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
async def get_raw_text(
    resume_id: str,
    db: AsyncSession = Depends(get_db),
    workspace_id: str = Depends(get_workspace_id),
):
    """Return the raw extracted text for debugging parser issues."""
    resume = await resume_service.get_resume(db, resume_id, workspace_id)
    return {"raw_text": resume.raw_text or ""}


@router.get("/{resume_id}", response_model=dict)
async def get_resume(
    resume_id: str,
    db: AsyncSession = Depends(get_db),
    workspace_id: str = Depends(get_workspace_id),
):
    """Get a resume by ID including its parsed data."""
    resume = await resume_service.get_resume(db, resume_id, workspace_id)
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
    workspace_id: str = Depends(get_workspace_id),
):
    """
    Start the full optimization pipeline for a resume + job description pair.
    Pipeline runs in background, returns immediately with session ID.
    """
    session = await resume_service.start_optimization(db, request, workspace_id)
    # Read all values NOW before the background task detaches the ORM object
    response = OptimizationStatusResponse(
        id=session.id,
        resume_id=session.resume_id,
        status=session.status,
        error_message=session.error_message,
        overall_match_score=session.overall_match_score,
        created_at=session.created_at,
        updated_at=session.updated_at,
    )
    return response


@router.get("/sessions/{session_id}", response_model=OptimizationResultResponse)
async def get_optimization_result(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    workspace_id: str = Depends(get_workspace_id),
):
    """Get the full result of an optimization session."""
    session = await resume_service.get_session(db, session_id, workspace_id)

    return OptimizationResultResponse(
        id=session.id,
        resume_id=session.resume_id,
        status=session.status,
        error_message=session.error_message,
        jd_analysis=JDAnalysis(**session.jd_analysis) if session.jd_analysis else None,
        match_results=MatchResults(**session.match_results) if session.match_results else None,
        skill_gaps=session.skill_gaps.get("critical_gaps") if session.skill_gaps else None,
        optimized_resume=session.final_resume or session.optimized_resume,
        integrity_report=session.integrity_report,
        overall_match_score=session.overall_match_score,
    )


@router.get("/{resume_id}/sessions", response_model=List[OptimizationStatusResponse])
async def list_sessions(
    resume_id: str,
    db: AsyncSession = Depends(get_db),
    workspace_id: str = Depends(get_workspace_id),
):
    """List all optimization sessions for a resume."""
    sessions = await resume_service.list_sessions(db, resume_id, workspace_id)
    return [
        OptimizationStatusResponse(
            id=s.id,
            resume_id=s.resume_id,
            status=s.status,
            error_message=s.error_message,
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
    workspace_id: str = Depends(get_workspace_id),
):
    """Accept/reject individual modifications and save the final resume."""
    session = await resume_service.apply_user_edits(
        db, session_id, edit_request.edits, workspace_id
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
    workspace_id: str = Depends(get_workspace_id),
):
    """Generate interview questions tailored to the resume + JD."""
    result = await resume_service.get_interview_questions(
        db, session_id, workspace_id
    )
    return InterviewQuestionsResponse(**result)


# ─── Download ────────────────────────────────────────────────────────────────

@router.get("/sessions/{session_id}/download/docx")
async def download_docx(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    workspace_id: str = Depends(get_workspace_id),
):
    """Download the optimized resume as DOCX."""
    session = await resume_service.get_session(db, session_id, workspace_id)
    if session.output_docx_content:
        return Response(
            content=session.output_docx_content,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": 'attachment; filename="optimized_resume.docx"'},
        )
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
    db: AsyncSession = Depends(get_db),
    workspace_id: str = Depends(get_workspace_id),
):
    """Download the optimized resume as PDF."""
    from app.ml.document_generator import generate_pdf, TEMPLATES, TEMPLATE_ALIASES
    session = await resume_service.get_session(db, session_id, workspace_id)
    resume_data = session.final_resume or session.optimized_resume
    if not resume_data:
        raise HTTPException(status_code=404, detail="Resume not yet optimized.")

    from app.schemas.resume import OptimizedResume
    optimized = OptimizedResume(**resume_data)
    template = TEMPLATE_ALIASES.get(template, template)
    template = template if template in TEMPLATES else "jake"
    pdf_path = generate_pdf(optimized, session.id, template)
    try:
        with open(pdf_path, "rb") as pdf_file:
            content = pdf_file.read()
    finally:
        if os.path.exists(pdf_path):
            os.remove(pdf_path)
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="resume_{template}.pdf"'},
    )


@router.delete("/{resume_id}", status_code=204)
async def delete_resume(
    resume_id: str,
    db: AsyncSession = Depends(get_db),
    workspace_id: str = Depends(get_workspace_id),
):
    """Permanently delete an owned resume and all related analysis data."""
    await resume_service.delete_resume(db, resume_id, workspace_id)
