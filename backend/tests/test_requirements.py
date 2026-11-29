"""Requirement intake, preview and groundability endpoint tests.

The LLM boundary (``llm_json``) is stubbed so these tests are deterministic and
do not require a running Ollama server. The endpoints, validation, database
persistence and retrieval-backed groundability are still exercised for real.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

import app.pipeline.intake as intake_module
import app.pipeline.groundability as groundability_module
import app.pipeline.preview as preview_module

SAMPLE_QUESTIONS = [
    "What tone should the agent use?",
    "Which topics must the agent refuse?",
]
SAMPLE_SPEC = {
    "agent_name": "HR Policy Assistant",
    "purpose": "Answer employee questions about leave and attendance.",
    "target_audience": "Employees",
    "scope": "Leave and attendance policies only.",
    "tone": "professional",
    "must_answer_topics": ["annual leave", "sick leave"],
    "must_refuse_topics": ["salary negotiation"],
    "unsupported_topics": ["legal advice"],
}


def test_create_requirement_defaults_to_draft(client: TestClient) -> None:
    resp = client.post("/api/requirements", json={"brief": "I need an HR assistant."})
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "draft"
    assert body["spec"] is None
    assert body["groundability"] is None
    assert body["questions"] == []


def test_create_requirement_requires_brief(client: TestClient) -> None:
    assert client.post("/api/requirements", json={"brief": ""}).status_code == 422


def test_create_requirement_with_unknown_knowledge_base_returns_404(
    client: TestClient,
) -> None:
    resp = client.post(
        "/api/requirements", json={"brief": "x", "knowledge_base_id": "does-not-exist"}
    )
    assert resp.status_code == 404


def test_generate_questions_persists_questions(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(
        intake_module, "llm_json", lambda *a, **k: {"questions": SAMPLE_QUESTIONS}
    )
    req = client.post("/api/requirements", json={"brief": "HR assistant"}).json()

    resp = client.post(f"/api/requirements/{req['id']}/generate-questions")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "questions_generated"
    assert [q["question"] for q in body["questions"]] == SAMPLE_QUESTIONS
    assert [q["order_index"] for q in body["questions"]] == [0, 1]
    assert all(q["answer"] is None for q in body["questions"])


def test_generate_questions_is_capped_at_five(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(
        intake_module,
        "llm_json",
        lambda *a, **k: {"questions": [f"Question {i}" for i in range(9)]},
    )
    req = client.post("/api/requirements", json={"brief": "HR assistant"}).json()
    body = client.post(f"/api/requirements/{req['id']}/generate-questions").json()
    assert len(body["questions"]) == 5


def test_llm_parse_failure_returns_502(client: TestClient, monkeypatch) -> None:
    def _boom(*_a, **_k):
        raise ValueError("LLM did not return JSON")

    monkeypatch.setattr(intake_module, "llm_json", _boom)
    req = client.post("/api/requirements", json={"brief": "HR assistant"}).json()
    resp = client.post(f"/api/requirements/{req['id']}/generate-questions")
    assert resp.status_code == 502


def test_answer_questions_then_preview(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(
        intake_module, "llm_json", lambda *a, **k: {"questions": SAMPLE_QUESTIONS}
    )
    monkeypatch.setattr(preview_module, "llm_json", lambda *a, **k: SAMPLE_SPEC)

    req = client.post("/api/requirements", json={"brief": "HR assistant"}).json()
    questions = client.post(
        f"/api/requirements/{req['id']}/generate-questions"
    ).json()["questions"]

    answered = client.post(
        f"/api/requirements/{req['id']}/answer-questions",
        json={"answers": [{"question_id": questions[0]["id"], "answer": "Professional"}]},
    )
    assert answered.status_code == 200
    assert answered.json()["status"] == "questions_answered"
    assert answered.json()["questions"][0]["answer"] == "Professional"

    preview = client.post(f"/api/requirements/{req['id']}/preview")
    assert preview.status_code == 200, preview.text
    body = preview.json()
    assert body["status"] == "preview_ready"
    assert body["spec"]["agent_name"] == "HR Policy Assistant"
    assert body["spec"]["must_answer_topics"] == ["annual leave", "sick leave"]


def test_reviewed_spec_is_validated_and_invalidates_old_groundability(client: TestClient) -> None:
    req = client.post("/api/requirements", json={"brief": "HR assistant"}).json()
    payload = {
        **SAMPLE_SPEC,
        "agent_name": "Reviewed HR Assistant",
        "must_answer_topics": ["annual leave accrual"],
    }
    response = client.put(f"/api/requirements/{req['id']}/spec", json=payload)
    assert response.status_code == 200
    assert response.json()["spec"]["must_answer_topics"] == ["annual leave accrual"]
    assert response.json()["groundability"] is None
    assert response.json()["status"] == "preview_ready"
    invalid = client.put(f"/api/requirements/{req['id']}/spec", json={"agent_name": ""})
    assert invalid.status_code == 422


def test_groundability_requires_preview(client: TestClient) -> None:
    req = client.post("/api/requirements", json={"brief": "HR assistant"}).json()
    resp = client.post(f"/api/requirements/{req['id']}/groundability")
    assert resp.status_code == 400


def test_groundability_without_knowledge_base(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(preview_module, "llm_json", lambda *a, **k: SAMPLE_SPEC)
    req = client.post("/api/requirements", json={"brief": "HR assistant"}).json()
    client.post(f"/api/requirements/{req['id']}/preview")

    resp = client.post(f"/api/requirements/{req['id']}/groundability")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "groundability_done"
    topics = body["groundability"]["topics"]
    assert [t["topic"] for t in topics] == ["annual leave", "sick leave"]
    assert all(t["status"] == "no_knowledge_base" for t in topics)
    assert body["groundability"]["decision"] == "BLOCK"


def test_groundability_uses_knowledge_base_retrieval(
    client: TestClient, monkeypatch, kb_factory, upload_factory
) -> None:
    monkeypatch.setattr(
        preview_module,
        "llm_json",
        lambda *a, **k: {
            **SAMPLE_SPEC,
            "must_answer_topics": ["annual leave"],
            "must_refuse_topics": [],
        },
    )
    monkeypatch.setattr(
        groundability_module,
        "llm_json",
        lambda _prompt, **_kwargs: {
            "assessments": [
                {
                    "topic": "annual leave",
                    "assessment": "supported",
                    "missing_information": [],
                    "risk": "",
                }
            ]
        },
    )
    kb = kb_factory("Groundability KB")
    upload_factory(knowledge_base_id=kb["id"])

    req = client.post(
        "/api/requirements",
        json={"brief": "HR assistant", "knowledge_base_id": kb["id"]},
    ).json()
    client.post(f"/api/requirements/{req['id']}/preview")

    resp = client.post(f"/api/requirements/{req['id']}/groundability")
    assert resp.status_code == 200, resp.text
    topic = resp.json()["groundability"]["topics"][0]
    assert topic["topic"] == "annual leave"
    assert topic["status"] in {"supported", "partially_supported", "unsupported"}
    assert topic["top_score"] is not None
    assert topic["evidence"]
    assert topic["evidence"][0]["chunk_id"]
    assert topic["evidence"][0]["document_id"]
    assert resp.json()["groundability"]["decision"] == "ALLOW"


def test_groundability_assessment_timeout_is_retryable_and_not_saved(
    client: TestClient, monkeypatch, kb_factory, upload_factory
) -> None:
    monkeypatch.setattr(
        preview_module,
        "llm_json",
        lambda *args, **kwargs: {**SAMPLE_SPEC, "must_answer_topics": ["annual leave"]},
    )
    monkeypatch.setattr(
        groundability_module,
        "llm_json",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(ValueError("provider timeout")),
    )
    kb = kb_factory("Groundability retry KB")
    upload_factory(knowledge_base_id=kb["id"])
    req = client.post(
        "/api/requirements",
        json={"brief": "HR assistant", "knowledge_base_id": kb["id"]},
    ).json()
    assert client.post(f"/api/requirements/{req['id']}/preview").status_code == 200
    response = client.post(f"/api/requirements/{req['id']}/groundability")
    assert response.status_code == 502
    assert "retry" in response.json()["detail"].lower()
    saved = client.get(f"/api/requirements/{req['id']}").json()
    assert saved["groundability"] is None
    assert saved["status"] == "preview_ready"


def test_get_unknown_requirement_returns_404(client: TestClient) -> None:
    assert client.get("/api/requirements/does-not-exist").status_code == 404
