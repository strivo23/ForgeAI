"""Optimization runs and immutable iteration decisions."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def _uuid() -> str:
    return uuid.uuid4().hex


class OptimizationRun(Base):
    __tablename__ = "optimization_runs"
    __table_args__ = (
        CheckConstraint("max_iterations BETWEEN 1 AND 3", name="ck_optimization_runs_max_iterations"),
        Index("ix_optimization_runs_agent_created", "agent_id", "created_at"),
        Index("ix_optimization_runs_status", "status"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    agent_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("agents.id", ondelete="RESTRICT"), nullable=False
    )
    source_suite_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("evaluation_suites.id", ondelete="RESTRICT"), nullable=False
    )
    baseline_run_id: Mapped[str | None] = mapped_column(
        String(32), ForeignKey("evaluation_runs.id", ondelete="SET NULL"), nullable=True
    )
    best_evaluation_run_id: Mapped[str | None] = mapped_column(
        String(32), ForeignKey("evaluation_runs.id", ondelete="SET NULL"), nullable=True
    )
    best_version_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("agent_versions.id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="queued")
    max_iterations: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    completed_iterations: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    stop_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(500), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    iterations: Mapped[list["OptimizationIteration"]] = relationship(
        back_populates="run", cascade="all, delete-orphan", order_by="OptimizationIteration.iteration_number"
    )


class OptimizationIteration(Base):
    __tablename__ = "optimization_iterations"
    __table_args__ = (
        UniqueConstraint("optimization_run_id", "iteration_number", name="uq_optimization_iterations_run_number"),
        CheckConstraint("iteration_number BETWEEN 1 AND 3", name="ck_optimization_iterations_number"),
        Index("ix_optimization_iterations_status", "status"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    optimization_run_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("optimization_runs.id", ondelete="CASCADE"), nullable=False
    )
    iteration_number: Mapped[int] = mapped_column(Integer, nullable=False)
    previous_version_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("agent_versions.id", ondelete="RESTRICT"), nullable=False
    )
    candidate_version_id: Mapped[str | None] = mapped_column(
        String(32), ForeignKey("agent_versions.id", ondelete="RESTRICT"), nullable=True
    )
    evaluation_run_id: Mapped[str | None] = mapped_column(
        String(32), ForeignKey("evaluation_runs.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    failure_analysis: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    proposed_changes: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    before_scores: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    after_scores: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    improvement_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    run: Mapped[OptimizationRun] = relationship(back_populates="iterations")
