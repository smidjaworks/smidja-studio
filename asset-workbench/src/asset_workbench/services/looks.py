"""The gallery's "by look" groups: renders sorted into the characters they show.

One ``looks.json`` in the project, written whole each time: the describe pipeline used,
when, and the groups (``{summary, ids, tag}``), the largest first. Read fresh, and against
the renders still held, so a render that has dropped out of the index drops out of its
group rather than leaving a hole; a group left with none is gone.

Each group also tags its renders (``tag``: ``look-a`` unless renamed), so a look can be
filtered on in the grid, searched, and carried to the library on keep like any tag. The
group the model could not place has no tag, since it is not one character. This module
says which tags go where (``retag``); the caller writes them through the renders' marks.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from workbench_core.jsonstore import write_atomic

from ..marks import clean_tags
from ..projectdir import state_file

FILE = "looks.json"


def letter(at: int) -> str:
    return chr(ord("a") + at % 26) + (str(at // 26) if at >= 26 else "")


def default_tag(at: int) -> str:
    return f"look-{letter(at)}"


def clean_tag(text: str) -> str:
    """One tag as the marks keep it (lower case, at most 24 characters); blank is refused."""
    tags = clean_tags([text])
    if not tags:
        raise ValueError("a look's tag cannot be blank")
    return tags[0]


def read(folder: Path, held: set[str]) -> dict | None:
    """The saved groups, keeping only renders in ``held``; None when there are none."""
    try:
        data = json.loads(state_file(folder, FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("groups"), list):
        return None
    groups = []
    for group in data["groups"]:
        if not isinstance(group, dict) or not isinstance(group.get("ids"), list):
            continue
        ids = [i for i in group["ids"] if isinstance(i, str) and i in held]
        if ids:
            # A file written before looks were tagged has none; the next grouping adds them.
            tag = group.get("tag") if isinstance(group.get("tag"), str) else None
            groups.append({"summary": str(group.get("summary") or ""), "ids": ids, "tag": tag})
    if not groups:
        return None
    return {"workflow": data.get("workflow"), "made": data.get("made"), "groups": groups}


def save(folder: Path, workflow: str | None, groups: list[dict], made: str | None = None) -> dict:
    looks = {
        "workflow": workflow,
        "made": made or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "groups": [{"summary": g["summary"], "ids": list(g["ids"]), "tag": g.get("tag")} for g in groups],
    }
    write_atomic(state_file(folder, FILE), json.dumps(looks, indent=2))
    return looks


def retag(before: list[dict], after: list[dict]) -> dict[str, tuple[list[str], list[str]]]:
    """``{render id: (tags to add, tags to remove)}`` to go from the groups ``before`` to
    ``after``: each render loses the look tag it had and gains the one it has now. A render
    whose tag does not change is left out."""
    had = {i: g["tag"] for g in before for i in g["ids"] if g.get("tag")}
    has = {i: g["tag"] for g in after for i in g["ids"] if g.get("tag")}
    changes = {}
    for render in set(had) | set(has):
        old, new = had.get(render), has.get(render)
        if old != new:
            changes[render] = ([new] if new else [], [old] if old else [])
    return changes


def merged(looks: dict, group: int, into: int) -> list[dict]:
    """The groups with group ``group`` folded into group ``into`` (both counted from 0)."""
    groups = [dict(g, ids=list(g["ids"])) for g in looks["groups"]]
    if not (0 <= group < len(groups) and 0 <= into < len(groups)) or group == into:
        raise ValueError("choose two different groups to merge")
    groups[into]["ids"] += [i for i in groups[group]["ids"] if i not in groups[into]["ids"]]
    del groups[group]
    return groups


def renamed(looks: dict, group: int, tag: str) -> list[dict]:
    """The groups with group ``group``'s tag set to ``tag``, refused if another group has it."""
    groups = [dict(g, ids=list(g["ids"])) for g in looks["groups"]]
    if not 0 <= group < len(groups):
        raise ValueError("no such group")
    tag = clean_tag(tag)
    if any(g.get("tag") == tag for at, g in enumerate(groups) if at != group):
        raise ValueError(f"another look is already tagged {tag}")
    groups[group]["tag"] = tag
    return groups
