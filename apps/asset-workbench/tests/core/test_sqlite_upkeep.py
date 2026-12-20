"""The SQLite files are compacted and analysed as they are opened, and optimised as they are let go."""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine

from asset_workbench import sqlite_upkeep


@pytest.fixture
def engine(tmp_path):
    made = create_engine(f"sqlite:///{tmp_path / 'f.sqlite3'}")
    with made.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT)")
        connection.exec_driver_sql("CREATE INDEX ix_notes_body ON notes (body)")
    yield made
    made.dispose()


def _fill(engine, rows: int) -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < ?) "
            "INSERT INTO notes (body) SELECT printf('%0500d', i) FROM n",
            (rows,),
        )


def _pages(engine) -> tuple[int, int]:
    with engine.connect() as connection:
        pages = connection.exec_driver_sql("PRAGMA page_count").scalar()
        free = connection.exec_driver_sql("PRAGMA freelist_count").scalar()
    return int(pages or 0), int(free or 0)


def test_a_file_mostly_free_pages_is_compacted_when_opened(engine):
    _fill(engine, 4000)
    with engine.begin() as connection:
        connection.exec_driver_sql("DELETE FROM notes WHERE id > 1000")
    pages, free = _pages(engine)
    assert free >= pages * sqlite_upkeep.FREE_SHARE

    sqlite_upkeep.on_open(engine)

    assert _pages(engine)[1] == 0
    assert _pages(engine)[0] < pages


def test_a_small_file_is_left_as_it_is(engine):
    _fill(engine, 40)
    with engine.begin() as connection:
        connection.exec_driver_sql("DELETE FROM notes WHERE id > 10")
    before = _pages(engine)
    assert before[1] > 0 and before[0] < sqlite_upkeep.MIN_PAGES

    sqlite_upkeep.on_open(engine)

    # Not rebuilt: as many pages as before (the statistics ANALYZE writes may take a free one).
    assert _pages(engine)[0] >= before[0]


def test_statistics_are_gathered_once_and_optimised_on_close(engine):
    _fill(engine, 100)

    sqlite_upkeep.on_open(engine)
    sqlite_upkeep.on_close(engine)

    with engine.connect() as connection:
        rows = connection.exec_driver_sql("SELECT tbl FROM sqlite_stat1").scalars().all()
    assert "notes" in rows
