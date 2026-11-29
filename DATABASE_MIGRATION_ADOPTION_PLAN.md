# Existing PostgreSQL Database Migration Adoption Plan

## Current verified baseline

- Existing development database: `forgai`.
- Read-only inspection found it reachable, without an `alembic_version` table, and without the PostgreSQL `vector` extension.
- The initial schema migration is `c865154e74c5_initial_schema.py`. The current migration chain head is `1e2ecb5d419c`.
- The complete chain, including the audit event migration, upgraded cleanly and passed `alembic check` on the separately provisioned disposable `forgeai_migrate_codex_20261129` database.
- Application startup no longer calls `metadata.create_all`; schema changes must be migration-controlled. FAISS remains active.

## Adoption steps (do not execute on `forgai` yet)

1. **Freeze and capture a recoverable backup.** Use PostgreSQL administration tools to create and verify a full backup of `forgai`. Record PostgreSQL version, database size, table row counts, indexes, constraints, extensions, and current application version. Keep the backup outside the live database host where practical.
2. **Restore a disposable clone.** Restore the backup into a uniquely named database matching the test guard convention, for example `forgeai_test_adoption_<date>`. Confirm the clone's current database name before any schema write. Never use `forgai` as a test target.
3. **Inventory schema drift.** Compare the clone's tables, column types/nullability/defaults, primary/foreign keys, indexes, constraints, JSONB fields and Alembic baseline against `c865154e74c5`. Compare row counts and sample referential integrity. Preserve the original records; do not truncate or rebuild the clone as a shortcut.
4. **Choose baseline reconciliation only after evidence.** If the clone schema exactly matches the initial migration, rehearse stamping **the clone only** to `c865154e74c5`, then upgrade it through the reviewed later migrations. If it differs, do not stamp it. Produce a reconciliation migration or a reviewed data-preserving baseline migration that explicitly accounts for each difference, and rehearse from a fresh clone.
5. **Validate the upgraded clone.** Run Alembic `check`, existing application tests against a separately approved disposable test DB, row-count and foreign-key checks, upload/search/retrieval smoke tests, agent/version/history queries, and backup restore verification. Verify old FAISS references still resolve; retain FAISS artifacts and backups.
6. **Review and approve a production change window.** Present the exact migration SQL/diff, lock and duration estimate, backup identifier, validation output, rollback/restore procedure, and any data repair to the database owner. Apply only the reviewed change to `forgai` with a fresh backup and monitoring. If validation fails, stop and restore the backup rather than improvising stamps or destructive DDL.

## pgvector is a separate change

The current database server did not report the `vector` extension. Do not enable or assume it. First install a PostgreSQL-version-compatible extension through the database administrator, verify it on a disposable instance, design a 384-dimensional cosine column/backfill/index migration, and test dual-read/rebuild parity while FAISS remains available. Only plan a cutover after counts, retrieval quality and rollback are validated.

## Stop conditions

Stop before any live write if the schema differs from the reviewed plan, a backup cannot be restored, migration locks exceed the agreed window, records fail integrity checks, or pgvector is unavailable for a vector-specific migration. Do not drop/recreate the live database or use `alembic stamp head` as a shortcut.
