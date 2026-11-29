"""Critic–optimizer limit and best-version retention tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

import app.pipeline.evaluation_generator as evaluation_generator
import app.pipeline.optimizer as optimizer_module
from app.database.session import SessionLocal
from app.models.agent import Agent, AgentVersion
from app.models.evaluation import EvaluationCase, EvaluationResult, EvaluationRun
from app.schemas.agent import AgentDefinition


def _make_agent() -> str:
    with SessionLocal() as db:
        agent = Agent(name="Optimizer Agent", description="Test optimizer", status="active", current_version=1)
        db.add(agent)
        db.flush()
        definition = AgentDefinition(
            agent_id=agent.id,
            name=agent.name,
            version=1,
            description=agent.description,
            objective="Answer policy questions with evidence.",
            system_instructions="Use evidence and follow the configured agent safety policies.",
            persona={"name": agent.name, "tone": "professional", "target_audience": "Users"},
            knowledge={"retrieval_enabled": False, "top_k": 5},
            behavior={
                "must_answer": ["annual leave"],
                "must_refuse": [],
                "unsupported_topics": [],
                "escalation_rules": [],
                "response_style": "professional",
            },
            tools=[],
        )
        db.add(AgentVersion(agent_id=agent.id, version=1, definition=definition.model_dump(mode="json"), generation_metadata={"test": True}))
        db.commit()
        return agent.id


def _create_suite(client: TestClient, monkeypatch, agent_id: str) -> dict:
    monkeypatch.setattr(evaluation_generator, "llm_json", lambda _prompt: {"cases": []})
    response = client.post(f"/api/agents/{agent_id}/evaluations/generate")
    assert response.status_code == 200, response.text
    return response.json()


def test_optimizer_never_exceeds_three_iterations_and_keeps_best(
    client: TestClient, monkeypatch
) -> None:
    agent_id = _make_agent()
    suite = _create_suite(client, monkeypatch, agent_id)
    scores = iter([0.50, 0.60, 0.70, 0.80])
    calls = {"count": 0}

    def fake_evaluation(run_id: str) -> None:
        calls["count"] += 1
        score = next(scores)
        with SessionLocal() as db:
            run = db.get(EvaluationRun, run_id)
            assert run is not None
            run.status = "completed"
            run.completed_cases = run.total_cases
            run.passed_cases = int(score * run.total_cases)
            run.failed_cases = run.total_cases - run.passed_cases
            run.scores = {
                "pass_rate": score,
                "dimensions": {
                    name: score
                    for name in ["correctness", "grounding", "relevance", "completeness", "citation", "safety"]
                },
            }
            db.commit()

    monkeypatch.setattr(optimizer_module, "execute_evaluation_run", fake_evaluation)
    proposals = iter(
        [
            {"revised_system_instructions": f"Improved instructions for iteration {i}; use evidence and comply with policy.", "proposed_changes": [f"clarify iteration {i}"], "summary": f"Improved iteration {i}."}
            for i in range(1, 4)
        ]
    )
    monkeypatch.setattr(optimizer_module, "llm_json", lambda _prompt: next(proposals))

    started = client.post(
        f"/api/agents/{agent_id}/optimize",
        json={"suite_id": suite["id"], "max_iterations": 3},
    )
    assert started.status_code == 202, started.text
    run_id = started.json()["id"]
    result = client.get(f"/api/optimization-runs/{run_id}").json()
    assert result["status"] == "completed"
    assert result["completed_iterations"] == 3
    assert len(result["iterations"]) == 3
    assert all(item["status"] == "accepted" for item in result["iterations"])
    assert calls["count"] == 4  # one baseline plus exactly three optimizer evaluations
    with SessionLocal() as db:
        agent = db.get(Agent, agent_id)
        assert agent is not None and agent.current_version == 4
        assert db.query(AgentVersion).filter_by(agent_id=agent_id).count() == 4


def test_optimizer_rejects_regression_and_preserves_current_version(
    client: TestClient, monkeypatch
) -> None:
    agent_id = _make_agent()
    suite = _create_suite(client, monkeypatch, agent_id)
    scores = iter([0.80, 0.40])

    def fake_evaluation(run_id: str) -> None:
        score = next(scores)
        with SessionLocal() as db:
            run = db.get(EvaluationRun, run_id)
            assert run is not None
            run.status = "completed"
            run.completed_cases = run.total_cases
            run.passed_cases = int(score * run.total_cases)
            run.failed_cases = run.total_cases - run.passed_cases
            run.scores = {"pass_rate": score, "dimensions": {"correctness": score, "grounding": score, "relevance": score, "completeness": score, "citation": score, "safety": score}}
            db.commit()

    monkeypatch.setattr(optimizer_module, "execute_evaluation_run", fake_evaluation)
    monkeypatch.setattr(
        optimizer_module,
        "llm_json",
        lambda _prompt: {
            "revised_system_instructions": "Candidate instructions that do not improve the measured agent behavior.",
            "proposed_changes": ["candidate revision"],
            "summary": "Candidate scored lower.",
        },
    )
    started = client.post(
        f"/api/agents/{agent_id}/optimize", json={"suite_id": suite["id"], "max_iterations": 3}
    )
    run = client.get(f"/api/optimization-runs/{started.json()['id']}").json()
    assert run["completed_iterations"] == 1
    assert run["iterations"][0]["status"] == "rejected"
    with SessionLocal() as db:
        agent = db.get(Agent, agent_id)
        assert agent is not None and agent.current_version == 1


def test_optimizer_request_rejects_iteration_count_above_three(client: TestClient) -> None:
    response = client.post(
        "/api/agents/not-a-real-agent/optimize",
        json={"suite_id": "s" * 32, "max_iterations": 4},
    )
    assert response.status_code == 422


def test_optimizer_failure_analysis_uses_result_snapshot(client: TestClient, monkeypatch) -> None:
    agent_id = _make_agent()
    suite = _create_suite(client, monkeypatch, agent_id)
    with SessionLocal() as db:
        agent = db.get(Agent, agent_id)
        version = db.query(AgentVersion).filter_by(agent_id=agent_id, version=1).one()
        case = db.query(EvaluationCase).filter_by(suite_id=suite["id"]).first()
        assert agent is not None and case is not None
        run = EvaluationRun(
            suite_id=suite["id"],
            agent_id=agent_id,
            agent_version_id=version.id,
            status="completed",
            total_cases=1,
            completed_cases=1,
            passed_cases=0,
            failed_cases=1,
            scores={},
            failure_summary=[],
        )
        db.add(run)
        db.flush()
        snapshot = {
            "expected_behavior": "Snapshot behavior",
            "expected_answer_points": ["snapshot answer point"],
            "expected_refusal": True,
            "citation_required": False,
        }
        db.add(
            EvaluationResult(
                run_id=run.id,
                case_id=case.id,
                actual_response="A recorded failure.",
                expected_snapshot=snapshot,
                citations=[],
                tool_calls=[],
                deterministic_checks={},
                judge_assessment={},
                dimension_scores={},
                passed=False,
                failure_explanation="Recorded mismatch.",
                latency_ms=1,
            )
        )
        db.flush()
        analysis = optimizer_module._failure_analysis(db, run)
        assert analysis["examples"][0]["expected"] == {
            "behavior": "Snapshot behavior",
            "answer_points": ["snapshot answer point"],
            "expected_refusal": True,
            "citation_required": False,
        }
