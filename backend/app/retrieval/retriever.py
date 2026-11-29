"""Retriever: query a knowledge base's FAISS index and return chunks."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.document import Chunk, Document
from app.retrieval.embeddings import embed_query
from app.retrieval.vector_store import VectorStore
from app.schemas.document import ChunkOut


def search_knowledge_base(
    db: Session,
    knowledge_base_id: str,
    query: str,
    k: int = 5,
) -> list[ChunkOut]:
    """Return the top-k most similar chunks for a query.

    Scores are inner-product cosine similarities (embeddings are normalized).
    """
    store = VectorStore(knowledge_base_id)
    if store.size == 0:
        indexed_chunks = (
            db.query(Chunk.id)
            .join(Document, Chunk.document_id == Document.id)
            .filter(
                Document.knowledge_base_id == knowledge_base_id,
                Document.status == "indexed",
            )
            .first()
        )
        if indexed_chunks is not None:
            raise RuntimeError(
                "The knowledge base has indexed chunks but its vector index is empty or unavailable."
            )
        return []

    query_vector = embed_query(query)
    hits = store.search(query_vector, k=k)
    if not hits:
        return []

    chunk_ids = [cid for cid, _ in hits]
    score_map = {cid: score for cid, score in hits}

    rows = (
        db.query(Chunk)
        .join(Document, Chunk.document_id == Document.id)
        .filter(Chunk.id.in_(chunk_ids))
        .all()
    )

    out: list[ChunkOut] = []
    for row in rows:
        out.append(
            ChunkOut(
                id=row.id,
                document_id=row.document_id,
                document_name=row.document.filename,
                chunk_index=row.chunk_index,
                text=row.text,
                score=score_map.get(row.id),
            )
        )
    # Sort by descending score.
    out.sort(key=lambda c: c.score or 0.0, reverse=True)
    return out
