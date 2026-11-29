"""Agent generation, immutable version history, and configuration editing."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.agent import Agent, AgentVersion, ToolDefinition
from app.models.audit_event import AuditEvent
from app.models.conversation import Conversation
from app.models.requirement import Requirement
from app.llm.ollama import OllamaError
from app.pipeline.agent_generator import AgentGenerationConflict, build_agent_definition
from app.runtime.agent_runner import run_agent_message
from app.schemas.agent import (
    AgentDefinition,
    AgentDetail,
    AgentGenerateRequest,
    AgentOut,
    AgentUpdateRequest,
    AgentVersionOut,
    ToolDefinitionOut,
)
from app.schemas.chat import ChatRequest, ChatResponse, ConversationDetail, ConversationOut
from app.tools.registry import ensure_builtin_tools

router = APIRouter(tags=["agents"])


def _detail(db: Session, agent: Agent) -> AgentDetail:
    version = (
        db.query(AgentVersion)
        .filter_by(agent_id=agent.id, version=agent.current_version)
        .one_or_none()
    )
    if version is None:
        raise HTTPException(status_code=500, detail="Current agent version is missing")
    return AgentDetail(
        **AgentOut.model_validate(agent).model_dump(),
        current_definition=AgentDefinition.model_validate(version.definition),
    )


@router.get("/agents", response_model=list[AgentOut], summary="List agents")
def list_agents(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> list[AgentOut]:
    return (
        db.query(Agent)
        .filter(Agent.status == "active")
        .order_by(Agent.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.post("/agents/generate", response_model=AgentDetail, summary="Generate an agent")
def generate_agent(
    payload: AgentGenerateRequest, db: Session = Depends(get_db)
) -> AgentDetail:
    requirement = db.get(Requirement, payload.requirement_id)
    if requirement is None:
        raise HTTPException(status_code=404, detail="Requirement not found")
    try:
        agent, _version = build_agent_definition(
            db, requirement, allow_warnings=payload.allow_warnings
        )
        db.add(AuditEvent(event_type="agent.generated", entity_type="agent", entity_id=agent.id, details={"version": 1, "requirement_id": requirement.id}))
        db.commit()
        db.refresh(agent)
        return _detail(db, agent)
    except AgentGenerationConflict as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        db.rollback()
        raise HTTPException(
            status_code=502,
            detail="Ollama returned an invalid agent definition or generation timed out. Check its model and backend logs, then retry.",
        ) from exc
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        # Keep internal model/DB exception details out of the API response.
        raise HTTPException(status_code=502, detail="Agent generation failed.") from exc


@router.get("/agents/{agent_id}", response_model=AgentDetail, summary="Get an agent")
def get_agent(agent_id: str, db: Session = Depends(get_db)) -> AgentDetail:
    agent = db.get(Agent, agent_id)
    if agent is None or agent.status != "active":
        raise HTTPException(status_code=404, detail="Agent not found")
    return _detail(db, agent)


@router.get(
    "/agents/{agent_id}/versions",
    response_model=list[AgentVersionOut],
    summary="List immutable agent versions",
)
def list_agent_versions(agent_id: str, db: Session = Depends(get_db)) -> list[AgentVersionOut]:
    if db.get(Agent, agent_id) is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    return (
        db.query(AgentVersion)
        .filter_by(agent_id=agent_id)
        .order_by(AgentVersion.version.desc())
        .all()
    )


@router.put("/agents/{agent_id}", response_model=AgentDetail, summary="Create an edited version")
def update_agent(
    agent_id: str,
    payload: AgentUpdateRequest,
    db: Session = Depends(get_db),
) -> AgentDetail:
    agent = db.get(Agent, agent_id)
    if agent is None or agent.status != "active":
        raise HTTPException(status_code=404, detail="Agent not found")
    current = (
        db.query(AgentVersion)
        .filter_by(agent_id=agent.id, version=agent.current_version)
        .one_or_none()
    )
    if current is None:
        raise HTTPException(status_code=500, detail="Current agent version is missing")
    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    updated = dict(current.definition)
    updated.update(changes)
    next_version = (
        db.query(func.max(AgentVersion.version)).filter_by(agent_id=agent.id).scalar() or 0
    ) + 1
    updated["version"] = next_version
    try:
        registry = ensure_builtin_tools(db)
        enabled = {item.name for item in registry if item.enabled}
        unknown = set(updated.get("tools") or []) - enabled
        if unknown:
            raise ValueError(f"Unregistered tools: {', '.join(sorted(unknown))}")
        validated = AgentDefinition.model_validate(updated)
        version = AgentVersion(
            agent_id=agent.id,
            version=validated.version,
            definition=validated.model_dump(mode="json"),
            generation_metadata={
                "source": "user_edit",
                "parent_version": agent.current_version,
            },
        )
        db.add(version)
        db.add(AuditEvent(event_type="agent.version_edited", entity_type="agent", entity_id=agent.id, details={"version": validated.version, "parent_version": agent.current_version}))
        agent.current_version = validated.version
        agent.name = validated.name
        agent.description = validated.description
        db.commit()
        db.refresh(agent)
        return _detail(db, agent)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.delete("/agents/{agent_id}", summary="Archive an agent")
def archive_agent(agent_id: str, db: Session = Depends(get_db)) -> dict[str, str]:
    agent = db.get(Agent, agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    # Soft-delete preserves version and future evaluation history.
    agent.status = "archived"
    db.add(AuditEvent(event_type="agent.archived", entity_type="agent", entity_id=agent.id, details={"current_version": agent.current_version}))
    db.commit()
    return {"status": "archived", "id": agent_id}


@router.post(
    "/agents/{agent_id}/chat",
    response_model=ChatResponse,
    summary="Run a message through the generic agent runtime",
)
def chat_with_agent(
    agent_id: str,
    payload: ChatRequest,
    db: Session = Depends(get_db),
) -> ChatResponse:
    agent = db.get(Agent, agent_id)
    if agent is None or agent.status != "active":
        raise HTTPException(status_code=404, detail="Agent not found")
    try:
        return ChatResponse.model_validate(
            run_agent_message(db, agent, payload.message, payload.conversation_id)
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Conversation not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except OllamaError as exc:
        raise HTTPException(status_code=502, detail="The configured language model request failed.") from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail="Agent runtime could not complete the message.") from exc


@router.get(
    "/agents/{agent_id}/conversations",
    response_model=list[ConversationOut],
    summary="List conversations for an agent",
)
def list_conversations(
    agent_id: str,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> list[ConversationOut]:
    if db.get(Agent, agent_id) is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    return (
        db.query(Conversation)
        .filter_by(agent_id=agent_id)
        .order_by(Conversation.updated_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationDetail,
    summary="Get conversation history",
)
def get_conversation(
    conversation_id: str, db: Session = Depends(get_db)
) -> ConversationDetail:
    conversation = db.get(Conversation, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conversation


@router.get("/tools", response_model=list[ToolDefinitionOut], summary="List registered tools")
def list_tools(db: Session = Depends(get_db)) -> list[ToolDefinitionOut]:
    tools = ensure_builtin_tools(db)
    db.commit()
    return tools
