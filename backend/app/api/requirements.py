"""Requirement intake endpoints: brief -> questions -> spec -> groundability."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.document import KnowledgeBase
from app.models.requirement import IntakeQuestion, Requirement
from app.pipeline.groundability import GroundabilityAssessmentError, analyze_groundability
from app.pipeline.intake import generate_intake_questions
from app.pipeline.preview import build_requirements_spec
from app.schemas.requirement import (
    AnswerSubmission,
    RequirementCreate,
    RequirementDetail,
    RequirementOut,
)
from app.schemas.agent import AgentSpecification

router = APIRouter(prefix="/requirements", tags=["requirements"])


@router.put("/{req_id}/spec", response_model=RequirementDetail, summary="Save a reviewed requirements specification")
def update_requirement_spec(
    req_id: str, payload: AgentSpecification, db: Session = Depends(get_db)
) -> RequirementDetail:
    req = db.get(Requirement, req_id)
    if req is None:
        raise HTTPException(status_code=404, detail="Requirement not found")
    req.spec = payload.model_dump()
    req.groundability = None
    req.status = "preview_ready"
    db.commit()
    db.refresh(req)
    return _detail(req)


def _detail(req: Requirement) -> RequirementDetail:
    return RequirementDetail(
        id=req.id,
        brief=req.brief,
        knowledge_base_id=req.knowledge_base_id,
        status=req.status,
        spec=req.spec,
        groundability=req.groundability,
        created_at=req.created_at,
        updated_at=req.updated_at,
        questions=req.questions,
    )


@router.get("", response_model=list[RequirementOut], summary="List requirements")
def list_requirements(db: Session = Depends(get_db)) -> list[RequirementOut]:
    return db.query(Requirement).order_by(Requirement.created_at.desc()).all()


@router.post("", response_model=RequirementDetail, summary="Create a requirement")
def create_requirement(
    payload: RequirementCreate, db: Session = Depends(get_db)
) -> RequirementDetail:
    if payload.knowledge_base_id is not None:
        kb = db.get(KnowledgeBase, payload.knowledge_base_id)
        if kb is None:
            raise HTTPException(status_code=404, detail="Knowledge base not found")
    req = Requirement(
        brief=payload.brief,
        knowledge_base_id=payload.knowledge_base_id,
        status="draft",
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return _detail(req)


@router.get("/{req_id}", response_model=RequirementDetail, summary="Get a requirement")
def get_requirement(req_id: str, db: Session = Depends(get_db)) -> RequirementDetail:
    req = db.get(Requirement, req_id)
    if req is None:
        raise HTTPException(status_code=404, detail="Requirement not found")
    return _detail(req)


@router.post(
    "/{req_id}/generate-questions",
    response_model=RequirementDetail,
    summary="Generate up to 5 clarification questions",
)
def generate_questions(req_id: str, db: Session = Depends(get_db)) -> RequirementDetail:
    req = db.get(Requirement, req_id)
    if req is None:
        raise HTTPException(status_code=404, detail="Requirement not found")

    # Replace any previously generated questions.
    for q in list(req.questions):
        db.delete(q)
    db.flush()

    try:
        questions = generate_intake_questions(db, req)
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    for idx, text in enumerate(questions):
        db.add(
            IntakeQuestion(
                requirement_id=req.id,
                order_index=idx,
                question=text,
                answer=None,
            )
        )
    req.status = "questions_generated"
    db.commit()
    db.refresh(req)
    return _detail(req)


@router.post(
    "/{req_id}/answer-questions",
    response_model=RequirementDetail,
    summary="Submit answers to clarification questions",
)
def answer_questions(
    req_id: str, payload: AnswerSubmission, db: Session = Depends(get_db)
) -> RequirementDetail:
    req = db.get(Requirement, req_id)
    if req is None:
        raise HTTPException(status_code=404, detail="Requirement not found")

    answer_map = {a.question_id: a.answer for a in payload.answers}
    for q in req.questions:
        if q.id in answer_map:
            q.answer = answer_map[q.id]

    req.status = "questions_answered"
    db.commit()
    db.refresh(req)
    return _detail(req)


@router.post(
    "/{req_id}/preview",
    response_model=RequirementDetail,
    summary="Generate the structured requirements preview",
)
def generate_preview(req_id: str, db: Session = Depends(get_db)) -> RequirementDetail:
    req = db.get(Requirement, req_id)
    if req is None:
        raise HTTPException(status_code=404, detail="Requirement not found")

    try:
        spec = build_requirements_spec(db, req)
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    req.spec = spec
    req.status = "preview_ready"
    db.commit()
    db.refresh(req)
    return _detail(req)


@router.post(
    "/{req_id}/groundability",
    response_model=RequirementDetail,
    summary="Run groundability analysis on the requirement spec",
)
def run_groundability(req_id: str, db: Session = Depends(get_db)) -> RequirementDetail:
    req = db.get(Requirement, req_id)
    if req is None:
        raise HTTPException(status_code=404, detail="Requirement not found")
    if not req.spec:
        raise HTTPException(
            status_code=400,
            detail="Generate the requirements preview before running groundability.",
        )

    try:
        report = analyze_groundability(db, req)
    except GroundabilityAssessmentError as exc:
        db.rollback()
        raise HTTPException(
            status_code=502,
            detail="Semantic grounding did not finish or returned incomplete results. Check Ollama and retry; no grounding result was saved.",
        ) from exc
    req.groundability = report
    req.status = "groundability_done"
    db.commit()
    db.refresh(req)
    return _detail(req)


@router.delete("/{req_id}", summary="Delete a requirement")
def delete_requirement(req_id: str, db: Session = Depends(get_db)) -> dict[str, str]:
    req = db.get(Requirement, req_id)
    if req is None:
        raise HTTPException(status_code=404, detail="Requirement not found")
    db.delete(req)
    db.commit()
    return {"status": "deleted", "id": req_id}
