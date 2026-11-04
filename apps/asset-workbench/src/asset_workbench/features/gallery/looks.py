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

from pathlib import Path

from sprite_workbench.web.errors import Invalid

from ... import clock
from ...marks import clean_tags
from ...projectdir import project_file


def letter(at: int) -> str:
    return chr(ord("a") + at % 26) + (str(at // 26) if at >= 26 else "")


def default_tag(at: int) -> str:
    return f"look-{letter(at)}"


def clean_tag(text: str) -> str:
    """One tag as the marks keep it (lower case, at most 24 characters); blank is refused."""
    tags = clean_tags([text])
    if not tags:
        raise Invalid("looks.tag_blank", "a look's tag cannot be blank")
    return tags[0]


def read(folder: Path, held: set[str]) -> dict | None:
    """The saved groups, keeping only renders in ``held``; None when there are none."""
    data = project_file(folder, "looks").read()
    if not isinstance(data.get("groups"), list):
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
        "made": made or clock.now(),
        "groups": [
            {"summary": g["summary"], "ids": list(g["ids"]), "tag": g.get("tag")} for g in groups
        ],
    }
    project_file(folder, "looks").write(looks)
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


def added(
    looks: dict, into: dict[int, list[str]], new: list[dict], left: list[str], unplaced: str
) -> list[dict]:
    """The groups with new renders filed in, the existing groups keeping their place and tag.

    ``into`` maps a group (by place, from 0) to the renders it takes; ``new`` is groups
    of renders for characters no look shows (``{summary, ids}``), which take the first
    ``look-x`` tag no group has and sit before the group of unplaced renders; ``left`` are
    renders the model placed nowhere, which join that unplaced group (made if need be). A
    render that was in the unplaced group and is now filed leaves it.
    """
    groups = [dict(group, ids=list(group["ids"])) for group in looks["groups"]]
    moving = {render for ids in into.values() for render in ids}
    moving |= {render for group in new for render in group["ids"]}

    def is_unplaced(group: dict) -> bool:
        return group.get("tag") is None and group["summary"] == unplaced

    for group in groups:
        if is_unplaced(group):
            group["ids"] = [render for render in group["ids"] if render not in moving]
    for at, ids in into.items():
        if not 0 <= at < len(groups):
            raise Invalid("looks.no_group", "no such group")
        groups[at]["ids"] += [render for render in ids if render not in groups[at]["ids"]]

    fresh = _tagged(new, {group.get("tag") for group in groups})
    unplaced_at = next((at for at, group in enumerate(groups) if is_unplaced(group)), None)
    if left:
        if unplaced_at is None:
            groups.append({"summary": unplaced, "ids": [], "tag": None})
            unplaced_at = len(groups) - 1
        held = groups[unplaced_at]["ids"]
        held += [render for render in left if render not in held]
    at = len(groups) if unplaced_at is None else unplaced_at
    groups[at:at] = fresh
    return [group for group in groups if group["ids"]]


def _tagged(new: list[dict], used: set) -> list[dict]:
    """The new groups, each given the first ``look-x`` tag no group has."""
    count = 0
    tagged = []
    for group in new:
        while default_tag(count) in used:
            count += 1
        used.add(default_tag(count))
        tagged.append(
            {"summary": group["summary"], "ids": list(group["ids"]), "tag": default_tag(count)}
        )
    return tagged


def merged(looks: dict, group: int, into: int) -> list[dict]:
    """The groups with group ``group`` folded into group ``into`` (both counted from 0)."""
    groups = [dict(g, ids=list(g["ids"])) for g in looks["groups"]]
    if not (0 <= group < len(groups) and 0 <= into < len(groups)) or group == into:
        raise Invalid("looks.merge_same", "choose two different groups to merge")
    groups[into]["ids"] += [i for i in groups[group]["ids"] if i not in groups[into]["ids"]]
    del groups[group]
    return groups


def renamed(looks: dict, group: int, tag: str) -> list[dict]:
    """The groups with group ``group``'s tag set to ``tag``, refused if another group has it."""
    groups = [dict(g, ids=list(g["ids"])) for g in looks["groups"]]
    if not 0 <= group < len(groups):
        raise Invalid("looks.no_group", "no such group")
    tag = clean_tag(tag)
    if any(g.get("tag") == tag for at, g in enumerate(groups) if at != group):
        raise Invalid("looks.tag_taken", "another look is already tagged {tag}", tag=tag)
    groups[group]["tag"] = tag
    return groups
