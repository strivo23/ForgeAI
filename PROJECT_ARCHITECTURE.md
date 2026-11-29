# ForgeAI Architecture

## Layers

- **Frontend:** React, TypeScript, Vite, Tailwind and Axios. Feature pages call the API client; the shared layout provides navigation.
- **API:** FastAPI routers validate requests/responses and map expected failures to HTTP status codes.
- **Application/pipeline:** Requirement intake, groundability, agent generation, evaluation generation/judging and optimization are independently testable modules.
- **Domain/persistence:** SQLAlchemy models retain knowledge bases, requirements, agents and immutable versions, tools, conversations/messages/executions, evaluation suites/cases/runs/results, optimization runs/iterations, and audit events.
- **Infrastructure:** PostgreSQL repositories via SQLAlchemy, Ollama adapter, Sentence Transformers embeddings, FAISS store and local document storage.

## Runtime workflow

1. Intake stores a brief, ordered questions/answers and validated specification.
2. Groundability retrieves evidence, asks the model to assess semantic support, and retains real document/chunk IDs. Similarity alone does not declare support. `BLOCK` prevents generation; `WARN` requires acknowledgement.
3. Agent generation accepts only validated declarative JSON and registered tool names. It does not execute generated source code. Each edit creates a new immutable version.
4. Chat pins a conversation to a version; retrieves context; treats document text as untrusted; validates tool names/arguments and timeouts; then validates citations against stored rows.
5. Evaluation generation creates at least 20 unique cases. Evaluation runs execute against the generic runner and combine deterministic checks with a separately identified LLM judge estimate.
6. Optimization preserves candidate versions and evaluates changes against the suite. The database/API constrain the loop to at most three iterations, accepting only measured improvement.
7. Reports derive from persisted evaluation results and provide JSON/PDF exports.

## Storage decisions

PostgreSQL stores application records and JSONB configuration/history. FAISS remains the active vector store behind the existing retrieval implementation. `chunks` contain text and document relationships; vector embeddings are stored in local FAISS artifacts. The pgvector Python dependency does not mean the PostgreSQL extension is installed or active.

Alembic owns schema changes. The FastAPI startup path deliberately does not call `create_all`; new installations must migrate first. The existing `forgai` database is untracked by Alembic and was not migrated. Rehearse an adoption plan on a disposable clone before adoption.

## Long-running workflows and limits

Evaluation and optimization use FastAPI in-process background tasks, with process-local locks/concurrency guards. This is suitable for local development, not durable distributed job processing; process restarts can interrupt queued work. A persistent queue is a future scaling decision. Tool execution uses a fixed registry and does not permit shell/Python generation or arbitrary URL access.
