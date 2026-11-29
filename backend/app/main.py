"""ForgeAI FastAPI application entry point."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import settings
from app.models import document as _document_models  # noqa: F401  (registers tables)
from app.models import requirement as _requirement_models  # noqa: F401  (registers tables)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Application lifecycle; schema changes are managed through reviewed migrations."""
    yield


app = FastAPI(
    title=settings.app_name,
    description="ForgeAI - The Autonomous AI Agent Factory",
    version="0.1.0",
    debug=settings.debug,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api")


@app.get("/", tags=["root"])
def root() -> dict[str, str]:
    return {"app": settings.app_name, "docs": "/docs"}
