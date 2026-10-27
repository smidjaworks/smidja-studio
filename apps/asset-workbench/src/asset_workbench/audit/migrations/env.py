"""Alembic's environment for the audit file (``audit.sqlite3``), apart from the catalog's.

The app passes a live connection (``config.attributes["connection"]``, see ``audit.store``).
For writing a new revision from the command line:

    DATABASE_URL=sqlite:///scratch.db alembic -c src/asset_workbench/audit/alembic.ini revision --autogenerate -m "what changed"
"""

import os

from alembic import context
from sqlalchemy import engine_from_config, pool

from asset_workbench.audit.schema import metadata

config = context.config
target_metadata = metadata
OPTIONS = {
    "target_metadata": target_metadata,
    "render_as_batch": True,
    "version_table": "audit_version",
}


def _url() -> str:
    given = context.get_x_argument(as_dictionary=True).get("url") or os.environ.get("DATABASE_URL")
    return given or config.get_main_option("sqlalchemy.url")


def run_migrations_online() -> None:
    connection = config.attributes.get("connection")
    if connection is not None:
        context.configure(connection=connection, **OPTIONS)
        with context.begin_transaction():
            context.run_migrations()
        return
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = _url()
    connectable = engine_from_config(section, prefix="sqlalchemy.", poolclass=pool.NullPool)
    with connectable.connect() as live:
        context.configure(connection=live, **OPTIONS)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    context.configure(url=_url(), literal_binds=True, **OPTIONS)
    with context.begin_transaction():
        context.run_migrations()
else:
    run_migrations_online()
