"""Health and root endpoint tests."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_reports_ok(client: TestClient) -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["app"] == "ForgeAI"
    assert body["environment"] == "test"
    assert body["llm_provider"] == "ollama"
    assert body["database_configured"] is True
    assert isinstance(body["ollama_available"], bool)


def test_root_endpoint(client: TestClient) -> None:
    resp = client.get("/")
    assert resp.status_code == 200
    assert resp.json()["app"] == "ForgeAI"
