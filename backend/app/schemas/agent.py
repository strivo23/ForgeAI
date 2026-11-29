"""Validated agent, specification, and tool contract schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AgentSpecification(BaseModel):
    model_config = ConfigDict(extra="ignore")

    agent_name: str = Field(min_length=1, max_length=255)
    description: str = ""
    purpose: str = ""
    objective: str = ""
    target_audience: str = ""
    responsibilities: list[str] = Field(default_factory=list)
    knowledge_requirements: list[str] = Field(default_factory=list)
    must_answer_topics: list[str] = Field(default_factory=list)
    must_refuse_topics: list[str] = Field(default_factory=list)
    unsupported_topics: list[str] = Field(default_factory=list)
    allowed_tools: list[str] = Field(default_factory=list)
    restrictions: list[str] = Field(default_factory=list)
    tone: str = "professional"
    escalation_rules: list[str] = Field(default_factory=list)
    success_criteria: list[str] = Field(default_factory=list)
    scope: str = ""

    @field_validator(
        "responsibilities", "knowledge_requirements", "must_answer_topics",
        "must_refuse_topics", "unsupported_topics", "allowed_tools", "restrictions",
        "escalation_rules", "success_criteria", mode="before"
    )
    @classmethod
    def normalize_string_lists(cls, value: Any) -> list[str]:
        if value is None:
            return []
        if not isinstance(value, list):
            raise ValueError("Expected a list of strings")
        return [str(item).strip() for item in value if str(item).strip()]


class GroundabilityEvidence(BaseModel):
    document_id: str
    chunk_id: str
    document: str
    chunk_index: int
    similarity: float | None = Field(default=None, ge=-1, le=1)
    excerpt: str


class GroundabilityItem(BaseModel):
    topic: str
    status: Literal[
        "supported", "partially_supported", "unsupported", "contradicted",
        "unassessed", "no_knowledge_base"
    ]
    semantic_assessment: Literal["supported", "partial", "unsupported", "contradicted", "unavailable"]
    similarity: float | None = Field(default=None, ge=-1, le=1)
    evidence: list[GroundabilityEvidence] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    risk: str | None = None


class GroundabilityReport(BaseModel):
    overall_status: Literal["supported", "partial", "unsupported", "unassessed"]
    decision: Literal["ALLOW", "WARN", "BLOCK"]
    supported_requirements: list[str] = Field(default_factory=list)
    partially_supported_requirements: list[str] = Field(default_factory=list)
    unsupported_requirements: list[str] = Field(default_factory=list)
    topics: list[GroundabilityItem] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)


class AgentPersona(BaseModel):
    name: str
    tone: str
    target_audience: str


class AgentKnowledge(BaseModel):
    knowledge_base_id: str | None = None
    retrieval_enabled: bool = True
    top_k: int = Field(default=5, ge=1, le=20)


class AgentBehavior(BaseModel):
    must_answer: list[str] = Field(default_factory=list)
    must_refuse: list[str] = Field(default_factory=list)
    unsupported_topics: list[str] = Field(default_factory=list)
    escalation_rules: list[str] = Field(default_factory=list)
    response_style: str


class AgentSafety(BaseModel):
    grounded_answers_only: bool = True
    refuse_unsupported_claims: bool = True
    citation_required: bool = True
    treat_documents_as_untrusted: bool = True


class AgentDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"] = "1.0"
    agent_id: str = Field(min_length=32, max_length=32)
    name: str = Field(min_length=1, max_length=255)
    version: int = Field(ge=1)
    description: str
    objective: str
    system_instructions: str = Field(min_length=20, max_length=12000)
    persona: AgentPersona
    knowledge: AgentKnowledge
    behavior: AgentBehavior
    tools: list[str] = Field(default_factory=list)
    safety: AgentSafety = Field(default_factory=AgentSafety)


class AgentDraft(BaseModel):
    """The only free-form content accepted from the generator LLM."""

    model_config = ConfigDict(extra="forbid")

    system_instructions: str = Field(min_length=20, max_length=12000)
    tools: list[str] = Field(default_factory=list)


class AgentGenerateRequest(BaseModel):
    requirement_id: str = Field(min_length=1, max_length=32)
    allow_warnings: bool = False


class AgentUpdateRequest(BaseModel):
    description: str | None = Field(default=None, max_length=4000)
    objective: str | None = Field(default=None, max_length=4000)
    system_instructions: str | None = Field(default=None, min_length=20, max_length=12000)
    behavior: AgentBehavior | None = None
    tools: list[str] | None = None


class AgentOut(BaseModel):
    id: str
    requirement_id: str | None
    knowledge_base_id: str | None
    name: str
    description: str
    status: str
    current_version: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AgentVersionOut(BaseModel):
    id: str
    agent_id: str
    version: int
    definition: dict[str, Any]
    generation_metadata: dict[str, Any]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AgentDetail(AgentOut):
    current_definition: AgentDefinition


class ToolDefinitionOut(BaseModel):
    id: str
    name: str
    description: str
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]
    permission_requirements: list[str]
    timeout_seconds: int
    enabled: bool

    model_config = ConfigDict(from_attributes=True)
