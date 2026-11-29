"""Database-backed contracts for the platform's bounded built-in tools."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.agent import ToolDefinition

BUILTIN_TOOLS = [
    {
        "name": "knowledge_search",
        "description": "Search the agent's attached knowledge base for supporting passages.",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string", "minLength": 1}},
            "required": ["query"],
            "additionalProperties": False,
        },
        "output_schema": {
            "type": "object",
            "properties": {"results": {"type": "array"}},
            "required": ["results"],
        },
        "permission_requirements": ["knowledge:read"],
        "timeout_seconds": 15,
    },
    {
        "name": "document_lookup",
        "description": "Find a document in the attached knowledge base by filename or phrase.",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string", "minLength": 1}},
            "required": ["query"],
            "additionalProperties": False,
        },
        "output_schema": {
            "type": "object",
            "properties": {"documents": {"type": "array"}},
            "required": ["documents"],
        },
        "permission_requirements": ["knowledge:read"],
        "timeout_seconds": 10,
    },
    {
        "name": "calculator",
        "description": "Evaluate a basic arithmetic expression without executing code.",
        "input_schema": {
            "type": "object",
            "properties": {"expression": {"type": "string", "maxLength": 200}},
            "required": ["expression"],
            "additionalProperties": False,
        },
        "output_schema": {
            "type": "object",
            "properties": {"value": {"type": "number"}},
            "required": ["value"],
        },
        "permission_requirements": ["compute:arithmetic"],
        "timeout_seconds": 2,
    },
    {
        "name": "csv_lookup",
        "description": "Search rows in CSV documents attached to the agent's knowledge base.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "minLength": 1},
                "limit": {"type": "integer", "minimum": 1, "maximum": 20},
            },
            "required": ["query"],
            "additionalProperties": False,
        },
        "output_schema": {
            "type": "object",
            "properties": {"rows": {"type": "array"}},
            "required": ["rows"],
        },
        "permission_requirements": ["knowledge:read"],
        "timeout_seconds": 15,
    },
]


def ensure_builtin_tools(db: Session) -> list[ToolDefinition]:
    """Insert missing built-in tool metadata; caller owns the transaction."""
    registered: list[ToolDefinition] = []
    for contract in BUILTIN_TOOLS:
        tool = db.query(ToolDefinition).filter_by(name=contract["name"]).one_or_none()
        if tool is None:
            tool = ToolDefinition(**contract, enabled=True)
            db.add(tool)
            db.flush()
        registered.append(tool)
    return registered
