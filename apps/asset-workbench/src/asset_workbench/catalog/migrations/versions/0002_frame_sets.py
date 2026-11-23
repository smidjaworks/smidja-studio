"""Frame sets are catalog rows; links name a set by id (ADR 0007).

Creates ``frame_sets`` and the id (and optional version) columns of every frame-set link: a
slot's, a scene's, a background's and an asset's ``source_set``/``source_version``, a portrait's
``portrait_set``/``portrait_version`` and a gallery picture's ``set_id``/``version``.

Then, for a game's own catalog (a file in a game's ``.asset-workbench/``), it reads what is on
disk once: every ``frames/<set>/frameset.json`` of the game (a picture-edit working set is
skipped) and every footage folder of its ``sources.json`` become rows; what each set was made from
(its manifest's ``source.set``) becomes ``made_from_set``; its character is guessed once, as the
app guessed it before (the character with most slots linking it, a portrait counting one; a set
made from one takes its source's). The links that name one of these sets by name and by the
game's folder (a footage set: by its folder) are given its id, as are the library sheets and
animations whose provenance names it, and the set's item in the history. A link that matches
nothing keeps its old values; it shows as missing.

The code here is frozen with the revision: it does not call the app, whose ways of reading sets
will move on.

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-23

"""

from __future__ import annotations

import json
import os
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import NotRequired, TypedDict, cast

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Every frame-set link: its table and the prefix of its columns (kind, ref, project, set, version).
LINKS = (
    ("animations", "source"),
    ("assets", "source"),
    ("backgrounds", "source"),
    ("scenes", "source"),
    ("characters", "portrait"),
)
# A gallery picture's link columns have no prefix.
REFS = "character_refs"
STAGING = (".building", ".replaced", ".extracting", ".removing")


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _stamp(value: object) -> str:
    """A manifest's ISO time as the catalog's ``...Z`` stamp; now when it cannot be read."""
    try:
        when = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return _now()
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    return when.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _norm(path: object) -> str:
    try:
        return os.path.normcase(str(Path(str(path)).resolve()))
    except (OSError, ValueError):
        return os.path.normcase(str(path))


def _read_json(file: Path) -> object:
    try:
        return json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _relative(folder: Path, root: Path) -> str:
    """``folder`` from ``root`` with forward slashes when it is inside it, else as it is."""
    try:
        return (
            Path(os.path.relpath(folder, root)).as_posix() if _inside(folder, root) else str(folder)
        )
    except ValueError:  # another drive
        return str(folder)


def _inside(folder: Path, root: Path) -> bool:
    a, b = _norm(folder), _norm(root)
    return a == b or a.startswith(b.rstrip(os.sep) + os.sep)


def _game_root() -> Path | None:
    """The game's work root when this file is a game's catalog (``<root>/.asset-workbench/``)."""
    database = op.get_bind().engine.url.database
    if not database:
        return None
    path = Path(database)
    return path.parent.parent if path.parent.name == ".asset-workbench" else None


def _schema() -> None:
    op.create_table(
        "frame_sets",
        sa.Column("id", sa.VARCHAR(length=8), nullable=False),
        sa.Column("name", sa.VARCHAR(length=64), nullable=False),
        sa.Column("folder", sa.VARCHAR(length=1024), nullable=False),
        sa.Column("footage", sa.VARCHAR(length=64), nullable=True),
        sa.Column("character_id", sa.VARCHAR(length=8), nullable=True),
        sa.Column("made_from_set", sa.VARCHAR(length=8), nullable=True),
        sa.Column("made_from_version", sa.Integer(), nullable=True),
        sa.Column("made_how", sa.VARCHAR(length=32), nullable=False),
        sa.Column("source_clip_id", sa.VARCHAR(length=40), nullable=True),
        sa.Column("source_render_id", sa.VARCHAR(length=40), nullable=True),
        sa.Column("removed_at", sa.VARCHAR(length=20), nullable=True),
        sa.Column("created", sa.VARCHAR(length=20), nullable=False),
        sa.ForeignKeyConstraint(
            ["character_id"],
            ["characters.id"],
            name=op.f("fk_frame_sets_character_id_characters"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["made_from_set"],
            ["frame_sets.id"],
            name=op.f("fk_frame_sets_made_from_set_frame_sets"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_frame_sets")),
    )
    with op.batch_alter_table("frame_sets", schema=None) as batch_op:
        batch_op.create_index("ix_frame_sets_character_id", ["character_id"], unique=False)
        batch_op.create_index("ix_frame_sets_made_from_set", ["made_from_set"], unique=False)
        batch_op.create_index(
            "ux_frame_sets_live_name",
            ["name"],
            unique=True,
            sqlite_where=sa.text("removed_at IS NULL"),
        )
    for table, prefix in LINKS:
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.add_column(sa.Column(f"{prefix}_set", sa.VARCHAR(length=8), nullable=True))
            batch_op.add_column(sa.Column(f"{prefix}_version", sa.Integer(), nullable=True))
    with op.batch_alter_table(REFS, schema=None) as batch_op:
        batch_op.add_column(sa.Column("set_id", sa.VARCHAR(length=8), nullable=True))
        batch_op.add_column(sa.Column("version", sa.Integer(), nullable=True))


# ---- reading the game's sets ------------------------------------------------------------


class _Set(TypedDict):
    """A set found on disk, as its row is inserted."""

    id: str
    name: str
    folder: str
    footage: str | None
    made_how: str
    source_render_id: str | None
    created: str | None
    path: Path
    # The name of the set it was made from, read and replaced by that set's id.
    made_from: NotRequired[str | None]
    made_from_set: NotRequired[str | None]


def _object(value: object) -> dict[str, object]:
    return cast("dict[str, object]", value) if isinstance(value, dict) else {}


def _built_sets(root: Path) -> list[_Set]:
    """The sets built in the game: one per ``frames/<name>/frameset.json``, a working set of a
    picture's edit left out."""
    frames = root / "frames"
    if not frames.is_dir():
        return []
    found: list[_Set] = []
    for folder in sorted(frames.iterdir()):
        if not folder.is_dir() or folder.suffix in STAGING:
            continue
        held = _read_json(folder / "frameset.json")
        if not isinstance(held, dict):
            continue
        source = _object(_object(held).get("source"))
        if source.get("kind") == "picture":
            continue
        found.append(
            {
                "id": uuid.uuid4().hex[:8],
                "name": folder.name,
                "folder": f"frames/{folder.name}",
                "footage": None,
                "made_how": str(source.get("kind") or "renders")[:32],
                "made_from": made_from if isinstance(made_from := source.get("set"), str) else None,
                "source_render_id": str(source["render_id"])[:40]
                if source.get("render_id")
                else None,
                "created": _stamp(_object(held).get("created")),
                "path": folder,
            }
        )
    return found


def _footage_sets(root: Path, taken: set[str]) -> list[_Set]:
    """The footage folders of the game's ``sources.json``, each a set named after its folder,
    unless a set built here has that name (the app showed the built one)."""
    rows = _read_json(root / ".asset-workbench" / "sources.json")
    found: list[_Set] = []
    for each in cast("list[object]", rows) if isinstance(rows, list) else []:
        source = _object(each)
        path = source.get("path")
        if not isinstance(path, str):
            continue
        folder = Path(path)
        if not folder.is_dir() or folder.name in taken or len(folder.name) > 64:
            continue
        taken.add(folder.name)
        found.append(
            {
                "id": uuid.uuid4().hex[:8],
                "name": folder.name,
                "folder": _relative(folder, root),
                "footage": str(source.get("id") or "")[:64],
                "made_how": "footage",
                "made_from": None,
                "source_render_id": None,
                "created": _now(),
                "path": folder,
            }
        )
    return found


# ---- the links -------------------------------------------------------------------------


def _id_for(by_place: dict[tuple[str, str], str], project: object, ref: object) -> str | None:
    if not project or not ref:
        return None
    return by_place.get((_norm(project), str(ref)))


def _link_columns(connection: sa.Connection, by_place: dict[tuple[str, str], str]) -> None:
    for table, prefix in LINKS:
        rows = connection.execute(
            sa.text(
                f"SELECT id, {prefix}_ref, {prefix}_project FROM {table} "
                f"WHERE {prefix}_kind = 'frameset'"
            )
        ).all()
        for row_id, ref, project in rows:
            found = _id_for(by_place, project, ref)
            if found is not None:
                connection.execute(
                    sa.text(f"UPDATE {table} SET {prefix}_set = :set WHERE id = :id"),
                    {"set": found, "id": row_id},
                )
    rows = connection.execute(
        sa.text(f"SELECT id, ref, project FROM {REFS} WHERE kind = 'frameset'")
    ).all()
    for row_id, ref, project in rows:
        found = _id_for(by_place, project, ref)
        if found is not None:
            connection.execute(
                sa.text(f"UPDATE {REFS} SET set_id = :set WHERE id = :id"),
                {"set": found, "id": row_id},
            )


def _library(connection: sa.Connection, by_place: dict[tuple[str, str], str]) -> None:
    """The sheets and animations kept from a set name it by id in their provenance too."""
    rows = connection.execute(
        sa.text("SELECT id, extra FROM library_entries WHERE kind IN ('sheet', 'animation')")
    ).all()
    for row_id, extra in rows:
        held = json.loads(extra) if isinstance(extra, str) else extra
        if not isinstance(held, dict) or not isinstance(held.get("provenance"), dict):
            continue
        provenance = held["provenance"]
        found = _id_for(by_place, provenance.get("project_path"), provenance.get("set"))
        if found is None or provenance.get("set_id") == found:
            continue
        held = {**held, "provenance": {**provenance, "set_id": found}}
        connection.execute(
            sa.text("UPDATE library_entries SET extra = :extra WHERE id = :id"),
            {"extra": json.dumps(held), "id": row_id},
        )


def _lineage(connection: sa.Connection, root: Path, ids: dict[str, str]) -> None:
    """A built set's item in the history is keyed by its id from now on."""
    project = str(root.resolve())
    rows = connection.execute(
        sa.text("SELECT id, project, item_id FROM lineage_items WHERE kind = 'frameset'")
    ).all()
    taken = {(p, i) for _, p, i in rows}
    for row_id, held_project, item_id in rows:
        found = ids.get(item_id)
        if found is None or _norm(held_project) != _norm(project) or (held_project, found) in taken:
            continue
        connection.execute(
            sa.text("UPDATE lineage_items SET item_id = :to WHERE id = :id"),
            {"to": found, "id": row_id},
        )


# ---- whose a set is, guessed once --------------------------------------------------------


def _characters(connection: sa.Connection) -> dict[str, str]:
    """``{set id: character id}``: the character with the most slots linking a set, its
    portrait counting one, as the app guessed it before."""
    counts: dict[str, dict[str, int]] = {}
    for set_id, character_id in connection.execute(
        sa.text(
            "SELECT source_set, character_id FROM animations "
            "WHERE source_set IS NOT NULL AND character_id IS NOT NULL"
        )
    ).all():
        counts.setdefault(set_id, {}).setdefault(character_id, 0)
        counts[set_id][character_id] += 1
    for set_id, character_id in connection.execute(
        sa.text("SELECT portrait_set, id FROM characters WHERE portrait_set IS NOT NULL")
    ).all():
        counts.setdefault(set_id, {}).setdefault(character_id, 0)
        counts[set_id][character_id] += 1
    return {
        set_id: max(by.items(), key=lambda item: (item[1], item[0]))[0]
        for set_id, by in counts.items()
    }


def _inherited(rows: list[_Set], guessed: dict[str, str]) -> dict[str, str]:
    """A set with no character of its own takes the one of the set it was made from."""
    made_from = {r["id"]: r.get("made_from_set") for r in rows}
    found = dict(guessed)
    for row in rows:
        seen: set[str] = set()
        at = row["id"]
        while at not in found and at not in seen:
            source = made_from.get(at)
            if not source:
                break
            seen.add(at)
            at = source
        if at in found:
            found[row["id"]] = found[at]
    return found


# ---- the data step -----------------------------------------------------------------------


def _rows(root: Path) -> list[_Set]:
    built = _built_sets(root)
    rows = built + _footage_sets(root, {r["name"] for r in built})
    ids = {r["name"]: r["id"] for r in built}
    for row in rows:
        row["made_from_set"] = ids.get(row.pop("made_from", None) or "")
        if row["made_from_set"] == row["id"]:
            row["made_from_set"] = None
    return rows


def _data(root: Path) -> None:
    connection = op.get_bind()
    rows = _rows(root)
    if not rows:
        return
    insert = sa.text(
        "INSERT INTO frame_sets (id, name, folder, footage, character_id, made_from_set, "
        "made_from_version, made_how, source_clip_id, source_render_id, removed_at, created) "
        "VALUES (:id, :name, :folder, :footage, NULL, NULL, NULL, :made_how, NULL, "
        ":source_render_id, NULL, :created)"
    )
    for row in rows:
        connection.execute(insert, {k: v for k, v in row.items() if k not in ("path",)})
    for row in rows:
        if made_from := row.get("made_from_set"):
            connection.execute(
                sa.text("UPDATE frame_sets SET made_from_set = :from WHERE id = :id"),
                {"from": made_from, "id": row["id"]},
            )
    game = _norm(root)
    by_place: dict[tuple[str, str], str] = {}
    for row in rows:
        by_place[(game, row["name"])] = row["id"]
        if row["footage"] is not None:
            by_place[(_norm(row["path"]), row["name"])] = row["id"]
    _link_columns(connection, by_place)
    _library(connection, by_place)
    _lineage(connection, root, {r["name"]: r["id"] for r in rows if r["footage"] is None})
    for set_id, character_id in _inherited(rows, _characters(connection)).items():
        connection.execute(
            sa.text("UPDATE frame_sets SET character_id = :c WHERE id = :id"),
            {"c": character_id, "id": set_id},
        )


def upgrade() -> None:
    _schema()
    root = _game_root()
    if root is not None:
        _data(root)


def downgrade() -> None:
    """Links by id go back to a name and the game's folder; the rows go."""
    connection = op.get_bind()
    root = _game_root()
    project = str(root) if root is not None else None
    for table, prefix in LINKS:
        connection.execute(
            sa.text(
                f"UPDATE {table} SET {prefix}_ref = (SELECT name FROM frame_sets "
                f"WHERE frame_sets.id = {table}.{prefix}_set), "
                f"{prefix}_project = COALESCE({prefix}_project, :project) "
                f"WHERE {prefix}_set IN (SELECT id FROM frame_sets)"
            ),
            {"project": project},
        )
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.drop_column(f"{prefix}_version")
            batch_op.drop_column(f"{prefix}_set")
    connection.execute(
        sa.text(
            f"UPDATE {REFS} SET ref = (SELECT name FROM frame_sets "
            f"WHERE frame_sets.id = {REFS}.set_id), project = COALESCE(project, :project) "
            "WHERE set_id IN (SELECT id FROM frame_sets)"
        ),
        {"project": project},
    )
    with op.batch_alter_table(REFS, schema=None) as batch_op:
        batch_op.drop_column("version")
        batch_op.drop_column("set_id")
    connection.execute(
        sa.text(
            "UPDATE lineage_items SET item_id = (SELECT name FROM frame_sets "
            "WHERE frame_sets.id = lineage_items.item_id) WHERE kind = 'frameset' "
            "AND item_id IN (SELECT id FROM frame_sets)"
        )
    )
    with op.batch_alter_table("frame_sets", schema=None) as batch_op:
        batch_op.drop_index("ux_frame_sets_live_name")
        batch_op.drop_index("ix_frame_sets_made_from_set")
        batch_op.drop_index("ix_frame_sets_character_id")
    op.drop_table("frame_sets")
