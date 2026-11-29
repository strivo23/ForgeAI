"""Evaluation case generation, queued execution, and run inspection."""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.agent import Agent, AgentVersion
from app.models.evaluation import EvaluationCase, EvaluationResult, EvaluationRun, EvaluationSuite
from app.models.optimization import OptimizationRun
from app.pipeline.evaluation_generator import generate_evaluation_suite
from app.pipeline.evaluation_runner import execute_evaluation_run
from app.schemas.evaluation import (
    EvaluationRunDetail,
    EvaluationRunOut,
    EvaluationRunRequest,
    EvaluationSuiteDetail,
    EvaluationSuiteOut,
)

router = APIRouter(tags=["evaluations"])


@router.post(
    "/agents/{agent_id}/evaluations/generate",
    response_model=EvaluationSuiteDetail,
    summary="Generate a unique evaluation suite of at least 20 cases",
)
def create_evaluation_suite(agent_id: str, db: Session = Depends(get_db)) -> EvaluationSuiteDetail:
    agent = db.get(Agent, agent_id)
    if agent is None or agent.status != "active":
        raise HTTPException(status_code=404, detail="Agent not found")
    try:
        return generate_evaluation_suite(db, agent)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        raise HTTPException(status_code=502, detail="Evaluation case generation failed.") from exc


@router.get(
    "/agents/{agent_id}/evaluation-suites",
    response_model=list[EvaluationSuiteOut],
    summary="List generated evaluation suites",
)
def list_evaluation_suites(
    agent_id: str,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> list[EvaluationSuiteOut]:
    if db.get(Agent, agent_id) is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    return (
        db.query(EvaluationSuite)
        .filter_by(agent_id=agent_id)
        .order_by(EvaluationSuite.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.get(
    "/evaluation-suites/{suite_id}",
    response_model=EvaluationSuiteDetail,
    summary="Get an evaluation suite and its cases",
)
def get_evaluation_suite(suite_id: str, db: Session = Depends(get_db)) -> EvaluationSuiteDetail:
    suite = db.get(EvaluationSuite, suite_id)
    if suite is None:
        raise HTTPException(status_code=404, detail="Evaluation suite not found")
    return suite


@router.post(
    "/agents/{agent_id}/evaluations/run",
    response_model=EvaluationRunOut,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Queue an evaluation run against the generic runtime",
)
def start_evaluation_run(
    agent_id: str,
    payload: EvaluationRunRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> EvaluationRunOut:
    agent = db.get(Agent, agent_id)
    if agent is None or agent.status != "active":
        raise HTTPException(status_code=404, detail="Agent not found")
    suite = db.get(EvaluationSuite, payload.suite_id)
    if suite is None or suite.agent_id != agent_id:
        raise HTTPException(status_code=404, detail="Evaluation suite not found for this agent")
    actual_case_count = db.query(EvaluationCase).filter_by(suite_id=suite.id).count()
    if actual_case_count < 20:
        raise HTTPException(status_code=409, detail="Evaluation suite does not meet the 20-case minimum")
    active = (
        db.query(EvaluationRun)
        .filter(EvaluationRun.status.in_(["queued", "running"]))
        .count()
    )
    optimizing = (
        db.query(OptimizationRun)
        .filter(OptimizationRun.status.in_(["queued", "running"]))
        .count()
    )
    if active or optimizing:
        raise HTTPException(status_code=409, detail="Another evaluation run is already queued or running")
    version_id = payload.agent_version_id or suite.agent_version_id
    version = db.get(AgentVersion, version_id)
    if version is None or version.agent_id != agent.id:
        raise HTTPException(status_code=409, detail="Agent version for this suite is unavailable")
    run = EvaluationRun(
        suite_id=suite.id,
        agent_id=agent.id,
        agent_version_id=version.id,
        status="queued",
        total_cases=actual_case_count,
        completed_cases=0,
        passed_cases=0,
        failed_cases=0,
        scores={},
        failure_summary=[],
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    background_tasks.add_task(execute_evaluation_run, run.id)
    return run


@router.get(
    "/agents/{agent_id}/evaluations",
    response_model=list[EvaluationRunOut],
    summary="List evaluation runs for an agent",
)
def list_evaluation_runs(
    agent_id: str,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> list[EvaluationRunOut]:
    if db.get(Agent, agent_id) is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    return (
        db.query(EvaluationRun)
        .filter_by(agent_id=agent_id)
        .order_by(EvaluationRun.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.get(
    "/evaluations/{run_id}",
    response_model=EvaluationRunDetail,
    summary="Get full evaluation scores and per-case failures",
)
def get_evaluation_run(run_id: str, db: Session = Depends(get_db)) -> EvaluationRunDetail:
    run = db.get(EvaluationRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Evaluation run not found")
    return run


@router.post(
    "/evaluations/{run_id}/resume",
    response_model=EvaluationRunOut,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Resume only the unfinished cases of an interrupted evaluation",
)
def resume_evaluation_run(
    run_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> EvaluationRunOut:
    run = db.get(EvaluationRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Evaluation run not found")
    if run.status not in {"failed", "partial", "cancelled"}:
        raise HTTPException(status_code=409, detail="Only interrupted or incomplete runs can be resumed")
    if db.query(EvaluationRun).filter(EvaluationRun.status.in_(["queued", "running"])).count():
        raise HTTPException(status_code=409, detail="Another evaluation run is already queued or running")
    if db.query(OptimizationRun).filter(OptimizationRun.status.in_(["queued", "running"])).count():
        raise HTTPException(status_code=409, detail="An optimization run is active")
    result_case_ids = {
        row[0]
        for row in db.query(EvaluationResult.case_id).filter_by(run_id=run.id).all()
    }
    case_ids = {
        row[0]
        for row in db.query(EvaluationCase.id).filter_by(suite_id=run.suite_id).all()
    }
    if len(result_case_ids) >= len(case_ids):
        raise HTTPException(status_code=409, detail="This run has no unfinished cases to resume")
    run.status = "queued"
    run.error_message = None
    run.completed_at = None
    db.commit()
    db.refresh(run)
    background_tasks.add_task(execute_evaluation_run, run.id)
    return run
