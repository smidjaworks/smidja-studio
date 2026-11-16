"""Projects become games, once: the home's shared catalog split into each game's own file.

Before 2026-10-24 every project shared ``catalog.sqlite3`` in the workbench home: the library,
saved prompts, the catalog and the item history. Now a game keeps those in its own folder, and a
project inside another project's folder (frames decoded from a clip, opened on their own) is
footage of that game rather than a game. ``proposal`` says what there is and what each project
would become; ``apply`` makes it so:

- each library entry and saved prompt goes to the game its project (by label) became; one whose
  project is gone (a folder called ``input``) goes to the game chosen for the rest, as do the
  catalog's own tables (characters, areas, levels, ...);
- the item history follows: a render's or frame set's by its folder, a library entry's with it;
- footage leaves the projects list and is added to its game's sources, with its output root;
- the activity log stays in the home, where the landing page's calendar counts every game.

The home's file is copied aside first and left as it was. A marker in the home keeps the
question from being asked again.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from sprite_workbench.web.errors import Invalid, Missing
from workbench_core.jsonstore import JsonFile

from ... import clock, sources
from ...busy import Busy
from ...services.catalog_database import FILENAME, CatalogDatabase, for_project
from ...services.registry import Registry
from ...studio import project_sets

MARKER = "games.json"

# Kept in the home: what spans every game, and the schema's own bookkeeping.
STAYS = {"alembic_version", "activity_events", "activity_counts"}
# Split by project: (table, the column naming its project, the tables hanging off it by id).
BY_PROJECT = {
    "library_entries": ("library_tags", "entry_id"),
    "saved_prompts": ("prompt_tags", "prompt_id"),
}
# A row the migrations seed (the same ids in every file): the home's edited one wins.
SEEDED = {"anim_types", "asset_types"}


def _marker(home: Path) -> JsonFile:
    return JsonFile(home / MARKER, dict)


def _inside(child: str, parent: str) -> bool:
    a, b = Path(child).resolve(), Path(parent).resolve()
    return a != b and a.is_relative_to(b)


def _read(home_file: Path, sql: str) -> list[tuple]:
    if not home_file.is_file():
        return []
    with closing(sqlite3.connect(home_file.resolve().as_uri() + "?mode=ro", uri=True)) as con:
        try:
            return con.execute(sql).fetchall()
        except sqlite3.Error:
            return []


def _tables(con: sqlite3.Connection, schema: str) -> list[str]:
    return [
        r[0] for r in con.execute(f"SELECT name FROM {schema}.sqlite_master WHERE type='table'")
    ]


def _columns(con: sqlite3.Connection, schema: str, table: str) -> list[str]:
    return [r[1] for r in con.execute(f'PRAGMA {schema}.table_info("{table}")')]


class GameMerge:
    def __init__(self, registry: Registry, home: Path) -> None:
        self._registry = registry
        self._home = home
        self._file = home / FILENAME

    def done(self) -> bool:
        return bool(_marker(self._home).read().get("merged"))

    def proposal(self) -> dict:
        """``{needed, rows, rest, moves}``: each listed project with what it holds and the game it
        would be footage of (``becomes``: that project's id, or None for a game of its own); the
        labels of saved rows whose project is not listed (``rest``); and the counts that move."""
        entries = self._registry.entries()
        library = dict(
            _read(self._file, "SELECT project, count(*) FROM library_entries GROUP BY project")
        )
        prompts = dict(
            _read(self._file, "SELECT project, count(*) FROM saved_prompts GROUP BY project")
        )
        catalog = {
            name: (_read(self._file, f"SELECT count(*) FROM {name}") or [(0,)])[0][0]
            for name in ("characters", "areas", "backgrounds", "assets", "levels", "scenes")
        }
        history = (_read(self._file, "SELECT count(*) FROM lineage_items") or [(0,)])[0][0]
        rows = []
        for entry in entries:
            containers = [
                e for e in entries if e["id"] != entry["id"] and _inside(entry["path"], e["path"])
            ]
            # The outermost folder: footage of footage is still the game's.
            container = min(
                containers, key=lambda e: len(Path(e["path"]).resolve().parts), default=None
            )
            sets = (
                project_sets(entry["path"], entry.get("frames"))
                if Path(entry["path"]).is_dir()
                else []
            )
            rows.append(
                {
                    "id": entry["id"],
                    "label": entry["label"],
                    "path": entry["path"],
                    "library": library.get(entry["label"], 0),
                    "prompts": prompts.get(entry["label"], 0),
                    "sets": len(sets),
                    "becomes": container["id"] if container else None,
                }
            )
        labels = {e["label"] for e in entries}
        rest = sorted({*library, *prompts} - labels - {None, ""})
        rest_rows = [
            {"label": label, "library": library.get(label, 0), "prompts": prompts.get(label, 0)}
            for label in rest
        ]
        moves = {
            "library": sum(library.values()),
            "prompts": sum(prompts.values()),
            "catalog": catalog,
            "history": history,
        }
        has_data = moves["library"] or moves["prompts"] or any(catalog.values()) or history
        nested = any(r["becomes"] for r in rows)
        return {
            "needed": not self.done() and bool(entries) and bool(has_data or nested),
            "rows": rows,
            "rest": rest_rows,
            "moves": moves,
        }

    def apply(self, becomes: dict[str, str | None], rest_to: str | None) -> dict:
        """Make the games: ``becomes`` maps a project id to the id of the game it joins as footage,
        or None to stay a game; ``rest_to`` is the game that takes the catalog and the rows of no
        listed project (the first game when None). Answers ``{games, footage, backup}``."""
        entries = {e["id"]: e for e in self._registry.entries()}
        choice = {i: becomes.get(i) for i in entries}
        self._check_choice(entries, choice)
        games = [entries[i] for i, g in choice.items() if g is None]
        if not games:
            raise Invalid("game.merge_none_left", "at least one project stays a game")
        rest = entries[rest_to] if rest_to in entries and choice.get(rest_to) is None else games[0]
        self._check_idle(entries, choice)

        backup = self._backup()
        game_of_label = {e["label"]: entries[choice[i] or i]["path"] for i, e in entries.items()}
        folders_of = {
            g["path"]: [g["path"], *(entries[i]["path"] for i, c in choice.items() if c == g["id"])]
            for g in games
        }
        if self._file.is_file():
            self._split(games, rest["path"], game_of_label, folders_of)
        footage = self._fold_footage(entries, choice)
        _marker(self._home).write(
            {
                "merged": clock.now(),
                "games": [g["path"] for g in games],
                "backup": str(backup) if backup else None,
            }
        )
        return {
            "games": [g["id"] for g in games],
            "footage": footage,
            "backup": str(backup) if backup else None,
        }

    @staticmethod
    def _check_choice(entries: dict[str, dict], choice: dict[str, str | None]) -> None:
        """Each project joins a known game that stays one, never itself."""
        for entry_id, game_id in choice.items():
            if game_id is None:
                continue
            if game_id not in entries:
                raise Missing("project.missing", "no project {id}", id=game_id)
            if choice.get(game_id) is not None or game_id == entry_id:
                raise Invalid(
                    "game.merge_into_merged",
                    "{name} can only join a game that stays one",
                    name=entries[entry_id]["label"],
                )

    def _check_idle(self, entries: dict[str, dict], choice: dict[str, str | None]) -> None:
        """A project that becomes footage must have nothing running."""
        for entry_id, game_id in choice.items():
            studio = self._registry.studio_at(entries[entry_id]["path"]) if game_id else None
            reason = studio.busy() if studio is not None else None
            if reason:
                raise Busy(
                    f"{reason} in {entries[entry_id]['label']}; wait for it before making games"
                )

    def _fold_footage(self, entries: dict[str, dict], choice: dict[str, str | None]) -> list[str]:
        """Add each joining project's frames to its game as a source and forget the project."""
        footage = []
        for entry_id, game_id in choice.items():
            if game_id is None:
                continue
            entry, game = entries[entry_id], entries[game_id]
            frames = entry.get("frames") or entry["path"]
            if Path(frames).is_dir():
                sources.add(
                    game["path"], frames, label=entry["label"], output_root=entry.get("output_root")
                )
            footage.append(entry_id)
        if footage:
            self._registry.forget(footage)
        return footage

    def _backup(self) -> Path | None:
        """A copy of the home's catalog beside it, taken with SQLite's backup (safe while open)."""
        if not self._file.is_file():
            return None
        stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
        target = self._file.with_name(f"catalog.before-games-{stamp}.sqlite3")
        with (
            closing(sqlite3.connect(self._file)) as source,
            closing(sqlite3.connect(target)) as copy,
        ):
            source.backup(copy)
        return target

    def _split(self, games: list[dict], rest: str, game_of_label: dict, folders_of: dict) -> None:
        library = _read(self._file, "SELECT id, project FROM library_entries")
        prompts = _read(self._file, "SELECT id, project FROM saved_prompts")
        styles = _read(self._file, "SELECT id, project FROM prompt_styles")
        items = _read(self._file, "SELECT id, kind, project, item_id FROM lineage_items")
        links = _read(self._file, "SELECT id, child_id, parent_id FROM lineage_links")

        def game_of(label) -> str:
            return game_of_label.get(label) or rest

        def game_at(folder: str) -> str:
            for game, folders in folders_of.items():
                if folder and any(sources.same_path(folder, f) for f in folders):
                    return game
            return rest

        for game in games:
            path = game["path"]
            library_ids = [i for i, label in library if game_of(label) == path]
            prompt_ids = [i for i, label in prompts if game_of(label) == path]
            style_ids = [i for i, label in styles if (game_of(label) if label else rest) == path]
            held = set(library_ids)
            mine = {
                i
                for i, kind, project, item in items
                if (item in held if kind == "library" else game_at(project) == path)
            }
            # The links into what is kept here, and what they came from, however far back.
            chosen_links = set()
            grew = True
            while grew:
                grew = False
                for link_id, child, parent in links:
                    if child in mine and link_id not in chosen_links:
                        chosen_links.add(link_id)
                        if parent not in mine:
                            mine.add(parent)
                            grew = True
            db = for_project(path)
            with db.writing():
                pass  # made and brought up to date here, so the copy lands in the current schema
            self._copy(
                db,
                {
                    "library_entries": library_ids,
                    "saved_prompts": prompt_ids,
                    "prompt_styles": style_ids,
                    "lineage_items": sorted(mine),
                    "lineage_links": sorted(chosen_links),
                },
                everything_else=path == rest,
            )

    def _copy(self, db: CatalogDatabase, ids: dict[str, list], *, everything_else: bool) -> None:
        with db._write_lock, closing(sqlite3.connect(db.path)) as con:
            con.execute("PRAGMA foreign_keys=OFF")
            con.execute("ATTACH DATABASE ? AS home", (str(self._file),))
            try:
                home_tables = set(_tables(con, "home"))
                for table in _tables(con, "main"):
                    if table in STAYS or table not in home_tables or table.startswith("sqlite_"):
                        continue
                    cols = [
                        c
                        for c in _columns(con, "main", table)
                        if c in set(_columns(con, "home", table))
                    ]
                    names = ", ".join(f'"{c}"' for c in cols)
                    verb = "INSERT OR REPLACE" if table in SEEDED else "INSERT OR IGNORE"
                    if table in ids:
                        where, params = (
                            "id IN (SELECT value FROM json_each(?))",
                            (json.dumps(ids[table]),),
                        )
                    elif any(table == child for child, _ in BY_PROJECT.values()):
                        parent = next(p for p, (child, _) in BY_PROJECT.items() if child == table)
                        key = BY_PROJECT[parent][1]
                        where, params = (
                            f"{key} IN (SELECT value FROM json_each(?))",
                            (json.dumps(ids[parent]),),
                        )
                    elif table in ("prompt_versions", "prompt_outputs"):
                        where, params = (
                            "prompt_id IN (SELECT value FROM json_each(?))",
                            (json.dumps(ids["saved_prompts"]),),
                        )
                    elif everything_else:
                        where, params = "1", ()
                    else:
                        continue
                    con.execute(
                        f'{verb} INTO main."{table}" ({names}) SELECT {names} FROM home."{table}" WHERE {where}',
                        params,
                    )
                con.commit()
            except BaseException:
                con.rollback()
                raise
            finally:
                con.execute("DETACH DATABASE home")
