from fastapi import APIRouter
import httpx
from app.core.config import settings

router = APIRouter(tags=["Health"])


@router.get("/health")
async def health_check():
    """Basic health check."""
    return {"status": "ok", "version": settings.app_version}


@router.get("/health/ollama")
async def ollama_health():
    """Check if Ollama is reachable and the model is available."""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{settings.ollama_base_url}/api/tags")
            models = resp.json().get("models", [])
            model_names = [m.get("name", "") for m in models]
            available = any(settings.ollama_model in name for name in model_names)
            return {
                "status": "ok",
                "ollama_reachable": True,
                "model": settings.ollama_model,
                "model_available": available,
                "available_models": model_names,
            }
    except Exception as e:
        return {
            "status": "degraded",
            "ollama_reachable": False,
            "error": str(e),
        }
