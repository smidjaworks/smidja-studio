"""What a project holds that can be made again, and deleting it.

A *rule* is one kind of prunable thing. It only looks: ``scan`` answers the candidates it finds
in one project, each with the paths it would delete. Deleting is one function here, so a rule
never touches the disk, every path is checked to lie inside the project, and the page that
lists the rules needs no code of its own for a new one.

Adding a rule is one ``@rule(...)`` function below. Its ``risk`` says how the page treats it:

- ``safe``: redrawn on use, ticked for the person.
- ``costly``: the work can be redone but takes a run, ticked for the person.
- ``way-back``: the only copy of a step, never ticked for the person.
"""

from __future__ import annotations

import shutil
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from sprite_workbench import anchors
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


@dataclass(frozen=True)
class Candidate:
    """Something a rule would delete. ``set`` is the frame set it belongs to, if one does;
    ``whole`` says it is that set itself, which goes through the host's own remove."""

    key: str
    set: str | None
    paths: tuple[Path, ...]
    bytes: int
    whole: bool = False


@dataclass(frozen=True)
class Rule:
    id: str
    label: str
    hint: str
    risk: str
    scan: Callable[[Target], list[Candidate]]

    @property
    def default(self) -> bool:
        return self.risk != "way-back"


RULES: list[Rule] = []


def rule(id: str, label: str, hint: str, risk: str):
    """Register a scan function as a rule."""
    if risk not in RISKS:
        raise ValueError(f"risk is one of {RISKS}, not {risk!r}")
    if any(r.id == id for r in RULES):
        raise ValueError(f"a rule {id!r} is already registered")

    def register(scan: Callable[[Target], list[Candidate]]):
        RULES.append(Rule(id, label, hint, risk, scan))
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
    "Redrawn compose frames",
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
    "Thumbnails",
    "Made again from each picture the next time it is shown.",
    "safe",
)
def thumbnails(target: Target) -> list[Candidate]:
    folder = state_dir(target.folder) / THUMBS
    if not folder.is_dir():
        return []
    return [Candidate("thumbs", None, (folder,), set_admin.path_bytes(folder))]


@rule(
    "built-versions",
    "Older versions of sets that were built",
    "The current version stays; going back to a cleared one is no longer possible.",
    "safe",
)
def built_versions(target: Target) -> list[Candidate]:
    found = []
    for name in _owned(target):
        if not _built(target, name):
            continue
        paths = (
            *set_admin.older_versions(target.output_root, name),
            *(p for p in [target.output_root / "picked" / name] if p.is_dir()),
        )
        if paths:
            found.append(Candidate(name, name, paths, sum(set_admin.path_bytes(p) for p in paths)))
    return found


@rule(
    "built-cutouts",
    "Cutouts of sets that were built",
    "Costs a background-removal run to redo.",
    "costly",
)
def built_cutouts(target: Target) -> list[Candidate]:
    return _stage_folder(target, "cutouts")


@rule(
    "source-sets",
    "Sets other sets were made from",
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
    "Pictures taken off the board",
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
    "Drawings taken off the board",
    "Drawn on a board, then rubbed out, changed or removed: no board, removed or not, names them.",
    "way-back",
)
def board_vectors(target: Target) -> list[Candidate]:
    return [
        Candidate(p.name, None, (p,), p.stat().st_size)
        for p in Boards(target.folder).unused_vectors()
    ]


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


def prune(
    target: Target, rule_id: str, keys: list[str], remove_set: Callable[[str], object]
) -> list[dict]:
    """Delete the candidates of one rule that carry these keys; a key the rule no longer finds
    is left alone. ``remove_set`` is the host's remove, for a candidate that is a whole set.
    Answers what went, one row per candidate."""
    chosen = next((r for r in RULES if r.id == rule_id), None)
    if chosen is None:
        raise Missing("prune.rule_missing", "no clean-up rule {id}", id=rule_id)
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
            for path in c.paths:
                shutil.rmtree(path, ignore_errors=True) if path.is_dir() else path.unlink(
                    missing_ok=True
                )
        gone.append({"rule": rule_id, "key": c.key, "set": c.set, "bytes": c.bytes})
    return gone
