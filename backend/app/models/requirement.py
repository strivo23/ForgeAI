"""Requirement intake ORM models.

A ``Requirement`` captures the user's one-paragraph brief plus the optional
knowledge base it should be grounded in. Clarification questions and the
derived structured spec / groundability analysis are stored as JSON.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def _uuid() -> str:
    return uuid.uuid4().hex


class Requirement(Base):
    __tablename__ = "requirements"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    brief: Mapped[str] = mapped_column(Text, nullable=False)
    knowledge_base_id: Mapped[str | None] = mapped_column(
        String(32),
        ForeignKey("knowledge_bases.id", ondelete="SET NULL"),
        nullable=True,
    )
    # Status: draft -> questions_generated -> questions_answered ->
    #         preview_ready -> groundability_done
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")

    # Structured requirement spec generated from the brief + answers.
    spec: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    # Groundability analysis per topic.
    groundability: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    questions: Mapped[list["IntakeQuestion"]] = relationship(
        back_populates="requirement",
        cascade="all, delete-orphan",
        order_by="IntakeQuestion.order_index",
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Requirement {self.id[:8]} ({self.status})>"


class IntakeQuestion(Base):
    __tablename__ = "intake_questions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    requirement_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("requirements.id", ondelete="CASCADE"), nullable=False
    )
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[str | None] = mapped_column(Text, nullable=True)

    requirement: Mapped[Requirement] = relationship(back_populates="questions")
