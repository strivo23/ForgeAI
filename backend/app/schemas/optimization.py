"""Critic–optimizer API schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class OptimizationStartRequest(BaseModel):
    suite_id: str = Field(min_length=32, max_length=32)
    max_iterations: int = Field(default=3, ge=1, le=3)
    baseline_run_id: str | None = Field(default=None, min_length=32, max_length=32)


class OptimizationIterationOut(BaseModel):
    id: str
    optimization_run_id: str
    iteration_number: int
    previous_version_id: str
    candidate_version_id: str | None
    evaluation_run_id: str | None
    status: str
    failure_analysis: dict[str, Any]
    proposed_changes: dict[str, Any]
    before_scores: dict[str, Any]
    after_scores: dict[str, Any]
    improvement_summary: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class OptimizationRunOut(BaseModel):
    id: str
    agent_id: str
    source_suite_id: str
    baseline_run_id: str | None
    best_evaluation_run_id: str | None
    best_version_id: str
    status: str
    max_iterations: int
    completed_iterations: int
    stop_reason: str | None
    error_message: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class OptimizationRunDetail(OptimizationRunOut):
    iterations: list[OptimizationIterationOut]
