"""The open game's one vocabulary of tags: what the game place's tags tab lists and changes.

Every tag the game's catalog items, assets, saved prompts and renders carry is one entry, with
how many of each carry it, the old spellings kept for it ("also written as") and whether it
looks like another (``catalog/tag_words.py``). Rename and merge rewrite the tag in every store
at once (the catalog file's tables, and the looks' ``looks.json``: a group's tag, the tags it
keeps and the ones struck from it) and keep the old spelling, so a tag typed that way later saves as the kept one (``marks.clean_tags``
with the aliases). Remove takes a tag off everything. *Not the same* records that look-alikes are
two tags, so the pair is no longer offered.

A render's tags live on its assets row (``GenerateStage.retag``), so the renders column counts
the rows of this game's renders that carry a tag, and a tag's total counts them once, among the
assets.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlmodel import Session

from sprite_workbench.web.errors import Exists, Invalid, Missing

from ...catalog.repository import LibraryRepository, TagRepository
from ...catalog.tag_words import look_alike_groups
from ...marks import clean_tags
from ...projectdir import project_file

if TYPE_CHECKING:
    from ...studio import Studio


def _one(text: str) -> str:
    """One tag as the marks keep it; a blank one, or a list, is refused."""
    tags = clean_tags([text])
    if len(tags) != 1:
        raise Invalid("tags.blank", "a tag cannot be blank")
    return tags[0]


def vocabulary(session: Session | None, studio: Studio) -> dict:
    """Every tag of the game, most used first, with its counts per store and its old spellings,
    and the look-alike groups (``{tag, others}``) not marked as not the same."""
    repo = TagRepository(session) if session is not None else None
    counts = repo.counts() if repo else {"catalog": {}, "assets": {}, "prompts": {}}
    renders: dict[str, int] = {}
    for tags in _render_tags(session, studio).values():
        for tag in tags:
            renders[tag] = renders.get(tag, 0) + 1
    made = repo.made() if repo else []
    aliases = repo.aliases() if repo else {}
    names = {*made, *renders, *(tag for store in counts.values() for tag in store)}
    spelled: dict[str, list[str]] = {}
    for alias, tag in sorted(aliases.items()):
        spelled.setdefault(tag, []).append(alias)
    rows = []
    for tag in names:
        row = {
            "tag": tag,
            "aliases": spelled.get(tag, []),
            "catalog": counts["catalog"].get(tag, 0),
            "assets": counts["assets"].get(tag, 0),
            "prompts": counts["prompts"].get(tag, 0),
            "renders": renders.get(tag, 0),
            "made": tag in made,
        }
        row["total"] = row["catalog"] + row["prompts"] + row["assets"]
        rows.append(row)
    rows.sort(key=lambda r: (-r["total"], r["tag"]))
    groups = look_alike_groups({r["tag"]: r["total"] for r in rows}, repo.apart() if repo else [])
    return {"tags": rows, "look_alike": groups, "aliases": aliases}


def _render_tags(session: Session | None, studio: Studio) -> dict[str, list[str]]:
    """``{row id: tags}`` of the rows of this game's renders that carry any."""
    if session is None:
        return {}
    here = str(studio.folder.resolve())
    repo = LibraryRepository(session)
    ids = [r[0] for r in repo.render_rows() if r[1] and r[2] in (here, None)]
    return repo.tags.tags_of("library", ids)


def _held(session: Session | None, studio: Studio) -> set[str]:
    return {row["tag"] for row in vocabulary(session, studio)["tags"]}


def _rewrite(session: Session, studio: Studio, mapping: dict[str, str | None]) -> dict:
    """The tags rewritten in every store; how many items of each changed (the renders among the
    assets, counted apart as the tab lists them)."""
    renders = sum(
        any(tag in mapping for tag in tags) for tags in _render_tags(session, studio).values()
    )
    changed = TagRepository(session).rewrite(mapping)
    changed["renders"] = renders
    _rewrite_looks(studio, mapping)
    return changed


def _renamed(tags: object, mapping: dict[str, str | None]) -> list[str] | None:
    """A group's list of tags with ``mapping`` applied (a tag taken off, two that became one kept
    once); None when it names none of them."""
    if not isinstance(tags, list) or not any(tag in mapping for tag in tags):
        return None
    kept = [mapping.get(tag, tag) for tag in tags]
    return list(dict.fromkeys(tag for tag in kept if tag))


def _rewrite_looks(studio: Studio, mapping: dict[str, str | None]) -> None:
    """A look group follows its renders (``looks.py`` keeps it per group): its own tag, the tags
    it puts on them and the ones struck from it. Otherwise the next retag would put a removed
    tag back."""
    file = project_file(studio.folder, "looks")
    data = file.read()
    groups = data.get("groups") if isinstance(data, dict) else None
    if not isinstance(groups, list):
        return
    touched = False
    for group in groups:
        if not isinstance(group, dict):
            continue
        if group.get("tag") in mapping:
            group["tag"] = mapping[group["tag"]]
            touched = True
        for key in ("tags", "struck"):
            renamed = _renamed(group.get(key), mapping)
            if renamed is not None:
                group[key] = [tag for tag in renamed if tag != group.get("tag")]
                touched = True
        if isinstance(group.get("struck"), list) and isinstance(group.get("tags"), list):
            group["struck"] = [tag for tag in group["struck"] if tag not in group["tags"]]
    if touched:
        file.write(data)


def make(session: Session, studio: Studio, text: str) -> dict:
    """A tag of the game before anything carries it (*new tag…*)."""
    tag = _one(text)
    repo = TagRepository(session)
    if tag in _held(session, studio):
        raise Exists("tags.exists", "{tag} is a tag of this game already", tag=tag)
    if tag in repo.aliases():
        raise Exists(
            "tags.is_alias",
            "{tag} is written as {kept} in this game",
            tag=tag,
            kept=repo.aliases()[tag],
        )
    repo.make(tag)
    return {"tag": tag, "changed": {}}


def rename(session: Session, studio: Studio, old: str, to: str) -> dict:
    """``old`` is ``to`` everywhere, and ``old`` an old spelling of it. A name another tag has
    already is refused: that is a merge."""
    old, new = _one(old), _one(to)
    held = _held(session, studio)
    if old not in held:
        raise Missing("tags.missing", "this game has no tag {tag}", tag=old)
    if new == old:
        raise Invalid("tags.same_name", "{tag} is already called that", tag=old)
    if new in held:
        raise Exists("tags.name_taken", "{tag} is a tag already; merge into it instead", tag=new)
    changed = _rewrite(session, studio, {old: new})
    TagRepository(session).alias(old, new)
    return {"tag": new, "changed": changed}


def merge(session: Session, studio: Studio, tags: list[str], into: str) -> dict:
    """Each of ``tags`` is ``into`` everywhere, and an old spelling of it."""
    kept = _one(into)
    gone = [t for t in dict.fromkeys(_one(t) for t in tags) if t != kept]
    held = _held(session, studio)
    for tag in [kept, *gone]:
        if tag not in held:
            raise Missing("tags.missing", "this game has no tag {tag}", tag=tag)
    if not gone:
        raise Invalid("tags.merge_nothing", "choose a tag to merge into {tag}", tag=kept)
    changed = _rewrite(session, studio, dict.fromkeys(gone, kept))
    repo = TagRepository(session)
    for tag in gone:
        repo.alias(tag, kept)
    return {"tag": kept, "changed": changed}


def remove(session: Session, studio: Studio, text: str) -> dict:
    """``text`` off every item of the game; its old spellings and the auto-tag rules that add it go."""
    tag = _one(text)
    if tag not in _held(session, studio):
        raise Missing("tags.missing", "this game has no tag {tag}", tag=tag)
    return {"tag": tag, "changed": _rewrite(session, studio, {tag: None})}


def keep_apart(session: Session, studio: Studio, tags: list[str]) -> dict:
    """These tags look alike but are not the same: no longer offered for a merge."""
    named = list(dict.fromkeys(_one(t) for t in tags))
    if len(named) < 2:
        raise Invalid("tags.apart_one", "name at least two tags that are not the same")
    held = _held(session, studio)
    for tag in named:
        if tag not in held:
            raise Missing("tags.missing", "this game has no tag {tag}", tag=tag)
    TagRepository(session).keep_apart(named)
    return {"tag": named[0], "changed": {}}
