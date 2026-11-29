"""Agent generation, immutable versioning, and safety gate tests."""

from __future__ import annotations

from fastapi.testclient import TestClient
import pytest

import app.pipeline.agent_generator as generator_module
from app.database.session import SessionLocal
from app.models.agent import Agent
from app.models.requirement import Requirement

SPEC = {
    "agent_name": "Policy Assistant",
    "description": "Answers employee policy questions.",
    "purpose": "Answer employee policy questions using approved documents.",
    "objective": "Provide accurate policy answers with evidence.",
    "target_audience": "Employees",
    "responsibilities": ["Answer policy questions"],
    "knowledge_requirements": ["Use attached policy documents"],
    "must_answer_topics": ["annual leave"],
    "must_refuse_topics": ["individual legal advice"],
    "unsupported_topics": ["payroll"],
    "allowed_tools": [],
    "restrictions": ["Do not invent policy"],
    "tone": "professional",
    "escalation_rules": ["Escalate unresolved employee-specific cases"],
    "success_criteria": ["Cite relevant policy evidence"],
    "scope": "Company policies only",
}


def _ready_requirement(client: TestClient, decision: str = "ALLOW") -> str:
    req = client.post("/api/requirements", json={"brief": "Create a policy assistant"}).json()
    with SessionLocal() as db:
        row = db.get(Requirement, req["id"])
        assert row is not None
        row.spec = SPEC
        row.groundability = {
            "decision": decision,
            "overall_status": "supported" if decision == "ALLOW" else "unsupported",
            "topics": [],
        }
        db.commit()
    return req["id"]


def test_agent_generation_persists_definition_and_registered_tools(
    client: TestClient, monkeypatch
) -> None:
    monkeypatch.setattr(
        generator_module,
        "llm_json",
        lambda _prompt, **_kwargs: {
            "system_instructions": (
                "Answer policy questions only from retrieved evidence. Cite each policy "
                "claim and refuse unsupported requests."
            ),
            "tools": ["knowledge_search"],
        },
    )
    kb = client.post("/api/knowledge", json={"name": "Policy source"}).json()
    req_id = _ready_requirement(client)
    with SessionLocal() as db:
        requirement = db.get(Requirement, req_id)
        assert requirement is not None
        requirement.knowledge_base_id = kb["id"]
        db.commit()

    response = client.post("/api/agents/generate", json={"requirement_id": req_id})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["name"] == "Policy Assistant"
    assert body["current_version"] == 1
    assert body["current_definition"]["schema_version"] == "1.0"
    assert body["current_definition"]["tools"] == ["knowledge_search"]
    assert body["current_definition"]["safety"]["citation_required"] is True

    versions = client.get(f"/api/agents/{body['id']}/versions")
    assert versions.status_code == 200
    assert [item["version"] for item in versions.json()] == [1]


def test_agent_generation_requires_explicit_warning_acceptance(
    client: TestClient,
) -> None:
    req_id = _ready_requirement(client, decision="WARN")
    response = client.post("/api/agents/generate", json={"requirement_id": req_id})
    assert response.status_code == 409
    assert response.json()["detail"].startswith("Groundability has warnings")


def test_invalid_model_output_is_reported_as_generation_failure(
    client: TestClient, monkeypatch
) -> None:
    def invalid_output(*_args, **_kwargs):
        raise ValueError("invalid model JSON")

    monkeypatch.setattr(generator_module, "llm_json", invalid_output)
    req_id = _ready_requirement(client)
    response = client.post("/api/agents/generate", json={"requirement_id": req_id})
    assert response.status_code == 502
    assert "invalid agent definition" in response.json()["detail"]


def test_agent_generation_never_overrides_groundability_block(
    client: TestClient, monkeypatch
) -> None:
    monkeypatch.setattr(
        generator_module,
        "llm_json",
        lambda _prompt, **_kwargs: pytest.fail("generator must not run after a BLOCK decision"),
    )
    req_id = _ready_requirement(client, decision="BLOCK")
    response = client.post(
        "/api/agents/generate",
        json={"requirement_id": req_id, "allow_warnings": True},
    )
    assert response.status_code == 409
    assert "blocked" in response.json()["detail"].lower()
    with SessionLocal() as db:
        assert db.query(Agent).count() == 0


def test_agent_edit_creates_immutable_version_and_archive_preserves_it(
    client: TestClient, monkeypatch
) -> None:
    monkeypatch.setattr(
        generator_module,
        "llm_json",
        lambda _prompt, **_kwargs: {
            "system_instructions": "Use retrieved policy evidence, cite it, and refuse unsupported claims.",
            "tools": [],
        },
    )
    req_id = _ready_requirement(client)
    created = client.post("/api/agents/generate", json={"requirement_id": req_id}).json()
    agent_id = created["id"]

    edited = client.put(
        f"/api/agents/{agent_id}",
        json={"description": "Edited description for policy users."},
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["current_version"] == 2
    assert edited.json()["current_definition"]["description"] == "Edited description for policy users."
    versions = client.get(f"/api/agents/{agent_id}/versions").json()
    assert [item["version"] for item in versions] == [2, 1]
    assert versions[1]["definition"]["description"] == SPEC["description"]

    archived = client.delete(f"/api/agents/{agent_id}")
    assert archived.status_code == 200
    assert client.get(f"/api/agents/{agent_id}").status_code == 404
    assert len(client.get(f"/api/agents/{agent_id}/versions").json()) == 2


def test_tool_list_returns_registered_contracts(client: TestClient) -> None:
    response = client.get("/api/tools")
    assert response.status_code == 200
    names = {tool["name"] for tool in response.json()}
    assert {"knowledge_search", "document_lookup", "calculator", "csv_lookup"} <= names
