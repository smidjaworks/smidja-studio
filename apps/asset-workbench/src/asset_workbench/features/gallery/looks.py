"""The gallery's "by look" groups: renders sorted into the characters they show.

One ``looks.json`` in the project, written whole each time: the describe pipeline used,
when, and the groups (``{summary, ids, tag, name, tags, struck}``), the largest first. Read fresh, and against
the renders still held, so a render that has dropped out of the index drops out of its
group rather than leaving a hole; a group left with none is gone.

Each group also tags its renders (``tag``: ``look-a`` unless renamed), so a look can be
filtered on in the grid, searched, and carried to the library on keep like any tag. The
group the model could not place has no tag, since it is not one character. This module
says which tags go where (``retag``); the caller writes them through the renders' marks.

A look also carries the tags the writer picked for what makes it that character (``tags``: red
hair, blue robe, ...), put on its renders with the look tag, and the ones struck from it
(``struck``), kept so a strike can be taken back. ``name`` is what the look is called in its
head (the writer's, or one typed; None shows "look A").
"""

from __future__ import annotations

from pathlib import Path

from sprite_workbench.web.errors import Invalid

from ... import clock
from ...marks import clean_tags
from ...projectdir import project_file

# Most tags a look puts on its renders besides its look tag, so a render keeps room for its own.
MAX_LOOK_TAGS = 8
MAX_STRUCK = 24
MAX_NAME = 40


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
            groups.append(
                {"summary": str(group.get("summary") or ""), "ids": ids, "tag": tag} | _words(group)
            )
    if not groups:
        return None
    return {"workflow": data.get("workflow"), "made": data.get("made"), "groups": groups}


def _words(group: dict) -> dict:
    """A group's name, tags and struck tags as they are kept (none for a file written before
    looks had them)."""
    name = group.get("name")

    def listed(key: str, most: int) -> list[str]:
        value = group.get(key)
        return clean_tags(value, strict=False)[:most] if isinstance(value, list) else []

    return {
        "name": name if isinstance(name, str) and name else None,
        "tags": listed("tags", MAX_LOOK_TAGS),
        "struck": listed("struck", MAX_STRUCK),
    }


def save(folder: Path, workflow: str | None, groups: list[dict], made: str | None = None) -> dict:
    looks = {
        "workflow": workflow,
        "made": made or clock.now(),
        "groups": [
            {"summary": g["summary"], "ids": list(g["ids"]), "tag": g.get("tag")} | _words(g)
            for g in groups
        ],
    }
    project_file(folder, "looks").write(looks)
    return looks


def look_tags(group: dict) -> list[str]:
    """What a group puts on its renders: its look tag first, then the tags kept for it."""
    tags = [group["tag"]] if group.get("tag") else []
    return tags + [tag for tag in group.get("tags") or [] if tag not in tags]


def retag(before: list[dict], after: list[dict]) -> dict[str, tuple[list[str], list[str]]]:
    """``{render id: (tags to add, tags to remove)}`` to go from the groups ``before`` to
    ``after``: each render loses the look's tags it had and gains the ones it has now, its look
    tag first. A render whose tags do not change is left out."""
    had = {i: look_tags(g) for g in before for i in g["ids"]}
    has = {i: look_tags(g) for g in after for i in g["ids"]}
    changes = {}
    for render in set(had) | set(has):
        old, new = had.get(render, []), has.get(render, [])
        add = [tag for tag in new if tag not in old]
        remove = [tag for tag in old if tag not in new]
        if add or remove:
            changes[render] = (add, remove)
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
        tagged.append(dict(group, ids=list(group["ids"]), tag=default_tag(count)))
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
    # A tag a look keeps is no look's own tag either, or moving a render would mix the two.
    if any(g.get("tag") == tag for at, g in enumerate(groups) if at != group) or any(
        tag in (g.get("tags") or []) for g in groups
    ):
        raise Invalid("looks.tag_taken", "another look is already tagged {tag}", tag=tag)
    groups[group]["tag"] = tag
    return groups


def edited(looks: dict, group: int, change: dict) -> list[dict]:
    """The groups with group ``group`` changed by ``change``: ``name`` (blank is back to
    "look A"), ``tags`` (the ones kept, put on its renders) and ``struck`` (the ones said no
    to); a key left out leaves that as it was, and a tag both kept and struck is kept.

    Refused: a kept tag that is a look's own tag, more than ``MAX_LOOK_TAGS``, a name too long.
    """
    groups: list[dict] = [dict(g, ids=list(g["ids"])) for g in looks["groups"]]
    if not 0 <= group < len(groups):
        raise Invalid("looks.no_group", "no such group")
    target = groups[group]
    if "name" in change:
        target["name"] = _name(change["name"])
    if change.get("tags") is not None:
        target["tags"] = _kept(groups, target, change["tags"])
    struck = change.get("struck")
    struck = clean_tags(struck if struck is not None else target.get("struck") or [], strict=False)
    target["struck"] = [tag for tag in struck if tag not in (target.get("tags") or [])][:MAX_STRUCK]
    return groups


def _name(text: str | None) -> str | None:
    name = " ".join((text or "").split())
    if len(name) > MAX_NAME:
        raise Invalid(
            "looks.name_too_long", "a look's name can be at most {max} characters", max=MAX_NAME
        )
    return name or None


def _kept(groups: list[dict], target: dict, tags: list[str]) -> list[str]:
    """``tags`` cleaned as the marks keep them, the look's own tag left out."""
    kept = [tag for tag in clean_tags(tags) if tag != target.get("tag")]
    taken = next((tag for tag in kept if any(g.get("tag") == tag for g in groups)), None)
    if taken:
        raise Invalid("looks.tag_is_a_look", "{tag} is a look's own tag", tag=taken)
    if len(kept) > MAX_LOOK_TAGS:
        raise Invalid(
            "looks.too_many_tags",
            "a look can put at most {max} tags on its pictures",
            max=MAX_LOOK_TAGS,
        )
    return kept
