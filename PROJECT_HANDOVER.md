# ForgeAI developer handover

Updated: 2026-11-29. This document reflects the implementation present in the repository on that date. Consult `PROJECT_PROGRESS.md` for verification details and historical evaluation records.

## Project objective

ForgeAI takes a natural-language agent brief and a knowledge base through intake, evidence review, declarative agent generation, evaluation, bounded optimization, reporting, and generic chat. The same runtime is intended to support the sample HR and Ship-Spare data.

## Current architecture

- `backend/app/api/`: FastAPI endpoints for health, Ollama, knowledge, documents, requirements, agents, dashboard, evaluations, optimization, and reports.
- `backend/app/pipeline/`: intake, specification, groundability, agent and evaluation generation, judging, and optimization workflows.
- `backend/app/runtime/` and `backend/app/tools/`: generic agent runtime and registered tool execution.
- `backend/app/models/` and `backend/app/schemas/`: SQLAlchemy persistence and Pydantic API/definition validation.
- `backend/app/document_processing/` and `backend/app/retrieval/`: PDF/CSV/TXT/DOCX extraction, chunking, embeddings, FAISS indexing, and retrieval.
- `backend/alembic/`: ordered migrations through revision `1e2ecb5d419c`.
- `frontend/src/`: React routes/pages, shared layout, Axios API client, and TypeScript API types.
- `backend/data/demo_sources/`: labeled example HR and procurement source documents.

The current persistence layer is PostgreSQL with SQLAlchemy. Ollama supplies generation and semantic judging. Sentence Transformers (`all-MiniLM-L6-v2`, 384 dimensions) supplies embeddings. FAISS is the active vector store. Agent versions, evaluation runs, conversations, and optimization history are persisted.

## Current status

The core intake, generation, runtime, evaluation, optimization, reporting, and frontend workflows are implemented. Automated test suites and frontend checks passed during the implementation session (see progress notes), but those checks do not establish semantic answer quality. Historical live suite results were 11/20 for procurement candidate v2 and 4/20 for HR v1. Corrected-root comparison runs were interrupted and marked incomplete. Do not report them as completed scores.

Sample HR and procurement files are available. Full live evaluation workflows for both datasets are not verified as successful end to end. The Ollama model and local hardware affect latency and answer quality.

## Database and test safety

- Existing development database `forgai` has no Alembic revision row and does not have the PostgreSQL `vector` extension. It was not migrated.
- Migrations were tested through head on the disposable `forgeai_migrate_codex_20261129` database; this does not establish that the existing development database is migration-ready.
- The test fixture truncates rows in its target database after each test. It requires `FORGEAI_TEST_DATABASE_URL`, explicit `FORGEAI_ALLOW_TEST_DB_RESET=YES`, and a pre-provisioned PostgreSQL database named `forgeai_test_<unique_suffix>`.
- Do not direct tests, migrations, or extension operations at `forgai`. Follow `DATABASE_MIGRATION_ADOPTION_PLAN.md` before adoption.
- FAISS remains active. A Python pgvector dependency does not mean the server extension or vector column is available.

## Local setup

Use Python 3.12, PostgreSQL, Node.js/npm, and Ollama with the configured model (`llama3.2:3b` by default). Copy `backend/.env.example` to `backend/.env`, set local database configuration, and keep the real file out of source control. Provision a fresh database, run Alembic from `backend/`, start FastAPI there, then run `npm ci` and `npm run dev` from `frontend/`. See `README.md` for the exact PowerShell commands.

## Important operational limits

- Evaluation and optimization jobs run as in-process FastAPI background tasks; process restart can interrupt them.
- Semantic evaluation includes model estimates and can vary; inspect case-level outputs, evidence, deterministic checks, and judge explanations.
- No API authentication was found. Keep the service on a trusted local network until access control and deployment security are addressed.
- The existing database adoption and any pgvector cutover need separate reviewed plans.
- Keep sample HR/purchasing content labeled as illustrative. It is not official policy or live supplier information.

## Suggested next task

Review and resolve the two sample-agent evaluation quality gaps using the existing historical case evidence. Run new comparisons only against the same persisted suites and criteria, preserve prior results, and distinguish completed runs from interrupted ones. Validate citations against stored documents and chunks before accepting any claimed improvement.

## Continuation rules

- Do not generate or execute arbitrary Python, shell commands, or unrestricted network requests as agent tools.
- Keep tool selection restricted to the registered tool set and validate inputs before execution.
- Never fabricate citations, scores, metrics, or test results.
- Preserve immutable agent versions and historical evaluation results.
- Enforce the optimizer's three-iteration maximum.
- Retain FAISS and its runtime artifacts until a tested migration and rollback plan exists.
- Never run tests, migrations, or destructive database operations against `forgai`.
