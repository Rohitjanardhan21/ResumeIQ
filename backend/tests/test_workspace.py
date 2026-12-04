import asyncio
import uuid

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.database import Base, _add_workspace_storage_columns
from app.core.workspace import get_workspace_id
from app.models.resume import OptimizationSession, OptimizationStatus, Resume
from app.services.resume_service import ResumeService


def test_workspace_token_is_hashed_and_validated():
    token = str(uuid.uuid4())
    assert get_workspace_id(token) == get_workspace_id(token)
    assert get_workspace_id(token) != get_workspace_id(str(uuid.uuid4()))
    with pytest.raises(HTTPException) as error:
        get_workspace_id("invalid")
    assert error.value.status_code == 401


def test_delete_resume_removes_all_owned_session_data():
    async def run():
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        service = ResumeService()

        async with sessions() as db:
            resume = await service.save_uploaded_resume(
                db,
                "owner-one",
                "resume.pdf",
                b"%PDF-1.7 data",
                ".pdf",
            )
            optimization = OptimizationSession(
                id=str(uuid.uuid4()),
                resume_id=resume.id,
                job_description="Backend engineer",
                status=OptimizationStatus.COMPLETED,
                output_docx_content=b"generated document",
            )
            db.add(optimization)
            await db.flush()

            with pytest.raises(HTTPException) as error:
                await service.delete_resume(db, resume.id, "owner-two")
            assert error.value.status_code == 404

            await service.delete_resume(db, resume.id, "owner-one")
            assert await db.get(Resume, resume.id) is None
            assert (
                await db.execute(
                    select(OptimizationSession).where(
                        OptimizationSession.id == optimization.id
                    )
                )
            ).scalar_one_or_none() is None

        await engine.dispose()

    asyncio.run(run())


def test_existing_database_gets_workspace_and_file_storage_columns():
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as connection:
        connection.execute(text(
            "CREATE TABLE resumes (id VARCHAR PRIMARY KEY, filename VARCHAR NOT NULL, "
            "file_path VARCHAR NOT NULL, file_type VARCHAR NOT NULL)"
        ))
        connection.execute(text(
            "CREATE TABLE optimization_sessions (id VARCHAR PRIMARY KEY, "
            "resume_id VARCHAR NOT NULL, job_description TEXT NOT NULL)"
        ))
        _add_workspace_storage_columns(connection)

        assert {
            "owner_id",
            "file_content",
        }.issubset({column["name"] for column in inspect(connection).get_columns("resumes")})
        assert {
            "error_message",
            "output_docx_content",
        }.issubset({
            column["name"]
            for column in inspect(connection).get_columns("optimization_sessions")
        })
        assert "ix_resumes_owner_id" in {
            index["name"] for index in inspect(connection).get_indexes("resumes")
        }
    engine.dispose()


def test_pipeline_failure_is_persisted_for_the_workspace():
    async def run():
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        service = ResumeService()

        async with sessions() as db:
            resume = await service.save_uploaded_resume(
                db, "owner-one", "resume.pdf", b"%PDF-1.7 data", ".pdf"
            )
            optimization = OptimizationSession(
                id=str(uuid.uuid4()),
                resume_id=resume.id,
                job_description="Backend engineer",
                status=OptimizationStatus.ANALYZING,
            )
            db.add(optimization)
            await db.commit()
            session_id = optimization.id

        monkeypatch = pytest.MonkeyPatch()
        monkeypatch.setattr("app.core.database.AsyncSessionLocal", sessions)

        async def fail_pipeline(*args):
            raise RuntimeError("LLM provider is unavailable")

        monkeypatch.setattr(service, "_run_pipeline", fail_pipeline)
        await service._run_pipeline_independent(session_id)

        async with sessions() as db:
            failed = await db.get(OptimizationSession, session_id)
            assert failed.status == OptimizationStatus.ERROR
            assert failed.error_message == "LLM provider is unavailable"

        monkeypatch.undo()
        await engine.dispose()

    asyncio.run(run())


def test_user_edits_generate_a_final_docx_export(tmp_path, monkeypatch):
    async def run():
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        service = ResumeService()
        optimized_resume = {
            "contact": {"name": "Candidate"},
            "summary": "Original summary",
        }

        async with sessions() as db:
            resume = await service.save_uploaded_resume(
                db, "owner-one", "resume.pdf", b"%PDF-1.7 data", ".pdf"
            )
            optimization = OptimizationSession(
                id=str(uuid.uuid4()),
                resume_id=resume.id,
                job_description="Backend engineer",
                status=OptimizationStatus.COMPLETED,
                optimized_resume=optimized_resume,
            )
            db.add(optimization)
            await db.commit()
            session_id = optimization.id

        def create_docx(_, session_id):
            path = tmp_path / f"{session_id}.docx"
            path.write_bytes(b"final docx")
            return str(path)

        monkeypatch.setattr("app.services.resume_service.generate_docx", create_docx)
        async with sessions() as db:
            updated = await service.apply_user_edits(
                db, session_id, {"summary": "Edited summary"}, "owner-one"
            )
            assert updated.final_resume["summary"] == "Edited summary"
            assert updated.output_docx_content == b"final docx"
            assert updated.output_docx_path is None
            await db.commit()

        assert not (tmp_path / f"{session_id}.docx").exists()
        await engine.dispose()

    asyncio.run(run())
