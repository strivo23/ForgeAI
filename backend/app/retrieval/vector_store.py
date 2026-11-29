"""FAISS vector store, one index per knowledge base.

Each knowledge base directory holds:
- ``index.faiss``   : the FAISS flat index
- ``chunks.json``   : ordered list of chunk IDs aligned with index rows

Chunk text and metadata live in Postgres (Chunk table). The FAISS index only
stores dense vectors; chunk IDs are stored alongside for reverse lookup.
"""

from __future__ import annotations

import json
from pathlib import Path

import faiss
import numpy as np

from app.core.config import settings


class VectorStore:
    def __init__(self, kb_id: str) -> None:
        self.kb_id = kb_id
        self.dir = Path(settings.faiss_index_dir) / kb_id
        self.dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.dir / "index.faiss"
        self.ids_path = self.dir / "chunks.json"
        self._index: faiss.IndexFlatIP | None = None
        self._ids: list[str] = []

    # ------------------------------------------------------------------ load
    def _load(self) -> None:
        if self._index is not None:
            return
        if self.index_path.exists():
            self._index = faiss.read_index(str(self.index_path))
        else:
            self._index = faiss.IndexFlatIP(settings.embedding_dim)
        if self.ids_path.exists():
            self._ids = json.loads(self.ids_path.read_text(encoding="utf-8"))
        else:
            self._ids = []

    def _save(self) -> None:
        assert self._index is not None
        faiss.write_index(self._index, str(self.index_path))
        self.ids_path.write_text(
            json.dumps(self._ids), encoding="utf-8"
        )

    # ------------------------------------------------------------------ ops
    @property
    def size(self) -> int:
        self._load()
        assert self._index is not None
        return self._index.ntotal

    def add(self, chunk_ids: list[str], vectors: np.ndarray) -> None:
        """Insert vectors aligned with chunk_ids. Appends to the index."""
        self._load()
        assert self._index is not None
        if vectors.shape[0] == 0:
            return
        self._index.add(vectors)
        self._ids.extend(chunk_ids)
        self._save()

    def rebuild(self, chunk_ids: list[str], vectors: np.ndarray) -> None:
        """Replace the entire index with the given vectors.

        Used when re-deriving a knowledge base index from the database so that
        vectors belonging to deleted or re-indexed documents cannot be left
        orphaned in the index.
        """
        self._index = faiss.IndexFlatIP(settings.embedding_dim)
        if vectors.shape[0] > 0:
            self._index.add(vectors)
        self._ids = list(chunk_ids)
        self._save()

    def search(self, query_vector: np.ndarray, k: int = 5) -> list[tuple[str, float]]:
        """Return [(chunk_id, score), ...] for the top-k nearest vectors."""
        self._load()
        assert self._index is not None
        if self._index.ntotal == 0:
            return []
        q = query_vector.reshape(1, -1).astype(np.float32)
        scores, indices = self._index.search(q, min(k, self._index.ntotal))
        results: list[tuple[str, float]] = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0:
                continue
            results.append((self._ids[idx], float(score)))
        return results

    def delete(self) -> None:
        """Remove the index and id mapping for this knowledge base."""
        if self.index_path.exists():
            self.index_path.unlink()
        if self.ids_path.exists():
            self.ids_path.unlink()
        self._index = None
        self._ids = []
