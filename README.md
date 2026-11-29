# ForgeAI — The Agent That Builds Agents

ForgeAI turns a natural-language brief and a knowledge base into a versioned agent definition. It includes intake, evidence review, agent generation, evaluations, bounded optimization, reporting, and a generic chat runner. The project is a local-first modular monolith; model output and quality depend on the configured Ollama model and available hardware.

## Key features

The items below describe the current code and recorded verification, not a production-readiness claim.

| Capability | Current status |
|---|---|
| Intake interviewer | Implemented: collects a brief, generates up to five questions, stores answers, and builds a specification. The live model workflow can be slow and its output should be reviewed. |
| Groundability guard | Implemented: retrieves document evidence, records chunk references, assesses support, and returns allow, warn, or block. It is an evidence review aid, not a guarantee that a policy is correct. |
| Declarative agent generator | Implemented: validates JSON definitions and registered tool names, and retains agent versions. |
| Evaluation generator | Implemented: generates and persists suites with at least 20 unique cases. |
| Automated judge | Implemented: combines deterministic checks with labeled Ollama semantic assessments. Results vary with model output. |
| Critic–optimizer | Implemented with a maximum of three iterations and persisted versions/history. It has not demonstrated reliable quality improvement on both sample suites. |
| Evaluation reporting | Implemented from stored runs and case results, including JSON and PDF export. Historical results below show material quality gaps. |
| Generic agent runtime | Implemented: uses retrieval, registered tools, citations, refusal behavior, and persisted conversations. Live-answer quality still needs improvement. |
| Demonstration agents | Sample HR and procurement source files are included. Both complete 20-case workflows have not been verified as successful demonstrations. |

## Architecture

The frontend calls a FastAPI API. Application workflows use SQLAlchemy models stored in PostgreSQL, with Ollama for text generation and judging. Sentence Transformers creates 384-dimensional embeddings; FAISS is the active vector store. Document files and FAISS indexes are local runtime data.

```mermaid
flowchart LR
  U[User] --> FE[React and Vite frontend]
  FE --> API[FastAPI routers]
  API --> APP[Intake, grounding, generation, evaluation, optimization]
  APP --> DB[(PostgreSQL via SQLAlchemy)]
  APP --> LLM[Ollama adapter]
  API --> ING[Document extraction and chunking]
  ING --> EMB[Sentence Transformers, 384 dimensions]
  EMB --> VS[FAISS vector store]
  VS --> RET[Retrieval and evidence]
  RET --> APP
  APP --> RUN[Generic agent runtime and tool registry]
  RUN --> DB
```

See [PROJECT_ARCHITECTURE.md](PROJECT_ARCHITECTURE.md) for workflow and storage details.

## Technology stack

- Frontend: React 18, Vite 6, TypeScript 5, Tailwind CSS 3, Axios, React Router, and Lucide React. Recharts is declared as a dependency but is not imported by the current frontend.
- Backend: Python 3.12, FastAPI, Pydantic, SQLAlchemy 2.x, psycopg 3, and Alembic.
- Persistence and retrieval: PostgreSQL, Sentence Transformers (`all-MiniLM-L6-v2`, 384 dimensions), and FAISS.
- Model runtime: Ollama; the configured default model is `llama3.2:3b`.
- Document formats: PDF, CSV, TXT, and DOCX.

Backend dependency versions are not pinned in `backend/requirements.txt`; frontend versions are declared in `frontend/package.json` and locked in `frontend/package-lock.json`.

## How it works

```text
User requirements → Intake → Specification → Groundability → Agent generation
→ Evaluation generation → Evaluation and judging → Optimization → Reporting
→ Generic chat runtime
```

Evaluation runs use the stored agent version and suite. Interrupted runs remain incomplete and can resume unfinished cases. Reports derive from persisted results; an incomplete run is not a completed score.

## Demonstrations

The repository includes illustrative source data for:

- **HR Policy Assistant:** annual leave, attendance, and employee-handbook sample PDFs.
- **Ship-Spare Procurement Assistant:** a parts CSV and supplier sample PDFs.

These files are sample data only. They are not official company policies, live stock, supplier quotations, or commercial records. Follow [DEMO_GUIDE.md](DEMO_GUIDE.md) to load them through the normal workflow. Full live evaluations for both corpora remain unverified.

## Project structure

```text
backend/
  app/api/                 FastAPI routers and endpoint handlers
  app/core/                Environment-backed application settings
  app/database/            SQLAlchemy engine, sessions, and base
  app/document_processing/ File extraction, chunking, indexing
  app/llm/                 Ollama HTTP adapter
  app/models/              Database entities and relationships
  app/pipeline/             Intake, grounding, generation, evaluation, optimization
  app/retrieval/            Embeddings, FAISS store, retrieval
  app/runtime/              Generic agent execution and registered tools
  app/schemas/              API and agent-definition validation
  app/tools/                Tool contracts and registry
  alembic/                  Versioned database migrations
  data/demo_sources/        Labeled sample documents and CSV
  tests/                    Backend test suite
frontend/src/
  components/              Shared layout and navigation
  lib/                      API client
  pages/                    Dashboard and feature pages
  types/                    Frontend API types
```

Local uploads, FAISS indexes, secrets, virtual environments, and build outputs are excluded from the repository. See `.gitignore`.

## Prerequisites

- Windows PowerShell 5.1 or another supported development shell.
- Python 3.12.
- Node.js and npm compatible with Vite 6 (the checked-in lockfile should be used).
- PostgreSQL. The development environment was checked with PostgreSQL 18.
- Ollama with `llama3.2:3b` available, or another model configured in the backend environment.

The first embedding use may download the configured Sentence Transformers model. Local inference time depends on CPU/GPU and available memory.

## Installation and setup (Windows PowerShell)

1. Clone the repository and enter it:

   ```powershell
   git clone https://github.com/strivo23/ForgeAI.git
   cd ForgeAI
   ```

2. Create and activate the backend environment, then install the declared dependencies:

   ```powershell
   py -3.12 -m venv backend\.venv
   .\backend\.venv\Scripts\Activate.ps1
   Set-Location backend
   python -m pip install -r requirements.txt
   Copy-Item .env.example .env
   ```

3. Edit `backend\.env` with your local PostgreSQL database settings. Keep that file private. The application defaults to database `forgeai`; use a separately provisioned database for a fresh installation. Create it in pgAdmin, or use PostgreSQL's full executable path if `createdb` is not on `PATH`. For PostgreSQL 18's default Windows installation:

   ```powershell
   & 'C:\Program Files\PostgreSQL\18\bin\createdb.exe' -U postgres forgeai_local
   ```

   Set `POSTGRES_DB=forgeai_local` in `backend\.env` before the next step. Enter the database password only in your local environment or password prompt, never in this README.

4. Install/start Ollama and pull the configured model in a separate PowerShell window:

   ```powershell
   ollama pull llama3.2:3b
   ```

   Keep the Ollama service running. If using another model, set `OLLAMA_MODEL` in `backend\.env` and pull that model.

5. From `backend\`, run the migrations against the new database:

   ```powershell
   python -m alembic upgrade head
   ```

   Do not point this command at the existing `forgai` development database. Its schema has not been adopted into Alembic; review [DATABASE_MIGRATION_ADOPTION_PLAN.md](DATABASE_MIGRATION_ADOPTION_PLAN.md) before any adoption work.

6. Start FastAPI from `backend\`:

   ```powershell
   uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```

   API docs: <http://127.0.0.1:8000/docs>.

7. In a second terminal, install frontend dependencies from the lockfile and start Vite:

   ```powershell
   Set-Location frontend
   npm ci
   npm run dev
   ```

   Open <http://localhost:5173>.

## Configuration

Copy [backend/.env.example](backend/.env.example) to `backend/.env`. Common settings include:

| Variable | Purpose |
|---|---|
| `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | PostgreSQL connection parts. |
| `DATABASE_URL` | Optional complete SQLAlchemy URL; when set it takes precedence in the application. |
| `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, `OLLAMA_REQUEST_TIMEOUT` | Local model service, model name, and request timeout. |
| `OLLAMA_MAX_CONCURRENT_REQUESTS`, `EVALUATION_CASE_CONCURRENCY` | Bound parallel model and evaluation work. |
| `EMBEDDING_MODEL`, `EMBEDDING_DIM`, `EMBEDDING_DEVICE` | Embedding model, vector dimension, and device. |
| `VECTOR_STORE`, `FAISS_INDEX_DIR` | Active FAISS configuration and local index path. |
| `UPLOAD_DIR`, `MAX_UPLOAD_MB`, `CHUNK_SIZE`, `CHUNK_OVERLAP` | Upload storage and document processing limits. |
| `CORS_ORIGINS` | Allowed frontend origins. |

Alembic accepts `ALEMBIC_DATABASE_URL` as a one-command override. The test suite requires `FORGEAI_TEST_DATABASE_URL` and `FORGEAI_ALLOW_TEST_DB_RESET=YES`; details are below.

## Running tests

Backend tests create tables and truncate their target after each test. They require a dedicated, already provisioned PostgreSQL database named `forgeai_test_<unique_suffix>`. Never use `forgai`, `forgeai_local`, or any database containing data you need to preserve.

Create a disposable database first (pgAdmin or PostgreSQL's `createdb.exe`), then from `backend\` set its connection URL locally:

```powershell
$env:FORGEAI_TEST_DATABASE_URL = 'postgresql+psycopg://postgres:<local-password>@localhost:5432/forgeai_test_local_001'
$env:FORGEAI_ALLOW_TEST_DB_RESET = 'YES'
python -m pytest -q
```

Replace the placeholder with your local credentials without saving them to source control. The test fixture rejects database names outside the required `forgeai_test_...` pattern. Release verification completed **56 backend tests** on the explicitly provisioned disposable database on 2026-11-29. Repeat tests in your environment before relying on that result.

Frontend checks from `frontend\`:

```powershell
npm run typecheck
npm run build
```

## API documentation

- Interactive API reference: <http://127.0.0.1:8000/docs>
- [API_DOCUMENTATION.md](API_DOCUMENTATION.md)

## Historical evaluation results

These results were recorded in the disposable database, not in production:

| Demonstration | Agent/run | Result |
|---|---|---:|
| Ship-Spare Procurement | Candidate v2 | 20/20 passed (100%) |
| HR Policy Assistant | v1 | 16/20 passed (80%) |

The runs completed, but the evaluation environment used stale or empty local FAISS/upload roots. Later corrected-root same-suite comparison runs were interrupted and marked incomplete, so they do not provide replacement scores. These historical results expose substantial answer-quality and citation gaps; they are not evidence that either demonstration is ready for operational use. See [PROJECT_PROGRESS.md](PROJECT_PROGRESS.md) for timing and verification details.

## Limitations and future work

- FAISS is the active vector store. The pgvector Python package is declared, but the PostgreSQL `vector` extension was not available in the existing development database; no pgvector migration or backfill has been verified.
- The existing `forgai` database has not been brought under Alembic. Do not run migrations or stamp it without a backup, disposable-clone rehearsal, and reviewed adoption plan.
- Evaluation results show that answer quality and citation accuracy need further work. Model-generated semantic judgments can vary and should be inspected alongside deterministic checks and case evidence.
- Ollama inference speed depends on the local model and hardware. Long-running evaluation and optimization jobs use in-process background tasks and are not restart-durable.
- No authentication layer was found in the current API. Treat the local application as a development system; public deployment needs an access-control and operational-security review.
- Full 20-case live evaluations for both sample corpora have not been verified as successful end-to-end demonstrations.
- No license has been added. All rights are reserved unless a license is added by the project owner.

## License

No license file is present. The project is not currently released under an open-source license.

## Project documentation

- [Project architecture](PROJECT_ARCHITECTURE.md)
- [API quick reference](API_DOCUMENTATION.md)
- [Demo guide](DEMO_GUIDE.md)
- [Database migration adoption plan](DATABASE_MIGRATION_ADOPTION_PLAN.md)
- [Implementation progress](PROJECT_PROGRESS.md)
- [Current status audit](PROJECT_STATUS_AUDIT.md)
- [Developer handover](PROJECT_HANDOVER.md)
