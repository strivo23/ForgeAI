"""Live dashboard summary and activity feed."""
from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.agent import Agent
from app.models.evaluation import EvaluationRun
from app.models.optimization import OptimizationRun

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard/summary")
def summary(db: Session = Depends(get_db)) -> dict:
    agents = db.query(func.count(Agent.id)).filter(Agent.status == "active").scalar() or 0
    runs = db.query(func.count(EvaluationRun.id)).scalar() or 0
    completed = db.query(EvaluationRun).filter(EvaluationRun.status == "completed", EvaluationRun.completed_cases > 0).all()
    avg = sum((r.passed_cases / r.completed_cases) for r in completed) / len(completed) if completed else None
    active_eval = db.query(EvaluationRun).filter(EvaluationRun.status.in_(["queued", "running"])).count()
    active_opt = db.query(OptimizationRun).filter(OptimizationRun.status.in_(["queued", "running"])).count()
    by_agent: dict[str, dict] = {}
    rows = (
        db.query(EvaluationRun, Agent)
        .join(Agent, Agent.id == EvaluationRun.agent_id)
        .filter(EvaluationRun.status == "completed", EvaluationRun.completed_cases > 0)
        .filter(EvaluationRun.created_at >= datetime.now() - timedelta(days=30))
        .order_by(EvaluationRun.created_at.desc())
        .all()
    )
    for run, agent in rows:
        item = by_agent.setdefault(agent.id, {"agent_id": agent.id, "name": agent.name, "run_count": 0, "pass_rates": [], "last_run_at": run.created_at.isoformat() if run.created_at else None})
        item["run_count"] += 1
        item["pass_rates"].append(run.passed_cases / run.completed_cases)
    performance = [{"agent_id": item["agent_id"], "name": item["name"], "run_count": item["run_count"], "average_pass_rate": round(sum(item["pass_rates"]) / len(item["pass_rates"]), 4), "last_run_at": item["last_run_at"]} for item in by_agent.values()]
    return {"agents": agents, "evaluation_runs": runs, "average_pass_rate": round(avg, 4) if avg is not None else None, "active_pipelines": active_eval + active_opt, "completed_evaluations": len(completed), "agent_performance": performance}


@router.get("/dashboard/activity")
def activity(limit: int = Query(10, ge=1, le=50), db: Session = Depends(get_db)) -> list[dict]:
    events = []
    for agent in db.query(Agent).order_by(Agent.created_at.desc()).limit(limit).all():
        events.append({"type": "agent_created", "id": agent.id, "label": f"Agent created: {agent.name}", "created_at": agent.created_at.isoformat() if agent.created_at else None})
    for run in db.query(EvaluationRun).order_by(EvaluationRun.created_at.desc()).limit(limit).all():
        events.append({"type": "evaluation", "id": run.id, "label": f"Evaluation {run.status}: {run.passed_cases}/{run.completed_cases} passed", "created_at": run.created_at.isoformat() if run.created_at else None, "status": run.status})
    events.sort(key=lambda e: e["created_at"] or "", reverse=True)
    return events[:limit]
