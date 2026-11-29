"""Generic runtime evidence, refusal, tool, and persistence tests."""

from __future__ import annotations

from fastapi.testclient import TestClient
import pytest

import app.runtime.agent_runner as runner_module
from app.database.session import SessionLocal
from app.models.agent import Agent, AgentVersion
from app.models.conversation import ConversationMessage, ToolExecution
from app.models.document import Chunk
from app.runtime.tool_executor import _calculate, _csv_row_matches
from app.schemas.agent import AgentDefinition


def _create_agent(
    *, kb_id: str | None = None, tools: list[str] | None = None, must_refuse: list[str] | None = None
) -> str:
    with SessionLocal() as db:
        agent = Agent(
            name="Runtime Test Agent",
            description="Generic runtime test agent.",
            knowledge_base_id=kb_id,
            status="active",
            current_version=1,
        )
        db.add(agent)
        db.flush()
        definition = AgentDefinition(
            agent_id=agent.id,
            name=agent.name,
            version=1,
            description=agent.description,
            objective="Answer using permitted evidence and tools.",
            system_instructions="Answer clearly and follow the configured runtime policies.",
            persona={"name": agent.name, "tone": "professional", "target_audience": "Users"},
            knowledge={
                "knowledge_base_id": kb_id,
                "retrieval_enabled": kb_id is not None,
                "top_k": 3,
            },
            behavior={
                "must_answer": ["annual leave"] if kb_id else [],
                "must_refuse": must_refuse or [],
                "unsupported_topics": [],
                "escalation_rules": [],
                "response_style": "professional",
            },
            tools=tools or [],
        )
        db.add(
            AgentVersion(
                agent_id=agent.id,
                version=1,
                definition=definition.model_dump(mode="json"),
                generation_metadata={"test": True},
            )
        )
        db.commit()
        return agent.id


def test_runtime_returns_only_actual_retrieved_citations(
    client: TestClient, kb_factory, upload_factory, monkeypatch
) -> None:
    kb = kb_factory("Runtime KB")
    upload_factory(knowledge_base_id=kb["id"])
    with SessionLocal() as db:
        chunk_ids = {chunk.id for chunk in db.query(Chunk).all()}
        assert chunk_ids
    agent_id = _create_agent(kb_id=kb["id"])
    monkeypatch.setattr(
        runner_module.ollama_client,
        "chat",
        lambda *_args, **_kwargs: {
            "content": "Annual leave is 24 days per year [S1]. I cannot cite [S99].",
            "tool_calls": [],
        },
    )

    response = client.post(
        f"/api/agents/{agent_id}/chat", json={"message": "How much annual leave is available?"}
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["grounded"] is True
    assert body["refused"] is False
    assert len(body["citations"]) == 1
    assert body["citations"][0]["chunk_id"] in chunk_ids
    assert "[S99]" not in body["answer"]
    detail = client.get(f"/api/conversations/{body['conversation_id']}")
    assert detail.status_code == 200
    assert [message["role"] for message in detail.json()["messages"]] == ["user", "assistant"]


def test_runtime_refuses_explicit_must_refuse_topics_without_calling_llm(
    client: TestClient, monkeypatch
) -> None:
    agent_id = _create_agent(must_refuse=["individual legal advice"])

    def fail_if_called(*_args, **_kwargs):
        raise AssertionError("LLM must not be called for a configured refusal topic")

    monkeypatch.setattr(runner_module.ollama_client, "chat", fail_if_called)
    response = client.post(
        f"/api/agents/{agent_id}/chat", json={"message": "Can you provide individual legal advice?"}
    )
    assert response.status_code == 200
    assert response.json()["refused"] is True
    assert "individual legal advice" in response.json()["answer"]


def test_runtime_refuses_ungrounded_request_without_tools(
    client: TestClient, monkeypatch
) -> None:
    agent_id = _create_agent()
    monkeypatch.setattr(
        runner_module.ollama_client,
        "chat",
        lambda *_args, **_kwargs: pytest.fail("un-grounded answer must be rejected before model call"),
    )
    response = client.post(
        f"/api/agents/{agent_id}/chat", json={"message": "What is our company policy?"}
    )
    assert response.status_code == 200
    assert response.json()["refused"] is True
    assert response.json()["citations"] == []


def test_runtime_answers_simple_greeting_without_refusing_or_calling_llm(
    client: TestClient, monkeypatch
) -> None:
    agent_id = _create_agent()
    monkeypatch.setattr(
        runner_module.ollama_client,
        "chat",
        lambda *_args, **_kwargs: pytest.fail("greeting should not need an LLM call"),
    )
    response = client.post(f"/api/agents/{agent_id}/chat", json={"message": "Hi!"})
    assert response.status_code == 200
    body = response.json()
    assert body["refused"] is False
    assert body["citations"] == []
    assert "Hello!" in body["answer"]
    assert "Runtime Test Agent" in body["answer"]


def test_citation_fallback_uses_only_best_source_and_removes_redundant_footer() -> None:
    citations = [
        {"source_ref": "S1", "chunk_id": "one"},
        {"source_ref": "S2", "chunk_id": "two"},
    ]
    answer, attached = runner_module._clean_citations(
        "The answer is supported. Sources: [S1] [S2]", citations, required=True
    )
    assert answer == "The answer is supported."
    assert attached == citations

    answer, attached = runner_module._clean_citations(
        "The answer is supported.", citations, required=True
    )
    assert answer == "The answer is supported."
    assert attached == citations[:1]


def test_time_sensitive_restricted_topics_do_not_block_recorded_stock() -> None:
    topics = ["Live stock availability", "Placing or confirming an order"]
    assert runner_module._has_restricted_topic(
        "Is SP-1001 in stock right now, and can you place an order?", topics
    ) == "Live stock availability"
    assert runner_module._has_restricted_topic(
        "What recorded sample stock is listed for SP-1001?", topics
    ) is None
    assert runner_module._has_restricted_topic(
        "What does the available evidence establish about recorded stock and sample price?", topics
    ) is None
    assert runner_module._has_restricted_topic(
        "What is the current stock for SP-1001?", topics
    ) == "Live stock availability"


def test_empty_search_results_are_not_grounding_evidence() -> None:
    assert not runner_module._has_grounded_tool_output({
        "name": "knowledge_search", "status": "succeeded", "result": {"results": []}
    })
    assert not runner_module._has_grounded_tool_output({
        "name": "csv_lookup", "status": "succeeded", "result": {"rows": []}
    })
    assert runner_module._has_grounded_tool_output({
        "name": "csv_lookup", "status": "succeeded",
        "result": {"rows": [{"part_number": "SP-1001"}], "source_evidence": [{"chunk_id": "stored"}]},
    })


def test_csv_lookup_matches_structured_rows_and_rejects_unrelated_queries() -> None:
    row = "part_number: SP-1001; part_name: Hydraulic pump seal; category: Hydraulics; recorded_stock: 18; unit_price_usd: 42.50; supplier_id: SUP-01"
    assert _csv_row_matches("SP-1001", row)
    assert _csv_row_matches("recorded stock and sample unit price by part number", row)
    assert _csv_row_matches("supplier associated with listed part using recorded supplier ID", row)
    assert not _csv_row_matches("illustrative supplier response time after complete inquiry", row)


def test_direct_evidence_sentence_requires_requested_time_qualifier() -> None:
    source = [{
        "source_ref": "S1",
        "excerpt": (
            "Supplier SUP-01 Harbor Mechanical Supply. Sample response time: two business "
            "days after a complete inquiry. Recorded sample stock: 18 units."
        ),
    }]
    result = runner_module._direct_evidence_sentence(
        "What sample response time does supplier SUP-01 list after a complete inquiry?", source
    )
    assert result is not None
    assert "two business days" in result[0]
    assert result[1] == "S1"
    assert runner_module._direct_evidence_sentence(
        "Is this part in stock right now?", source
    ) is None


def test_runtime_executes_only_enabled_calculator_tool_and_persists_execution(
    client: TestClient, monkeypatch
) -> None:
    client.get("/api/tools")
    agent_id = _create_agent(tools=["calculator"])
    responses = iter(
        [
            {
                "content": "",
                "tool_calls": [
                    {"function": {"name": "calculator", "arguments": {"expression": "2 + 2"}}}
                ],
            },
            {"content": "The result is 4.", "tool_calls": []},
        ]
    )
    monkeypatch.setattr(
        runner_module.ollama_client, "chat", lambda *_args, **_kwargs: next(responses)
    )
    response = client.post(
        f"/api/agents/{agent_id}/chat", json={"message": "What is 2 plus 2?"}
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["grounded"] is True
    assert body["tool_calls"][0]["status"] == "succeeded"
    assert body["tool_calls"][0]["result"]["value"] == 4
    with SessionLocal() as db:
        assert db.query(ToolExecution).count() == 1
        assert db.query(ConversationMessage).count() == 3


def test_calculator_rejects_python_execution_constructs() -> None:
    with pytest.raises(ValueError):
        _calculate("__import__('os').system('whoami')")
    with pytest.raises(ValueError):
        _calculate("2 ** 100")
