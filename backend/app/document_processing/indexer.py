"""Document indexing pipeline.

Takes a stored document file, runs it through loaders -> chunker -> embeddings
-> FAISS, and records chunks in the database.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.config import settings
from app.document_processing.chunker import chunk_text
from app.document_processing.loaders import load_document
from app.models.document import Chunk, Document, KnowledgeBase
from app.retrieval.embeddings import embed_texts
from app.retrieval.vector_store import VectorStore


def _new_id() -> str:
    return uuid.uuid4().hex


def _build_chunk_rows(db: Session, document: Document) -> list[Chunk]:
    """Load, chunk and persist the chunk rows for a single document.

    Returns the new rows (not yet embedded). ``vector_position`` is assigned
    once the vectors are written to the FAISS index.
    """
    # 1. Load raw text blocks with source metadata
    blocks = load_document(document.storage_path)
    if not blocks:
        raise ValueError("Document yielded no extractable text")

    # 2. Chunk
    chunks = chunk_text(blocks, settings.chunk_size, settings.chunk_overlap)
    if not chunks:
        raise ValueError("Document yielded no chunks")

    # 3. Persist chunk rows (vector_position assigned after embedding)
    chunk_rows: list[Chunk] = []
    for text, meta in chunks:
        row = Chunk(
            id=_new_id(),
            document_id=document.id,
            chunk_index=meta["chunk_index"],
            text=text,
            vector_position=None,
        )
        db.add(row)
        chunk_rows.append(row)
    db.flush()
    return chunk_rows


def rebuild_kb_index(db: Session, knowledge_base_id: str) -> None:
    """Rebuild a knowledge base's FAISS index from the database.

    The chunk table is the single source of truth: every chunk currently stored
    for the knowledge base is re-embedded into a fresh index. Any vectors left
    behind by deleted or re-indexed documents are therefore dropped instead of
    surviving as orphans.
    """
    rows = (
        db.query(Chunk)
        .join(Document, Chunk.document_id == Document.id)
        .filter(Document.knowledge_base_id == knowledge_base_id)
        .order_by(Document.id, Chunk.chunk_index)
        .all()
    )

    texts = [row.text for row in rows]
    vectors = embed_texts(texts)
    VectorStore(knowledge_base_id).rebuild([row.id for row in rows], vectors)

    for position, row in enumerate(rows):
        row.vector_position = position


def index_document(
    db: Session, document: Document, *, rebuild: bool = False
) -> None:
    """Process, chunk, embed and index a single document.

    By default the document's vectors are appended to its knowledge base index.
    Pass ``rebuild=True`` to re-derive the whole knowledge base index from the
    database instead (used when re-indexing so old vectors cannot survive).

    Updates the document status in place (caller commits).
    """
    knowledge_base_id = document.knowledge_base_id
    if knowledge_base_id is None:
        raise ValueError("Document must belong to a knowledge base before indexing")

    document.status = "processing"
    document.error_message = None
    db.flush()

    try:
        chunk_rows = _build_chunk_rows(db, document)

        if rebuild:
            # Re-derive the entire index from the DB so nothing is orphaned.
            rebuild_kb_index(db, knowledge_base_id)
        else:
            # 4. Embed all chunks in one batch
            vectors = embed_texts([row.text for row in chunk_rows])

            # 5. Add to the knowledge base's FAISS index and record positions
            store = VectorStore(knowledge_base_id)
            start = store.size
            store.add([row.id for row in chunk_rows], vectors)
            for offset, row in enumerate(chunk_rows):
                row.vector_position = start + offset

        document.chunk_count = len(chunk_rows)
        document.status = "indexed"
        document.indexed_at = datetime.now(timezone.utc).replace(tzinfo=None)
    except Exception as exc:  # noqa: BLE001 - record any failure on the document
        document.status = "failed"
        document.error_message = str(exc)
        raise
