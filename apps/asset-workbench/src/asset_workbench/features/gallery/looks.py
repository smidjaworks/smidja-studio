"""The gallery's "by look" groups: renders sorted into the characters they show.

One ``looks.json`` in the project, written whole each time: the describe pipeline used,
when, and the groups (``{id, summary, ids, name}``), the largest first. Read fresh, and against
the renders still held, so a render that has dropped out of the index drops out of its
group rather than leaving a hole; a group left with none is gone.

A group's tags (``tag``, ``tags``, ``struck`` below) are not in the file: they are the game's tag
rows, linked to the group's ``id`` (``look_tags``, through ``TagService``), so a tag renamed,
merged or removed in the tags tab is renamed or gone here too with no file written. An older file
that kept them (or has groups with no ``id``) gives them to the catalog once when it is read,
and is written again without them. The page reads the groups as it always did: with their tags,
without their ``id`` (``public``).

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

import logging
from collections.abc import Mapping
from pathlib import Path

from sprite_workbench.web.errors import Invalid

from ... import clock
from ...catalog.db.base import new_id
from ...projectdir import project_file
from ...services import tag_service
from ...services.tag_service import LookWords

_log = logging.getLogger(__name__)

# Most words a look group carries to put on its renders besides its look tag (the writer's, or
# kept in the group's head): a group's own size, never a picture's cap. A picture's is MAX_TAGS,
# and a look's words are the app's there, so they never push out one typed.
MAX_LOOK_TAGS = 8
MAX_STRUCK = 24
MAX_NAME = 40
# What a group kept in looks.json before its tags were rows of the catalog.
_OLD_WORDS = ("tag", "tags", "struck")


def letter(at: int) -> str:
    return chr(ord("a") + at % 26) + (str(at // 26) if at >= 26 else "")


def default_tag(at: int) -> str:
    return f"look-{letter(at)}"


def clean_tag(text: str) -> str:
    """One tag as the marks keep it (lower case, at most 24 characters); blank is refused."""
    tag = tag_service.one(text)
    if tag is None:
        raise Invalid("looks.tag_blank", "a look's tag cannot be blank")
    return tag


def _listed(value: object) -> list[object]:
    return value if isinstance(value, list) else []


def _file_words(group: Mapping[str, object]) -> LookWords:
    """The tags an older looks.json kept on a group, as stored names (none when it kept none)."""
    tag = group.get("tag")
    return LookWords(
        tag=tag if isinstance(tag, str) and tag else None,
        tags=tag_service.words(_listed(group.get("tags"))),
        struck=tag_service.words(_listed(group.get("struck"))),
    )


def _groups_in(data: object) -> list[dict[str, object]]:
    groups = data.get("groups") if isinstance(data, dict) else None
    return [g for g in groups if isinstance(g, dict)] if isinstance(groups, list) else []


def _file(folder: Path) -> dict[str, object]:
    """``looks.json`` as kept now: each group with its ``id``, its tags in the catalog. An older
    file is brought up to that once: each group is given an id, the tags it kept become its rows
    and the file is written without them. A catalog that cannot be written to now leaves the file
    as it was (its groups read with the tags it keeps) for the next read."""
    file = project_file(folder, "looks")
    data = file.read()
    old = [
        g
        for g in _groups_in(data)
        if not isinstance(g.get("id"), str) or any(key in g for key in _OLD_WORDS)
    ]
    if not old:
        return data
    for group in old:
        if not isinstance(group.get("id"), str):
            group["id"] = new_id()
    try:
        with tag_service.writing(folder) as tags:
            for group in old:
                tags.set_look(str(group["id"]), _file_words(group))
    except Exception:  # noqa: BLE001 -- the groups still read; their tags move on the next read
        _log.warning("the looks of %s keep their tags in looks.json for now", folder, exc_info=True)
        return data
    for group in old:
        for key in _OLD_WORDS:
            group.pop(key, None)
    file.write(data)
    return data


def settle(folder: Path) -> None:
    """Bring an older ``looks.json`` up to date (``_file``) in a transaction of its own: before a
    change of the vocabulary, so the names it still keeps are rows the change reaches, never names
    read back after it."""
    _file(folder)


def _words(group: Mapping[str, object], stored: LookWords) -> dict[str, object]:
    """A group's name and its tags, as the page reads them."""
    name = group.get("name")
    return {
        "name": name if isinstance(name, str) and name else None,
        "tag": stored.tag,
        "tags": stored.tags[:MAX_LOOK_TAGS],
        "struck": stored.struck[:MAX_STRUCK],
    }


def read(folder: Path, held: set[str]) -> dict | None:
    """The saved groups, keeping only renders in ``held``, each with its id and its tags; None
    when there are none."""
    data = _file(folder)
    found: list[tuple[dict[str, object], list[str]]] = []
    for group in _groups_in(data):
        ids = [i for i in _listed(group.get("ids")) if isinstance(i, str) and i in held]
        if ids:
            found.append((group, ids))
    if not found:
        return None
    with tag_service.reading(folder) as tags:
        stored: dict[str, LookWords] = (
            {} if tags is None else tags.looks(str(g["id"]) for g, _ in found)
        )
    groups = [
        {"id": group["id"], "summary": str(group.get("summary") or ""), "ids": ids}
        | _words(
            group,
            # Read before the catalog could take them (``_file``): the file's own.
            _file_words(group)
            if any(key in group for key in _OLD_WORDS)
            else stored.get(str(group["id"]), LookWords()),
        )
        for group, ids in found
    ]
    return {"workflow": data.get("workflow"), "made": data.get("made"), "groups": groups}


def members(folder: Path, held: set[str]) -> list[list[str]]:
    """Each saved group's renders among ``held``, as the file keeps them; nothing is written and
    the catalog is not read (a caller may be holding it)."""
    groups = _groups_in(project_file(folder, "looks").read())
    found = [[i for i in _listed(g.get("ids")) if isinstance(i, str) and i in held] for g in groups]
    return [ids for ids in found if ids]


def public(looks: Mapping[str, object] | None) -> dict[str, object] | None:
    """The looks as the page reads them: a group without its ``id``."""
    if looks is None:
        return None
    groups = [{k: v for k, v in g.items() if k != "id"} for g in _groups_in(looks)]
    return {**looks, "groups": groups}


def save(folder: Path, workflow: str | None, groups: list[dict], made: str | None = None) -> dict:
    """Keep ``groups``: which renders each holds in looks.json, its tags as the catalog's rows
    (a group no longer there loses its). The looks as ``read`` answers them."""
    before = {str(g["id"]) for g in _groups_in(_file(folder)) if isinstance(g.get("id"), str)}
    kept = [dict(g, id=g["id"] if isinstance(g.get("id"), str) else new_id()) for g in groups]
    with tag_service.writing(folder) as tags:
        stored = {
            g["id"]: tags.set_look(
                g["id"],
                LookWords(
                    tag=g.get("tag") or None,
                    tags=tag_service.words(_listed(g.get("tags")), most=MAX_LOOK_TAGS),
                    struck=tag_service.words(_listed(g.get("struck")), most=MAX_STRUCK),
                ),
            )
            for g in kept
        }
        tags.forget_looks(before - set(stored))
    looks = {
        "workflow": workflow,
        "made": made or clock.now(),
        "groups": [
            {"id": g["id"], "summary": g["summary"], "ids": list(g["ids"]), "name": g.get("name")}
            for g in kept
        ],
    }
    project_file(folder, "looks").write(looks)
    return {
        **looks,
        "groups": [
            {"id": g["id"], "summary": g["summary"], "ids": list(g["ids"])}
            | _words(g, stored[g["id"]])
            for g in kept
        ],
    }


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
    struck = tag_service.words(struck if struck is not None else target.get("struck") or [])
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
    kept = [tag for tag in tag_service.typed(tags) if tag != target.get("tag")]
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
