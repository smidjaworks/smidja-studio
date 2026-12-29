"""What made an exported file: its marks (``marks.py``) turned back into things the page can open.

A file found in Godot is traced two ways: by what it says of itself, wherever it was moved to, and,
when it says nothing (written before files carried marks, or saved by a program that dropped
them), by the path the last syncs wrote it at (``godot-origins.json``, kept by ``keep``). A sound's takes
have no place to say it, so they are found by their path alone.

Each answer is a hit as the search gives one (``/search.json``), so the page opens it the same way:
the catalog's slot (its character or asset), level or background first, then the frame set and the
picture in the assets it was made from. A sound or a line is its character's; nobody's sound is the
track in the assets it plays. What was removed since has no hit. A file of another
listed game answers that game alone, for only its own window can open what is in it.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import NotRequired, TypedDict, cast

from sprite_workbench.web.errors import Missing

from .... import game_ids, projects
from ....projectdir import project_file
from ....services.registry import Registry
from ....set_rows import SetRows
from ....studio import Studio
from ..catalog_service import SoundsRead
from . import marks

Row = Mapping[str, object]

RES = "res://"
# The files an export marks, and the most of one read to ask it.
KINDS = (*marks.PICTURES, ".json", ".tres", ".tscn")
MAX_BYTES = 64 * 1024 * 1024
STATUS = {
    "approved": "approved",
    "needs_review": "to review",
    "in_progress": "in progress",
    "planned": "planned",
    "missing": "missing",
}


class Hit(TypedDict):
    """One thing that made a file, as a search hit."""

    kind: str
    id: str
    label: str
    detail: str
    feature: NotRequired[str]
    project: NotRequired[str]
    path: NotRequired[str]


class MadeBy(TypedDict):
    """The file asked about and what made it, the nearest first; no hits when nothing says."""

    path: str
    hits: list[Hit]


@dataclass(frozen=True)
class Names:
    """What the ids are looked up in: the catalog, the assets, the frame sets and the games, and
    the game's sounds and lines, read when a file is one."""

    snapshot: Row
    entry_of: Callable[[str], Row | None]
    registry: Registry
    sounds: Callable[[], SoundsRead]

    def _row(self, table: str, row_id: object) -> Row | None:
        rows = cast("list[Row]", self.snapshot.get(table) or [])
        return next((row for row in rows if row["id"] == row_id), None) if row_id else None

    def main(self, said: marks.Marks) -> Hit | None:
        """The one thing a file is of: its slot, level or background, whose sound it is, else its
        picture or track."""
        found = (
            self._slot(said.get("animation"))
            or self._named("areas", "level", said.get("level"), "levels")
            or self._named("backgrounds", "background", said.get("background"), "catalog")
            or self._heard(said)
        )
        return found or self._picture(said.get("asset"))

    def all(self, said: marks.Marks) -> list[Hit]:
        """Everything that made a file, the nearest first."""
        hits = [self.main(said), self._set(said), self._picture(said.get("asset"))]
        kept: list[Hit] = []
        for hit in hits:
            if hit is not None and hit not in kept:
                kept.append(hit)
        return kept

    def _slot(self, animation_id: str | None) -> Hit | None:
        slot = self._row("animations", animation_id)
        if slot is None:
            return None
        kind = "character" if slot.get("character_id") else "asset"
        owner = self._row(kind + "s", slot.get(kind + "_id"))
        if owner is None:
            return None
        action = self._row("anim_types", slot.get("anim_type_id"))
        said = [
            owner["name"],
            action and action["name"],
            str(slot.get("direction") or "").replace("_", " "),
        ]
        status = str(slot.get("status") or "")
        return {
            "kind": kind,
            "id": str(owner["id"]),
            "label": " · ".join(str(part) for part in said if part),
            "detail": " · ".join(
                part for part in ("animation", STATUS.get(status, status)) if part
            ),
            "feature": "catalog",
        }

    def _heard(self, said: marks.Marks) -> Hit | None:
        """Whose sound or line it is, or for nobody's the first track it plays."""
        if sound_id := said.get("sound"):
            return self._nobodys(sound_id)
        character = self._row("characters", said.get("character"))
        if character is None:
            return None
        action = self._row("anim_types", said.get("action"))
        name, detail = str(action["name"]) if action else "", "sound"
        if line_id := said.get("line"):
            line = next((each for each in self.sounds().lines if each["id"] == line_id), None)
            name, detail = (line["name"] or line["dialog"]) if line else "", "spoken line"
        return {
            "kind": "character",
            "id": str(character["id"]),
            "label": " · ".join(part for part in (str(character["name"]), name) if part),
            "detail": detail,
            "feature": "catalog",
        }

    def _nobodys(self, sound_id: str) -> Hit | None:
        read = self.sounds()
        sound = next((row for row in read.rows if row["id"] == sound_id), None)
        tracks = [t["library_id"] for t in read.takes if t["sound_id"] == sound_id and t["in_use"]]
        hit = next((hit for track in tracks if (hit := self._picture(track))), None)
        return {**hit, "label": sound["name"]} if hit and sound else None

    def _named(self, table: str, kind: str, row_id: str | None, feature: str) -> Hit | None:
        row = self._row(table, row_id)
        if row is None:
            return None
        return {
            "kind": kind,
            "id": str(row["id"]),
            "label": str(row["name"]),
            "detail": kind,
            "feature": feature,
        }

    def _picture(self, asset_id: str | None) -> Hit | None:
        entry = self.entry_of(asset_id) if asset_id else None
        if entry is None:
            return None
        label = entry.get("label") or entry.get("prompt") or entry["id"]
        detail = " · ".join(str(part) for part in (entry.get("kind"), "assets") if part)
        return {"kind": "library", "id": str(entry["id"]), "label": str(label), "detail": detail}

    def _set(self, said: marks.Marks) -> Hit | None:
        if not (wanted := said.get("set")):
            return None
        for project in self.registry.known():
            name = next(
                (r["name"] for r in SetRows(project["path"]).rows() if r["id"] == wanted), ""
            )
            if name:
                version = said.get("version")
                return {
                    "kind": "frameset",
                    "id": name,
                    "label": name,
                    "detail": "frame set" + (f" · v{version}" if version else ""),
                    "project": project["path"],
                }
        return None

    def game(self, game: str) -> Hit | None:
        """Another listed game, by the id its files carry."""
        for entry in self.registry.entries():
            if game_ids.read(projects.work_root(entry)) == game:
                return {
                    "kind": "project",
                    "id": entry["id"],
                    "label": entry["label"],
                    "detail": "made in another game",
                    "path": entry["path"],
                }
        return None


def hits_of(said: marks.Marks, names: Names, studio: Studio) -> list[Hit]:
    """What made a file that says ``said``: this game's things, or the other game it is from."""
    if not said:
        return []
    if said.get("game") != game_ids.read(studio.folder):
        other = names.game(said.get("game", ""))
        return [other] if other else []
    return names.all(said)


# ---- by the path it was written at --------------------------------------------------------------


def keep(studio: Studio, written: Mapping[str, marks.Marks]) -> None:
    """Keep what each synced file is of, by its ``res://`` path, over what earlier syncs kept."""
    project_file(studio.folder, "godot_origins").update(lambda held: {**held, **written})


def _kept(studio: Studio, reference: str) -> marks.Marks:
    held = cast("Row", project_file(studio.folder, "godot_origins").read()).get(reference)
    if not isinstance(held, dict):
        return {}
    return {str(k): str(v) for k, v in cast("dict[object, object]", held).items()}


# ---- the file asked about -----------------------------------------------------------------------


def _missing(path: str) -> Missing:
    return Missing("made_by.no_file", "no exported file at {path}", path=path)


def _inside(folder: Path, path: Path) -> str | None:
    """``path`` under ``folder`` with forward slashes, or None when it is outside it."""
    try:
        return path.resolve().relative_to(folder.resolve()).as_posix()
    except ValueError:
        return None


def _located(studio: Studio, asked: str) -> tuple[Path, str | None]:
    """The file ``asked`` names (``res://…`` or a whole path on disk) and its path in the game's
    folder, None outside it. A path that climbs out of the project, is not whole, or is on
    another computer's share is refused as no file, unread."""
    text = asked.strip().strip("\"'")
    folder = studio.game_folder
    if text.lower().startswith(RES):
        # A sub-resource (``res://a.tscn::3``) is in its file.
        path = folder / text[len(RES) :].split("::", 1)[0].lstrip("/\\")
        rel = _inside(folder, path)
        if rel is None:
            raise _missing(asked)
        return path, rel
    path = Path(text)
    is_share = text.startswith(("\\\\", "//"))
    if not path.is_absolute() or (
        is_share and not str(path).lower().startswith(str(folder).lower())
    ):
        raise _missing(asked)
    return path, _inside(folder, path)


def _is_marked_kind(path: Path) -> bool:
    try:
        return path.suffix.lower() in KINDS and path.is_file() and path.stat().st_size <= MAX_BYTES
    except OSError:
        return False


def of_path(studio: Studio, names: Names, asked: str) -> MadeBy:
    """What made the file at ``asked``; ``made_by.no_file`` when there is none and no sync wrote one."""
    path, rel = _located(studio, asked)
    is_there = _is_marked_kind(path)
    said = marks.read(path) if is_there else {}
    if not said and rel is not None:
        said = _kept(studio, RES + rel)
    if not said and not is_there:
        raise _missing(asked)
    return {
        "path": RES + rel if rel and studio.godot else str(path),
        "hits": hits_of(said, names, studio),
    }


def of_file(studio: Studio, names: Names, name: str, data: bytes) -> MadeBy:
    """What made a file handed in: by what it says of itself alone."""
    return {"path": name, "hits": hits_of(marks.of_data(name, data), names, studio)}
