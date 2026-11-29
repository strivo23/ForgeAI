"""Truthful report projections built only from persisted evaluation data."""
from __future__ import annotations

import io
import json
from collections import defaultdict
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload

from app.database.session import get_db
from app.models.agent import Agent, AgentVersion
from app.models.evaluation import EvaluationCase, EvaluationResult, EvaluationRun, EvaluationSuite
from app.models.optimization import OptimizationRun

router = APIRouter(tags=["reports"])


def report_for(run: EvaluationRun, db: Session) -> dict:
    suite = db.get(EvaluationSuite, run.suite_id)
    agent = db.get(Agent, run.agent_id)
    version = db.get(AgentVersion, run.agent_version_id)
    results = db.query(EvaluationResult).options(joinedload(EvaluationResult.run)).filter_by(run_id=run.id).all()
    case_ids = [r.case_id for r in results]
    cases = {c.id: c for c in db.query(EvaluationCase).filter(EvaluationCase.id.in_(case_ids)).all()} if case_ids else {}
    categories: dict[str, list[EvaluationResult]] = defaultdict(list)
    failures = []
    for result in results:
        case = cases.get(result.case_id)
        if case:
            categories[case.category].append(result)
        if not result.passed:
            failures.append({"case_id": result.case_id, "category": case.category if case else "unknown", "input": case.user_input if case else "", "response": result.actual_response, "reason": result.failure_explanation or "One or more acceptance checks failed.", "citations": result.citations, "deterministic_checks": result.deterministic_checks, "judge_assessment": result.judge_assessment})
    category_scores = {name: {"cases": len(items), "passed": sum(x.passed for x in items), "pass_rate": round(sum(x.passed for x in items) / len(items), 4)} for name, items in categories.items()}
    optimizer_runs = db.query(OptimizationRun).filter_by(agent_id=run.agent_id).order_by(OptimizationRun.created_at.desc()).all()
    return {
        "agent": {"id": agent.id, "name": agent.name} if agent else None,
        "version": version.version if version else None,
        "run_id": run.id, "suite_id": suite.id if suite else None,
        "created_at": run.created_at.isoformat() if run.created_at else None,
        "status": run.status, "total_cases": run.total_cases, "completed_cases": run.completed_cases,
        "passed": run.passed_cases, "failed": run.failed_cases,
        "pass_rate": (
            round(run.passed_cases / run.completed_cases, 4)
            if run.status == "completed" and run.completed_cases == run.total_cases and run.completed_cases
            else None
        ),
        "scores": run.scores, "category_performance": category_scores, "failures": failures,
        "optimization_history": [{"id": x.id, "status": x.status, "iterations": x.completed_iterations, "created_at": x.created_at.isoformat() if x.created_at else None, "stop_reason": x.stop_reason} for x in optimizer_runs],
        "measurement_notes": {"scores": "Persisted evaluation measurements. Deterministic checks and LLM judge estimates are retained separately per result.", "llm_judge": "LLM-as-judge dimensions are estimates; they do not override deterministic safety/correctness checks."},
        "recommendation": "Review the recorded failures and per-case checks." if failures else ("Run an evaluation to obtain results." if run.status in {"queued", "running"} else "No failed cases were recorded in this run."),
    }


@router.get("/reports")
def list_reports(limit: int = Query(50, ge=1, le=100), db: Session = Depends(get_db)) -> list[dict]:
    runs = db.query(EvaluationRun).order_by(EvaluationRun.created_at.desc()).limit(limit).all()
    return [report_for(run, db) for run in runs]


@router.get("/reports/{run_id}")
def get_report(run_id: str, db: Session = Depends(get_db)) -> dict:
    run = db.get(EvaluationRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Evaluation report not found")
    return report_for(run, db)


@router.get("/reports/{run_id}/export")
def export_report(run_id: str, format: str = Query("json", pattern="^(json|pdf)$"), db: Session = Depends(get_db)):
    run = db.get(EvaluationRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Evaluation report not found")
    report = report_for(run, db)
    if format == "json":
        data = json.dumps(report, indent=2, ensure_ascii=False).encode("utf-8")
        return StreamingResponse(io.BytesIO(data), media_type="application/json", headers={"Content-Disposition": f'attachment; filename="forgeai-report-{run.id}.json"'})
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=letter)
    _, height = letter
    y = height - 48
    lines = ["ForgeAI Evaluation Report", f"Agent: {(report['agent'] or {}).get('name', 'Unknown')} - Version {report['version']}", f"Run: {run.id}", f"Status: {run.status}", f"Cases: {run.completed_cases}/{run.total_cases} - Passed: {run.passed_cases} - Failed: {run.failed_cases}", f"Pass rate: {report['pass_rate'] if report['pass_rate'] is not None else 'pending'}", "", "Category performance:"]
    for category, values in report["category_performance"].items():
        lines.append(f"{category}: {values['passed']}/{values['cases']} passed ({values['pass_rate']:.0%})")
    lines += ["", "Recorded failures:"] + [f"- {x['category']}: {x['reason'][:160]}" for x in report["failures"]]
    lines += ["", report["measurement_notes"]["scores"]]
    for line in lines:
        if y < 48:
            pdf.showPage(); y = height - 48
        pdf.drawString(48, y, line[:110]); y -= 16
    pdf.save(); buffer.seek(0)
    return StreamingResponse(buffer, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="forgeai-report-{run.id}.pdf"'})
