"""Document endpoints: upload, list, get, delete, re-index."""

from __future__ import annotations

import uuid
import logging
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.session import get_db
from app.document_processing.indexer import index_document, rebuild_kb_index
from app.document_processing.loaders import supported_types
from app.models.document import Document, KnowledgeBase
from app.schemas.document import DocumentOut

router = APIRouter(prefix="/documents", tags=["documents"])
logger = logging.getLogger(__name__)

MAX_UPLOAD_BYTES = settings.max_upload_mb * 1024 * 1024


def _upload_dir() -> Path:
    p = Path(settings.upload_dir)
    p.mkdir(parents=True, exist_ok=True)
    return p


def _ext(filename: str) -> str:
    return Path(filename).suffix.lower().lstrip(".")


@router.get(
    "/supported-types",
    response_model=list[str],
    summary="List supported document types",
)
def supported_document_types() -> list[str]:
    return supported_types()


@router.get("", response_model=list[DocumentOut], summary="List documents")
def list_documents(
    knowledge_base_id: str | None = None, db: Session = Depends(get_db)
) -> list[DocumentOut]:
    q = db.query(Document)
    if knowledge_base_id:
        q = q.filter(Document.knowledge_base_id == knowledge_base_id)
    return q.order_by(Document.created_at.desc()).all()


@router.get("/{doc_id}", response_model=DocumentOut, summary="Get a document")
def get_document(doc_id: str, db: Session = Depends(get_db)) -> DocumentOut:
    doc = db.get(Document, doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


@router.post(
    "/upload",
    response_model=DocumentOut,
    summary="Upload and index a document into a knowledge base",
)
async def upload_document(
    file: UploadFile = File(...),
    knowledge_base_id: str | None = Form(None),
    db: Session = Depends(get_db),
) -> DocumentOut:
    if file.filename is None:
        raise HTTPException(status_code=400, detail="File name is required")

    ext = _ext(file.filename)
    if ext not in supported_types():
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '.{ext}'. Supported: {supported_types()}",
        )

    if knowledge_base_id is not None:
        kb = db.get(KnowledgeBase, knowledge_base_id)
        if kb is None:
            raise HTTPException(status_code=404, detail="Knowledge base not found")
    else:
        # Auto-create a knowledge base named after the file stem.
        kb = KnowledgeBase(name=Path(file.filename).stem)
        db.add(kb)
        db.commit()
        db.refresh(kb)
        knowledge_base_id = kb.id

    # Save the uploaded file to disk.
    stored_name = f"{uuid.uuid4().hex}.{ext}"
    dest = _upload_dir() / stored_name
    size = 0
    with dest.open("wb") as out:
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > MAX_UPLOAD_BYTES:
                out.close()
                dest.unlink(missing_ok=True)
                raise HTTPException(
                    status_code=413,
                    detail=f"File exceeds {settings.max_upload_mb} MB limit",
                )
            out.write(chunk)

    doc = Document(
        knowledge_base_id=knowledge_base_id,
        filename=file.filename,
        file_type=ext,
        file_size=size,
        storage_path=str(dest),
        status="pending",
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    # Run the indexing pipeline synchronously (local files only).
    try:
        index_document(db, doc)
        db.commit()
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        # Rolling back also discards the "failed" status set by the indexer, so
        # persist it explicitly before surfacing the error to the caller.
        failed = db.get(Document, doc.id)
        if failed is not None:
            failed.status = "failed"
            failed.error_message = str(exc)
            db.commit()
        logger.exception("Document indexing failed for document %s", doc.id)
        raise HTTPException(status_code=500, detail="Document indexing failed.") from exc

    return doc


@router.delete("/{doc_id}", summary="Delete a document")
def delete_document(doc_id: str, db: Session = Depends(get_db)) -> dict[str, str]:
    doc = db.get(Document, doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")
    knowledge_base_id = doc.knowledge_base_id
    storage_path = doc.storage_path
    try:
        db.delete(doc)
        db.flush()
        # Re-derive the index so the deleted document's vectors cannot survive.
        if knowledge_base_id is not None:
            rebuild_kb_index(db, knowledge_base_id)
        db.commit()
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.exception("Document delete failed for document %s", doc_id)
        raise HTTPException(status_code=500, detail="Document deletion failed.") from exc
    # Only remove the file once the database change is committed.
    try:
        Path(storage_path).unlink(missing_ok=True)
    except OSError:
        pass
    return {"status": "deleted", "id": doc_id}


@router.post("/{doc_id}/reindex", response_model=DocumentOut, summary="Re-index a document")
def reindex_document(doc_id: str, db: Session = Depends(get_db)) -> DocumentOut:
    doc = db.get(Document, doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")
    if doc.knowledge_base_id is None:
        raise HTTPException(
            status_code=400,
            detail="Document is not attached to a knowledge base and cannot be re-indexed.",
        )
    try:
        # Remove existing chunks for this document, then rebuild the entire
        # knowledge base index so no stale vectors remain.
        for c in list(doc.chunks):
            db.delete(c)
        db.flush()
        index_document(db, doc, rebuild=True)
        db.commit()
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        failed = db.get(Document, doc_id)
        if failed is not None:
            failed.status = "failed"
            failed.error_message = str(exc)
            db.commit()
        logger.exception("Document re-index failed for document %s", doc_id)
        raise HTTPException(status_code=500, detail="Document re-indexing failed.") from exc
    db.refresh(doc)
    return doc
