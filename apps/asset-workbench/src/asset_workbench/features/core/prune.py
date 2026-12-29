"""What a project holds that can be made again, and deleting it.

A *rule* is one kind of prunable thing. It only looks: ``scan`` answers the candidates it finds
in one project, each with the paths it would delete. Deleting is one function here, so a rule
never touches the disk, every path is checked to lie inside the project, and the page that
lists the rules needs no code of its own for a new one.

Adding a rule is one ``@rule(...)`` function below. Its ``risk`` says how the page treats it:

- ``safe``: redrawn on use, ticked for the person.
- ``costly``: the work can be redone but takes a run, ticked for the person.
- ``way-back``: the only copy of a step, never ticked for the person.

A rule may have one ``knob``, a whole number the person sets on its row (how many of each set's
older versions stay): the page sends it with the plan and with the prune, by the knob's id, and
the rule reads it from ``Target.knobs``. Nothing is pruned on its own: a rule runs only when the
person prunes.
"""

from __future__ import annotations

import shutil
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from sprite_workbench import anchors
from sprite_workbench import versions as set_versions
from sprite_workbench.web.errors import Missing

from ... import frameset
from ...board import Boards
from ...projectdir import state_dir
from ...services import set_admin
from ...services.thumbs_cache import FOLDER as THUMBS

RISKS = ("safe", "costly", "way-back")


@dataclass(frozen=True)
class Target:
    """One project as the rules see it."""

    folder: Path
    output_root: Path
    sets: list[frameset.ListedSet]
    used: dict[str, list[str]] = field(default_factory=dict)  # set name -> catalog entries using it
    active: str | None = None  # the set the project has open, when it is open
    # set name -> its catalog id (ADR 0007): the sheets started from a set name it by its id.
    ids: dict[str, str] = field(default_factory=dict)
    # A rule's knob by its id, as the person set it; a knob not sent is at its default.
    knobs: dict[str, int] = field(default_factory=dict)
    # set name -> the versions of it a sheet, a catalog link or the library names
    # (services/version_holds.py): never cleared.
    holds: Callable[[str], Mapping[int, set_versions.Kept]] = lambda _name: {}
    # The game's recordings of spoken lines that no take names (catalog/voice_files.py).
    recordings: Callable[[], list[Path]] = list
    # The game's sound effects that no take names (catalog/voice_files.py).
    effects: Callable[[], list[Path]] = list

    def knob(self, rule_id: str) -> int:
        """The value of the knob of the rule ``rule_id``: as sent, else its default."""
        chosen = next(r for r in RULES if r.id == rule_id).knob
        assert chosen is not None, f"{rule_id} has no knob"
        return max(chosen.low, self.knobs.get(chosen.id, chosen.default))


@dataclass(frozen=True)
class Candidate:
    """Something a rule would delete. ``set`` is the frame set it belongs to, if one does;
    ``whole`` says it is that set itself, which goes through the host's own remove."""

    key: str
    set: str | None
    paths: tuple[Path, ...]
    bytes: int
    whole: bool = False
    # What of the set goes, in short ("v2", "v5"), and how many there are: a set's versions.
    parts: tuple[str, ...] = ()
    of: int | None = None
    # Done instead of deleting ``paths`` one by one, when the owner must (a set's versions file):
    # what it leaves of ``paths`` is deleted after.
    remove: Callable[[], object] | None = None


@dataclass(frozen=True)
class Knob:
    """A rule's one setting: a whole number from ``low``, ``default`` until the person sets it."""

    id: str
    default: int
    low: int = 0
    high: int = 99


@dataclass(frozen=True)
class Rule:
    id: str
    label: str
    hint: str
    risk: str
    scan: Callable[[Target], list[Candidate]]
    knob: Knob | None = None

    @property
    def default(self) -> bool:
        return self.risk != "way-back"


RULES: list[Rule] = []


def rule(id: str, label: str, hint: str, risk: str, knob: Knob | None = None):
    """Register a scan function as a rule."""
    if risk not in RISKS:
        raise ValueError(f"risk is one of {RISKS}, not {risk!r}")
    if any(r.id == id for r in RULES):
        raise ValueError(f"a rule {id!r} is already registered")

    def register(scan: Callable[[Target], list[Candidate]]):
        RULES.append(Rule(id, label, hint, risk, scan, knob))
        return scan

    return register


def _owned(target: Target):
    """The sets the stages can have written outputs for: not a folder opened as it is."""
    return [s["name"] for s in target.sets if not s.get("external")]


def _names(target: Target) -> list[str]:
    """Every set's name, so a set named ``<name>.<more>`` keeps its own outputs."""
    return [s["name"] for s in target.sets]


def _outputs(target: Target, name: str) -> dict[str, list[Path]]:
    """What the stages wrote for the set ``name``, the sheets started from it by its id too."""
    return set_admin.outputs(target.output_root, name, _names(target), target.ids.get(name))


def _built(target: Target, name: str) -> bool:
    """Whether a sheet or an animation was made from the set: what it came to, so the older
    versions and cutouts on the way there are only a way to redo it."""
    found = _outputs(target, name)
    return bool(found["sheets"] or found["animations"])


def _hand_made(folder: Path) -> bool:
    """Whether a stage's folder holds what no rerun gives back: edit's kept hand work
    (sprite_workbench.work), or points placed by hand (what a scene's layers ride), which a
    folder saved before the work was kept, or written by the command line, holds alone."""
    return (folder / ".edit").is_dir() or (folder / anchors.FILE).is_file()


def _stage_folder(target: Target, kind: str) -> list[Candidate]:
    found = []
    for name in _owned(target):
        if not _built(target, name):
            continue
        paths = tuple(p for p in _outputs(target, name)[kind] if not _hand_made(p))
        if paths:
            found.append(Candidate(name, name, paths, sum(set_admin.path_bytes(p) for p in paths)))
    return found


@rule(
    "compose-cache",
    "redrawn compose frames",
    "Drawn again the next time compose needs them.",
    "safe",
)
def compose_cache(target: Target) -> list[Candidate]:
    root = target.output_root / "compose"
    if not root.is_dir():
        return []
    found = []
    for folder in sorted(root.glob("*-drawn")):
        if folder.is_dir():
            name = folder.name[: -len("-drawn")]
            found.append(
                Candidate(
                    name,
                    name if name in _owned(target) else None,
                    (folder,),
                    set_admin.path_bytes(folder),
                )
            )
    return [c for c in found if c.bytes]


@rule(
    "thumbnails",
    "thumbnails",
    "Made again from each picture the next time it is shown.",
    "safe",
)
def thumbnails(target: Target) -> list[Candidate]:
    folder = state_dir(target.folder) / THUMBS
    if not folder.is_dir():
        return []
    return [Candidate("thumbs", None, (folder,), set_admin.path_bytes(folder))]


# The id is the one it had while it cleared only sets with a sheet: kept, so a pruned event and
# a person's habit still name it.
VERSIONS_RULE = "built-versions"


@rule(
    VERSIONS_RULE,
    "older versions of every set",
    "Each set keeps its newest few, and every version in use: the first, the current, edit's, "
    "and any a sheet, a link or the library names. Going back to a cleared one is no longer "
    "possible.",
    "safe",
    Knob("keep", default=2),
)
def built_versions(target: Target) -> list[Candidate]:
    found = []
    keep = target.knob(VERSIONS_RULE)
    for name in _owned(target):
        candidate = _older_versions(target, name, keep)
        if candidate is not None:
            found.append(candidate)
    return found


def _older_versions(target: Target, name: str, keep: int) -> Candidate | None:
    """The versions of the set ``name`` a clear-out keeping the ``keep`` newest of those not in
    use removes (``versions.older``), and, once the set was built into a sheet or an animation,
    picks left from before versions (not read in yet, they are its newest); None for nothing."""
    held = set_versions.stored(target.output_root, name)
    holds = target.holds(name) if held else {}
    gone = set_versions.older(held, holds, keep=keep) if held else []
    root = set_versions.root_of(target.output_root, name)
    picked = target.output_root / "picked" / name
    legacy = [picked] if picked.is_dir() and _built(target, name) else []
    paths = (*(root / str(n) for n in gone), *legacy)
    if not paths:
        return None
    folder = frameset.set_path(target.folder, name)
    return Candidate(
        name,
        name,
        paths,
        sum(set_admin.path_bytes(p) for p in paths),
        parts=tuple(f"v{n}" for n in gone),
        of=len(held["versions"]) if held else None,
        remove=(lambda: set_versions.Versions(folder, target.output_root).forget_all(gone, holds))
        if gone
        else None,
    )


@rule(
    "built-cutouts",
    "cutouts of sets that were built",
    "Costs a background-removal run to redo.",
    "costly",
)
def built_cutouts(target: Target) -> list[Candidate]:
    return _stage_folder(target, "cutouts")


@rule(
    "source-sets",
    "sets other sets were made from",
    "The way back to the original frames: nothing else holds them.",
    "way-back",
)
def source_sets(target: Target) -> list[Candidate]:
    """A set that others were made from, that no catalog entry uses, nothing was built from
    and that is not open. The rest of the project can still be rebuilt from its children."""
    parents = {s["from"] for s in target.sets if s.get("from")}
    found = []
    for name in _owned(target):
        if name not in parents or target.used.get(name) or name == target.active:
            continue
        if any(_outputs(target, name).values()):
            continue
        found.append(
            Candidate(
                name,
                name,
                (frameset.set_path(target.folder, name),),
                set_admin.disk_bytes(target.folder, target.output_root, name),
                whole=True,
            )
        )
    return found


@rule(
    "board-pictures",
    "pictures taken off the board",
    "Dropped or pasted on a board, then removed from it: no board, removed or not, holds them.",
    "way-back",
)
def board_pictures(target: Target) -> list[Candidate]:
    return [
        Candidate(p.name, None, (p,), p.stat().st_size)
        for p in Boards(target.folder).unused_pictures()
    ]


@rule(
    "board-vectors",
    "drawings taken off the board",
    "Drawn on a board, then rubbed out, changed or removed: no board, removed or not, names them.",
    "way-back",
)
def board_vectors(target: Target) -> list[Candidate]:
    return [
        Candidate(p.name, None, (p,), p.stat().st_size)
        for p in Boards(target.folder).unused_vectors()
    ]


@rule(
    "voice-recordings",
    "recordings of lines taken out",
    "Takes of a line, a dialog or a character that is gone: nothing names them any more.",
    "way-back",
)
def voice_recordings(target: Target) -> list[Candidate]:
    return [Candidate(p.name, None, (p,), p.stat().st_size) for p in target.recordings()]


@rule(
    "sound-takes",
    "takes of sounds taken out",
    "Made for a sound, an animation or a character that is gone: nothing names them any more.",
    "way-back",
)
def sound_takes(target: Target) -> list[Candidate]:
    return [Candidate(p.name, None, (p,), p.stat().st_size) for p in target.effects()]


def scan(target: Target) -> dict[str, list[Candidate]]:
    """Every rule's candidates in one project, by rule id."""
    return {r.id: r.scan(target) for r in RULES}


def prunable_by_set(target: Target) -> dict[str, list[dict]]:
    """For each set, what a prune could free and under which rule, for the table's last column."""
    out: dict[str, list[dict]] = {}
    for r in RULES:
        for c in r.scan(target):
            if c.set:
                out.setdefault(c.set, []).append({"rule": r.id, "risk": r.risk, "bytes": c.bytes})
    return out


def _inside(target: Target, path: Path) -> bool:
    """Under the project's folder or its output root, and neither root itself: the output root
    usually lies inside the folder, and deleting it would take every stage's work."""
    resolved = path.resolve()
    roots = [root.resolve() for root in (target.folder, target.output_root)]
    return resolved not in roots and any(resolved.is_relative_to(root) for root in roots)


def rule_named(rule_id: str) -> Rule:
    """The rule ``rule_id``; refused (``prune.rule_missing``) when there is none."""
    chosen = next((r for r in RULES if r.id == rule_id), None)
    if chosen is None:
        raise Missing("prune.rule_missing", "no clean-up rule {id}", id=rule_id)
    return chosen


def prune(
    target: Target, rule_id: str, keys: list[str], remove_set: Callable[[str], object]
) -> list[dict]:
    """Delete the candidates of one rule that carry these keys; a key the rule no longer finds
    is left alone. ``remove_set`` is the host's remove, for a candidate that is a whole set.
    Answers what went, one row per candidate."""
    chosen = rule_named(rule_id)
    wanted = set(keys)
    gone = []
    for c in chosen.scan(target):
        if c.key not in wanted:
            continue
        if c.whole:
            remove_set(c.set)
        else:
            for path in c.paths:
                if not _inside(target, path):
                    raise ValueError(f"{rule_id} reached outside the project: {path}")
            if c.remove is not None:
                c.remove()
            for path in (p for p in c.paths if p.exists()):
                shutil.rmtree(path, ignore_errors=True) if path.is_dir() else path.unlink(
                    missing_ok=True
                )
        gone.append({"rule": rule_id, "key": c.key, "set": c.set, "bytes": c.bytes})
    return gone
