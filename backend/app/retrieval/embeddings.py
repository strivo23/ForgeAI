"""Local embedding model wrapper (sentence-transformers).

No external API key is required. The model is downloaded once and cached
locally by sentence-transformers.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Sequence

import numpy as np

from app.core.config import settings


@lru_cache(maxsize=1)
def get_embedder():
    """Lazily load the embedding model (cached so it loads once per process)."""
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(
        settings.embedding_model, device=settings.embedding_device
    )


def embed_texts(texts: Sequence[str]) -> np.ndarray:
    """Embed a list of texts into a float32 numpy array of shape (n, dim)."""
    if not texts:
        return np.zeros((0, settings.embedding_dim), dtype=np.float32)
    model = get_embedder()
    embeddings = model.encode(
        list(texts),
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return embeddings.astype(np.float32)


def embed_query(text: str) -> np.ndarray:
    """Embed a single query string."""
    return embed_texts([text])[0]
