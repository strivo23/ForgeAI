"""Knowledge base creation, listing and detail tests."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_create_list_and_get_knowledge_base(client: TestClient, kb_factory) -> None:
    kb = kb_factory("HR Policies")
    assert kb["name"] == "HR Policies"
    assert kb["document_count"] == 0
    assert kb["id"]

    listing = client.get("/api/knowledge")
    assert listing.status_code == 200
    assert any(item["id"] == kb["id"] for item in listing.json())

    detail = client.get(f"/api/knowledge/{kb['id']}")
    assert detail.status_code == 200
    assert detail.json()["id"] == kb["id"]
    assert detail.json()["documents"] == []


def test_get_unknown_knowledge_base_returns_404(client: TestClient) -> None:
    assert client.get("/api/knowledge/does-not-exist").status_code == 404


def test_create_knowledge_base_requires_name(client: TestClient) -> None:
    assert client.post("/api/knowledge", json={"name": ""}).status_code == 422
