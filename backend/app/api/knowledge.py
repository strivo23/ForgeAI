"""Knowledge Base endpoints: create, list, detail, delete."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.document import KnowledgeBase
from app.retrieval.retriever import search_knowledge_base
from app.schemas.document import (
    ChunkOut,
    KnowledgeBaseCreate,
    KnowledgeBaseDetail,
    KnowledgeBaseOut,
)
from app.retrieval.vector_store import VectorStore

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


def _to_out(kb: KnowledgeBase) -> KnowledgeBaseOut:
    return KnowledgeBaseOut(
        id=kb.id,
        name=kb.name,
        description=kb.description,
        document_count=len(kb.documents),
        created_at=kb.created_at,
    )


@router.get("", response_model=list[KnowledgeBaseOut], summary="List knowledge bases")
def list_knowledge_bases(db: Session = Depends(get_db)) -> list[KnowledgeBaseOut]:
    bases = db.query(KnowledgeBase).order_by(KnowledgeBase.created_at.desc()).all()
    return [_to_out(kb) for kb in bases]


@router.post("", response_model=KnowledgeBaseOut, summary="Create a knowledge base")
def create_knowledge_base(
    payload: KnowledgeBaseCreate, db: Session = Depends(get_db)
) -> KnowledgeBaseOut:
    kb = KnowledgeBase(name=payload.name, description=payload.description)
    db.add(kb)
    db.commit()
    db.refresh(kb)
    return _to_out(kb)


@router.get("/{kb_id}", response_model=KnowledgeBaseDetail, summary="Knowledge base detail")
def get_knowledge_base(kb_id: str, db: Session = Depends(get_db)) -> KnowledgeBaseDetail:
    kb = db.get(KnowledgeBase, kb_id)
    if kb is None:
        raise HTTPException(status_code=404, detail="Knowledge base not found")
    return KnowledgeBaseDetail(
        id=kb.id,
        name=kb.name,
        description=kb.description,
        document_count=len(kb.documents),
        created_at=kb.created_at,
        documents=kb.documents,
    )


@router.delete("/{kb_id}", summary="Delete a knowledge base and its index")
def delete_knowledge_base(kb_id: str, db: Session = Depends(get_db)) -> dict[str, str]:
    kb = db.get(KnowledgeBase, kb_id)
    if kb is None:
        raise HTTPException(status_code=404, detail="Knowledge base not found")
    db.delete(kb)
    db.commit()
    VectorStore(kb_id).delete()
    return {"status": "deleted", "id": kb_id}


@router.get(
    "/{kb_id}/search",
    response_model=list[ChunkOut],
    summary="Search a knowledge base by natural-language query",
)
def search_kb(
    kb_id: str,
    q: str = Query(..., min_length=1, description="Search query"),
    k: int = Query(5, ge=1, le=20),
    db: Session = Depends(get_db),
) -> list[ChunkOut]:
    kb = db.get(KnowledgeBase, kb_id)
    if kb is None:
        raise HTTPException(status_code=404, detail="Knowledge base not found")
    return search_knowledge_base(db, kb_id, q, k=k)
