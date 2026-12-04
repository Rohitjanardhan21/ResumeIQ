"""
Resume Service
Orchestrates the full optimization pipeline and handles DB operations.
"""
import logging
import uuid
import os

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import delete, select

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
from app.ml.document_generator import generate_docx

logger = logging.getLogger(__name__)


class ResumeService:

    # ── Upload ───────────────────────────────────────────────────────────────

    async def save_uploaded_resume(
        self,
        db: AsyncSession,
        owner_id: str,
        filename: str,
        content: bytes,
        file_ext: str,
    ) -> Resume:
        """Persist uploaded file and create a Resume record."""
        resume_id = str(uuid.uuid4())

        resume = Resume(
            id=resume_id,
            owner_id=owner_id,
            filename=filename,
            file_path=f"database://{resume_id}",
            file_type=file_ext.lstrip("."),
            file_content=content,
            status=ResumeStatus.UPLOADED,
        )
        db.add(resume)
        await db.flush()
        return resume

    # ── Parse ────────────────────────────────────────────────────────────────

    async def parse_resume(self, db: AsyncSession, resume_id: str, owner_id: str) -> Resume:
        """Extract text and build a CandidateProfile from the uploaded file."""
        resume = await self._get_resume_or_404(db, resume_id, owner_id)
        resume.status = ResumeStatus.PARSING

        try:
            raw_text = extract_raw_text(
                resume.file_path,
                resume.file_type,
                resume.file_content,
            )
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
        owner_id: str,
    ) -> OptimizationSession:
        """Create a durable pending optimization job."""
        resume = await self._get_resume_or_404(db, request.resume_id, owner_id)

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

        return session

    async def recover_interrupted_jobs(self) -> None:
        """Requeue work left in a non-terminal state by a process restart."""
        from sqlalchemy import update
        from app.core.database import AsyncSessionLocal

        async with AsyncSessionLocal() as db:
            await db.execute(
                update(OptimizationSession)
                .where(OptimizationSession.status.in_([
                    OptimizationStatus.ANALYZING,
                    OptimizationStatus.MATCHING,
                    OptimizationStatus.OPTIMIZING,
                    OptimizationStatus.VERIFYING,
                ]))
                .values(status=OptimizationStatus.PENDING)
            )
            await db.commit()

    async def run_pending_jobs(self) -> None:
        """Process persisted jobs sequentially; unfinished work survives restarts."""
        import asyncio
        from app.core.database import AsyncSessionLocal

        while True:
            try:
                async with AsyncSessionLocal() as db:
                    result = await db.execute(
                        select(OptimizationSession)
                        .where(OptimizationSession.status == OptimizationStatus.PENDING)
                        .order_by(OptimizationSession.created_at)
                        .limit(1)
                        .with_for_update(skip_locked=True)
                    )
                    session = result.scalar_one_or_none()
                    if session is None:
                        session_id = None
                    else:
                        session_id = session.id
                        session.status = OptimizationStatus.ANALYZING
                        await db.commit()

                if session_id is None:
                    await asyncio.sleep(1)
                else:
                    await self._run_pipeline_independent(session_id)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Optimization worker failed")
                await asyncio.sleep(1)

    async def _run_pipeline_independent(self, session_id: str):
        """Run a claimed pipeline job in its own database session."""
        from app.core.database import AsyncSessionLocal
        async with AsyncSessionLocal() as db:
            try:
                result = await db.execute(
                    select(OptimizationSession).where(OptimizationSession.id == session_id)
                )
                session = result.scalar_one()
                result2 = await db.execute(
                    select(Resume).where(Resume.id == session.resume_id)
                )
                resume = result2.scalar_one()
                await self._run_pipeline(db, session, resume)
                await db.commit()
            except Exception as error:
                logger.exception("Background pipeline error for session %s", session_id)
                await db.rollback()
                failed = await db.execute(
                    select(OptimizationSession).where(
                        OptimizationSession.id == session_id
                    )
                )
                session = failed.scalar_one_or_none()
                if session is not None:
                    session.status = OptimizationStatus.ERROR
                    session.error_message = str(error)[:1000]
                    await db.commit()

    async def _run_pipeline(
        self,
        db: AsyncSession,
        session: OptimizationSession,
        resume: Resume,
    ):
        try:
            # 1. Load candidate profile
            if not resume.parsed_data:
                resume = await self.parse_resume(db, resume.id, resume.owner_id)

            profile = CandidateProfile(**resume.parsed_data)

            # 2. Analyze JD
            session.status = OptimizationStatus.ANALYZING
            await db.commit()
            jd = analyze_job_description(session.job_description)
            session.jd_analysis = jd.model_dump()

            # 3. Match
            session.status = OptimizationStatus.MATCHING
            await db.commit()
            match = compute_match(profile, jd)
            session.match_results = match.model_dump()
            session.overall_match_score = match.overall_score

            # 4. Skill gap
            gaps = analyze_skill_gaps(profile, jd, match)
            session.skill_gaps = gaps

            # 5. Optimize
            session.status = OptimizationStatus.OPTIMIZING
            await db.commit()
            optimized = await optimize_resume(profile, jd, match)
            session.optimized_resume = optimized.model_dump()

            # 6. Integrity verification
            session.status = OptimizationStatus.VERIFYING
            await db.commit()
            integrity = verify_resume(profile, optimized)
            session.integrity_report = integrity.model_dump()

            # 7. Generate documents
            docx_path = generate_docx(optimized, session.id)
            session.output_docx_content = _read_and_remove(docx_path)
            session.output_docx_path = None

            session.status = OptimizationStatus.COMPLETED
            session.error_message = None

        except Exception as e:
            logger.error(f"Pipeline error for session {session.id}: {e}")
            session.status = OptimizationStatus.ERROR
            session.error_message = str(e)[:1000]
            raise
        finally:
            await db.flush()

    # ── Queries ──────────────────────────────────────────────────────────────

    async def get_resume(self, db: AsyncSession, resume_id: str, owner_id: str) -> Resume:
        return await self._get_resume_or_404(db, resume_id, owner_id)

    async def list_resumes(self, db: AsyncSession, owner_id: str) -> list[Resume]:
        result = await db.execute(
            select(Resume)
            .where(Resume.owner_id == owner_id)
            .order_by(Resume.created_at.desc())
        )
        return result.scalars().all()

    async def get_session(
        self, db: AsyncSession, session_id: str, owner_id: str
    ) -> OptimizationSession:
        return await self._get_session_or_404(db, session_id, owner_id)

    async def list_sessions(
        self, db: AsyncSession, resume_id: str, owner_id: str
    ) -> list[OptimizationSession]:
        result = await db.execute(
            select(OptimizationSession)
            .join(Resume)
            .where(
                OptimizationSession.resume_id == resume_id,
                Resume.owner_id == owner_id,
            )
            .order_by(OptimizationSession.created_at.desc())
        )
        return result.scalars().all()

    async def apply_user_edits(
        self,
        db: AsyncSession,
        session_id: str,
        edits: dict,
        owner_id: str,
    ) -> OptimizationSession:
        """Persist user's accept/reject changes on the optimized resume."""
        session = await self._get_session_or_404(db, session_id, owner_id)
        session.user_edits = edits

        # Merge edits with optimized_resume to build final_resume
        if session.optimized_resume:
            from copy import deepcopy
            final = deepcopy(session.optimized_resume)
            # Apply section-level overrides from edits
            for section, value in edits.items():
                if section in final:
                    final[section] = value
            if "experience" in edits:
                for job in final["experience"]:
                    job["bullets"] = [
                        bullet if isinstance(bullet, dict) else {
                            "original": bullet,
                            "optimized": bullet,
                            "change_type": "unchanged",
                        }
                        for bullet in job.get("bullets", [])
                    ]
            from app.schemas.resume import OptimizedResume
            final_resume = OptimizedResume(**final)
            session.final_resume = final_resume.model_dump()
            docx_path = generate_docx(final_resume, session.id)
            session.output_docx_content = _read_and_remove(docx_path)
            session.output_docx_path = None
            session.output_pdf_path = None
        await db.flush()
        return session

    async def get_interview_questions(
        self, db: AsyncSession, session_id: str, owner_id: str
    ) -> dict:
        session = await self._get_session_or_404(db, session_id, owner_id)

        from app.schemas.resume import JDAnalysis
        resume = await self._get_resume_or_404(db, session.resume_id, owner_id)
        if resume.parsed_data:
            profile = CandidateProfile(**resume.parsed_data)
        else:
            profile = CandidateProfile()

        jd = JDAnalysis(**(session.jd_analysis or {}))
        return await generate_interview_questions(profile, jd)

    # ── Internal ─────────────────────────────────────────────────────────────

    async def delete_resume(self, db: AsyncSession, resume_id: str, owner_id: str) -> None:
        resume = await self._get_resume_or_404(db, resume_id, owner_id)
        result = await db.execute(
            select(OptimizationSession).where(OptimizationSession.resume_id == resume_id)
        )
        sessions = result.scalars().all()

        for path in [resume.file_path] + [
            item for session in sessions
            for item in (session.output_docx_path, session.output_pdf_path)
        ]:
            if not path or path.startswith("database://"):
                continue
            resolved = os.path.realpath(path)
            for directory in (settings.upload_dir, settings.output_dir):
                root = os.path.realpath(directory)
                try:
                    if os.path.commonpath((root, resolved)) == root and os.path.isfile(resolved):
                        os.remove(resolved)
                        break
                except ValueError:
                    continue

        await db.execute(
            delete(OptimizationSession).where(OptimizationSession.resume_id == resume_id)
        )
        await db.delete(resume)
        await db.flush()

    async def _get_resume_or_404(
        self, db: AsyncSession, resume_id: str, owner_id: str
    ) -> Resume:
        result = await db.execute(
            select(Resume).where(
                Resume.id == resume_id,
                Resume.owner_id == owner_id,
            )
        )
        resume = result.scalar_one_or_none()
        if not resume:
            from fastapi import HTTPException
            raise HTTPException(status_code=404, detail=f"Resume {resume_id} not found")
        return resume

    async def _get_session_or_404(
        self, db: AsyncSession, session_id: str, owner_id: str
    ) -> OptimizationSession:
        result = await db.execute(
            select(OptimizationSession)
            .join(Resume)
            .where(
                OptimizationSession.id == session_id,
                Resume.owner_id == owner_id,
            )
        )
        session = result.scalar_one_or_none()
        if not session:
            from fastapi import HTTPException
            raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
        return session


resume_service = ResumeService()


def _read_and_remove(path: str) -> bytes:
    try:
        with open(path, "rb") as output_file:
            return output_file.read()
    finally:
        if os.path.exists(path):
            os.remove(path)
