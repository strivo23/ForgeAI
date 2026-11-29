"""Pydantic schemas for documents and knowledge bases."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


# ---------- Knowledge Base ----------
class KnowledgeBaseCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = None


class KnowledgeBaseOut(BaseModel):
    id: str
    name: str
    description: str | None
    document_count: int
    created_at: datetime

    model_config = {"from_attributes": True}


class KnowledgeBaseDetail(KnowledgeBaseOut):
    documents: list["DocumentOut"]


# ---------- Document ----------
class DocumentOut(BaseModel):
    id: str
    knowledge_base_id: str | None
    filename: str
    file_type: str
    file_size: int
    status: str
    error_message: str | None
    chunk_count: int
    created_at: datetime
    indexed_at: datetime | None

    model_config = {"from_attributes": True}


# ---------- Chunk (for retrieval responses) ----------
class ChunkOut(BaseModel):
    id: str
    document_id: str
    document_name: str
    chunk_index: int
    text: str
    score: float | None = None
