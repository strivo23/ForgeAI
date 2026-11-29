"""Evaluation generation, execution, and report response schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Category = Literal[
    "correctness", "grounding", "citation", "relevance", "completeness",
    "unsupported", "refusal", "edge_case", "tool_execution", "safety"
]


class EvaluationCaseDraft(BaseModel):
    model_config = ConfigDict(extra="ignore")

    category: Category
    user_input: str = Field(min_length=1, max_length=4000)
    expected_behavior: str = Field(min_length=1, max_length=2000)
    expected_answer_points: list[str] = Field(default_factory=list, max_length=20)
    expected_refusal: bool = False
    citation_required: bool = False
    evaluation_criteria: list[str] = Field(min_length=1, max_length=20)


class EvaluationCaseBatch(BaseModel):
    cases: list[EvaluationCaseDraft] = Field(default_factory=list, max_length=40)


class EvaluationCaseOut(BaseModel):
    id: str
    suite_id: str
    case_key: str
    position: int
    category: str
    user_input: str
    expected_behavior: str
    expected_answer_points: list[str]
    expected_refusal: bool
    citation_required: bool
    evaluation_criteria: list[str]
    source_metadata: dict[str, Any]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class EvaluationSuiteOut(BaseModel):
    id: str
    agent_id: str
    agent_version_id: str
    name: str
    status: str
    case_count: int
    generation_metadata: dict[str, Any]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class EvaluationSuiteDetail(EvaluationSuiteOut):
    cases: list[EvaluationCaseOut]


class EvaluationRunOut(BaseModel):
    id: str
    suite_id: str
    agent_id: str
    agent_version_id: str
    status: str
    total_cases: int
    completed_cases: int
    passed_cases: int
    failed_cases: int
    scores: dict[str, Any]
    failure_summary: list[dict[str, Any]]
    error_message: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class EvaluationResultOut(BaseModel):
    id: str
    run_id: str
    case_id: str
    actual_response: str
    expected_snapshot: dict[str, Any]
    citations: list[dict[str, Any]]
    tool_calls: list[dict[str, Any]]
    deterministic_checks: dict[str, Any]
    judge_assessment: dict[str, Any]
    dimension_scores: dict[str, float | None]
    passed: bool
    failure_explanation: str | None
    latency_ms: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class EvaluationRunDetail(EvaluationRunOut):
    results: list[EvaluationResultOut]


class EvaluationRunRequest(BaseModel):
    suite_id: str = Field(min_length=32, max_length=32)
    agent_version_id: str | None = Field(default=None, min_length=32, max_length=32)
