"""Alembic environment.

Wires Alembic to the application's SQLAlchemy ``Base`` metadata and resolves the
database URL from the application configuration (``app.core.config.settings``),
so migrations always target the same database the app uses.

The URL can be overridden for one-off commands (e.g. autogenerate against a
scratch database) with the ``ALEMBIC_DATABASE_URL`` environment variable. This
keeps credentials out of ``alembic.ini`` and out of version control.
"""

from __future__ import annotations

import os
import sys
from logging.config import fileConfig
from pathlib import Path

from sqlalchemy import engine_from_config, pool

from alembic import context

# Make the ``app`` package importable when Alembic runs from ``backend/``.
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings  # noqa: E402
from app.database.session import Base  # noqa: E402

# Import models so every table is registered on ``Base.metadata``.
from app.models import agent as _agent_models  # noqa: E402,F401
from app.models import document as _document_models  # noqa: E402,F401
from app.models import requirement as _requirement_models  # noqa: E402,F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _database_url() -> str:
    """Resolve the target database URL (explicit override wins)."""
    return (
        os.environ.get("ALEMBIC_DATABASE_URL")
        or os.environ.get("DATABASE_URL")
        or settings.sqlalchemy_database_uri
    )


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode (emit SQL without a DB connection)."""
    context.configure(
        url=_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode (with a DB connection)."""
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = _database_url()

    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
