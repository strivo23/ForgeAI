"""Dashboard metrics come from persisted records, including real empty states."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.database.session import SessionLocal
from app.models.agent import Agent, AgentVersion
from app.models.evaluation import EvaluationRun, EvaluationSuite


def test_dashboard_empty_summary_has_no_fabricated_average(client: TestClient) -> None:
    response = client.get("/api/dashboard/summary")
    assert response.status_code == 200
    assert response.json()["agents"] == 0
    assert response.json()["evaluation_runs"] == 0
    assert response.json()["average_pass_rate"] is None
    assert response.json()["agent_performance"] == []


def test_dashboard_per_agent_performance_uses_completed_runs(client: TestClient) -> None:
    with SessionLocal() as db:
        agent = Agent(name="Dashboard test", description="", status="active", current_version=1)
        db.add(agent); db.flush()
        version = AgentVersion(agent_id=agent.id, version=1, definition={"schema_version":"test"}, generation_metadata={})
        db.add(version); db.flush()
        suite = EvaluationSuite(agent_id=agent.id, agent_version_id=version.id, name="suite", status="ready", case_count=4)
        db.add(suite); db.flush()
        db.add(EvaluationRun(suite_id=suite.id, agent_id=agent.id, agent_version_id=version.id, status="completed", total_cases=4, completed_cases=4, passed_cases=3, failed_cases=1, scores={}, failure_summary=[]))
        db.commit()
        agent_id = agent.id
    body = client.get("/api/dashboard/summary").json()
    assert body["agents"] == 1
    assert body["average_pass_rate"] == 0.75
    assert len(body["agent_performance"]) == 1
    performance = body["agent_performance"][0]
    assert performance["agent_id"] == agent_id
    assert performance["run_count"] == 1
    assert performance["average_pass_rate"] == 0.75
