"""Intake interview: generate up to 5 clarification questions.

Questions are generated from the user's brief plus an optional summary of the
attached knowledge base. The output is validated to be a list of at most 5
strings.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.document import Document
from app.models.requirement import Requirement
from app.pipeline.llm_json import llm_json

MAX_QUESTIONS = 5


def _kb_summary(db: Session, knowledge_base_id: str | None) -> str:
    if not knowledge_base_id:
        return "No knowledge base attached."
    docs = (
        db.query(Document)
        .filter(Document.knowledge_base_id == knowledge_base_id)
        .all()
    )
    if not docs:
        return "The attached knowledge base is currently empty."
    lines = [f"- {d.filename} ({d.file_type.upper()}, {d.chunk_count} chunks)" for d in docs]
    return "Attached documents:\n" + "\n".join(lines)


def generate_intake_questions(db: Session, requirement: Requirement) -> list[str]:
    """Return up to MAX_QUESTIONS clarification questions for the requirement."""
    kb_summary = _kb_summary(db, requirement.knowledge_base_id)

    prompt = f"""You are an AI agent requirements analyst. Given a one-paragraph user requirement
and a list of attached knowledge documents, generate up to {MAX_QUESTIONS} useful
clarification questions. Only ask questions whose answers materially change how the
agent would be built. Do not ask questions already answered by the requirement.

USER REQUIREMENT:
{requirement.brief}

{kb_summary}

Return ONLY a JSON object with this shape, no prose:
{{"questions": ["question 1", "question 2"]}}

If the requirement is already clear, return an empty list.
"""
    data = llm_json(prompt)
    questions = data.get("questions", []) if isinstance(data, dict) else []
    if not isinstance(questions, list):
        raise ValueError("LLM returned a non-list 'questions' field")
    # Clean and cap.
    cleaned = [str(q).strip() for q in questions if str(q).strip()]
    return cleaned[:MAX_QUESTIONS]
