"""The game's one vocabulary of tags, across the stores of its catalog file.

A tag lives on catalog items (``tags``), assets (``library_tags``), saved prompts
(``prompt_tags``) and auto-tag rules (``tag_rules``); the renders' tags are in the game's
``images.json`` and are the service's (``features/gallery/tags.py``). This repository counts the tags
per store, keeps the old spellings (``tag_aliases``), the tags made by hand (``game_tags``) and
the look-alikes that are not the same (``tag_pairs``), and rewrites a tag in every store at once.

Same contract as the other repositories: one class over one ``Session``; the caller owns the
transaction.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping

from sqlalchemy import delete, func
from sqlmodel import Session, col, select

from ..db import GameTag, LibraryTag, PromptTag, Tag, TagAlias, TagPair, TagRule
from ..tag_words import pair

# The stores of the catalog file, as the tags tab names its columns.
STORES = ("catalog", "assets", "prompts")


def aliases_of(session: Session | None) -> dict[str, str]:
    """``{old spelling: the tag kept}``; none while the game has no catalog file."""
    if session is None:
        return {}
    return {a.alias: a.tag for a in session.exec(select(TagAlias)).all()}


class TagRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    # ---- reading -----------------------------------------------------------------------

    def _count(self, column) -> Counter:
        rows = self.session.exec(select(column, func.count()).group_by(column)).all()
        return Counter(dict(rows))

    def counts(self) -> dict[str, Counter]:
        """How many items of each store carry each tag."""
        return {
            "catalog": self._count(Tag.tag),
            "assets": self._count(LibraryTag.tag),
            "prompts": self._count(PromptTag.tag),
        }

    def made(self) -> list[str]:
        """The tags made by hand, by name."""
        return sorted(t.tag for t in self.session.exec(select(GameTag)).all())

    def aliases(self) -> dict[str, str]:
        return aliases_of(self.session)

    def apart(self) -> list[tuple[str, str]]:
        """The pairs marked as not the same."""
        return [(p.a, p.b) for p in self.session.exec(select(TagPair)).all()]

    def rules_with(self, tag: str) -> int:
        return len(self.session.exec(select(TagRule.id).where(TagRule.tag == tag)).all())

    # ---- writing -----------------------------------------------------------------------

    def make(self, tag: str) -> None:
        if self.session.get(GameTag, tag) is None:
            self.session.add(GameTag(tag=tag))
            self.session.flush()

    def keep_apart(self, tags: list[str]) -> None:
        """Every two of ``tags`` are not the same."""
        for i, a in enumerate(tags):
            for b in tags[i + 1 :]:
                if a == b:
                    continue
                first, second = pair(a, b)
                if self.session.get(TagPair, (first, second)) is None:
                    self.session.add(TagPair(a=first, b=second))
        self.session.flush()

    def rewrite(self, mapping: Mapping[str, str | None]) -> dict[str, int]:
        """Give every item of every store the tag ``mapping`` names for each old one (``None``
        takes it off). An item that has the new tag already keeps it once. The old spellings
        follow (an alias of a tag renamed points at the new name, one of a tag removed goes),
        and so do the tags made by hand, the pairs and the auto-tag rules (a rule that adds a
        tag removed goes with it). How many items of each store changed."""
        changed = dict.fromkeys(STORES, 0)
        if not mapping:
            return changed
        old = list(mapping)
        s = self.session

        for row in s.exec(select(Tag).where(col(Tag.tag).in_(old))).all():
            new = mapping[row.tag]
            s.delete(row)
            s.flush()
            if new is not None and s.get(Tag, (row.owner_kind, row.owner_id, new)) is None:
                s.add(Tag(owner_kind=row.owner_kind, owner_id=row.owner_id, tag=new))
                s.flush()
            changed["catalog"] += 1

        for row in s.exec(select(LibraryTag).where(col(LibraryTag.tag).in_(old))).all():
            new, ordinal, entry = mapping[row.tag], row.ordinal, row.entry_id
            s.delete(row)
            s.flush()
            if new is not None and s.get(LibraryTag, (entry, new)) is None:
                s.add(LibraryTag(entry_id=entry, tag=new, ordinal=ordinal))
                s.flush()
            changed["assets"] += 1

        for row in s.exec(select(PromptTag).where(col(PromptTag.tag).in_(old))).all():
            new, prompt = mapping[row.tag], row.prompt_id
            s.delete(row)
            s.flush()
            if new is not None and s.get(PromptTag, (prompt, new)) is None:
                s.add(PromptTag(prompt_id=prompt, tag=new))
                s.flush()
            changed["prompts"] += 1

        for rule in s.exec(select(TagRule).where(col(TagRule.tag).in_(old))).all():
            new = mapping[rule.tag]
            if new is None:
                s.delete(rule)
            else:
                rule.tag = new
                s.add(rule)

        for made in s.exec(select(GameTag).where(col(GameTag.tag).in_(old))).all():
            new = mapping[made.tag]
            s.delete(made)
            s.flush()
            if new is not None and s.get(GameTag, new) is None:
                s.add(GameTag(tag=new))

        for alias in s.exec(select(TagAlias).where(col(TagAlias.tag).in_(old))).all():
            new = mapping[alias.tag]
            if new is None or new == alias.alias:
                s.delete(alias)
            else:
                alias.tag = new
                s.add(alias)
        s.flush()

        for apart in s.exec(
            select(TagPair).where(col(TagPair.a).in_(old) | col(TagPair.b).in_(old))
        ).all():
            a, b = mapping.get(apart.a, apart.a), mapping.get(apart.b, apart.b)
            s.delete(apart)
            s.flush()
            if a is not None and b is not None and a != b:
                first, second = pair(a, b)
                if s.get(TagPair, (first, second)) is None:
                    s.add(TagPair(a=first, b=second))
                    s.flush()
        s.flush()
        return changed

    def alias(self, spelling: str, tag: str) -> None:
        """Remember ``spelling`` as an old one of ``tag``; a tag is never its own alias."""
        if spelling == tag:
            return
        held = self.session.get(TagAlias, spelling)
        if held is None:
            self.session.add(TagAlias(alias=spelling, tag=tag))
        else:
            held.tag = tag
            self.session.add(held)
        # The tag itself is no longer an alias of anything.
        self.session.exec(delete(TagAlias).where(col(TagAlias.alias) == tag))
        self.session.flush()
