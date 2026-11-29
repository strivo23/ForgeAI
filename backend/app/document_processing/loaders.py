"""Document loaders.

Each loader returns a list of ``(text, metadata)`` tuples. Metadata is a dict
carrying source location info (e.g. page numbers, CSV row ranges) so that
chunks can later cite their origin.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any


def _ext(path: str) -> str:
    return Path(path).suffix.lower().lstrip(".")


def load_pdf(path: str) -> list[tuple[str, dict[str, Any]]]:
    """Extract text from a PDF page by page using PyMuPDF."""
    import pymupdf

    parts: list[tuple[str, dict[str, Any]]] = []
    with pymupdf.open(path) as doc:
        for page_num, page in enumerate(doc, start=1):
            text = page.get_text("text").strip()
            if text:
                parts.append((text, {"page": page_num}))
    return parts


def load_csv(path: str) -> list[tuple[str, dict[str, Any]]]:
    """Load a CSV as a series of row records (each row becomes a text block)."""
    parts: list[tuple[str, dict[str, Any]]] = []
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames or []
        for i, row in enumerate(reader, start=2):  # row 1 is the header
            cells = "; ".join(f"{h}: {row.get(h, '')}" for h in headers if h)
            if cells.strip():
                parts.append((cells, {"row": i, "columns": headers}))
    return parts


def load_txt(path: str) -> list[tuple[str, dict[str, Any]]]:
    """Load a plain-text file."""
    text = Path(path).read_text(encoding="utf-8", errors="replace").strip()
    return [(text, {})] if text else []


def load_docx(path: str) -> list[tuple[str, dict[str, Any]]]:
    """Extract paragraphs from a DOCX using python-docx."""
    import docx

    parts: list[tuple[str, dict[str, Any]]] = []
    document = docx.Document(path)
    for i, para in enumerate(document.paragraphs, start=1):
        text = para.text.strip()
        if text:
            parts.append((text, {"paragraph": i}))
    return parts


LOADERS = {
    "pdf": load_pdf,
    "csv": load_csv,
    "txt": load_txt,
    "docx": load_docx,
}


def load_document(path: str) -> list[tuple[str, dict[str, Any]]]:
    """Dispatch to the correct loader based on file extension."""
    ext = _ext(path)
    loader = LOADERS.get(ext)
    if loader is None:
        raise ValueError(f"Unsupported file type: .{ext}")
    return loader(path)


def supported_types() -> list[str]:
    return sorted(LOADERS.keys())
