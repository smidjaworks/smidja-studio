"""The game's frame sets as rows (ADR 0007), and links to them by id.

``FrameSetRepository`` keeps the rows: a set made, adopted from the disk, renamed (one column),
removed (stamped, never deleted) or given its character. ``SetLinks`` is what the other
repositories use on a link: on the way in, a frame-set link named by its id (or, for one release,
by its name and its project's folder) becomes the set's id; on the way out, a link by id answers
the set's name and folder as they are now, and whether it was removed.

The catalog's file is ``<work root>/.asset-workbench/catalog.sqlite3``, so the rows' folders are
read against the folder the file is in (``catalog_root``): a game moved with its folder keeps
every link.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import TypedDict

from sqlmodel import Session, col, select

from sprite_workbench.web.errors import Gone, Invalid, Missing

from ...sources import norm_file
from ...stored_paths import from_stored, to_stored
from ..db import (
    Animation,
    AnimType,
    Asset,
    Background,
    Character,
    CharacterRef,
    FrameSet,
    Scene,
)
from ..db.base import now
from .mapper import LinkRow

# Where a set built in the game keeps its frames, from the work root.
FRAMES = "frames"
STATE_DIR = ".asset-workbench"
# The entities that link a frame set, with the prefix of their link's columns (``<prefix>_set``,
# ``<prefix>_version``); a gallery picture (``CharacterRef``) has none.
_LINKED: tuple[tuple[type, str], ...] = (
    (Animation, "source"),
    (Asset, "source"),
    (Background, "source"),
    (Scene, "source"),
    (Character, "portrait"),
)


class SetRow(TypedDict):
    """A frame set as the API answers its row."""

    id: str
    name: str
    folder: str
    footage: str | None
    character_id: str | None
    made_from_set: str | None
    made_from_version: int | None
    made_how: str
    source_clip_id: str | None
    source_render_id: str | None
    removed_at: str | None
    fold_kept_at: str | None
    created: str


class MadeSet(TypedDict, total=False):
    """What a set was made from and how, as the code that made it says it."""

    made_how: str
    made_from_set: str | None
    made_from_version: int | None
    character_id: str | None
    source_clip_id: str | None
    source_render_id: str | None
    footage: str | None


class SetCharacter(TypedDict):
    """A character as the sets are grouped under it: a variation names its base."""

    id: str
    name: str
    variant_of: str | None


class SetLink(TypedDict):
    """A frame-set link's columns: the name it was linked under, the project folder of a link by
    name (null for one by id), the set's id and the version named."""

    ref: str
    project: str | None
    set_id: str | None
    version: int | None


def set_row(row: FrameSet) -> SetRow:
    return {
        "id": row.id,
        "name": row.name,
        "folder": row.folder,
        "footage": row.footage,
        "character_id": row.character_id,
        "made_from_set": row.made_from_set,
        "made_from_version": row.made_from_version,
        "made_how": row.made_how,
        "source_clip_id": row.source_clip_id,
        "source_render_id": row.source_render_id,
        "removed_at": row.removed_at,
        "fold_kept_at": row.fold_kept_at,
        "created": row.created,
    }


def catalog_root(session: Session) -> Path | None:
    """The work root of the game whose catalog ``session`` is on; None for the home's file (or
    any file that is not in a game's ``.asset-workbench/``)."""
    database = session.get_bind().engine.url.database
    if not database:
        return None
    path = Path(database)
    return path.parent.parent if path.parent.name == STATE_DIR else None


def built_folder(name: str) -> str:
    return f"{FRAMES}/{name}"


def relative_folder(folder: str | Path, root: Path | None) -> str:
    """``folder`` as a row keeps it: from ``root`` with forward slashes when inside it, else
    absolute with forward slashes (a footage folder of the person's own, which does not move
    with the game)."""
    return to_stored(Path(folder).resolve(), root.resolve() if root is not None else None)


def folder_path(row: FrameSet | SetRow, root: Path | None) -> Path:
    """Where a row's frames are: its folder read against ``root``. A folder kept absolute on
    another system (``C:/...`` read on Linux) stays that folder, missing here."""
    folder = row["folder"] if isinstance(row, dict) else row.folder
    return from_stored(folder, root)


class FrameSetRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.root = catalog_root(session)

    # ---- reading ---------------------------------------------------------------------------

    def get(self, set_id: str) -> FrameSet | None:
        return self.session.get(FrameSet, set_id)

    def live(self) -> list[FrameSet]:
        return list(
            self.session.exec(
                select(FrameSet)
                .where(col(FrameSet.removed_at).is_(None))
                .order_by(col(FrameSet.name))
            ).all()
        )

    def every(self) -> list[FrameSet]:
        return list(self.session.exec(select(FrameSet)).all())

    def named(self, name: str) -> FrameSet | None:
        """The live set called ``name``."""
        return self.session.exec(
            select(FrameSet).where(FrameSet.name == name, col(FrameSet.removed_at).is_(None))
        ).first()

    def rows(self) -> list[SetRow]:
        return [set_row(r) for r in self.live()]

    def characters(self) -> list[SetCharacter]:
        found = self.session.exec(select(Character).order_by(col(Character.name))).all()
        return [{"id": c.id, "name": c.name, "variant_of": c.variant_of} for c in found]

    # ---- writing ---------------------------------------------------------------------------

    def made(self, name: str, folder: str, how: MadeSet) -> FrameSet:
        """The row of the set ``name`` whose frames are in ``folder`` (from the work root): the
        live one when it is that folder (a set built again under its name, added to or replaced,
        is the same set), else a new row. A footage set of the name gives way to a set built
        here, as the set bar showed the built one."""
        whose = how.get("character_id")
        if whose and self.session.get(Character, whose) is None:
            whose = None
        held = self.named(name)
        if held is not None and self._same_folder(held.folder, folder):
            held.folder = folder  # a folder kept before in its old form takes the new one
            self.claim(held.id, whose)
            return held
        if held is not None:
            held.removed_at = now()
            self.session.add(held)
            self.session.flush()
        made_from = how.get("made_from_set")
        row = FrameSet(
            name=name,
            folder=folder,
            footage=how.get("footage"),
            made_how=(how.get("made_how") or "renders")[:32],
            made_from_set=made_from if made_from and self.get(made_from) else None,
            made_from_version=how.get("made_from_version"),
            character_id=whose or self._character_of(made_from),
            source_clip_id=how.get("source_clip_id"),
            source_render_id=how.get("source_render_id"),
        )
        self.session.add(row)
        self.session.flush()
        return row

    def _same_folder(self, held: str, folder: str) -> bool:
        """Whether two kept folders are one: the same text, or the same folder once read (one
        kept in the old form, with backslashes)."""
        if held == folder:
            return True
        return norm_file(from_stored(held, self.root)) == norm_file(from_stored(folder, self.root))

    def _character_of(self, set_id: str | None) -> str | None:
        """A set made from another is its source's character's."""
        source = self.get(set_id) if set_id else None
        return source.character_id if source is not None else None

    def renamed(self, name: str, to: str) -> FrameSet | None:
        """The live set ``name`` is called ``to``; a built set's folder follows its name. Every link
        names the id, so none moves. None when there is no such row."""
        row = self.named(name)
        if row is None:
            return None
        if row.folder == built_folder(name):
            row.folder = built_folder(to)
        row.name = to
        self.session.add(row)
        self.session.flush()
        return row

    def removed(self, name: str) -> FrameSet | None:
        """The live set ``name`` is removed: stamped, kept, so its links say "removed" and a new
        set of the name is another row."""
        row = self.named(name)
        if row is None:
            return None
        row.removed_at = now()
        self.session.add(row)
        self.session.flush()
        return row

    def fold_kept(self, name: str) -> FrameSet | None:
        """The live set ``name`` stays a set of its own: it is not offered to be folded into the
        set it was made from again. None when there is no such row."""
        row = self.named(name)
        if row is None:
            return None
        row.fold_kept_at = now()
        self.session.add(row)
        self.session.flush()
        return row

    def moved_links(
        self, from_id: str, to_id: str, version: int, numbers: Mapping[int, int]
    ) -> int:
        """Every catalog link that names the set ``from_id`` (a slot's, a scene's, a background's,
        an asset's source, a portrait, a gallery picture) names ``to_id`` instead, which it was
        folded into: at the number its version has there (``numbers``), at ``version`` (its
        current's) when it named none, or one that is gone. Answers how many moved."""
        moved = 0
        for model, prefix in _LINKED:
            for held in self.session.exec(
                select(model).where(getattr(model, f"{prefix}_set") == from_id)
            ).all():
                was = getattr(held, f"{prefix}_version")
                setattr(held, f"{prefix}_set", to_id)
                setattr(held, f"{prefix}_version", numbers.get(was or 0, version))
                self.session.add(held)
                moved += 1
        for ref in self.session.exec(select(CharacterRef).where(CharacterRef.set_id == from_id)):
            ref.set_id, ref.version = to_id, numbers.get(ref.version or 0, version)
            self.session.add(ref)
            moved += 1
        self.session.flush()
        return moved

    def linked_versions(self, set_id: str) -> list[tuple[int, str]]:
        """The versions of the set ``set_id`` a catalog link names (a slot's, a scene's, a
        background's, an asset's source, a portrait, a gallery picture), each with what links it
        ("Fox › walk", "Fox"): what removing versions must leave. A link to no version follows
        the current, so it holds none."""
        found: list[tuple[int, str]] = []
        for model, prefix in _LINKED:
            version = getattr(model, f"{prefix}_version")
            for held in self.session.exec(
                select(model).where(
                    getattr(model, f"{prefix}_set") == set_id, col(version).is_not(None)
                )
            ).all():
                found.append((int(getattr(held, f"{prefix}_version")), self._link_label(held)))
        for ref in self.session.exec(
            select(CharacterRef).where(
                CharacterRef.set_id == set_id, col(CharacterRef.version).is_not(None)
            )
        ).all():
            found.append((int(ref.version or 0), self._character_name(ref.character_id)))
        return found

    def _character_name(self, character_id: str | None) -> str:
        held = self.session.get(Character, character_id) if character_id else None
        return held.name if held is not None else ""

    def _link_label(self, held: object) -> str:
        """What a linking row is called: an animation by its character and kind (``Fox › walk``),
        a character (a portrait) or any other by its name."""
        if isinstance(held, Animation):
            kind = self.session.get(AnimType, held.anim_type_id)
            name = " ".join(
                filter(None, [kind.name if kind else held.anim_type_id, held.direction])
            )
            owner = self._character_name(held.character_id)
            return f"{owner} › {name}" if owner else name
        return str(getattr(held, "name", "") or "")

    def set_character(self, set_id: str, character_id: str | None) -> FrameSet:
        row = self.get(set_id)
        if row is None or row.removed_at is not None:
            raise Missing("frameset.unknown", "no frame set {id}", id=set_id)
        row.character_id = character_id
        self.session.add(row)
        self.session.flush()
        return row

    def claim(self, set_id: str | None, character_id: str | None) -> None:
        """A character's slot, portrait or picture links the set: it is that character's, unless
        it is someone's already."""
        row = self.get(set_id) if set_id and character_id else None
        if row is not None and row.character_id is None:
            row.character_id = character_id
            self.session.add(row)
            self.session.flush()

    def keep_characters(self) -> dict[str, str]:
        """``{set id: character id}``, for a catalog restore to give back once its characters
        are in again (deleting them set every set's character to null)."""
        return {r.id: r.character_id for r in self.every() if r.character_id}

    def give_characters(self, held: dict[str, str], present: set[str]) -> None:
        for set_id, character_id in held.items():
            row = self.get(set_id)
            if row is not None and character_id in present:
                row.character_id = character_id
                self.session.add(row)
        self.session.flush()


class SetLinks:
    """Links to frame sets, by id, over one session: read once, used by every row."""

    def __init__(self, session: Session) -> None:
        self._sets = FrameSetRepository(session)
        self._by_id: dict[str, FrameSet] | None = None

    @property
    def repo(self) -> FrameSetRepository:
        return self._sets

    def _rows(self) -> dict[str, FrameSet]:
        if self._by_id is None:
            self._by_id = {r.id: r for r in self._sets.every()}
        return self._by_id

    def forget(self) -> None:
        """Read the rows again: a set was made, renamed or removed in this session."""
        self._by_id = None

    def holder(self, row: FrameSet) -> str | None:
        """The folder a link by name named for ``row``: the game's work root for a set built
        here, the footage folder itself for a footage set."""
        root = self._sets.root
        if row.footage is not None:
            return str(folder_path(row, root))
        return str(root) if root is not None else None

    def fill(self, link: LinkRow) -> LinkRow:
        """A link as it is answered: one by id names its set's name and folder as they are now,
        and says ``removed`` once the set was removed. A link by name is as it was kept."""
        set_id = link.get("set_id")
        if link.get("kind") != "frameset" or not set_id:
            return link
        row = self._rows().get(set_id)
        if row is None:
            return {**link, "removed": False}
        return {
            **link,
            "ref": row.name,
            "project": self.holder(row),
            "removed": row.removed_at is not None,
        }

    def _by_name(self, project: str, name: str) -> FrameSet | None:
        """The live set a link by name means: the game's own set of that name, or the footage
        set whose folder is ``project``."""
        root = self._sets.root
        if root is None:
            return None
        here = norm_file(project)
        for row in self._rows().values():
            if row.removed_at is not None or row.name != name:
                continue
            if row.footage is not None and norm_file(folder_path(row, root)) == here:
                return row
            if norm_file(root) == here:
                return row
        return None

    def columns(self, link: Mapping[str, object], project: str | None) -> SetLink:
        """A frame-set link to keep: ``set_id`` names a live set of the game's (an unknown one is
        refused, a removed one is gone); a name with its project folder is read as the set's id
        when the game has it, else kept by name (a set of another project). ``version`` is kept
        as given."""
        version = _version(link.get("version"))
        set_id = str(link.get("set_id") or "").strip()
        if set_id:
            row = self._rows().get(set_id)
            if row is None:
                raise Missing("frameset.unknown", "no frame set {id}", id=set_id)
            if row.removed_at is not None:
                raise Gone("frameset.removed", "the frame set {name} was removed", name=row.name)
            return {"ref": row.name, "project": None, "set_id": row.id, "version": version}
        name = str(link.get("ref") or "").strip()
        found = self._by_name(project, name) if project else None
        if found is not None:
            return {"ref": found.name, "project": None, "set_id": found.id, "version": version}
        return {"ref": name, "project": project, "set_id": None, "version": version}


def _version(value: object) -> int | None:
    if value in (None, ""):
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise Invalid("catalog.link_version", "a link's version is a whole number from 1")
    return value
