"""
ResumeIQ Backend — FastAPI Application Entry Point
"""
import os
import asyncio

# Set offline mode BEFORE any HuggingFace imports to avoid network calls on startup
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("HF_DATASETS_OFFLINE", "1")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app.core.config import settings
from app.core.database import create_tables
from app.api.routes import resumes, health
from app.services.resume_service import resume_service

logging.basicConfig(
    level=logging.INFO if not settings.debug else logging.DEBUG,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    logger.info(f"Starting {settings.app_name} v{settings.app_version}")
    await create_tables()
    await resume_service.recover_interrupted_jobs()
    logger.info("Database tables ready")
    worker = asyncio.create_task(resume_service.run_pending_jobs())

    try:
        yield
    finally:
        worker.cancel()
        try:
            await worker
        except asyncio.CancelledError:
            pass
        logger.info("Shutting down")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "AI-Powered Resume Intelligence & Optimization Platform. "
        "Upload → Analyze → Match → Optimize → Verify → Edit → Download"
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# ── Middleware ───────────────────────────────────────────────────────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin for origin in settings.cors_origins
        if origin != "https://*.onrender.com"
    ],
    allow_origin_regex=(
        r"https://[a-zA-Z0-9-]+\.onrender\.com"
        if "https://*.onrender.com" in settings.cors_origins
        else None
    ),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=1000)

# ── Routers ──────────────────────────────────────────────────────────────────

app.include_router(health.router)
app.include_router(resumes.router)


@app.get("/")
async def root():
    return {
        "app": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "health": "/health",
    }
