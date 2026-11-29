# ForgeAI API Quick Reference

Base path: `/api`. Interactive OpenAPI is served at `/docs` by FastAPI.

## Health and runtime

- `GET /health`
- `GET /ollama/status`
- `GET /ollama/models`
- `GET /dashboard/summary`
- `GET /dashboard/activity?limit=10`

## Knowledge and intake

- `GET|POST /knowledge`
- `GET|DELETE /knowledge/{kb_id}`
- `GET /knowledge/{kb_id}/search?q=...&k=5`
- `GET|POST /documents` (POST upload uses multipart `file` and optional `knowledge_base_id`)
- `POST /documents/{document_id}/reindex`
- `POST /requirements` with `{brief, knowledge_base_id?}`
- `POST /requirements/{id}/generate-questions`
- `POST /requirements/{id}/answer-questions`
- `POST /requirements/{id}/preview`
- `PUT /requirements/{id}/spec` (save a reviewed, validated specification; clears prior groundability)
- `POST /requirements/{id}/groundability`

## Agents and chat

- `POST /agents/generate` with `{requirement_id, allow_warnings}`
- `GET /agents`, `GET /agents/{id}`, `PUT /agents/{id}`, `DELETE /agents/{id}` (archive)
- `GET /agents/{id}/versions`
- `POST /agents/{id}/chat` with `{message, conversation_id?}`
- `GET /agents/{id}/conversations`, `GET /conversations/{id}`
- `GET /tools`

## Evaluation, optimization and reports

- `POST /agents/{id}/evaluations/generate` (creates a suite of at least 20 unique cases)
- `GET /agents/{id}/evaluation-suites`, `GET /evaluation-suites/{suite_id}`
- `POST /agents/{id}/evaluations/run` with `{suite_id}`; returns `202` and a persisted run id
- `POST /evaluations/{run_id}/resume`; resumes only cases without a persisted result on an interrupted run
- `GET /agents/{id}/evaluations`, `GET /evaluations/{run_id}`
- `POST /agents/{id}/optimize` with `{suite_id, max_iterations: 1..3}`
- `GET /agents/{id}/optimization-history`, `GET /optimization-runs/{run_id}`
- `GET /reports`, `GET /reports/{run_id}`
- `GET /reports/{run_id}/export?format=json|pdf`

Evaluation scores include deterministic and model-estimated dimensions; inspect each result's `deterministic_checks`, `judge_assessment`, `dimension_scores`, citations and failure explanation. Report pass rates are calculated from persisted completed cases.
