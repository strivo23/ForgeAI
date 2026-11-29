"""Pydantic schemas for the requirement intake pipeline."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


# ---------- Requirement ----------
class RequirementCreate(BaseModel):
    brief: str = Field(..., min_length=1, description="One-paragraph user requirement")
    knowledge_base_id: str | None = None


class IntakeQuestionOut(BaseModel):
    id: str
    order_index: int
    question: str
    answer: str | None

    model_config = {"from_attributes": True}


class RequirementOut(BaseModel):
    id: str
    brief: str
    knowledge_base_id: str | None
    status: str
    spec: dict[str, Any] | None
    groundability: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class RequirementDetail(RequirementOut):
    questions: list[IntakeQuestionOut]


# ---------- Answer submission ----------
class AnswerItem(BaseModel):
    question_id: str
    answer: str


class AnswerSubmission(BaseModel):
    answers: list[AnswerItem]
