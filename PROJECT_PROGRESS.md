# ForgeAI Implementation Progress

Updated: 2026-11-29

## Evaluation speed implementation update — 2026-11-29

This section supersedes the earlier statements below that the two live demonstration evaluations had not yet been run.

### Changes

- Evaluation cases now run with configurable bounded concurrency (`EVALUATION_CASE_CONCURRENCY`, default 2); Ollama chat requests have a separate bounded cap (`OLLAMA_MAX_CONCURRENT_REQUESTS`, default 2).
- Evaluation execution resumes only cases that lack a stored result. Existing `(run_id, case_id)` records are preserved and checked before insert. `POST /evaluations/{run_id}/resume` exposes resumption for failed, partial, or cancelled runs.
- Deterministic runtime, refusal, citation, and permitted-tool failures stop before an unnecessary LLM judge call. These cases remain failures; semantic judging still gates every potential pass. Scoring thresholds and saved evaluation cases were not changed.
- Added per-case duration and Ollama logical-call counts, run duration/call aggregates, exact normalized-query retrieval reuse scoped to one evaluation run, configurable Ollama timeout (existing 120-second default), and one retry for connection establishment failures only. Read timeouts are not retried.
- The interrupted procurement candidate run was resumed on the same run ID. Its six prior result rows were preserved; only the remaining fourteen were executed. Agent v1 remains current and the optimizer iteration remains cancelled.

### Actual live evaluation results

| Run | Result | Runtime measurements |
|---|---|---|
| Ship-Spare interrupted candidate `cea051c5aff6433b92c2b1d6ce6a34d6` | Completed 20/20; 11 passed, 9 failed (55%). Existing six rows retained; 14 cases processed on resume. | 977,570 ms summed case time. 26 Ollama calls measured for 14 resumed cases; total call count is unknown because the original six predate instrumentation. The 1,906,104 ms first-start-to-completion interval includes time stopped between attempts and is not active runtime. |
| HR current-v1 run `1b4cb07335494b699009bcf326f19eda` | Completed 20/20; 4 passed, 16 failed (20%). | 418,328 ms wall time; 833,362 ms summed case time; 37 Ollama calls across 20 cases; 15 deterministic failures did not need an LLM judge and 5 semantic judge calls completed. |

The procurement and HR results above are the last completed runs recorded in the database. A later corrected-root same-suite quality comparison was interrupted by the user: procurement v2 stopped at 17/20 and its candidate v3 stopped at 16/20. Their completed case rows were preserved; both runs are marked failed/incomplete and have no pass rate. They are not evaluations and must not be compared as completed scores. Candidate agent v3 definitions were retained as non-current versions; agent v1 remains current for each demonstration. The HR v1/v3 comparison requests had been queued when work stopped; they were not run as completed evaluations.

For context, a prior HR run on the same current agent version and suite (`6b3e4c2ec7e54eb9afe150d0d3a0c12b`) took 1,123,802 ms wall time and passed 10/20 (50%). The new run was 62.8% shorter by wall time. Scores vary between model runs; the new measured pass rate is 20%, so this is a speed result, not evidence of improved answer quality. The procurement candidate is version 2; its 55% result must not be compared as a same-version quality regression against the older v1 procurement run.

### Verification and limits

- `python -m compileall -q app` and targeted imports passed after the code changes.
- Both live evaluation workflows actually executed against `forgeai_test_codex_20261129`; all 20 results were verified in PostgreSQL for each run. No migrations were run, and `forgai` was not accessed for these writes.
- Backend pytest was not run during this speed task because the test fixture can truncate its approved database, which now contains the live evaluation artifacts. No frontend files changed and no frontend build was rerun.
- Evaluation pass rates are low (55% candidate procurement; 20% HR). Review the persisted per-case failures before treating either sample agent as production-ready.

## Milestone status

| Milestone | Scope | Status | Evidence / limit |
|---|---|---|---|
| 1 | Safe database/test baseline | COMPLETE | Explicit disposable PostgreSQL opt-in; unsafe target guard; regression suite run without using `forgai`. |
| 2 | Groundability, schemas/models, agent generator | IMPLEMENTED | Validated generation, allowlisted tools, warning acknowledgement, immutable versions; tests stub model calls. |
| 3 | Tool registry and generic runtime | IMPLEMENTED | Safe calculator/CSV/knowledge tools, citations/refusals, conversation persistence and chat UI; Ollama adapter reachable, end-to-end agent chat not yet run against demo data. |
| 4 | Evaluation generation and judge | IMPLEMENTED | Minimum 20 unique suite cases, runtime execution, deterministic checks plus labeled LLM estimate; tests cover persistence and honesty. |
| 5 | Critic–optimizer | IMPLEMENTED | Hard maximum of three iterations, persisted candidates/comparisons, regression rejection; targeted tests cover cap and score comparisons. |
| 6 | Reporting and frontend | IMPLEMENTED | Persisted report endpoints and JSON/PDF exports; API-backed dashboard, evaluations, optimization, reports, settings, agent edit/chat and KB search/reindex. |
| 7 | Demonstrations | PARTIAL | Labeled HR/supplier PDFs and parts CSV supplied with workflow guide. Full 20+ case evaluations for both corpora have not been run and are not claimed. |
| 8 | Validation and documentation | PARTIAL | README, architecture, API, demo and handover docs; latest backend suite and frontend build verified below. Live demo execution and existing DB adoption remain outstanding. |

## Verification performed

- Initial safe baseline: 26 backend tests passed (76.16s); frontend typecheck/build passed.
- Later full backend run before reports: 36 tests passed. Evaluation generation/run tests: 3 passed. Optimizer tests: 3 passed.
- Latest backend suite before this release audit: **47 passed** (run only against the explicitly approved disposable `forgeai_test_codex_20261129` database). Release verification then ran the full suite on `forgeai_test_quality_20261129`: **56 passed** after updating three stale test fixtures/assertions to match current service contracts; no runtime behavior or evaluation criteria changed.
- Frontend `npm run typecheck`: passed. `npm run build`: passed after current UI changes.
- `python -m compileall -q app tests`: passed. `alembic check` on the disposable migration database reported no new upgrade operations.
- Ollama adapter tests verify timeouts are converted to safe errors and structured-generation calls request constrained JSON mode. Groundability now sends compact evidence snippets to the assessor.
- Chat polish: greetings receive a generic, non-refusal welcome; broad questions are instructed to answer supported portions with a sample/unofficial caveat; citation fallback now attaches only the top retrieved source and removes duplicate source footers. The refusal icon is hidden from copied/accessibility text. Runtime regression suite: 7 passed; frontend typecheck/build and Python compilation passed after these changes.
- Latest scratch migration database `forgeai_migrate_codex_20261129`: migration chain upgraded through `1e2ecb5d419c`; `alembic check` reported no new upgrade operations.
- Read-only development database verification: PostgreSQL reachable; database is `forgai`; `alembic_version` absent; `vector` extension absent. No changes were made to that database.
- Ollama status: reachable; configured `llama3.2:3b` reported installed.
- Live HR sample attempt: all three sample PDFs indexed in a disposable test environment. The generated specification included a broad "Handbook topics" answer requirement; semantic groundability marked it unsupported and correctly blocked generation. A reviewer refinement was attempted, but Ollama timed out before re-assessment. The reviewed-spec editor and safe timeout handling address this recovery path. No live sample evaluation scores were produced.

## Database safety

`backend/app/main.py` does not create tables on startup. Schema changes use Alembic. Do not run migration/stamp/extension operations against the untracked existing `forgai` database. Rehearse adoption on a disposable clone and review a baseline/adoption plan first. FAISS remains active; pgvector is not enabled.

The test fixture refuses to run without `FORGEAI_TEST_DATABASE_URL` and `FORGEAI_ALLOW_TEST_DB_RESET=YES`, and requires a PostgreSQL database named `forgeai_test_<unique_suffix>`. It never provisions a database itself.

## Immediate remaining work

1. Rehearse complete HR and Ship-Spare intake → grounding → generation → 20+ case evaluation → optimization → chat workflows on a separately approved disposable demonstration database. The live attempt used the previous unconstrained JSON path; inference exceeded the 120-second request timeout during grounding. Constrained JSON and compact evidence were added afterward but have not yet been exercised live. Model output and latency remain environment-dependent.
2. Review `DATABASE_MIGRATION_ADOPTION_PLAN.md` and rehearse against a restored disposable clone before applying schema changes to `forgai`.
3. Consider replacing in-process `BackgroundTasks` with a durable job runner if deployments need restart-safe evaluation/optimization.
