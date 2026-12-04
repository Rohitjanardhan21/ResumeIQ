"""
LLM Client — unified interface for Ollama (local) and HuggingFace Inference API (cloud).

Usage:
    from app.ml.llm_client import llm_generate
    result = await llm_generate(prompt, max_tokens=256)

The provider is selected via the LLM_PROVIDER environment variable:
  LLM_PROVIDER=ollama        → uses local Ollama (default)
  LLM_PROVIDER=huggingface   → uses HF Inference API (requires HUGGINGFACE_API_TOKEN)
"""
import logging
import httpx
import re
from typing import Optional

from app.core.config import settings

logger = logging.getLogger(__name__)

TIMEOUT = 120.0

# ─── Main entry point ─────────────────────────────────────────────────────────

async def llm_generate(prompt: str, max_tokens: int = 256) -> Optional[str]:
    """Call the configured LLM provider and return the response text."""
    if settings.llm_provider == "huggingface":
        return await _huggingface_generate(prompt, max_tokens)
    else:
        return await _ollama_generate(prompt, max_tokens)


# ─── Ollama ───────────────────────────────────────────────────────────────────

async def _ollama_generate(prompt: str, max_tokens: int) -> Optional[str]:
    url = f"{settings.ollama_base_url}/api/generate"
    payload = {
        "model": settings.ollama_model,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.2,
            "num_predict": max_tokens,
            "top_p": 0.9,
            "repeat_penalty": 1.2,
            "stop": ["\n\n\n", "###", "---"],
        },
    }
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            return resp.json().get("response", "")
    except httpx.ConnectError:
        logger.warning("Ollama not reachable — LLM features disabled")
        return None
    except Exception as e:
        logger.error(f"Ollama error: {e}")
        return None


# ─── HuggingFace Inference API ────────────────────────────────────────────────

# Serverless Inference API endpoint
_HF_URL = "https://api-inference.huggingface.co/models/{model}"

async def _huggingface_generate(prompt: str, max_tokens: int) -> Optional[str]:
    token = settings.huggingface_api_token
    if not token:
        logger.warning("HUGGINGFACE_API_TOKEN not set — LLM features disabled")
        return None

    model = settings.huggingface_model
    url   = _HF_URL.format(model=model)

    # HF chat-completion format for instruct models
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }

    # Use the messages API for instruct models (supported by most HF models)
    payload = {
        "inputs": f"<s>[INST] {prompt} [/INST]",
        "parameters": {
            "max_new_tokens": max_tokens,
            "temperature": 0.2,
            "top_p": 0.9,
            "repetition_penalty": 1.2,
            "do_sample": True,
            "return_full_text": False,
        },
    }

    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            resp = await client.post(url, headers=headers, json=payload)

            # Model may be loading (503) — wait and retry once
            if resp.status_code == 503:
                import asyncio
                logger.info("HF model loading, waiting 20s...")
                await asyncio.sleep(20)
                resp = await client.post(url, headers=headers, json=payload)

            resp.raise_for_status()
            data = resp.json()

            # HF returns a list of generated texts
            if isinstance(data, list) and data:
                text = data[0].get("generated_text", "")
                # Strip the prompt echo if present
                if "[/INST]" in text:
                    text = text.split("[/INST]", 1)[-1]
                return text.strip()

            return None

    except httpx.HTTPStatusError as e:
        logger.error(f"HF API HTTP error {e.response.status_code}: {e.response.text[:200]}")
        return None
    except Exception as e:
        logger.error(f"HF API error: {e}")
        return None


# ─── Health check ─────────────────────────────────────────────────────────────

async def llm_health() -> dict:
    """Return provider status for the /health/ollama endpoint."""
    if settings.llm_provider == "huggingface":
        has_token = bool(settings.huggingface_api_token)
        return {
            "provider": "huggingface",
            "model": settings.huggingface_model,
            "token_configured": has_token,
            "status": "ok" if has_token else "missing HUGGINGFACE_API_TOKEN",
        }
    else:
        # Check Ollama
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(f"{settings.ollama_base_url}/api/tags")
                models = resp.json().get("models", [])
                names  = [m.get("name", "") for m in models]
                available = any(settings.ollama_model in n for n in names)
                return {
                    "provider": "ollama",
                    "model": settings.ollama_model,
                    "ollama_reachable": True,
                    "model_available": available,
                    "available_models": names,
                    "status": "ok" if available else f"model {settings.ollama_model} not pulled",
                }
        except Exception as e:
            return {
                "provider": "ollama",
                "ollama_reachable": False,
                "status": f"unreachable: {e}",
            }
