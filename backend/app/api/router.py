"""Central API router: include all module routers here."""

from __future__ import annotations

from fastapi import APIRouter

from app.api import agents, dashboard, documents, evaluations, health, knowledge, ollama, optimization, reports, requirements

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(ollama.router)
api_router.include_router(knowledge.router)
api_router.include_router(documents.router)
api_router.include_router(requirements.router)
api_router.include_router(agents.router)
api_router.include_router(evaluations.router)
api_router.include_router(optimization.router)
api_router.include_router(reports.router)
api_router.include_router(dashboard.router)
