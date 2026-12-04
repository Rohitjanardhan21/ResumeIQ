from pydantic_settings import BaseSettings
from typing import List, Optional
import os


class Settings(BaseSettings):
    # App
    app_name: str = "ResumeIQ"
    app_version: str = "1.0.0"
    debug: bool = False

    # Security
    secret_key: str = "dev-secret-key-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440

    # Database
    database_url: str = "sqlite:///./data/resumeiq.db"

    # ── LLM provider selection ────────────────────────────────────────────────
    # Set LLM_PROVIDER=huggingface to use HF Inference API (for Render/cloud)
    # Set LLM_PROVIDER=ollama to use local Ollama (default for local dev)
    llm_provider: str = "ollama"           # "ollama" | "huggingface"

    # Ollama (local dev)
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2:3b"

    # HuggingFace Inference API (cloud/Render)
    # Get your token at: https://huggingface.co/settings/tokens
    huggingface_api_token: Optional[str] = None
    # Mistral-7B gives the best quality on the free HF tier
    huggingface_model: str = "mistralai/Mistral-7B-Instruct-v0.3"

    # File storage
    upload_dir: str = "./data/uploads"
    output_dir: str = "./data/outputs"
    max_upload_size_mb: int = 10

    # CORS — add your Render frontend URL here once deployed
    cors_origins: List[str] = [
        "http://localhost:5173",
        "http://localhost:3000",
        "https://*.onrender.com",
    ]

    # NLP / ML
    sentence_transformer_model: str = "all-MiniLM-L6-v2"
    similarity_threshold: float = 0.6

    class Config:
        env_file = ".env"
        case_sensitive = False
        extra = "ignore"


settings = Settings()

os.makedirs(settings.upload_dir, exist_ok=True)
os.makedirs(settings.output_dir, exist_ok=True)
