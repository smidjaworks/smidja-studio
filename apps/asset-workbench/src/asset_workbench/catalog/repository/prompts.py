"""Reading and writing the prompt library: kept prompts, their styles and saved searches.

Same contract as the catalog repository: one class over one ``Session``, the service
owns the transaction, a bad input is a ``ValueError`` (a 400) and an unknown id a
``KeyError`` (a 404). Answers are the plain dicts the page already reads.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import and_, delete, exists, func, not_, or_
from sqlmodel import Session, col, select

from ...marks import clean_tags
from .. import prompt_query
from ..db import PromptStyle, PromptTag, SavedPrompt, SavedSearch
from ..db.base import new_id

MAX_PROMPT_LENGTH = 4000
MAX_NAME = 60
MAX_QUERY = 500


def same(text: str) -> str:
    """A prompt as the duplicate check sees it: case and spacing do not make a new one."""
    return " ".join(text.split()).casefold()


def stamp() -> str:
    # Microseconds, as the JSON library wrote them, so a moved entry keeps its date shape.
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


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

    def _entry(self, row: SavedPrompt, tags: list[str]) -> dict:
        return {
            "id": row.id, "prompt": row.prompt, "label": row.label,
            "project": row.project, "tags": tags, "created": row.created,
        }

    def _set_tags(self, prompt_id: str, tags: list[str]) -> None:
        self.session.exec(delete(PromptTag).where(col(PromptTag.prompt_id) == prompt_id))
        for tag in tags:
            self.session.add(PromptTag(prompt_id=prompt_id, tag=tag))

    @staticmethod
    def _matches(q: prompt_query.Query) -> list:
        """The query as SQL conditions on ``saved_prompts``; every one must hold."""
        P, T = SavedPrompt, PromptTag
        has_tag = lambda cond: exists().where(and_(T.prompt_id == P.id, cond))  # noqa: E731
        conds = []
        for word in q.words:
            conds.append(or_(
                col(P.key).contains(word, autoescape=True),
                func.lower(P.label).contains(word, autoescape=True),
                func.lower(P.project).contains(word, autoescape=True),
                has_tag(col(T.tag).contains(word, autoescape=True)),
            ))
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

    def search(self, text: str = "", *, limit: int | None = None, offset: int = 0) -> dict:
        """Saved prompts newest first that fit ``text`` (see ``prompt_query``), and how many do in all."""
        conds = self._matches(prompt_query.parse(text))
        total = self.session.exec(select(func.count()).select_from(SavedPrompt).where(*conds)).one()
        stmt = select(SavedPrompt).where(*conds).order_by(col(SavedPrompt.position).desc())
        if limit is not None:
            stmt = stmt.limit(max(0, limit)).offset(max(0, offset))
        elif offset:
            stmt = stmt.offset(max(0, offset)).limit(-1)
        rows = self.session.exec(stmt).all()
        tags = self._tags_for([r.id for r in rows])
        return {"entries": [self._entry(r, tags[r.id]) for r in rows], "total": total}

    def facets(self) -> dict:
        """Every tag and project with how many prompts carry it, most used first: the search's suggestions."""
        tags = self.session.exec(
            select(PromptTag.tag, func.count()).group_by(PromptTag.tag)
            .order_by(func.count().desc(), PromptTag.tag)
        ).all()
        projects = self.session.exec(
            select(SavedPrompt.project, func.count()).where(SavedPrompt.project != "")
            .group_by(SavedPrompt.project).order_by(func.count().desc(), SavedPrompt.project)
        ).all()
        return {"tags": [[t, n] for t, n in tags], "projects": [[p, n] for p, n in projects]}

    def add(self, prompts: list[dict], *, project: str) -> dict:
        """Save prompts; one already saved (ignoring case and spacing) is not saved twice.

        A prompt that was already there still takes any new tags it comes with, so
        tagging a saved prompt is saving it again.
        """
        added: list[dict] = []
        already = 0
        seen: dict[str, SavedPrompt] = {}
        for item in prompts:
            text = " ".join(str(item.get("prompt", "")).split())
            if not text:
                continue
            if len(text) > MAX_PROMPT_LENGTH:
                raise ValueError(f"a saved prompt can be at most {MAX_PROMPT_LENGTH} characters")
            tags = clean_tags(item.get("tags"))
            key = same(text)
            row = seen.get(key) or self.session.exec(
                select(SavedPrompt).where(SavedPrompt.key == key)
            ).first()
            if row is not None:
                seen[key] = row
                already += 1
                old = self._tags_for([row.id])[row.id]
                merged = clean_tags([*old, *tags])
                if merged != old:
                    self._set_tags(row.id, merged)
                continue
            row = SavedPrompt(
                prompt=text, key=key, label=str(item.get("label", "")), project=project,
                position=self._next(SavedPrompt), created=stamp(),
            )
            self.session.add(row)
            self.session.flush()
            self._set_tags(row.id, tags)
            seen[key] = row
            added.append(self._entry(row, tags))
        return {"added": added, "already": already}

    def tag(self, entry_id: str, *, add: list[str] | None = None, remove: list[str] | None = None) -> dict:
        """Add and remove tags on one saved prompt; an unknown id or a bad tag changes nothing."""
        row = self.session.get(SavedPrompt, entry_id)
        if row is None:
            raise KeyError(entry_id)
        gone = set(clean_tags(remove))
        tags = [t for t in clean_tags([*self._tags_for([row.id])[row.id], *(add or [])]) if t not in gone]
        self._set_tags(row.id, tags)
        return self._entry(row, sorted(tags))

    def remove(self, entry_id: str) -> None:
        row = self.session.get(SavedPrompt, entry_id)
        if row is not None:
            self._set_tags(row.id, [])
            self.session.delete(row)

    # ---- styles ------------------------------------------------------------------------

    @staticmethod
    def _style(row: PromptStyle) -> dict:
        return {"id": row.id, "name": row.name, "line": row.line, "project": row.project, "created": row.created}

    def styles(self) -> list[dict]:
        rows = self.session.exec(select(PromptStyle).order_by(col(PromptStyle.position).desc())).all()
        return [self._style(r) for r in rows]

    def save_style(self, name: str, line: str, *, project: str) -> dict:
        """Save a style under a name; saving under a name already used replaces its line.

        A style is the rules text a person keeps typing ("pixel art, front view, flat
        white background"), so naming it again means they are correcting it.
        """
        name, line = _name(name), str(line).strip()
        if not name:
            raise ValueError("give the style a name")
        if len(name) > MAX_NAME:
            raise ValueError(f"a style name can be at most {MAX_NAME} characters")
        if not line:
            raise ValueError("there is nothing to save: the rules are empty")
        if len(line) > MAX_PROMPT_LENGTH:
            raise ValueError(f"a style can be at most {MAX_PROMPT_LENGTH} characters")
        key = name.casefold()
        row = self.session.exec(select(PromptStyle).where(PromptStyle.name_key == key)).first()
        if row is not None:
            row.name, row.line = name, line
            self.session.add(row)
            return {"style": self._style(row), "replaced": True}
        row = PromptStyle(
            name=name, name_key=key, line=line, project=project,
            position=self._next(PromptStyle), created=stamp(),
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
            raise ValueError("give the search a name")
        if len(name) > MAX_NAME:
            raise ValueError(f"a search name can be at most {MAX_NAME} characters")
        if not query:
            raise ValueError("there is nothing to save: the search is empty")
        if len(query) > MAX_QUERY:
            raise ValueError(f"a search can be at most {MAX_QUERY} characters")
        key = name.casefold()
        row = self.session.exec(select(SavedSearch).where(SavedSearch.name_key == key)).first()
        if row is not None:
            row.name, row.query = name, query
            self.session.add(row)
            return {"search": self._search(row), "replaced": True}
        row = SavedSearch(
            name=name, name_key=key, query=query, position=self._next(SavedSearch), created=stamp(),
        )
        self.session.add(row)
        self.session.flush()
        return {"search": self._search(row), "replaced": False}

    def remove_search(self, search_id: str) -> None:
        row = self.session.get(SavedSearch, search_id)
        if row is not None:
            self.session.delete(row)

    # ---- the old JSON files --------------------------------------------------------------

    def import_entries(self, prompts: list, styles: list) -> dict:
        """Bring in what the JSON library held, oldest first, keeping ids and dates.

        Tolerant as the JSON reader was: an item without a text or an id is skipped, a bad
        tag list reads as none, and a text already imported (ignoring case and spacing) is
        not imported twice.
        """
        counts = {"prompts": 0, "styles": 0}
        taken = {i for i in self.session.exec(select(SavedPrompt.id)).all()}
        for e in prompts:
            if not (isinstance(e, dict) and isinstance(e.get("id"), str) and isinstance(e.get("prompt"), str)):
                continue
            text = " ".join(e["prompt"].split())
            key = same(text)
            if not text or len(text) > MAX_PROMPT_LENGTH or e["id"] in taken or e["id"] == "":
                continue
            if self.session.exec(select(SavedPrompt.id).where(SavedPrompt.key == key)).first():
                continue
            self.session.add(SavedPrompt(
                id=e["id"][:8], prompt=text, key=key, label=str(e.get("label") or ""),
                project=str(e.get("project") or ""), position=self._next(SavedPrompt),
                created=str(e.get("created") or stamp()),
            ))
            self.session.flush()
            try:
                tags = clean_tags(e.get("tags"))
            except ValueError:
                tags = []
            self._set_tags(e["id"][:8], tags)
            taken.add(e["id"][:8])
            counts["prompts"] += 1
        for e in styles:
            if not (isinstance(e, dict) and isinstance(e.get("id"), str)
                    and isinstance(e.get("name"), str) and isinstance(e.get("line"), str)):
                continue
            name, line = _name(e["name"]), e["line"].strip()
            if not name or not line or len(name) > MAX_NAME or len(line) > MAX_PROMPT_LENGTH:
                continue
            if self.session.exec(select(PromptStyle.id).where(PromptStyle.name_key == name.casefold())).first():
                continue
            self.session.add(PromptStyle(
                id=e["id"][:8] if not self.session.get(PromptStyle, e["id"][:8]) else new_id(),
                name=name, name_key=name.casefold(), line=line, project=str(e.get("project") or ""),
                position=self._next(PromptStyle), created=str(e.get("created") or stamp()),
            ))
            self.session.flush()
            counts["styles"] += 1
        return counts
