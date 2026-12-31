"""The levels go: they are laid out in an app of their own, Smidja Level (ADR 0016).

Before ``levels`` is dropped, every level saved in this catalog is written into one JSON file beside
the database, ``levels-kept.json``: the name of its area and every column of its row, ``doc`` as the
JSON it holds. Nothing is written when no level was saved, and no file is ever written over: when
one of that name is there with something else in it, the next free name is taken
(``levels-kept-2.json``). An upgrade cut off after the file was written finds it again and drops the
table without another.

The downgrade makes the table again, empty: the levels stay in the file.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-31

"""

from __future__ import annotations

import json
from collections.abc import Iterator, Sequence
from pathlib import Path

import sqlalchemy as sa
from alembic import op

from workbench_fs import write_atomic

# revision identifiers, used by Alembic.
revision: str = "0008"
down_revision: str | Sequence[str] | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KEPT = "levels-kept"


def _document(text: object) -> object:
    """A level's document as the JSON it is; one that cannot be read, as its text."""
    try:
        return json.loads(str(text or "{}"))
    except ValueError:
        return text


def _saved() -> list[dict[str, object]]:
    """Every saved level: its area's name, then its row."""
    rows = op.get_bind().execute(
        sa.text(
            "SELECT areas.name AS area, levels.* FROM levels "
            "LEFT JOIN areas ON areas.id = levels.area_id ORDER BY areas.name, levels.id"
        )
    )
    return [{**row, "doc": _document(row["doc"])} for row in rows.mappings()]


def _names(folder: Path) -> Iterator[Path]:
    """``levels-kept.json``, then ``levels-kept-2.json`` and on."""
    yield folder / f"{KEPT}.json"
    number = 2
    while True:
        yield folder / f"{KEPT}-{number}.json"
        number += 1


def _holds(file: Path, text: str) -> bool:
    return file.is_file() and file.read_bytes() == text.encode("utf-8")


def _keep(levels: list[dict[str, object]], folder: Path) -> None:
    """Write ``levels`` into the first name that is free, unless a file there holds just them."""
    text = json.dumps({"levels": levels}, indent=2, ensure_ascii=False) + "\n"
    for file in _names(folder):
        if _holds(file, text):
            return
        if not file.exists():
            write_atomic(file, text)
            return


def upgrade() -> None:
    database = op.get_bind().engine.url.database
    if database and database != ":memory:" and (levels := _saved()):
        _keep(levels, Path(database).parent)
    op.drop_table("levels")


def downgrade() -> None:
    op.create_table(
        "levels",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("area_id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("w", sa.Integer(), nullable=False),
        sa.Column("h", sa.Integer(), nullable=False),
        sa.Column("view_w", sa.Integer(), nullable=False),
        sa.Column("view_h", sa.Integer(), nullable=False),
        sa.Column("tile", sa.Integer(), nullable=False),
        sa.Column("actor_h", sa.Integer(), nullable=False),
        sa.Column("doc", sa.Text(), nullable=False),
        sa.Column("created", sa.VARCHAR(length=20), nullable=False),
        sa.Column("updated", sa.VARCHAR(length=20), nullable=False),
        sa.ForeignKeyConstraint(
            ["area_id"], ["areas.id"], name=op.f("fk_levels_area_id_areas"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_levels")),
        sa.UniqueConstraint("area_id", name="uq_levels_area_id"),
    )
