"""The gallery's "by look" groups: renders sorted into the characters they show.

One ``looks.json`` in the project, written whole each time: the describe pipeline used,
when, and the groups (``{summary, ids}``), the largest first. Read fresh, and against the
renders still held, so a render that has dropped out of the index drops out of its group
rather than leaving a hole; a group left with none is gone.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from workbench_core.jsonstore import write_atomic

FILE = "looks.json"


def read(folder: Path, held: set[str]) -> dict | None:
    """The saved groups, keeping only renders in ``held``; None when there are none."""
    try:
        data = json.loads((Path(folder) / FILE).read_text(encoding="utf-8"))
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
            groups.append({"summary": str(group.get("summary") or ""), "ids": ids})
    if not groups:
        return None
    return {"workflow": data.get("workflow"), "made": data.get("made"), "groups": groups}


def save(folder: Path, workflow: str, groups: list[dict]) -> dict:
    looks = {
        "workflow": workflow,
        "made": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "groups": [{"summary": g["summary"], "ids": list(g["ids"])} for g in groups],
    }
    write_atomic(Path(folder) / FILE, json.dumps(looks, indent=2))
    return looks


def merge(folder: Path, held: set[str], group: int, into: int) -> dict:
    """Move every render of group ``group`` into group ``into`` (both counted from 0) and save."""
    looks = read(folder, held)
    if looks is None:
        raise ValueError("nothing is grouped by look yet")
    groups = looks["groups"]
    if not (0 <= group < len(groups) and 0 <= into < len(groups)) or group == into:
        raise ValueError("choose two different groups to merge")
    groups[into]["ids"] += [i for i in groups[group]["ids"] if i not in groups[into]["ids"]]
    del groups[group]
    return save(folder, looks["workflow"], groups)
