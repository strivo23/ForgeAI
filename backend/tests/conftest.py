"""Pytest configuration for the ForgeAI backend test-suite.

The suite runs against a dedicated PostgreSQL database (``forgeai_test``) and
temporary FAISS / upload directories, so development data in the main database is
never touched. The redirection happens through environment variables *before* the
application package is imported.
"""

from __future__ import annotations

import io
import os
import re
import tempfile
from collections.abc import Iterator
from pathlib import Path
from sqlalchemy.engine import make_url

_TMP_ROOT = Path(tempfile.mkdtemp(prefix="forgeai_test_"))

# Tests are allowed to create tables and truncate rows, so they must never
# infer a database from backend/.env or create one implicitly. A caller must
# provision a disposable database and opt in explicitly for this run.
_TEST_DATABASE_URL = os.environ.get("FORGEAI_TEST_DATABASE_URL", "").strip()
_ALLOW_TEST_DB_RESET = os.environ.get("FORGEAI_ALLOW_TEST_DB_RESET", "")
if not _TEST_DATABASE_URL:
    raise RuntimeError(
        "Tests require FORGEAI_TEST_DATABASE_URL pointing to an explicitly "
        "provisioned disposable PostgreSQL database."
    )
if _ALLOW_TEST_DB_RESET != "YES":
    raise RuntimeError(
        "Tests modify their target database. Set FORGEAI_ALLOW_TEST_DB_RESET=YES "
        "only after confirming the target is disposable."
    )

_test_url = make_url(_TEST_DATABASE_URL)
if not _test_url.drivername.startswith("postgresql"):
    raise RuntimeError("FORGEAI_TEST_DATABASE_URL must use PostgreSQL.")
if not _test_url.database or not re.fullmatch(
    r"forgeai_test_[a-z0-9_]+", _test_url.database
):
    raise RuntimeError(
        "The test database name must match forgeai_test_<unique_suffix>; "
        "development or unapproved databases are refused."
    )

os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = _TEST_DATABASE_URL
os.environ["FAISS_INDEX_DIR"] = str(_TMP_ROOT / "faiss")
os.environ["UPLOAD_DIR"] = str(_TMP_ROOT / "uploads")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.database.session import Base, engine  # noqa: E402


if make_url(settings.sqlalchemy_database_uri).database != _test_url.database:
    raise RuntimeError("Resolved application database differs from the approved test database.")

# Importing the application registers every ORM model on ``Base`` and mounts the
# routers; the engine created here points only at the explicitly approved test DB.
from app import main as _app_module  # noqa: E402,F401

_TABLES = [
    "audit_events",
    "agent_versions",
    "agents",
    "tool_definitions",
    "tool_executions",
    "conversation_messages",
    "conversations",
    "evaluation_results",
    "evaluation_runs",
    "evaluation_cases",
    "evaluation_suites",
    "optimization_iterations",
    "optimization_runs",
    "chunks",
    "intake_questions",
    "documents",
    "requirements",
    "knowledge_bases",
]

# Multi-chunk sample document (chunk_size is 800 chars by default).
SAMPLE_DOCUMENT = (
    "Employee Leave and Attendance Policy\n\n"
    "Annual leave: Every full-time employee is entitled to 24 days of paid annual "
    "leave per calendar year. Annual leave accrues monthly at a rate of two days per "
    "month and may be carried over to the following year up to a maximum of ten days. "
    "Unused leave beyond that limit is forfeited at the end of the leave year.\n\n"
    "Sick leave: Employees may take up to 12 days of paid sick leave per year. A "
    "medical certificate is required for any sick leave lasting more than two "
    "consecutive days. Sick leave must be reported to the reporting manager before "
    "the start of the shift where possible.\n\n"
    "Attendance: Core working hours are 09:30 to 17:30. Employees must record their "
    "daily attendance. Repeated lateness may result in a formal warning from the "
    "manager. Remote work is permitted two days per week with manager approval.\n\n"
    "Maternity and paternity leave: Maternity leave is 26 weeks of paid leave. "
    "Paternity leave is 10 days of paid leave taken within three months of the birth. "
    "Adoption leave follows the same rules as maternity leave.\n\n"
    "Public holidays: The company observes all national public holidays. If a public "
    "holiday falls on a weekend, a compensatory day off is granted during the same "
    "week. Holiday shifts are compensated at 1.5 times the standard rate.\n\n"
    "Leave approval: All leave requests must be submitted at least seven days in "
    "advance through the HR portal and approved by the reporting manager before any "
    "travel is booked. Emergency leave is handled case by case.\n\n"
    "Expenses: Travel and accommodation are reimbursed against receipts for approved "
    "business trips. Expense claims must be filed within 30 days of the trip."
)


@pytest.fixture(scope="session", autouse=True)
def _database_schema() -> Iterator[None]:
    """Create all tables once for the whole test session."""
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture()
def client() -> Iterator[TestClient]:
    """A TestClient bound to the app (runs the lifespan/startup)."""
    with TestClient(_app_module.app) as c:
        yield c


@pytest.fixture(autouse=True)
def _clean_tables() -> Iterator[None]:
    """Empty all tables after each test so runs are independent."""
    yield
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {', '.join(_TABLES)} RESTART IDENTITY CASCADE"))


@pytest.fixture()
def kb_factory(client: TestClient):
    """Factory that creates a knowledge base and returns its JSON payload."""

    def _create(name: str = "Test Knowledge Base") -> dict:
        resp = client.post("/api/knowledge", json={"name": name})
        assert resp.status_code == 200, resp.text
        return resp.json()

    return _create


@pytest.fixture()
def upload_factory(client: TestClient):
    """Factory that uploads a text document via the multipart form endpoint."""

    def _upload(
        knowledge_base_id: str | None = None,
        filename: str = "policy.txt",
        content: str | None = None,
    ):
        body = content if content is not None else SAMPLE_DOCUMENT
        files = {"file": (filename, io.BytesIO(body.encode("utf-8")), "text/plain")}
        data = {"knowledge_base_id": knowledge_base_id} if knowledge_base_id else None
        return client.post("/api/documents/upload", files=files, data=data)

    return _upload
