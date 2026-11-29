"""Text chunker.

Splits loaded (text, metadata) blocks into overlapping chunks of roughly
``chunk_size`` characters. Metadata is merged so each chunk retains its source
location (page, row, paragraph) for citation.
"""

from __future__ import annotations

from typing import Any

from app.core.config import settings


def chunk_text(
    blocks: list[tuple[str, dict[str, Any]]],
    chunk_size: int | None = None,
    overlap: int | None = None,
) -> list[tuple[str, dict[str, Any]]]:
    """Split document blocks into overlapping chunks.

    Returns a list of (chunk_text, metadata) tuples. ``metadata`` includes a
    source key from the originating block plus ``chunk_index``.
    """
    size = chunk_size or settings.chunk_size
    ov = overlap or settings.chunk_overlap
    if size <= 0:
        raise ValueError("chunk_size must be positive")
    if ov >= size:
        ov = max(0, size // 4)

    chunks: list[tuple[str, dict[str, Any]]] = []
    idx = 0
    for text, meta in blocks:
        if not text:
            continue
        start = 0
        n = len(text)
        while start < n:
            end = min(start + size, n)
            piece = text[start:end].strip()
            if piece:
                chunk_meta = dict(meta)
                chunk_meta["chunk_index"] = idx
                chunks.append((piece, chunk_meta))
                idx += 1
            if end >= n:
                break
            start = end - ov
    return chunks
