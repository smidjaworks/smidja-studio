"""Housekeeping for the app's SQLite files (the catalogs and the audit trail).

SQLite keeps the pages a delete frees inside the file, and plans its queries from statistics only
``ANALYZE`` writes. Neither happens by itself, so a file is tidied when it is opened (no other
connection is using it then): compacted when a fifth or more of it is free pages, and its
statistics gathered when it has none. When it is let go, ``PRAGMA optimize`` refreshes the
statistics the connection's queries showed were stale.

All of it is optional: a file that cannot be tidied (a full disk, a locked file) is used as it is.
"""

from __future__ import annotations

from sqlalchemy import Engine, exc

# Compact a file once this share of its pages is free, and not before it is this many pages (a
# megabyte at SQLite's 4 KiB page): rebuilding a small file gains nothing.
FREE_SHARE = 0.2
MIN_PAGES = 256
# Rows ANALYZE reads of each index: enough for the planner, quick on a large table.
ANALYSIS_LIMIT = 400


def on_open(engine: Engine) -> None:
    """Compact the file if much of it is free, and gather statistics if it has none."""
    try:
        with engine.connect() as connection:
            raw = connection.execution_options(isolation_level="AUTOCOMMIT")
            pages = int(raw.exec_driver_sql("PRAGMA page_count").scalar() or 0)
            free = int(raw.exec_driver_sql("PRAGMA freelist_count").scalar() or 0)
            if pages >= MIN_PAGES and free >= pages * FREE_SHARE:
                raw.exec_driver_sql("VACUUM")
            analysed = raw.exec_driver_sql(
                "SELECT 1 FROM sqlite_master WHERE name = 'sqlite_stat1'"
            ).first()
            if analysed is None:
                raw.exec_driver_sql(f"PRAGMA analysis_limit = {ANALYSIS_LIMIT}")
                raw.exec_driver_sql("ANALYZE")
    except exc.DBAPIError:
        pass


def on_close(engine: Engine) -> None:
    """Refresh the statistics the connection's queries found stale, before letting go."""
    try:
        with engine.connect() as connection:
            raw = connection.execution_options(isolation_level="AUTOCOMMIT")
            raw.exec_driver_sql(f"PRAGMA analysis_limit = {ANALYSIS_LIMIT}")
            raw.exec_driver_sql("PRAGMA optimize")
    except exc.DBAPIError:
        pass
