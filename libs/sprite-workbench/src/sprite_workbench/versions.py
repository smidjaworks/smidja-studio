"""A frame set's versions: every save that changes its frames, kept as history.

A set's first version is its own folder, the frames it was made with. Every pick and every
edit save makes the next version (the newest plus one): a folder of its own under
``<output_root>/versions/<set>/<n>/``, never written again once made, so any version can be
looked at, made the current again, or turned into a set of its own. ``versions.json`` beside
them says which is the current one (what pick, pack, compose and the catalog read) and which
one edit works on (``edit_base``): edit keeps its hand work beside its cutouts and lays it on
the frames it started from, so its saves are versions of their own without the work being
laid on twice. An edit save keeps that work with its copy (``<n>/.edit/``), so a version
switched back to is edited as it was saved, never with a later save's work. Making a version
the current only switches to it (``make_current``): nothing is made, and the versions after it
stay; edit's cutouts and work become that version's (work not saved yet is set aside first). Rows ``by`` ``revert`` are from before that (ADR 0004,
amended 2026-11-22), when going back made a copy on top.

A set from before versions is read into them once (``adopt``): its frames, then its picks,
then its cutouts while they were saved from the frames edit read.

Anything else that changes a set's frames but leaves it the same set (a background removed, a
resize, a normalise) is a version too (``derived``, ``by`` ``derive``). A set made that way before
(a ``-nobg`` set) folded back into the set it was made from brings every version it has (``folded``):
its own frames as a version ``by`` ``fold``, its other versions as what they were. Each row
carries a short ``mark`` the version select shows (``import``, ``pick``, ``edit``, ``nobg``,
``h64`` ...; ``mark_of``). Frames taken out of the set are a version too (``removed``, ``by``
``remove``): edit's frames without them, edit then working on it with its hand work carried over,
since that work is kept by the frames' names (``remove.py``).

``stored`` reads ``versions.json`` as it is kept and writes nothing (no adopting), for a host that
only looks: a listing, a thumbnail, a prune. ``protected`` says which versions must stay and
``kept_why`` why; a host adds what it knows holds a version (a sheet packed from it, a link naming
it) as ``holds``, which ``forget_all`` refuses too. ``space`` says what each version takes on disk
and ``older`` which ones a clear-out keeping the newest few removes.

A save asked to *replace* the current (``replace``) still makes the next version, then forgets
the one that was current before it, unless something keeps it (``every_kept``): nothing is
written over, and the number is never made again (ADR 0004, amended 2026-11-24). The new row
says which it replaced (``replaced``).
"""

from __future__ import annotations

import shutil
import threading
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, NamedTuple, NotRequired, TypedDict, cast
from uuid import uuid4

from workbench_fs import JsonFile, JsonObject, read_json

from . import clock
from . import work as kept_work
from .atomic import write_json
from .outputs import images_in
from .refusals import Conflict, Invalid, Missing

FILE = "versions.json"
PICK_SCRATCH = ".pick"
UNSAVED = ".unsaved"  # in edit's cutouts: hand work a switch set aside, unsaved, by when
ANCHORS = "anchors.json"  # sprite-packer's, beside edit's cutouts when a save placed them
DERIVE_SCRATCH = ".derive"
By = Literal["import", "pick", "edit", "revert", "derive", "fold", "remove"]
# The mark a row from before marks were kept shows: what made it, in one short word.
_MARKS: dict[str, str] = {"import": "import", "pick": "pick", "edit": "edit", "revert": "back"}
# An edit save that removed the background said so in its words before marks were kept.
_KEYED = "background removed"

_LOCK = threading.RLock()


class VersionRow(TypedDict):
    """One version as ``versions.json`` keeps it."""

    n: int
    what: str
    detail: str | None
    at: str | None
    count: int
    by: By
    base: int | None
    # The short kind the version select shows (``mark_of``); kept since 2026-11-23, worked out
    # from ``by`` for a row from before.
    mark: NotRequired[str]
    # The version this one replaced, forgotten as it was made (``Versions.replace``).
    replaced: NotRequired[int]


class StoredVersions(TypedDict):
    """``versions.json`` as kept: the current version, the one edit works on, every version, and
    the newest number ever made (``last``): a version after the current can be forgotten now,
    and its number is never made again. A file from before ``last`` goes by its rows."""

    current: int
    edit_base: int
    versions: list[VersionRow]
    last: NotRequired[int]
    # In an answer, never kept: the number the next version takes (``_next``), so a page can name
    # it (edit's "save v<n>") without knowing ``last``.
    next: NotRequired[int]


class Kept(TypedDict):
    """Why a version stays: ``first`` (the set's own frames), ``current``, ``edit`` (edit works on
    it), ``pick`` (the current pick was made from it), or what a host says holds it (``sheet``,
    ``link``, ``library``) with the ``name`` of what does."""

    why: str
    name: NotRequired[str]


# What holds which version, as a host says it (``Workbench.version_holds``).
Holds = Mapping[int, Kept]


class VersionSize(TypedDict):
    """One version's room on disk, and why it stays when it does (None: it can go)."""

    n: int
    bytes: int
    kept: Kept | None


class VersionSpace(TypedDict):
    """A set's versions, newest first, each with its size and why it stays; ``removable`` is what
    the ones that can go take together."""

    versions: list[VersionSize]
    removable: int


class Replaced(TypedDict):
    """What a save asked to replace (``n``, the version current before it) came to: gone (``kept``
    None), or kept, with why."""

    n: int
    kept: Kept | None


class MadeCurrent(StoredVersions):
    """A set's versions after one was made the current, with that version's row."""

    made: VersionRow


def _versions_in(data: JsonObject) -> StoredVersions | None:
    """What a versions file held, as written; None when it was empty, or not one. Its rows are as
    written too: ``_kept_rows`` keeps the ones that are versions still."""
    return cast(StoredVersions, data) if isinstance(data.get("versions"), list) else None


def _newest_folder(root: Path) -> int:
    """The highest version number with a folder under ``root``; 1 when there is none."""
    if not root.is_dir():
        return 1
    return max([1, *(int(f.name) for f in root.iterdir() if f.name.isdecimal() and f.is_dir())])


def _edit_base(data: StoredVersions) -> int:
    """The version edit works on."""
    return int(data["edit_base"])


def _kept_rows(root: Path, rows: list[VersionRow]) -> list[VersionRow]:
    """The rows whose folder is still there: a version cleared away (a prune) is gone too."""
    return [
        v
        for v in rows
        if isinstance(v, dict)
        and isinstance(v.get("n"), int)
        and (v["n"] == 1 or (root / str(v["n"])).is_dir())
    ]


def _newest_first(data: StoredVersions) -> list[Version]:
    return sorted((_version(v) for v in data["versions"]), key=lambda v: v.n, reverse=True)


def root_of(output_root: str | Path, name: str) -> Path:
    """Where the versions of the set ``name`` are kept under ``output_root``."""
    return Path(output_root) / "versions" / name


def stored(output_root: str | Path, name: str) -> StoredVersions | None:
    """The versions of the set ``name`` as kept under ``output_root``, read without writing
    anything: None for a set that has only its own frames, or one from before versions that is
    not read in yet (``adopt``, when its stages are first built)."""
    root = root_of(output_root, name)
    data = _versions_in(read_json(root / FILE))
    if data is None:
        return None
    rows = [_version(v).as_dict() for v in _kept_rows(root, data["versions"])]
    current = int(data.get("current") or 1)
    return {
        "current": current,
        "edit_base": int(data.get("edit_base") or current),
        "versions": sorted(rows, key=lambda v: v["n"], reverse=True),
        "next": _next_number(data),
    }


def _next_number(data: StoredVersions) -> int:
    """The newest number made plus one, also when that version was forgotten since."""
    return max([int(v["n"]) for v in data["versions"]] + [int(data.get("last") or 0)]) + 1


def mark_of(by: str, what: str, mark: str | None = None) -> str:
    """The short kind of a version: the one it was made with, else what ``by`` says (an edit save
    whose words say it removed the background, ``nobg``)."""
    if mark:
        return mark
    if by == "edit" and what.startswith(_KEYED):
        return "nobg"
    return _MARKS.get(by, by)


def kept_why(held: StoredVersions) -> dict[int, Kept]:
    """The versions that must stay, each with why: the one the current pick was made from (what
    picking again offers), the one edit works on, the first (the set's own frames), and the
    current; a later reason says so over an earlier one."""
    kept: dict[int, Kept] = {}
    current = next((v for v in held["versions"] if v["n"] == held["current"]), None)
    if current is not None and current["by"] == "pick" and current["base"]:
        kept[int(current["base"])] = {"why": "pick"}
    kept[int(held["edit_base"])] = {"why": "edit"}
    kept[1] = {"why": "first"}
    kept[int(held["current"])] = {"why": "current"}
    return kept


def protected(held: StoredVersions) -> set[int]:
    """The versions that must stay (``kept_why``)."""
    return set(kept_why(held))


def every_kept(held: StoredVersions, holds: Holds | None = None) -> dict[int, Kept]:
    """Why each version that stays does: the set's own reasons, else what holds it."""
    return {**dict(holds or {}), **kept_why(held)}


def older(held: StoredVersions, holds: Holds | None = None, *, keep: int = 0) -> list[int]:
    """The versions a clear-out removes, newest first: every one nothing keeps (``every_kept``),
    after the ``keep`` newest of those."""
    kept = every_kept(held, holds)
    free = sorted((int(v["n"]) for v in held["versions"] if int(v["n"]) not in kept), reverse=True)
    return free[max(0, keep) :]


def version_bytes(output_root: str | Path, name: str, n: int) -> int:
    """What version ``n`` of the set ``name`` takes on disk: its own folder (v1 is the set's
    folder, counted with the set, so 0 here)."""
    if n == 1:
        return 0
    folder = root_of(output_root, name) / str(n)
    return sum(f.stat().st_size for f in folder.rglob("*") if f.is_file()) if folder.is_dir() else 0


def space(output_root: str | Path, name: str, holds: Holds | None = None) -> VersionSpace | None:
    """Each version of the set ``name``, newest first, with what it takes and why it stays, read
    as kept (``stored``): None for a set with only its own frames."""
    held = stored(output_root, name)
    if held is None:
        return None
    kept = every_kept(held, holds)
    rows: list[VersionSize] = [
        {"n": v["n"], "bytes": version_bytes(output_root, name, v["n"]), "kept": kept.get(v["n"])}
        for v in held["versions"]
    ]
    return {"versions": rows, "removable": sum(r["bytes"] for r in rows if r["kept"] is None)}


@dataclass(frozen=True)
class Version:
    n: int
    what: str
    detail: str | None
    at: str | None
    count: int
    by: By
    base: int | None
    mark: str | None = None
    replaced: int | None = None

    def as_dict(self) -> VersionRow:
        row: VersionRow = {
            "n": self.n,
            "what": self.what,
            "detail": self.detail,
            "at": self.at,
            "count": self.count,
            "by": self.by,
            "base": self.base,
            "mark": mark_of(self.by, self.what, self.mark),
        }
        if self.replaced is not None:
            row["replaced"] = self.replaced
        return row


class Folded(NamedTuple):
    """What folding another set in made: the version its current is here, and the number each of
    its versions has here (``{there: here}``)."""

    version: Version
    numbers: dict[int, int]


class Versions:
    """The versions of the set whose first frames are ``folder``, kept under ``root``."""

    def __init__(self, folder: str | Path, output_root: str | Path) -> None:
        self.folder = Path(folder)
        self.name = self.folder.resolve().name
        self.root = root_of(output_root, self.name)
        # Edit's output and its kept hand work (``Workbench.cutouts_folder``).
        self.cutouts = Path(output_root) / "cutouts" / self.name

    # ---- reading ---------------------------------------------------------------

    def _read(self) -> StoredVersions | None:
        """The versions as kept, None for none. What is read here is written back, so a file that
        cannot be read now raises, and a broken one is set aside (``JsonFile``)."""
        return _versions_in(JsonFile(self.root / FILE).read())

    def _data(self) -> StoredVersions:
        data = self._read()
        if data is None:
            return self._first()
        data["versions"] = _kept_rows(self.root, data["versions"])
        return data

    def _first(self) -> StoredVersions:
        count = len(images_in(self.folder))
        return {
            "current": 1,
            "edit_base": 1,
            # Folders whose rows were lost (a broken file set aside) are never written over.
            "last": _newest_folder(self.root),
            "versions": [
                {
                    "n": 1,
                    "what": f"{count} frames",
                    "detail": None,
                    "at": None,
                    "count": count,
                    "by": "import",
                    "base": None,
                }
            ],
        }

    def exists(self) -> bool:
        return self._read() is not None

    def all(self) -> list[Version]:
        """Every version, newest first."""
        return _newest_first(self._data())

    def get(self, n: int) -> Version:
        for v in self.all():
            if v.n == n:
                return v
        raise KeyError(n)

    def known(self, n: int) -> Version:
        """Version ``n``; refused (``versions.no_version``) when the set has none."""
        try:
            return self.get(n)
        except KeyError:
            raise Missing("versions.no_version", "no version {version}", version=n) from None

    @property
    def current(self) -> int:
        return int(self._data()["current"])

    @property
    def edit_base(self) -> int:
        return _edit_base(self._data())

    def folder_of(self, n: int) -> Path:
        """Where version ``n``'s frames are."""
        return self.folder if n == 1 else self.root / str(n)

    def current_folder(self) -> Path:
        return self.folder_of(self.current)

    def edit_folder(self) -> Path:
        return self.folder_of(self.edit_base)

    def pick_scratch(self) -> Path:
        """Where the pick page's save is written before it becomes a version."""
        return self.root / PICK_SCRATCH

    def as_dict(self) -> StoredVersions:
        data = self._data()
        return {
            "current": int(data["current"]),
            "edit_base": _edit_base(data),
            "versions": [v.as_dict() for v in _newest_first(data)],
            "next": self._next(data),
        }

    # ---- writing ---------------------------------------------------------------

    def _write(self, data: StoredVersions) -> None:
        write_json(self.root / FILE, data)

    def _next(self, data: StoredVersions) -> int:
        """The newest number made plus one, also when that version was forgotten since."""
        return _next_number(data)

    def _add(
        self,
        data: StoredVersions,
        source: Path,
        *,
        what: str,
        detail: str | None,
        by: By,
        base: int | None,
        move: bool = False,
        work: Path | None = None,
        mark: str | None = None,
    ) -> Version:
        n = self._next(data)
        target = self.root / str(n)
        shutil.rmtree(target, ignore_errors=True)
        _snapshot(source, target, move=move)
        if work is not None and work.is_dir():
            # The hand work the frames were made with, so the version is edited as it was saved.
            shutil.copytree(work, target / kept_work.DIRNAME)
        version = Version(
            n=n,
            what=what,
            detail=detail,
            at=clock.now(),
            count=len(images_in(target)),
            by=by,
            base=base,
            mark=mark,
        )
        row = version.as_dict()
        if mark is None:
            del row["mark"]  # worked out from ``by`` when read, as for a row from before
        data["versions"].append(row)
        data["current"] = n
        data["last"] = n
        return version

    def protected(self) -> set[int]:
        """The versions ``forget`` leaves alone (module ``protected``)."""
        return protected(self.as_dict())

    def pick_source(self) -> int:
        """The version pick chooses from: what the current one was picked from when it is a
        pick (so picking again offers every frame, not only the ones kept), else the current.
        A base whose folder is gone (cleared away by hand) falls back to the current."""
        current = self.get(self.current)
        if current.by == "pick" and current.base and self.folder_of(current.base).is_dir():
            return current.base
        return current.n

    def picked(self, *, what: str, detail: str | None = None) -> Version:
        """The pick scratch as the next version, made from what pick chose from; edit starts
        from it."""
        with _LOCK:
            data = self._data()
            source = self.pick_source()
            version = self._add(
                data,
                self.pick_scratch(),
                what=what,
                detail=detail,
                by="pick",
                base=source,
                move=True,
            )
            data["edit_base"] = version.n
            self._write(data)
            return version

    def edited(
        self, cutouts: Path, *, what: str, detail: str | None = None, mark: str | None = None
    ) -> Version:
        """Edit's cutouts, as saved just now, as the next version, made on ``edit_base``."""
        with _LOCK:
            data = self._data()
            base = _edit_base(data)
            version = self._add(
                data,
                cutouts,
                what=what,
                detail=detail,
                by="edit",
                base=base,
                work=kept_work.folder(cutouts),
                mark=mark,
            )
            self._write(data)
            return version

    def derive_scratch(self) -> Path:
        """A folder, made now, where frames made outside the stages (a derive, frames taken out)
        are written before they become a version: one for each call, so two takes of the set
        made at once (the page and the chat) never share one."""
        scratch = self.root / f"{DERIVE_SCRATCH}-{uuid4().hex[:8]}"
        scratch.mkdir(parents=True)
        return scratch

    def derived(
        self,
        source: Path,
        *,
        what: str,
        mark: str,
        detail: str | None = None,
        move: bool = True,
    ) -> Version:
        """The frames in ``source`` as the next version, made on what edit works on: a background
        removed, a resize or a normalise of the set (``by`` ``derive``, the hand work baked in).
        Edit then works on it, with no work of its own; work not saved with a version is set
        aside first, never dropped (``_edit_as``)."""
        with _LOCK:
            data = self._data()
            base = _edit_base(data)
            version = self._add(
                data, source, what=what, detail=detail, by="derive", base=base, move=move, mark=mark
            )
            data["edit_base"] = version.n
            self._write(data)
            self._edit_as(version.n, with_work=False, saved=_work_kept(self, data))
            return version

    def folded(self, other: Versions, *, what: str, mark: str) -> Folded:
        """Every version of the set ``other`` copied in after this set's own, all or none: oldest
        first and ``other``'s current last, so that one is the newest and the current here.

        ``other``'s own frames are ``by`` ``fold``, made on what edit works on (``what`` made
        them, with ``mark``); each other version stays what it was (its words, mark, date, base
        and kept hand work), so it is picked from or edited again as before. The ``detail`` says
        which set it was. Edit then works on the current as after ``make_current``, this set's
        work not saved with a version set aside first; what ``other`` had set aside comes too.
        Work ``other`` never saved with a version does not (``unsaved_work``)."""
        with _LOCK:
            data = self._data()
            base, saved = _edit_base(data), _work_kept(self, data)
            theirs = sorted(other.all(), key=lambda v: (v.n == other.current, v.n))
            numbers = {v.n: n for n, v in enumerate(theirs, start=self._next(data))}
            try:
                for held in theirs:
                    self._add_folded(data, other, held, numbers)
            except BaseException:
                for n in numbers.values():
                    shutil.rmtree(self.root / str(n), ignore_errors=True)
                raise
            first = next(v for v in data["versions"] if int(v["n"]) == numbers[1])
            first.update({"what": what, "mark": mark, "base": base})
            made = data["versions"][-1]
            n = int(made["n"])
            kept = {int(v["n"]) for v in data["versions"]}
            data["edit_base"] = _edit_base_of(made, kept, self.folder_of(n))
            self._write(data)
            self._edit_as(n, with_work=data["edit_base"] != n, saved=saved)
            aside = other.cutouts / UNSAVED
            if aside.is_dir():
                shutil.copytree(aside, self.cutouts / UNSAVED, dirs_exist_ok=True)
            return Folded(_version(made), numbers)

    def _add_folded(
        self, data: StoredVersions, other: Versions, held: Version, numbers: Mapping[int, int]
    ) -> None:
        """Version ``held`` of ``other`` as the next one, its base by its number here."""
        folder = other.folder_of(held.n)
        own = held.n == 1
        was = f"was {other.name}" if own else f"was {other.name} v{held.n}"
        self._add(
            data,
            folder,
            what=held.what,
            detail=" · ".join(filter(None, [held.detail, was])),
            by="fold" if own else held.by,
            base=numbers.get(held.base) if held.base else None,
            work=kept_work.folder(folder),
            mark=held.mark,
        )
        if held.at:
            data["versions"][-1]["at"] = held.at
        # As old as it was: a sheet saved from it since is not behind these frames.
        shutil.copystat(folder, self.root / str(numbers[held.n]))

    def unsaved_work(self) -> int:
        """How many frames have hand work in edit that no version keeps: changed since its last
        save, or saved before an edit save kept its work."""
        frames = kept_work.frames_kept(self.cutouts)
        lost = frames and (_unsaved(self.cutouts) or not _work_kept(self, self._data()))
        return frames if lost else 0

    def removed(self, source: Path, *, what: str, detail: str | None = None) -> Version:
        """The frames in ``source`` (a scratch holding edit's frames but the ones taken out, moved
        in) as the next version, made on what edit works on, and edit then working on it. Edit's
        hand work stays where it is: it is kept by the frames' names, which have not changed."""
        with _LOCK:
            data = self._data()
            base = _edit_base(data)
            version = self._add(
                data,
                source,
                what=what,
                detail=detail,
                by="remove",
                base=base,
                move=True,
                mark="remove",
            )
            data["edit_base"] = version.n
            self._write(data)
            return version

    def make_current(self, n: int) -> MadeCurrent:
        """Version ``n`` as the current: a switch, no version made, the ones after it kept (the
        next save is still the newest plus one), and edit's cutouts and work made ``n``'s
        (``_edit_as``). Refused when there is none. Answers the versions as they are now with
        ``n``'s row: what a host's route answers."""
        with _LOCK:
            data = self._data()
            row = next((v for v in data["versions"] if int(v["n"]) == n), None)
            if row is None:
                raise Missing("versions.no_version", "no version {version}", version=n)
            switched = int(data["current"]) != n
            data["current"] = n
            kept = {int(v["n"]) for v in data["versions"]}
            data["edit_base"] = _edit_base_of(row, kept, self.folder_of(n))
            self._write(data)
            if switched:
                self._edit_as(n, with_work=data["edit_base"] != n, saved=_work_kept(self, data))
            return {**self.as_dict(), "made": _version(row).as_dict()}

    def _edit_as(self, n: int, *, with_work: bool, saved: bool) -> None:
        """Edit's cutouts and hand work as version ``n``'s: its own cutouts and the work they
        were saved with when edit lays that work on ``n``'s base (``with_work``), else none, edit
        working on ``n`` itself. Work no version keeps is set aside first, never dropped
        (``cutouts/<set>/.unsaved/<when>/``): changed since its last save, or saved before an
        edit save kept its work (not ``saved``)."""
        cutouts = self.cutouts
        held = kept_work.folder(cutouts)
        if kept_work.frames_kept(cutouts) and (_unsaved(cutouts) or not saved):
            aside = cutouts / UNSAVED / clock.now("milliseconds").replace(":", "-")
            aside.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(held), str(aside))
        shutil.rmtree(held, ignore_errors=True)
        for path in [*images_in(cutouts), cutouts / ANCHORS]:
            path.unlink(missing_ok=True)
        if not with_work:
            return
        version = self.folder_of(n)
        _snapshot(version, cutouts, move=False)
        shutil.copytree(version / kept_work.DIRNAME, held)

    def forget(self, n: int, holds: Holds | None = None) -> None:
        """Drop version ``n``'s frames and its row (``forget_all``)."""
        self.forget_all([n], holds)

    def forget_all(self, numbers: Collection[int], holds: Holds | None = None) -> None:
        """Drop these versions' frames and rows, all or none. Refused, nothing dropped, for one
        the set has not (``versions.no_version``), one the set keeps (the first, the current,
        edit's, what the current pick was made from: ``versions.keep_this_one``) and one
        ``holds`` names (``versions.in_use``). A number is never made again (``last``)."""
        with _LOCK:
            data = self._data()
            gone = set(numbers)
            _refuse_kept(data, gone, kept_why(self.as_dict()), holds or {})
            data["last"] = self._next(data) - 1
            data["versions"] = [v for v in data["versions"] if int(v["n"]) not in gone]
            for n in gone:
                shutil.rmtree(self.root / str(n), ignore_errors=True)
            self._write(data)

    def replace(self, previous: int, made: int, holds: Holds | None = None) -> Replaced:
        """Version ``previous`` (the current before the save that made ``made``) forgotten, as a
        save asked to replace it: kept, with why, when the set keeps it or ``holds`` names it
        (``every_kept``), else its frames and row gone and ``made``'s row saying it replaced it.
        The number is never made again (``last``)."""
        with _LOCK:
            data = self._data()
            kept = every_kept(self.as_dict(), holds).get(previous)
            if kept is not None or not any(int(v["n"]) == previous for v in data["versions"]):
                return {"n": previous, "kept": kept}
            data["last"] = self._next(data) - 1
            data["versions"] = [v for v in data["versions"] if int(v["n"]) != previous]
            for row in data["versions"]:
                if int(row["n"]) == made:
                    row["replaced"] = previous
            shutil.rmtree(self.root / str(previous), ignore_errors=True)
            self._write(data)
            return {"n": previous, "kept": None}

    def reset(self) -> None:
        """Forget every version after the first: the set's own frames were replaced."""
        with _LOCK:
            shutil.rmtree(self.root, ignore_errors=True)

    def adopt(self, picked: Path, cutouts: Path, cutouts_current: bool) -> None:
        """Read a set from before versions into them, once: its picks and current cutouts."""
        with _LOCK:
            if self.exists():
                return
            data = self._first()
            if images_in(picked):
                count = len(images_in(picked))
                # Picked from the set's own frames: picking again offers every one of them.
                version = self._add(
                    data, picked, what=f"picked {count}", detail=None, by="pick", base=1
                )
                data["edit_base"] = version.n
            if cutouts_current and images_in(cutouts):
                self._add(
                    data,
                    cutouts,
                    what="cut out",
                    detail=None,
                    by="edit",
                    base=int(data["edit_base"]),
                    work=kept_work.folder(cutouts),
                )
            self._write(data)


def _refuse_kept(data: StoredVersions, gone: set[int], own: dict[int, Kept], holds: Holds) -> None:
    """Refuse forgetting ``gone`` when one is no version of the set, one it keeps (``own``) or one
    something holds (``holds``)."""
    have = {int(v["n"]) for v in data["versions"]}
    for n in sorted(gone):
        if n not in have:
            raise Missing("versions.no_version", "no version {version}", version=n)
        if n in own:
            raise Invalid(
                "versions.keep_this_one",
                "v{version} is the first, the current, edit's or what the current pick was made "
                "from; it stays",
                version=n,
            )
        if n in holds:
            held = holds[n]
            raise Conflict(
                "versions.in_use",
                "v{version} is used by {by}; it stays",
                version=n,
                by=held.get("name") or held["why"],
            )


def _edit_base_of(row: VersionRow, kept: set[int], folder: Path) -> int:
    """The version edit works on once ``row``'s is the current: what it was made on when it was
    an edit save (edit lays the hand work kept with it, in ``folder``, on that, not on its own
    cutouts), else itself. An edit whose base is no longer kept (forgotten, pruned), or saved
    before its work was kept with it (2026-11-23), is worked on itself."""
    n, base = int(row["n"]), row.get("base")
    has_work = (folder / kept_work.DIRNAME).is_dir()
    if row.get("by") == "edit" and base and int(base) in kept and has_work:
        return int(base)
    return n


def _work_kept(versions: Versions, data: StoredVersions) -> bool:
    """Whether the newest edit save keeps its hand work (``<n>/.edit/``): the work in hand, as
    last saved, is kept with a version. Not so for one saved before 2026-11-23."""
    edits = [int(v["n"]) for v in data["versions"] if v.get("by") == "edit"]
    return not edits or (versions.folder_of(max(edits)) / kept_work.DIRNAME).is_dir()


def _unsaved(cutouts: Path) -> bool:
    """Whether edit's hand work beside ``cutouts`` changed since its cutouts were last saved."""
    when = kept_work.state(cutouts)
    return when["saved"] is None or (when["changed"] or "") > when["saved"]


def _version(raw: VersionRow) -> Version:
    base = raw.get("base")
    mark = raw.get("mark")
    return Version(
        n=int(raw["n"]),
        what=str(raw.get("what") or ""),
        detail=raw.get("detail"),
        at=raw.get("at"),
        count=int(raw.get("count") or 0),
        by=raw.get("by") or "import",
        base=int(base) if base else None,
        mark=mark or None,
        replaced=raw.get("replaced"),
    )


def _snapshot(source: Path, target: Path, *, move: bool) -> None:
    """The files directly in ``source`` (frames, their manifest, anchors) into ``target``.

    Moved when ``source`` is a scratch folder nothing else reads. Otherwise copied file by file,
    a real copy from a folder a stage writes over in place (edit's cutouts), so the version keeps
    what it was."""
    target.parent.mkdir(parents=True, exist_ok=True)
    if move:
        shutil.move(str(source), str(target))
        return
    target.mkdir(parents=True, exist_ok=True)
    for path in sorted(Path(source).iterdir()):
        if not path.is_file():
            continue
        shutil.copy2(path, target / path.name)
