"""Alembic's environment for the catalog.

Two ways in. The app passes a live connection (``config.attributes["connection"]``,
see ``db.database.upgrade``) so a project's catalog is migrated when it is opened.
The command line, for writing a new revision, takes the file from ``-x url=...`` or
``DATABASE_URL``:

    DATABASE_URL=sqlite:///scratch.db alembic -c src/asset_workbench/catalog/alembic.ini upgrade head
    DATABASE_URL=sqlite:///scratch.db alembic -c src/asset_workbench/catalog/alembic.ini revision --autogenerate -m "what changed"
"""

import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from asset_workbench.catalog import db  # noqa: F401  (registers every entity on the metadata)
from sqlmodel import SQLModel

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = SQLModel.metadata


def _url() -> str:
    given = context.get_x_argument(as_dictionary=True).get("url") or os.environ.get(
        "DATABASE_URL"
    )
    return given or config.get_main_option("sqlalchemy.url")


def run_migrations_offline() -> None:
    context.configure(
        url=_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    # SQLite cannot ALTER most things, so every change is a batch (a table rebuild).
    options = {"target_metadata": target_metadata, "render_as_batch": True}
    connection = config.attributes.get("connection")
    if connection is not None:
        context.configure(connection=connection, **options)
        with context.begin_transaction():
            context.run_migrations()
        return
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = _url()
    connectable = engine_from_config(
        section, prefix="sqlalchemy.", poolclass=pool.NullPool
    )
    with connectable.connect() as live:
        context.configure(connection=live, **options)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
