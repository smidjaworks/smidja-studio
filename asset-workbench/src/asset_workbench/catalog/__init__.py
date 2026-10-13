"""The catalog: what characters, animations, backgrounds and assets a game needs, and
which of them exist.

``db/`` holds the SQLModel entities and the engine, ``migrations/`` the Alembic
revisions that run when a project's catalog file is opened, ``repository/`` the reads
and writes, and ``coverage`` the pure arithmetic over a loaded catalog (what is
required, what is missing). ``services/catalog_service.py`` puts them behind the
routes.
"""
