"""Document upload, knowledge-base association, re-indexing and deletion tests."""

from __future__ import annotations

import io

from fastapi.testclient import TestClient
from sqlalchemy import func

from app.database.session import SessionLocal
from app.models.document import Chunk, Document
from app.retrieval.vector_store import VectorStore


def _chunk_count(kb_id: str) -> int:
    """Number of chunk rows currently stored for a knowledge base."""
    with SessionLocal() as db:
        return (
            db.query(func.count(Chunk.id))
            .join(Document, Chunk.document_id == Document.id)
            .filter(Document.knowledge_base_id == kb_id)
            .scalar()
        )


def test_upload_assigns_document_to_selected_knowledge_base(
    client: TestClient, kb_factory, upload_factory
) -> None:
    kb = kb_factory("KB A")

    resp = upload_factory(knowledge_base_id=kb["id"])
    assert resp.status_code == 200, resp.text
    doc = resp.json()

    # The uploaded document must belong to the KB that was selected.
    assert doc["knowledge_base_id"] == kb["id"]
    assert doc["status"] == "indexed"
    assert doc["chunk_count"] >= 1

    detail = client.get(f"/api/knowledge/{kb['id']}").json()
    assert [d["id"] for d in detail["documents"]] == [doc["id"]]
    assert detail["document_count"] == 1


def test_upload_does_not_create_extra_knowledge_base(
    client: TestClient, kb_factory, upload_factory
) -> None:
    kb = kb_factory("KB Only")
    upload_factory(knowledge_base_id=kb["id"])
    # A selected KB means no auto-created knowledge base should appear.
    assert len(client.get("/api/knowledge").json()) == 1


def test_upload_without_knowledge_base_auto_creates_one(
    client: TestClient, upload_factory
) -> None:
    resp = upload_factory(knowledge_base_id=None, filename="standalone_policy.txt")
    assert resp.status_code == 200, resp.text
    doc = resp.json()
    assert doc["knowledge_base_id"] is not None

    bases = client.get("/api/knowledge").json()
    assert len(bases) == 1
    assert bases[0]["id"] == doc["knowledge_base_id"]
    assert bases[0]["name"] == "standalone_policy"


def test_upload_to_unknown_knowledge_base_returns_404(
    client: TestClient, upload_factory
) -> None:
    assert upload_factory(knowledge_base_id="does-not-exist").status_code == 404


def test_upload_rejects_unsupported_file_type(client: TestClient) -> None:
    files = {"file": ("malware.exe", io.BytesIO(b"\x00\x01"), "application/octet-stream")}
    resp = client.post("/api/documents/upload", files=files)
    assert resp.status_code == 400


def test_reindex_keeps_index_and_chunks_consistent(
    client: TestClient, kb_factory, upload_factory
) -> None:
    kb = kb_factory("Reindex KB")
    doc = upload_factory(knowledge_base_id=kb["id"]).json()
    kb_id, doc_id = kb["id"], doc["id"]

    stored_before = _chunk_count(kb_id)
    assert stored_before == doc["chunk_count"]
    assert VectorStore(kb_id).size == stored_before

    resp = client.post(f"/api/documents/{doc_id}/reindex")
    assert resp.status_code == 200, resp.text
    reindexed = resp.json()

    stored_after = _chunk_count(kb_id)
    # Chunk rows are replaced (not duplicated) and the index mirrors them exactly.
    assert reindexed["chunk_count"] == doc["chunk_count"]
    assert stored_after == stored_before
    assert VectorStore(kb_id).size == stored_after

    # Retrieval still works and only returns the live document's chunks.
    hits = client.get(
        f"/api/knowledge/{kb_id}/search", params={"q": "annual leave"}
    ).json()
    assert hits
    assert {h["document_id"] for h in hits} == {doc_id}


def test_reindex_twice_stays_stable(
    client: TestClient, kb_factory, upload_factory
) -> None:
    kb = kb_factory("Reindex Twice")
    doc = upload_factory(knowledge_base_id=kb["id"]).json()

    for _ in range(2):
        resp = client.post(f"/api/documents/{doc['id']}/reindex")
        assert resp.status_code == 200, resp.text

    # Repeated re-indexing must not grow the index beyond the stored chunks.
    assert VectorStore(kb["id"]).size == doc["chunk_count"]


def test_two_documents_share_one_index(
    client: TestClient, kb_factory, upload_factory
) -> None:
    kb = kb_factory("Multi Doc KB")
    first = upload_factory(knowledge_base_id=kb["id"], filename="a.txt").json()
    second = upload_factory(knowledge_base_id=kb["id"], filename="b.txt").json()

    stored = _chunk_count(kb["id"])
    assert stored == first["chunk_count"] + second["chunk_count"]
    assert VectorStore(kb["id"]).size == stored


def test_delete_document_removes_vectors(
    client: TestClient, kb_factory, upload_factory
) -> None:
    kb = kb_factory("Delete KB")
    doc = upload_factory(knowledge_base_id=kb["id"]).json()
    assert VectorStore(kb["id"]).size == doc["chunk_count"]

    resp = client.delete(f"/api/documents/{doc['id']}")
    assert resp.status_code == 200

    # No orphaned vectors may survive a delete.
    assert VectorStore(kb["id"]).size == 0
    assert _chunk_count(kb["id"]) == 0


def test_reindex_document_without_knowledge_base_returns_400(client: TestClient) -> None:
    # Documents without a KB can only arise outside the API; create one directly.
    with SessionLocal() as db:
        doc = Document(
            knowledge_base_id=None,
            filename="orphan.txt",
            file_type="txt",
            file_size=1,
            storage_path="unused.txt",
            status="pending",
        )
        db.add(doc)
        db.commit()
        doc_id = doc.id

    assert client.post(f"/api/documents/{doc_id}/reindex").status_code == 400
