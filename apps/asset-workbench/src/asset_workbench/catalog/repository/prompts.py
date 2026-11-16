"""Reading and writing the prompt library: kept prompts, their styles and saved searches.

Same contract as the catalog repository: one class over one ``Session``, the service
owns the transaction, a bad input is a ``ValueError`` (a 400) and an unknown id a
``KeyError`` (a 404). Answers are the plain dicts the page already reads.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import and_, delete, exists, func, not_, or_
from sqlalchemy.orm import aliased
from sqlmodel import Session, col, select

from sprite_workbench.web.errors import Invalid, Missing

from ...marks import clean_tags
from .. import prompt_query
from ..db import (
    LibraryCollection,
    LibraryEntry,
    PromptOutput,
    PromptStyle,
    PromptTag,
    PromptVersion,
    SavedPrompt,
    SavedSearch,
)
from .tags import aliases_of

MAX_PROMPT_LENGTH = 4000
MAX_LYRICS_LENGTH = 8000
MAX_NAME = 60
MAX_QUERY = 500


def same(text: str) -> str:
    """A prompt as the duplicate check sees it: case and spacing do not make a new one."""
    return " ".join(text.split()).casefold()


def stamp() -> str:
    # Microseconds, as the JSON library wrote them, so a moved entry keeps its date shape.
    return datetime.now(UTC).isoformat(timespec="microseconds")


def _name(value: str) -> str:
    return " ".join(str(value).split())


class PromptRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def _next(self, table) -> int:
        top = self.session.exec(select(func.max(table.position))).one()
        return (top or 0) + 1

    # ---- prompts -----------------------------------------------------------------------

    def _tags_for(self, ids: list[str]) -> dict[str, list[str]]:
        found: dict[str, list[str]] = {i: [] for i in ids}
        if ids:
            rows = self.session.exec(
                select(PromptTag).where(col(PromptTag.prompt_id).in_(ids)).order_by(PromptTag.tag)
            ).all()
            for r in rows:
                found[r.prompt_id].append(r.tag)
        return found

    def _variations(self, ids: list[str]) -> dict[str, int]:
        """How many variations each of these prompts has."""
        found = dict.fromkeys(ids, 0)
        if ids:
            rows = self.session.exec(
                select(SavedPrompt.parent_id, func.count())
                .where(col(SavedPrompt.parent_id).in_(ids))
                .group_by(SavedPrompt.parent_id)
            ).all()
            found.update(dict(rows))
        return found

    def _entry(
        self,
        row: SavedPrompt,
        tags: list[str],
        variations: int | None = None,
        versions: int | None = None,
    ) -> dict:
        if variations is None:
            variations = self._variations([row.id])[row.id]
        if versions is None:
            versions = self._version_counts([row.id])[row.id]
        return {
            "id": row.id,
            "prompt": row.prompt,
            "label": row.label,
            "project": row.project,
            "tags": tags,
            "created": row.created,
            "parent_id": row.parent_id,
            "variations": variations,
            "versions": versions,
            **({"lyrics": row.lyrics} if row.lyrics else {}),
        }

    def _parent_for(self, parent_id: str | None, own_id: str | None) -> str | None:
        """``parent_id`` if a prompt may sit under it, else ``None``: it must exist, and must not be
        the prompt itself or one of the prompt's own variations (a family has no loops)."""
        if not parent_id or parent_id == own_id:
            return None
        node = self.session.get(SavedPrompt, parent_id)
        if node is None:
            return None
        seen = set()
        while node is not None and node.id not in seen:
            if own_id is not None and node.id == own_id:
                return None
            seen.add(node.id)
            node = self.session.get(SavedPrompt, node.parent_id) if node.parent_id else None
        return parent_id

    def _set_tags(self, prompt_id: str, tags: list[str]) -> None:
        self.session.exec(delete(PromptTag).where(col(PromptTag.prompt_id) == prompt_id))
        for tag in tags:
            self.session.add(PromptTag(prompt_id=prompt_id, tag=tag))

    @staticmethod
    def _matches(q: prompt_query.Query, *, parent: str | None = None, roots: bool = False) -> list:
        """The query as SQL conditions on ``saved_prompts``; every one must hold.

        ``parent`` keeps only that prompt's variations, ``roots`` only the prompts that are
        not a variation of anything.
        """
        P, T = SavedPrompt, PromptTag
        has_tag = lambda cond: exists().where(and_(T.prompt_id == P.id, cond))  # noqa: E731
        child = aliased(SavedPrompt)
        conds = []
        if parent is not None:
            conds.append(P.parent_id == parent)
        if roots:
            conds.append(col(P.parent_id).is_(None))
        for flag in q.flags:
            if flag == "is:root":
                conds.append(col(P.parent_id).is_(None))
            elif flag == "is:variation":
                conds.append(col(P.parent_id).is_not(None))
            elif flag == "has:variations":
                conds.append(exists().where(child.parent_id == P.id))
        for word in q.words:
            conds.append(
                or_(
                    col(P.key).contains(word, autoescape=True),
                    func.lower(P.label).contains(word, autoescape=True),
                    func.lower(P.project).contains(word, autoescape=True),
                    has_tag(col(T.tag).contains(word, autoescape=True)),
                )
            )
        for tag in q.tags:
            conds.append(has_tag(T.tag == tag))
        for tag in q.not_tags:
            conds.append(not_(has_tag(T.tag == tag)))
        if q.projects:
            conds.append(or_(*(func.lower(P.project) == p for p in q.projects)))
        for project in q.not_projects:
            conds.append(func.lower(P.project) != project)
        for label in q.labels:
            conds.append(func.lower(P.label).contains(label, autoescape=True))
        return conds

    def search(
        self,
        text: str = "",
        *,
        limit: int | None = None,
        offset: int = 0,
        parent: str | None = None,
        roots: bool = False,
    ) -> dict:
        """Saved prompts newest first that fit ``text`` (see ``prompt_query``), and how many do in all."""
        conds = self._matches(prompt_query.parse(text), parent=parent, roots=roots)
        total = self.session.exec(select(func.count()).select_from(SavedPrompt).where(*conds)).one()
        stmt = select(SavedPrompt).where(*conds).order_by(col(SavedPrompt.position).desc())
        if limit is not None:
            stmt = stmt.limit(max(0, limit)).offset(max(0, offset))
        elif offset:
            stmt = stmt.offset(max(0, offset)).limit(-1)
        rows = self.session.exec(stmt).all()
        ids = [r.id for r in rows]
        tags, kids, kept = self._tags_for(ids), self._variations(ids), self._version_counts(ids)
        renders = self._renders([r.prompt for r in rows])
        return {
            "entries": [
                {
                    **self._entry(r, tags[r.id], kids[r.id], kept[r.id]),
                    "render": renders.get(same(r.prompt)),
                }
                for r in rows
            ],
            "total": total,
        }

    def _renders(self, texts: list[str]) -> dict[str, str]:
        """The newest library entry kept with each of ``texts``, by ``same`` text: a row's thumbnail."""
        if not texts:
            return {}
        rows = self.session.exec(
            select(LibraryEntry.id, LibraryEntry.prompt)
            .where(func.lower(LibraryEntry.prompt).in_({t.lower() for t in texts}))
            .order_by(LibraryEntry.created)
        ).all()
        return {same(prompt): entry_id for entry_id, prompt in rows}

    def facets(self) -> dict:
        """Every tag and project with how many prompts carry it, most used first: the search's suggestions."""
        tags = self.session.exec(
            select(PromptTag.tag, func.count())
            .group_by(PromptTag.tag)
            .order_by(func.count().desc(), PromptTag.tag)
        ).all()
        projects = self.session.exec(
            select(SavedPrompt.project, func.count())
            .where(SavedPrompt.project != "")
            .group_by(SavedPrompt.project)
            .order_by(func.count().desc(), SavedPrompt.project)
        ).all()
        return {"tags": [[t, n] for t, n in tags], "projects": [[p, n] for p, n in projects]}

    def add(self, prompts: list[dict], *, project: str) -> dict:
        """Save prompts; one already saved (ignoring case and spacing) is not saved twice.

        A prompt that was already there still takes any new tags it comes with, so
        tagging a saved prompt is saving it again. An item may carry ``parent_id``, the saved
        prompt it is a variation of: a new prompt takes it, one already saved takes it only
        if it had no parent, and one that would make a loop is saved without it. A song's
        ``lyrics`` are kept with it the same way: one already saved takes them only if it had none.

        ``ids`` is the saved id of each item in order (``None`` for a blank one), the new
        ones and the ones already there alike, so a page can chain the next variation on it.
        """
        added: list[dict] = []
        ids: list[str | None] = []
        aliases = aliases_of(self.session)
        already = 0
        # The ones already saved, looked up at once rather than a query per item (an import
        # can bring thousands); SQLite takes some hundreds of values in one IN.
        keys = list({same(" ".join(str(item.get("prompt", "")).split())) for item in prompts})
        seen: dict[str, SavedPrompt] = {}
        for start in range(0, len(keys), 500):
            for row in self.session.exec(
                select(SavedPrompt).where(col(SavedPrompt.key).in_(keys[start : start + 500]))
            ):
                seen[row.key] = row
        position = None
        for item in prompts:
            text = " ".join(str(item.get("prompt", "")).split())
            if not text:
                ids.append(None)
                continue
            if len(text) > MAX_PROMPT_LENGTH:
                raise Invalid(
                    "prompts.too_long",
                    "a saved prompt can be at most {max} characters",
                    max=MAX_PROMPT_LENGTH,
                )
            tags = clean_tags(item.get("tags"), aliases=aliases)
            key = same(text)
            row = seen.get(key)
            wanted = item.get("parent_id")
            wanted = wanted if isinstance(wanted, str) else None
            lyrics = (
                item.get("lyrics")
                if isinstance(item.get("lyrics"), str) and item["lyrics"].strip()
                else None
            )
            if lyrics is not None and len(lyrics) > MAX_LYRICS_LENGTH:
                raise Invalid(
                    "prompts.lyrics_too_long",
                    "saved lyrics can be at most {max} characters",
                    max=MAX_LYRICS_LENGTH,
                )
            if row is not None:
                seen[key] = row
                already += 1
                ids.append(row.id)
                old = self._tags_for([row.id])[row.id]
                merged = clean_tags([*old, *tags])
                if merged != old:
                    self._set_tags(row.id, merged)
                if row.parent_id is None or (row.lyrics is None and lyrics):
                    row.parent_id = row.parent_id or self._parent_for(wanted, row.id)
                    row.lyrics = row.lyrics or lyrics
                    self.session.add(row)
                continue
            position = self._next(SavedPrompt) if position is None else position + 1
            row = SavedPrompt(
                prompt=text,
                key=key,
                label=str(item.get("label", "")),
                project=project,
                position=position,
                created=stamp(),
                parent_id=self._parent_for(wanted, None),
                lyrics=lyrics,
            )
            self.session.add(row)
            self.session.flush()
            for tag in tags:  # a new prompt has no tags to clear first
                self.session.add(PromptTag(prompt_id=row.id, tag=tag))
            seen[key] = row
            ids.append(row.id)
            added.append(self._entry(row, tags, 0, 0))
        return {"added": added, "already": already, "ids": ids}

    def set_parent(self, entry_id: str, parent_id: str | None) -> dict:
        """Make a saved prompt a variation of another, or a root again with ``None``."""
        row = self.session.get(SavedPrompt, entry_id)
        if row is None:
            raise Missing("prompts.missing", "no saved prompt {id}", id=entry_id)
        if parent_id is not None:
            if self.session.get(SavedPrompt, parent_id) is None:
                raise Missing("prompts.missing", "no saved prompt {id}", id=parent_id)
            if self._parent_for(parent_id, row.id) is None:
                raise Invalid(
                    "prompts.variation_loop",
                    "a prompt cannot be a variation of itself or of one of its own variations",
                )
        row.parent_id = parent_id
        self.session.add(row)
        self.session.flush()
        return self._entry(row, self._tags_for([row.id])[row.id])

    def tag(
        self, entry_id: str, *, add: list[str] | None = None, remove: list[str] | None = None
    ) -> dict:
        """Add and remove tags on one saved prompt; an unknown id or a bad tag changes nothing."""
        row = self.session.get(SavedPrompt, entry_id)
        if row is None:
            raise Missing("prompts.missing", "no saved prompt {id}", id=entry_id)
        gone = set(clean_tags(remove))
        tags = [
            t
            for t in clean_tags(
                [*self._tags_for([row.id])[row.id], *(add or [])], aliases=aliases_of(self.session)
            )
            if t not in gone
        ]
        self._set_tags(row.id, tags)
        return self._entry(row, sorted(tags))

    def _version_counts(self, ids: list[str]) -> dict[str, int]:
        """How many earlier texts each of these prompts has kept."""
        found = dict.fromkeys(ids, 0)
        if ids:
            rows = self.session.exec(
                select(PromptVersion.prompt_id, func.count())
                .where(col(PromptVersion.prompt_id).in_(ids))
                .group_by(PromptVersion.prompt_id)
            ).all()
            found.update(dict(rows))
        return found

    def _rewrite(self, row: SavedPrompt, text: str, label: str | None, note: str) -> None:
        """Put ``text`` on a prompt, keeping the text it had as a version. Nothing changes if the
        text and label are the same; a text that is another saved prompt is refused."""
        text = " ".join(str(text).split())
        if not text:
            raise Invalid("prompts.empty", "a saved prompt cannot be empty")
        if len(text) > MAX_PROMPT_LENGTH:
            raise Invalid(
                "prompts.too_long",
                "a saved prompt can be at most {max} characters",
                max=MAX_PROMPT_LENGTH,
            )
        label = row.label if label is None else str(label)
        if text == row.prompt and label == row.label:
            return
        key = same(text)
        clash = self.session.exec(select(SavedPrompt).where(SavedPrompt.key == key)).first()
        if clash is not None and clash.id != row.id:
            raise Invalid("prompts.duplicate", "that text is already saved as another prompt")
        if text != row.prompt:
            self.session.add(
                PromptVersion(
                    prompt_id=row.id, prompt=row.prompt, label=row.label, created=stamp(), note=note
                )
            )
        row.prompt, row.key, row.label = text, key, label
        self.session.add(row)
        self.session.flush()

    def edit(self, entry_id: str, prompt: str, label: str | None = None) -> dict:
        """Change a saved prompt's text (and label); the old text is kept as a version."""
        row = self.session.get(SavedPrompt, entry_id)
        if row is None:
            raise Missing("prompts.missing", "no saved prompt {id}", id=entry_id)
        self._rewrite(row, prompt, label, "edited")
        return self._entry(row, self._tags_for([row.id])[row.id])

    def versions(self, entry_id: str) -> list[dict]:
        """The current text first, then the earlier ones newest first. ``created`` on an earlier
        one is when it was replaced."""
        row = self.session.get(SavedPrompt, entry_id)
        if row is None:
            raise Missing("prompts.missing", "no saved prompt {id}", id=entry_id)
        old = self.session.exec(
            select(PromptVersion)
            .where(PromptVersion.prompt_id == entry_id)
            .order_by(col(PromptVersion.created).desc(), col(PromptVersion.id).desc())
        ).all()
        return [
            {
                "id": "current",
                "prompt": row.prompt,
                "label": row.label,
                "created": row.created,
                "note": "",
                "current": True,
            },
            *(
                {
                    "id": v.id,
                    "prompt": v.prompt,
                    "label": v.label,
                    "created": v.created,
                    "note": v.note,
                    "current": False,
                }
                for v in old
            ),
        ]

    def restore(self, entry_id: str, version_id: str) -> dict:
        """Make an earlier text current again; the text it replaces becomes a version in turn."""
        row = self.session.get(SavedPrompt, entry_id)
        if row is None:
            raise Missing("prompts.missing", "no saved prompt {id}", id=entry_id)
        version = self.session.get(PromptVersion, version_id)
        if version is None or version.prompt_id != entry_id:
            raise Missing(
                "prompts.version_missing", "that prompt has no version {id}", id=version_id
            )
        self._rewrite(row, version.prompt, version.label, "restored")
        return self._entry(row, self._tags_for([row.id])[row.id])

    def remove(self, entry_id: str) -> None:
        row = self.session.get(SavedPrompt, entry_id)
        if row is not None:
            self.session.exec(delete(PromptVersion).where(col(PromptVersion.prompt_id) == row.id))
            # What was made from it stays where it is; only its pairings with the prompt go.
            self.session.exec(delete(PromptOutput).where(col(PromptOutput.prompt_id) == row.id))
            self._set_tags(row.id, [])
            self.session.delete(row)

    # ---- styles ------------------------------------------------------------------------

    @staticmethod
    def _style(row: PromptStyle) -> dict:
        return {
            "id": row.id,
            "name": row.name,
            "line": row.line,
            "project": row.project,
            "created": row.created,
        }

    def styles(self) -> list[dict]:
        rows = self.session.exec(
            select(PromptStyle).order_by(col(PromptStyle.position).desc())
        ).all()
        return [self._style(r) for r in rows]

    def save_style(self, name: str, line: str, *, project: str) -> dict:
        """Save a style under a name; saving under a name already used replaces its line.

        A style is the rules text a person keeps typing ("pixel art, front view, flat
        white background"), so naming it again means they are correcting it.
        """
        name, line = _name(name), str(line).strip()
        if not name:
            raise Invalid("prompts.style.no_name", "give the style a name")
        if len(name) > MAX_NAME:
            raise Invalid(
                "prompts.style.name_too_long",
                "a style name can be at most {max} characters",
                max=MAX_NAME,
            )
        if not line:
            raise Invalid("prompts.style.empty", "there is nothing to save: the rules are empty")
        if len(line) > MAX_PROMPT_LENGTH:
            raise Invalid(
                "prompts.style.too_long",
                "a style can be at most {max} characters",
                max=MAX_PROMPT_LENGTH,
            )
        key = name.casefold()
        row = self.session.exec(select(PromptStyle).where(PromptStyle.name_key == key)).first()
        if row is not None:
            row.name, row.line = name, line
            self.session.add(row)
            return {"style": self._style(row), "replaced": True}
        row = PromptStyle(
            name=name,
            name_key=key,
            line=line,
            project=project,
            position=self._next(PromptStyle),
            created=stamp(),
        )
        self.session.add(row)
        self.session.flush()
        return {"style": self._style(row), "replaced": False}

    def remove_style(self, style_id: str) -> None:
        row = self.session.get(PromptStyle, style_id)
        if row is not None:
            self.session.delete(row)

    # ---- saved searches ----------------------------------------------------------------

    @staticmethod
    def _search(row: SavedSearch) -> dict:
        return {"id": row.id, "name": row.name, "query": row.query, "created": row.created}

    def searches(self) -> list[dict]:
        """In the order they were first saved: they sit in a row, and a row that moves is hard to use."""
        rows = self.session.exec(select(SavedSearch).order_by(col(SavedSearch.position))).all()
        return [self._search(r) for r in rows]

    def save_search(self, name: str, query: str) -> dict:
        """Keep a search under a name; naming it again replaces its query."""
        name, query = _name(name), " ".join(str(query).split())
        if not name:
            raise Invalid("prompts.search.no_name", "give the search a name")
        if len(name) > MAX_NAME:
            raise Invalid(
                "prompts.search.name_too_long",
                "a search name can be at most {max} characters",
                max=MAX_NAME,
            )
        if not query:
            raise Invalid("prompts.search.empty", "there is nothing to save: the search is empty")
        if len(query) > MAX_QUERY:
            raise Invalid(
                "prompts.search.too_long", "a search can be at most {max} characters", max=MAX_QUERY
            )
        key = name.casefold()
        row = self.session.exec(select(SavedSearch).where(SavedSearch.name_key == key)).first()
        if row is not None:
            row.name, row.query = name, query
            self.session.add(row)
            return {"search": self._search(row), "replaced": True}
        row = SavedSearch(
            name=name,
            name_key=key,
            query=query,
            position=self._next(SavedSearch),
            created=stamp(),
        )
        self.session.add(row)
        self.session.flush()
        return {"search": self._search(row), "replaced": False}

    def remove_search(self, search_id: str) -> None:
        row = self.session.get(SavedSearch, search_id)
        if row is not None:
            self.session.delete(row)

    # ---- library collections -------------------------------------------------------------

    @staticmethod
    def _collection(row: LibraryCollection) -> dict:
        return {"id": row.id, "name": row.name, "query": row.query, "created": row.created}

    def collections(self) -> list[dict]:
        """A collection is a name and a query over the library's renders; the page counts what it matches."""
        rows = self.session.exec(
            select(LibraryCollection).order_by(col(LibraryCollection.position))
        ).all()
        return [self._collection(r) for r in rows]

    def save_collection(self, name: str, query: str) -> dict:
        """Keep a library query under a name; naming it again replaces its query."""
        name, query = _name(name), " ".join(str(query).split())
        if not name:
            raise Invalid("prompts.collection.no_name", "give the collection a name")
        if len(name) > MAX_NAME:
            raise Invalid(
                "prompts.collection.name_too_long",
                "a collection name can be at most {max} characters",
                max=MAX_NAME,
            )
        if not query:
            raise Invalid("prompts.search.empty", "there is nothing to save: the search is empty")
        if len(query) > MAX_QUERY:
            raise Invalid(
                "prompts.collection.too_long",
                "a collection query can be at most {max} characters",
                max=MAX_QUERY,
            )
        key = name.casefold()
        row = self.session.exec(
            select(LibraryCollection).where(LibraryCollection.name_key == key)
        ).first()
        if row is not None:
            row.name, row.query = name, query
            self.session.add(row)
            return {"collection": self._collection(row), "replaced": True}
        row = LibraryCollection(
            name=name,
            name_key=key,
            query=query,
            position=self._next(LibraryCollection),
            created=stamp(),
        )
        self.session.add(row)
        self.session.flush()
        return {"collection": self._collection(row), "replaced": False}

    def remove_collection(self, collection_id: str) -> None:
        row = self.session.get(LibraryCollection, collection_id)
        if row is not None:
            self.session.delete(row)
