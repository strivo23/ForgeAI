"""Ollama connectivity, model discovery and test endpoints."""

from __future__ import annotations

from urllib.parse import urlsplit, urlunsplit

from fastapi import APIRouter, HTTPException

from app.core.config import settings
from app.llm.ollama import OllamaError, ollama_client
from app.schemas.common import (
    OllamaModel,
    OllamaModelInfoResponse,
    OllamaStatusResponse,
    OllamaTestRequest,
    OllamaTestResponse,
)

router = APIRouter(prefix="/ollama", tags=["ollama"])


@router.get("/status", response_model=OllamaStatusResponse, summary="Ollama connection status")
def ollama_status() -> OllamaStatusResponse:
    """Check whether the Ollama server is reachable and the configured model is installed."""
    available = ollama_client.is_available()
    model_installed = False
    if available:
        try:
            names = {m.get("name") for m in ollama_client.list_models()}
            model_installed = settings.ollama_model in names
        except OllamaError:
            model_installed = False
    return OllamaStatusResponse(
        available=available,
        base_url=_safe_base_url(settings.ollama_base_url),
        configured_model=settings.ollama_model,
        model_installed=model_installed,
    )


def _safe_base_url(value: str) -> str:
    """Return only the Ollama origin; configured paths and credentials stay private."""
    try:
        parsed = urlsplit(value)
        host = parsed.hostname or "localhost"
        if parsed.port:
            host = f"{host}:{parsed.port}"
        return urlunsplit((parsed.scheme or "http", host, "", "", ""))
    except ValueError:
        return "configured"


@router.get("/models", response_model=list[OllamaModel], summary="List installed Ollama models")
def ollama_models() -> list[OllamaModel]:
    """Return the list of models installed in the local Ollama server."""
    try:
        raw = ollama_client.list_models()
    except OllamaError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    models: list[OllamaModel] = []
    for m in raw:
        details = m.get("details", {}) or {}
        models.append(
            OllamaModel(
                name=m.get("name", ""),
                size=m.get("size"),
                parameter_size=details.get("parameter_size"),
                quantization_level=details.get("quantization_level"),
                modified_at=m.get("modified_at"),
                details=details,
            )
        )
    return models


@router.get(
    "/models/{model:path}",
    response_model=OllamaModelInfoResponse,
    summary="Get info about a specific Ollama model",
)
def ollama_model_info(model: str) -> OllamaModelInfoResponse:
    """Return details (family, context length, ...) for a given model."""
    try:
        info = ollama_client.get_model_info(model)
        return OllamaModelInfoResponse(model=model, available=True, info=info)
    except OllamaError:
        return OllamaModelInfoResponse(model=model, available=False, info={})


@router.post(
    "/test",
    response_model=OllamaTestResponse,
    summary="Run a test generation through the configured model",
)
def ollama_test(req: OllamaTestRequest) -> OllamaTestResponse:
    """Send a prompt to the configured Ollama model and return its response."""
    if not ollama_client.is_available():
        raise HTTPException(status_code=502, detail="Ollama server is not reachable.")
    try:
        text = ollama_client.generate(req.prompt)
    except OllamaError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return OllamaTestResponse(model=settings.ollama_model, response=text)
