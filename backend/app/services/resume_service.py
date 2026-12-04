"""
Resume Service
Orchestrates the full optimization pipeline and handles DB operations.
"""
import logging
import uuid
import os
import shutil
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.config import settings
from app.models.resume import Resume, OptimizationSession, ResumeStatus, OptimizationStatus
from app.schemas.resume import (
    CandidateProfile,
    OptimizationRequest,
    OptimizationResultResponse,
)
from app.ml.resume_parser import extract_raw_text
from app.ml.candidate_profiler import build_candidate_profile
from app.ml.jd_analyzer import analyze_job_description
from app.ml.matching_engine import compute_match
from app.ml.skill_gap_analyzer import analyze_skill_gaps
from app.ml.resume_optimizer import optimize_resume, generate_interview_questions
from app.ml.integrity_engine import verify_resume
from app.ml.document_generator import generate_docx, generate_pdf

logger = logging.getLogger(__name__)


class ResumeService:

    # ── Upload ───────────────────────────────────────────────────────────────

    async def save_uploaded_resume(
        self,
        db: AsyncSession,
        filename: str,
        content: bytes,
        file_ext: str,
    ) -> Resume:
        """Persist uploaded file and create a Resume record."""
        resume_id = str(uuid.uuid4())
        safe_name = f"{resume_id}{file_ext}"
        file_path = os.path.join(settings.upload_dir, safe_name)

        with open(file_path, "wb") as f:
            f.write(content)

        resume = Resume(
            id=resume_id,
            filename=filename,
            file_path=file_path,
            file_type=file_ext.lstrip("."),
            status=ResumeStatus.UPLOADED,
        )
        db.add(resume)
        await db.flush()
        return resume

    # ── Parse ────────────────────────────────────────────────────────────────

    async def parse_resume(self, db: AsyncSession, resume_id: str) -> Resume:
        """Extract text and build a CandidateProfile from the uploaded file."""
        resume = await self._get_resume_or_404(db, resume_id)
        resume.status = ResumeStatus.PARSING

        try:
            raw_text = extract_raw_text(resume.file_path)
            profile = build_candidate_profile(raw_text)
            resume.raw_text = raw_text
            resume.parsed_data = profile.model_dump()
            resume.status = ResumeStatus.PARSED
        except Exception as e:
            logger.error(f"Parse error for {resume_id}: {e}")
            resume.status = ResumeStatus.ERROR
            raise

        await db.flush()
        return resume

    # ── Optimize ─────────────────────────────────────────────────────────────

    async def start_optimization(
        self,
        db: AsyncSession,
        request: OptimizationRequest,
    ) -> OptimizationSession:
        """Create an OptimizationSession and return immediately — pipeline runs in background."""
        resume = await self._get_resume_or_404(db, request.resume_id)

        session = OptimizationSession(
            id=str(uuid.uuid4()),
            resume_id=resume.id,
            job_description=request.job_description,
            job_title=request.job_title,
            status=OptimizationStatus.PENDING,
        )
        db.add(session)
        await db.flush()
        await db.refresh(session)  # ensure all columns populated before detach

        # Capture plain values before the DB session closes
        session_id = session.id
        resume_id = resume.id

        # Fire and forget — pipeline runs independently in its own DB session
        import asyncio
        asyncio.create_task(self._run_pipeline_independent(session_id, resume_id))

        return session

    async def _run_pipeline_independent(self, session_id: str, resume_id: str):
        """Run the full pipeline in a background task with its own DB session."""
        from app.core.database import AsyncSessionLocal
        async with AsyncSessionLocal() as db:
            try:
                result = await db.execute(
                    select(OptimizationSession).where(OptimizationSession.id == session_id)
                )
                session = result.scalar_one()
                result2 = await db.execute(select(Resume).where(Resume.id == resume_id))
                resume = result2.scalar_one()
                await self._run_pipeline(db, session, resume)
                await db.commit()
            except Exception as e:
                logger.error(f"Background pipeline error: {e}")
                await db.rollback()

    async def _run_pipeline(
        self,
        db: AsyncSession,
        session: OptimizationSession,
        resume: Resume,
    ):
        try:
            # 1. Load candidate profile
            if not resume.parsed_data:
                resume = await self.parse_resume(db, resume.id)

            profile = CandidateProfile(**resume.parsed_data)

            # 2. Analyze JD
            session.status = OptimizationStatus.ANALYZING
            await db.flush()
            jd = analyze_job_description(session.job_description)
            session.jd_analysis = jd.model_dump()

            # 3. Match
            session.status = OptimizationStatus.MATCHING
            await db.flush()
            match = compute_match(profile, jd)
            session.match_results = match.model_dump()
            session.overall_match_score = match.overall_score

            # 4. Skill gap
            gaps = analyze_skill_gaps(profile, jd, match)
            session.skill_gaps = gaps

            # 5. Optimize
            session.status = OptimizationStatus.OPTIMIZING
            await db.flush()
            optimized = await optimize_resume(profile, jd, match)
            session.optimized_resume = optimized.model_dump()

            # 6. Integrity verification
            session.status = OptimizationStatus.VERIFYING
            await db.flush()
            integrity = verify_resume(profile, optimized)
            session.integrity_report = integrity.model_dump()

            # 7. Generate documents
            docx_path = generate_docx(optimized, session.id)
            session.output_docx_path = docx_path
            try:
                pdf_path = generate_pdf(optimized, session.id, "modern")
                session.output_pdf_path = pdf_path
            except Exception as pdf_err:
                logger.warning(f"PDF generation failed: {pdf_err}")

            session.status = OptimizationStatus.COMPLETED

        except Exception as e:
            logger.error(f"Pipeline error for session {session.id}: {e}")
            session.status = OptimizationStatus.ERROR
            raise
        finally:
            await db.flush()

    # ── Queries ──────────────────────────────────────────────────────────────

    async def get_resume(self, db: AsyncSession, resume_id: str) -> Resume:
        return await self._get_resume_or_404(db, resume_id)

    async def list_resumes(self, db: AsyncSession) -> list[Resume]:
        result = await db.execute(
            select(Resume).order_by(Resume.created_at.desc())
        )
        return result.scalars().all()

    async def get_session(self, db: AsyncSession, session_id: str) -> OptimizationSession:
        return await self._get_session_or_404(db, session_id)

    async def list_sessions(
        self, db: AsyncSession, resume_id: str
    ) -> list[OptimizationSession]:
        result = await db.execute(
            select(OptimizationSession)
            .where(OptimizationSession.resume_id == resume_id)
            .order_by(OptimizationSession.created_at.desc())
        )
        return result.scalars().all()

    async def apply_user_edits(
        self,
        db: AsyncSession,
        session_id: str,
        edits: dict,
    ) -> OptimizationSession:
        """Persist user's accept/reject changes on the optimized resume."""
        session = await self._get_session_or_404(db, session_id)
        session.user_edits = edits

        # Merge edits with optimized_resume to build final_resume
        if session.optimized_resume:
            from copy import deepcopy
            final = deepcopy(session.optimized_resume)
            # Apply section-level overrides from edits
            for section, value in edits.items():
                if section in final:
                    final[section] = value
            session.final_resume = final
        await db.flush()
        return session

    async def get_interview_questions(
        self, db: AsyncSession, session_id: str
    ) -> dict:
        session = await self._get_session_or_404(db, session_id)

        from app.schemas.resume import JDAnalysis
        profile_data = {}
        resume = await self._get_resume_or_404(db, session.resume_id)
        if resume.parsed_data:
            profile = CandidateProfile(**resume.parsed_data)
        else:
            profile = CandidateProfile()

        jd = JDAnalysis(**(session.jd_analysis or {}))
        return await generate_interview_questions(profile, jd)

    # ── Internal ─────────────────────────────────────────────────────────────

    async def _get_resume_or_404(self, db: AsyncSession, resume_id: str) -> Resume:
        result = await db.execute(select(Resume).where(Resume.id == resume_id))
        resume = result.scalar_one_or_none()
        if not resume:
            from fastapi import HTTPException
            raise HTTPException(status_code=404, detail=f"Resume {resume_id} not found")
        return resume

    async def _get_session_or_404(self, db: AsyncSession, session_id: str) -> OptimizationSession:
        result = await db.execute(
            select(OptimizationSession).where(OptimizationSession.id == session_id)
        )
        session = result.scalar_one_or_none()
        if not session:
            from fastapi import HTTPException
            raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
        return session


resume_service = ResumeService()
