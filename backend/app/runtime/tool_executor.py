"""Bounded, allowlisted built-in tool execution with strict input validation."""

from __future__ import annotations

import ast
import csv
import math
import re
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.session import SessionLocal
from app.models.agent import ToolDefinition
from app.models.document import Chunk, Document
from app.retrieval.retriever import search_knowledge_base

_EXECUTOR = ThreadPoolExecutor(max_workers=4, thread_name_prefix="forgeai-tool")
_TOOL_PERMISSIONS = {
    "knowledge_search": {"knowledge:read"},
    "document_lookup": {"knowledge:read"},
    "calculator": {"compute:arithmetic"},
    "csv_lookup": {"knowledge:read"},
}

_CSV_STOP_WORDS = {
    "a", "an", "and", "are", "as", "by", "for", "from", "in", "is", "of", "on",
    "or", "the", "to", "with", "about", "find", "search", "show", "tell", "give",
    "please", "what", "which", "sample", "recorded", "listed", "associated", "using",
    "available", "information", "details",
}


def _csv_terms(value: str) -> set[str]:
    terms = set(re.findall(r"[a-z0-9]+", value.casefold().replace("_", " "))) - _CSV_STOP_WORDS
    aliases = {"categories": "category", "parts": "part", "prices": "price", "stocks": "stock"}
    return {aliases.get(term, term) for term in terms}


def _csv_row_matches(query: str, row_text: str) -> bool:
    if query.strip() and query.casefold().strip() in row_text.casefold():
        return True
    query_terms = _csv_terms(query)
    if not query_terms:
        return False
    row_terms = _csv_terms(row_text)
    overlap = query_terms & row_terms
    # Exact identifier searches remain strict. Descriptive searches require
    # substantial overlap, so broad words such as "supplier" alone return no
    # arbitrary catalog rows.
    identifier_query = bool(re.search(r"\b(?:SP|SKU|SUP)[-_ ]?\d+\b", query, re.I))
    if identifier_query:
        return bool(overlap) and len(overlap) == len(query_terms)
    return len(overlap) >= min(3, len(query_terms)) and len(overlap) / len(query_terms) >= 0.7


def _check_schema(schema: dict[str, Any], value: Any) -> None:
    """Validate the JSON Schema subset used by built-in contracts."""
    expected = schema.get("type")
    if expected == "object":
        if not isinstance(value, dict):
            raise ValueError("Tool arguments must be a JSON object")
        required = schema.get("required", [])
        missing = set(required) - set(value)
        if missing:
            raise ValueError(f"Missing tool arguments: {', '.join(sorted(missing))}")
        properties = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            extra = set(value) - set(properties)
            if extra:
                raise ValueError(f"Unexpected tool arguments: {', '.join(sorted(extra))}")
        for key, item in value.items():
            if key in properties:
                _check_schema(properties[key], item)
        return
    if expected == "string":
        if not isinstance(value, str):
            raise ValueError("Tool argument must be a string")
        if len(value) < schema.get("minLength", 0) or len(value) > schema.get("maxLength", 1_000_000):
            raise ValueError("Tool string argument is outside its allowed length")
    elif expected == "integer":
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError("Tool argument must be an integer")
        if value < schema.get("minimum", value) or value > schema.get("maximum", value):
            raise ValueError("Tool integer argument is outside its allowed range")
    elif expected == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("Tool argument must be numeric")
    elif expected == "array" and not isinstance(value, list):
        raise ValueError("Tool argument must be an array")


def _calculate(expression: str) -> float | int:
    if len(expression) > 200:
        raise ValueError("Expression is too long")
    tree = ast.parse(expression, mode="eval")
    if len(list(ast.walk(tree))) > 40:
        raise ValueError("Expression is too complex")
    operators = {
        ast.Add: lambda a, b: a + b,
        ast.Sub: lambda a, b: a - b,
        ast.Mult: lambda a, b: a * b,
        ast.Div: lambda a, b: a / b,
        ast.FloorDiv: lambda a, b: a // b,
        ast.Mod: lambda a, b: a % b,
    }

    def evaluate(node: ast.AST) -> float | int:
        if isinstance(node, ast.Expression):
            return evaluate(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            if abs(node.value) > 1e100:
                raise ValueError("Numeric literal is too large")
            return node.value
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = evaluate(node.operand)
            return value if isinstance(node.op, ast.UAdd) else -value
        if isinstance(node, ast.BinOp):
            left, right = evaluate(node.left), evaluate(node.right)
            if isinstance(node.op, ast.Pow):
                if abs(right) > 8:
                    raise ValueError("Exponent is outside the allowed range")
                result = left**right
            else:
                operation = operators.get(type(node.op))
                if operation is None:
                    raise ValueError("Operator is not allowed")
                result = operation(left, right)
            if not math.isfinite(float(result)) or abs(result) > 1e100:
                raise ValueError("Calculation result is outside the allowed range")
            return result
        raise ValueError("Expression contains a disallowed operation")

    return evaluate(tree)


def _inside_upload_root(path: Path) -> bool:
    root = Path(settings.upload_dir).resolve()
    resolved = path.resolve()
    return resolved == root or root in resolved.parents


def _run_handler(
    db: Session, tool_name: str, args: dict[str, Any], knowledge_base_id: str | None
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    citations: list[dict[str, Any]] = []
    if tool_name == "calculator":
        return {"value": _calculate(args["expression"])}, citations

    if not knowledge_base_id:
        raise ValueError("This tool requires an attached knowledge base")
    if tool_name == "knowledge_search":
        hits = search_knowledge_base(db, knowledge_base_id, args["query"], k=5)
        hits = [
            hit for hit in hits
            if hit.score is not None and hit.score >= settings.retrieval_min_similarity
        ]
        for hit in hits:
            citations.append(
                {
                    "chunk_id": hit.id,
                    "document_id": hit.document_id,
                    "document": hit.document_name,
                    "chunk_index": hit.chunk_index,
                    "excerpt": hit.text[:1200],
                }
            )
        return {"results": citations}, citations

    if tool_name == "document_lookup":
        query = args["query"].casefold()
        rows = (
            db.query(Document)
            .filter(Document.knowledge_base_id == knowledge_base_id)
            .order_by(Document.created_at.desc())
            .limit(100)
            .all()
        )
        matched = [row for row in rows if query in row.filename.casefold()]
        return {
            "documents": [
                {"document_id": row.id, "filename": row.filename, "file_type": row.file_type}
                for row in matched[:20]
            ]
        }, citations

    if tool_name == "csv_lookup":
        query = args["query"].casefold()
        limit = args.get("limit", 10)
        documents = (
            db.query(Document)
            .filter(
                Document.knowledge_base_id == knowledge_base_id,
                Document.file_type == "csv",
                Document.status == "indexed",
            )
            .order_by(Document.created_at.desc())
            .limit(50)
            .all()
        )
        rows_out: list[dict[str, Any]] = []
        for document in documents:
            path = Path(document.storage_path)
            if not _inside_upload_root(path) or not path.is_file():
                continue
            with path.open("r", encoding="utf-8-sig", newline="") as source:
                reader = csv.DictReader(source)
                for row in reader:
                    row_text = "; ".join(f"{key}: {value}" for key, value in row.items() if key)
                    if not _csv_row_matches(query, row_text):
                        continue
                    rows_out.append(
                        {"document_id": document.id, "filename": document.filename, "row": row}
                    )
                    primary_values = [
                        str(value).strip()
                        for key, value in row.items()
                        if value and any(
                            label in str(key).casefold().replace("_", "")
                            for label in ("partnumber", "partid", "supplierid", "sku")
                        )
                    ]
                    identifiers = primary_values or [str(value).strip() for value in row.values() if value]
                    chunk = next(
                        (
                            candidate
                            for candidate in db.query(Chunk).filter_by(document_id=document.id).all()
                            if any(identifier.casefold() in candidate.text.casefold() for identifier in identifiers if identifier)
                        ),
                        None,
                    )
                    if chunk is not None:
                        citations.append(
                            {
                                "chunk_id": chunk.id,
                                "document_id": document.id,
                                "document": document.filename,
                                "chunk_index": chunk.chunk_index,
                                "excerpt": chunk.text[:1200],
                            }
                        )
                    if len(rows_out) >= limit:
                        break
            if len(rows_out) >= limit:
                break
        return {"rows": rows_out}, citations

    # A DB tool row cannot register executable code by itself. Every tool must
    # have a reviewed handler in this explicit dispatch table.
    raise ValueError("Tool has no approved built-in executor")


def execute_registered_tool(
    db: Session,
    contract: ToolDefinition,
    arguments: Any,
    knowledge_base_id: str | None,
) -> tuple[dict[str, Any], list[dict[str, Any]], int]:
    """Validate and execute one tool, enforcing its allowlisted contract timeout."""
    if not contract.enabled:
        raise ValueError("Tool is disabled")
    permitted = _TOOL_PERMISSIONS.get(contract.name)
    if permitted is None or not set(contract.permission_requirements).issubset(permitted):
        raise ValueError("Tool permission contract is not approved")
    if not 1 <= contract.timeout_seconds <= 30:
        raise ValueError("Tool timeout is outside the platform limit")
    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be an object")
    _check_schema(contract.input_schema, arguments)
    started = time.monotonic()
    def run_isolated():
        # SQLAlchemy sessions are not thread-safe; each bounded worker owns its
        # short-lived read session.
        with SessionLocal() as tool_db:
            return _run_handler(tool_db, contract.name, dict(arguments), knowledge_base_id)

    future = _EXECUTOR.submit(run_isolated)
    try:
        result, citations = future.result(timeout=contract.timeout_seconds)
    except FutureTimeout as exc:
        future.cancel()
        raise TimeoutError(f"Tool exceeded its {contract.timeout_seconds}s time limit") from exc
    _check_schema(contract.output_schema, result)
    elapsed_ms = int((time.monotonic() - started) * 1000)
    return result, citations, elapsed_ms
