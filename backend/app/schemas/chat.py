"""Conversation API schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=12000)
    conversation_id: str | None = Field(default=None, min_length=32, max_length=32)


class Citation(BaseModel):
    source_ref: str
    chunk_id: str
    document_id: str
    document: str
    chunk_index: int
    excerpt: str


class ChatResponse(BaseModel):
    answer: str
    citations: list[Citation]
    tool_calls: list[dict[str, Any]]
    grounded: bool
    refused: bool
    conversation_id: str
    agent_version: int


class ConversationOut(BaseModel):
    id: str
    agent_id: str
    agent_version_id: str
    title: str
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ConversationMessageOut(BaseModel):
    id: str
    role: str
    content: str
    citations: list[dict[str, Any]]
    metadata_json: dict[str, Any]
    grounded: bool | None
    refused: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationDetail(ConversationOut):
    messages: list[ConversationMessageOut]
