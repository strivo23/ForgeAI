"""Application configuration.

All settings are loaded from environment variables and/or the backend ``.env``
file. Secrets never leave the backend: nothing here is exposed to the frontend.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import quote_plus

from pydantic import computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/  (config.py lives at backend/app/core/config.py)
BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Strongly-typed application settings."""

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Application ---
    app_name: str = "ForgeAI"
    app_env: Literal["development", "production", "test"] = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    debug: bool = True
    log_level: str = "INFO"

    # --- Database (PostgreSQL) ---
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_user: str = "postgres"
    postgres_password: str = ""
    postgres_db: str = "forgeai"
    database_url: str | None = None

    # --- LLM provider (Ollama is the default and primary provider) ---
    llm_provider: Literal["ollama"] = "ollama"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2:3b"
    ollama_request_timeout: int = 120
    ollama_connect_retries: int = 1
    ollama_max_concurrent_requests: int = 2
    ollama_temperature: float = 0.2

    # Evaluation execution is deliberately bounded for local Ollama installs.
    evaluation_case_concurrency: int = 2

    # --- Embeddings (local) ---
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dim: int = 384
    embedding_device: str = "cpu"
    retrieval_min_similarity: float = 0.30

    # --- Vector store ---
    vector_store: Literal["faiss"] = "faiss"
    faiss_index_dir: str = "./data/faiss"

    # --- Document processing ---
    upload_dir: str = "./data/uploads"
    max_upload_mb: int = 25
    chunk_size: int = 800
    chunk_overlap: int = 120

    # --- Tools ---
    tool_http_timeout: int = 10
    tool_http_allowlist: str = ""

    # --- CORS ---
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def sqlalchemy_database_uri(self) -> str:
        """SQLAlchemy connection URL (explicit ``DATABASE_URL`` wins)."""
        if self.database_url:
            return self.database_url
        user = quote_plus(self.postgres_user)
        password = quote_plus(self.postgres_password)
        return (
            f"postgresql+psycopg://{user}:{password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def is_database_configured(self) -> bool:
        """True when a usable (non-placeholder) database password is present."""
        if self.database_url:
            return True
        return bool(self.postgres_password) and "CHANGE_ME" not in self.postgres_password

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def backend_dir(self) -> Path:
        return BACKEND_DIR


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()


settings = get_settings()
