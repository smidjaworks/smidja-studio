"""Alembic's environment for the catalog.

Two ways in. The app passes a live connection (``config.attributes["connection"]``,
see ``sqlite_upgrade.to_head``) so the catalog's file is migrated when it is opened.
Writing a new revision (``task workbench:revision MSG="what changed"``, which runs
``scripts/new-revision.py``) and the command line take the file from ``-x url=...`` or
``DATABASE_URL``.
"""

import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool
from sqlmodel import SQLModel

from asset_workbench.catalog import db  # noqa: F401  (registers every entity on the metadata)
from asset_workbench.catalog.db import words

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = SQLModel.metadata


def _described(
    _object: object, name: str | None, type_: str, _reflected: bool, _compared: object
) -> bool:
    """Whether an entity describes it: the word index's tables are written by hand."""
    return type_ != "table" or not words.is_index_table(name)


def _url() -> str:
    given = context.get_x_argument(as_dictionary=True).get("url") or os.environ.get("DATABASE_URL")
    return given or config.get_main_option("sqlalchemy.url")


def run_migrations_offline() -> None:
    context.configure(
        url=_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
        include_object=_described,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    # SQLite cannot ALTER most things, so every change is a batch (a table rebuild).
    options = {
        "target_metadata": target_metadata,
        "render_as_batch": True,
        "include_object": _described,
    }
    connection = config.attributes.get("connection")
    if connection is not None:
        context.configure(connection=connection, **options)
        with context.begin_transaction():
            context.run_migrations()
        return
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = _url()
    connectable = engine_from_config(section, prefix="sqlalchemy.", poolclass=pool.NullPool)
    with connectable.connect() as live:
        context.configure(connection=live, **options)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
