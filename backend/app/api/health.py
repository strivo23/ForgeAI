"""Health check endpoint."""

from __future__ import annotations

from fastapi import APIRouter

from app.core.config import settings
from app.llm.ollama import ollama_client
from app.schemas.common import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse, summary="Application health")
def health() -> HealthResponse:
    """Report application, database and Ollama connectivity status."""
    return HealthResponse(
        status="ok",
        app=settings.app_name,
        environment=settings.app_env,
        llm_provider=settings.llm_provider,
        database_configured=settings.is_database_configured,
        ollama_available=ollama_client.is_available(),
    )
