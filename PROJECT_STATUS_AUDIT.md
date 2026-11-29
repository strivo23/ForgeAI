# ForgeAI current status audit

**Updated:** 2026-11-29
**Scope:** Repository, implementation, recorded verification, and database safety status.
**Source of truth:** Current source and test records. The initial read-only audit in this file's history described an earlier codebase; its descriptions of missing agent, evaluation, runtime, and frontend features are superseded by the status below.

## Summary

ForgeAI is a local-first application for creating agents from a natural-language brief and a knowledge base. The repository contains the intake workflow, groundability assessment, validated agent definitions and versions, a generic runtime with registered tools, persisted evaluations, bounded optimization, reports, and API-connected feature pages.

Automated checks passed during the implementation session, but live evaluation quality remains weak. The recorded completed runs scored 11/20 for Ship-Spare candidate v2 and 4/20 for HR v1. Those runs used incorrect or stale local FAISS/upload roots. Follow-up comparisons using corrected roots were interrupted, preserved as incomplete, and must not be treated as scores. The sample agents are not ready for operational decisions.

PostgreSQL stores application records. FAISS is the active vector store. The development database `forgai` has not been adopted into Alembic and does not have the PostgreSQL `vector` extension. No migration, extension installation, or destructive test operation should target that database.

## Phase status

| Phase | Description | Status | Evidence and limits |
|---|---|---|---|
| 0 | Stabilization | Implemented; automated checks recorded | Intake, upload, reindex, question ordering, datetime, and guarded-test fixes are in source. See the test results below. |
| 1 | Alembic and vector storage | Alembic implemented; pgvector blocked/unavailable | Migration chain tested through head on a disposable migration database. Existing `forgai` has no Alembic revision. FAISS remains active; no pgvector server extension, vector column, or backfill is verified there. |
| 2 | Agent generator | Implemented | Pydantic-validated declarative definitions, registered tools, and immutable versions are present. |
| 3 | Evaluation generator and judge | Implemented | Suites persist at least 20 unique cases; runtime execution combines deterministic checks and labeled model assessment. Quality varies. |
| 4 | Critic–optimizer | Implemented | Iteration history is persisted and bounded to three. Quality improvement on both demonstrations is not established. |
| 5 | Generic agent runner | Implemented | Generic chat, retrieval, citations, refusals, tools, and conversation persistence are present. Further quality verification remains. |
| 6 | Frontend integration | Implemented | Dashboard, Create Agent, knowledge, agent library/chat, evaluations, optimization, reports, and settings pages are present and API-backed. |
| 7 | Demonstrations and final validation | Partial | Sample HR and supplier datasets exist. Both full live 20-case workflows have not been verified. Historical low scores and interrupted comparisons are retained. |

## Nine assignment requirements

| # | Requirement | Status | Notes |
|---|---|---|---|
| 1 | Intake interviewer | PARTIAL | Brief, up to five clarification questions, answers, and specification are implemented. Model output must be reviewed; full live workflow reliability is not established. |
| 2 | Groundability guard | PARTIAL | Evidence retrieval, semantic assessment, evidence references, and allow/warn/block outcomes exist. This is not proof of source correctness; live reliability needs more validation. |
| 3 | Declarative agent generator | COMPLETE in code | Definitions are Pydantic-validated, tool names restricted, and versions persisted. This does not imply answer quality is complete. |
| 4 | Automatic evaluation generator | COMPLETE in code | Generates and persists suites with at least 20 unique cases. |
| 5 | Automated judge | PARTIAL | Deterministic checks and Ollama semantic judge are persisted separately. Judge estimates can vary and should be inspected. |
| 6 | Critic–optimizer loop | COMPLETE in code | Persisted versions and iteration records; maximum is three. Effective improvements are not demonstrated on both samples. |
| 7 | Honest evaluation reporting | COMPLETE in code | Reports project persisted results and expose case-level failures. Interrupted runs have no completion score. |
| 8 | Generic agent runtime | PARTIAL | Generic retrieval, tool execution, citation, refusal, and conversation flows exist. Citation and answer quality still require focused verification. |
| 9 | Two demonstrations | PARTIAL | Sample HR and Ship-Spare documents exist; complete corrected-root live runs are not verified. |

## Architecture and data

- **Frontend:** React, Vite, TypeScript, Tailwind, Axios, React Router, Lucide React, and Recharts dependency. Feature pages live under `frontend/src/pages/` and call the shared API client.
- **Backend:** FastAPI routers under `backend/app/api/`; application workflows under `pipeline/`; generic execution under `runtime/` and `tools/`.
- **Database:** SQLAlchemy models for knowledge bases, documents/chunks, requirements/questions, agents/versions/tools, conversations, evaluations, optimization history, and audit events.
- **LLM:** Local Ollama adapter; default model configured as `llama3.2:3b`.
- **Embeddings and retrieval:** Sentence Transformers `all-MiniLM-L6-v2`, 384 dimensions; FAISS index artifacts with document/chunk metadata in PostgreSQL.
- **Documents:** PDF, CSV, TXT, and DOCX extraction; sample demo sources are in `backend/data/demo_sources/`.
- **Migrations:** Alembic chain through `1e2ecb5d419c`; checked on `forgeai_migrate_codex_20261129` only.

## Database and runtime state

- Existing development database: `forgai`; reachable at the time of inspection, without `alembic_version` and without the `vector` extension. It was not migrated.
- PostgreSQL server extension availability is not inferred from the Python `pgvector` package. No 384-dimensional PostgreSQL vector column/backfill has been verified.
- FAISS remains the active backend. Local uploads and indexes are runtime data and must be backed up together with their database references.
- Ollama with `llama3.2:3b` was reachable during the implementation session. Availability can change with the local service and model installation.
- Test fixtures truncate their target database. They require a pre-provisioned PostgreSQL `forgeai_test_<unique_suffix>` database, explicit test URL, and `FORGEAI_ALLOW_TEST_DB_RESET=YES`.

## Recorded verification and evaluation results

- Backend suite: 56 passed on the explicitly approved disposable database during release verification.
- Frontend `npm run typecheck` and `npm run build`: passed during the implementation session.
- `python -m compileall -q app tests`: passed during the implementation session.
- Migration chain through `1e2ecb5d419c` plus `alembic check`: passed on the disposable migration database.
- Ollama and PostgreSQL reachability checks: passed at that time; these are runtime-dependent.
- Completed historical evaluation runs: Ship-Spare candidate v2 11/20 (55%); HR v1 4/20 (20%). They used stale or incorrect local index/upload roots, so they are records of those runs rather than a reliable quality baseline.
- Corrected-root candidate comparison runs were interrupted at 17/20 and 16/20. Their completed case rows were preserved, run status is failed/incomplete, and no pass rate is recorded. They are not completed evaluation scores.

No automated test or historical metric guarantees successful behavior in another environment. Re-run checks locally against isolated data before release claims.

## Main risks

1. **Evaluation quality:** historical scores are low and corrected-root comparisons are incomplete. Inspect case responses and real source evidence before accepting improvements.
2. **Database adoption:** `forgai` is not on Alembic history. Do not stamp or migrate it without backup, schema reconciliation, and disposable-clone rehearsal.
3. **Vector-store mismatch:** FAISS is active and pgvector is not verified. A future transition needs a 384-dimension backfill, retrieval parity checks, and rollback plan.
4. **Job durability:** evaluation and optimization use in-process background tasks and can be interrupted by process restarts.
5. **Access control:** no authentication layer is present. Do not expose the local API publicly without access control and deployment security work.
6. **Local inference:** Ollama response time and semantic quality depend on the model and hardware.

## Next work

Use preserved case-level evidence to improve response quality and citation correctness without changing the evaluation cases or scoring criteria. Compare new immutable agent versions against the same suites, and report only completed runs. Separately, rehearse database adoption on a disposable restored clone before proposing changes to `forgai`.
