"""Bounded optimization workflow and historical iteration inspection."""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.agent import Agent, AgentVersion
from app.models.evaluation import EvaluationCase, EvaluationResult, EvaluationRun, EvaluationSuite
from app.models.optimization import OptimizationRun
from app.pipeline.optimizer import MAX_OPTIMIZATION_ITERATIONS, execute_optimization_run
from app.schemas.optimization import (
    OptimizationRunDetail,
    OptimizationRunOut,
    OptimizationStartRequest,
)

router = APIRouter(tags=["optimization"])


@router.post(
    "/agents/{agent_id}/optimize",
    response_model=OptimizationRunOut,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Optimize an agent using failed evaluation cases (maximum three iterations)",
)
def start_optimization(
    agent_id: str,
    payload: OptimizationStartRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> OptimizationRunOut:
    agent = db.get(Agent, agent_id)
    if agent is None or agent.status != "active":
        raise HTTPException(status_code=404, detail="Agent not found")
    suite = db.get(EvaluationSuite, payload.suite_id)
    if suite is None or suite.agent_id != agent.id:
        raise HTTPException(status_code=404, detail="Evaluation suite not found for this agent")
    baseline = None
    if payload.baseline_run_id:
        baseline = db.get(EvaluationRun, payload.baseline_run_id)
        if (
            baseline is None
            or baseline.agent_id != agent.id
            or baseline.suite_id != suite.id
            or baseline.agent_version_id != suite.agent_version_id
        ):
            raise HTTPException(status_code=409, detail="Baseline run does not match this agent, suite, and version")
        result_count = db.query(EvaluationResult).filter_by(run_id=baseline.id).count()
        if (
            baseline.status != "completed"
            or baseline.completed_cases != baseline.total_cases
            or result_count != baseline.total_cases
        ):
            raise HTTPException(status_code=409, detail="Only a fully completed baseline run can be reused")
    current_version_id = (
        db.query(AgentVersion.id)
        .filter_by(agent_id=agent.id, version=agent.current_version)
        .scalar()
    )
    if suite.agent_version_id != current_version_id:
        raise HTTPException(status_code=409, detail="Generate an evaluation suite for the current agent version first")
    if db.query(EvaluationCase).filter_by(suite_id=suite.id).count() < 20:
        raise HTTPException(status_code=409, detail="Evaluation suite must contain at least 20 cases")
    active_evaluation = (
        db.query(EvaluationRun)
        .filter(EvaluationRun.status.in_(["queued", "running"]))
        .count()
    )
    active_optimization = (
        db.query(OptimizationRun)
        .filter(OptimizationRun.status.in_(["queued", "running"]))
        .count()
    )
    if active_evaluation or active_optimization:
        raise HTTPException(status_code=409, detail="An evaluation or optimization run is already active")

    run = OptimizationRun(
        agent_id=agent.id,
        source_suite_id=suite.id,
        baseline_run_id=baseline.id if baseline is not None else None,
        best_version_id=suite.agent_version_id,
        status="queued",
        max_iterations=min(payload.max_iterations, MAX_OPTIMIZATION_ITERATIONS),
        completed_iterations=0,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    background_tasks.add_task(execute_optimization_run, run.id)
    return run


@router.get(
    "/agents/{agent_id}/optimization-history",
    response_model=list[OptimizationRunOut],
    summary="List optimization history",
)
def list_optimization_runs(
    agent_id: str,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> list[OptimizationRunOut]:
    if db.get(Agent, agent_id) is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    return (
        db.query(OptimizationRun)
        .filter_by(agent_id=agent_id)
        .order_by(OptimizationRun.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.get(
    "/optimization-runs/{run_id}",
    response_model=OptimizationRunDetail,
    summary="Get optimizer iterations and score comparisons",
)
def get_optimization_run(
    run_id: str, db: Session = Depends(get_db)
) -> OptimizationRunDetail:
    run = db.get(OptimizationRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Optimization run not found")
    return run
