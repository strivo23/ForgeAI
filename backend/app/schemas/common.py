"""Shared response schemas for health/Ollama endpoints."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    app: str
    environment: str
    llm_provider: str
    database_configured: bool
    ollama_available: bool


class OllamaStatusResponse(BaseModel):
    available: bool
    base_url: str
    configured_model: str
    model_installed: bool


class OllamaModel(BaseModel):
    name: str
    size: int | None = None
    parameter_size: str | None = None
    quantization_level: str | None = None
    modified_at: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)


class OllamaModelInfoResponse(BaseModel):
    model: str
    available: bool
    info: dict[str, Any] = Field(default_factory=dict)


class OllamaTestRequest(BaseModel):
    prompt: str = "Say hello in one short sentence."


class OllamaTestResponse(BaseModel):
    model: str
    response: str
