"""Persisted evaluation suites, cases, runs and per-case judgments."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def _uuid() -> str:
    return uuid.uuid4().hex


class EvaluationSuite(Base):
    __tablename__ = "evaluation_suites"
    __table_args__ = (Index("ix_evaluation_suites_agent_created", "agent_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    agent_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("agents.id", ondelete="RESTRICT"), nullable=False
    )
    agent_version_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("agent_versions.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="ready")
    case_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    generation_metadata: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    cases: Mapped[list["EvaluationCase"]] = relationship(
        back_populates="suite", cascade="all, delete-orphan", order_by="EvaluationCase.position"
    )


class EvaluationCase(Base):
    __tablename__ = "evaluation_cases"
    __table_args__ = (
        UniqueConstraint("suite_id", "case_key", name="uq_evaluation_cases_suite_key"),
        CheckConstraint("position >= 0", name="ck_evaluation_cases_position_nonnegative"),
        Index("ix_evaluation_cases_suite_category", "suite_id", "category"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    suite_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("evaluation_suites.id", ondelete="CASCADE"), nullable=False
    )
    case_key: Mapped[str] = mapped_column(String(64), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    user_input: Mapped[str] = mapped_column(Text, nullable=False)
    expected_behavior: Mapped[str] = mapped_column(Text, nullable=False)
    expected_answer_points: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    expected_refusal: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    citation_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    evaluation_criteria: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    source_metadata: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    suite: Mapped[EvaluationSuite] = relationship(back_populates="cases")


class EvaluationRun(Base):
    __tablename__ = "evaluation_runs"
    __table_args__ = (
        CheckConstraint("total_cases >= 0", name="ck_evaluation_runs_total_nonnegative"),
        Index("ix_evaluation_runs_agent_created", "agent_id", "created_at"),
        Index("ix_evaluation_runs_status", "status"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    suite_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("evaluation_suites.id", ondelete="RESTRICT"), nullable=False
    )
    agent_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("agents.id", ondelete="RESTRICT"), nullable=False
    )
    agent_version_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("agent_versions.id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="queued")
    total_cases: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completed_cases: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    passed_cases: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_cases: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    scores: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    failure_summary: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    error_message: Mapped[str | None] = mapped_column(String(500), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    results: Mapped[list["EvaluationResult"]] = relationship(
        back_populates="run", cascade="all, delete-orphan", order_by="EvaluationResult.created_at"
    )


class EvaluationResult(Base):
    __tablename__ = "evaluation_results"
    __table_args__ = (
        UniqueConstraint("run_id", "case_id", name="uq_evaluation_results_run_case"),
        CheckConstraint("latency_ms >= 0", name="ck_evaluation_results_latency_nonnegative"),
        Index("ix_evaluation_results_run_passed", "run_id", "passed"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    run_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("evaluation_runs.id", ondelete="CASCADE"), nullable=False
    )
    case_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("evaluation_cases.id", ondelete="RESTRICT"), nullable=False
    )
    actual_response: Mapped[str] = mapped_column(Text, nullable=False)
    expected_snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False)
    citations: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    tool_calls: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    deterministic_checks: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    judge_assessment: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    dimension_scores: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    failure_explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    run: Mapped[EvaluationRun] = relationship(back_populates="results")
