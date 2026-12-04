from fastapi import APIRouter
from app.core.config import settings
from app.ml.llm_client import llm_health

router = APIRouter(tags=["Health"])


@router.get("/health")
async def health_check():
    return {"status": "ok", "version": settings.app_version}


@router.get("/health/ollama")
async def ollama_health():
    """Check LLM provider status (works for both Ollama and HuggingFace)."""
    return await llm_health()
