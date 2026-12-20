"""Reading and writing what was made from each saved prompt (``prompt_outputs``).

Same contract as the other repositories: one class over one ``Session``, the service owns the
transaction. An output is named as the history names an item: its kind (``render`` or
``library``), the game holding it ('' for a library entry) and its id. The game is kept as its id
(``game_keys``) and answered as its folder where it is now; a pairing recorded before games had ids
holds the folder, is found by either form, and is named by the id by ``game_keys.upgrade``.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import TypedDict

from sqlalchemy import ColumnElement, delete, func, or_, text
from sqlmodel import Session, col, select

from ...game_keys import GameKeys
from ..db import PromptOutput, SavedPrompt
from .framesets import catalog_root
from .prompts import same

KINDS = ("render", "library")

# The game an output is held by: its key, or every key a row may hold it by (``game_keys.forms``).
Project = str | tuple[str, ...]


def has_project(project: Project) -> ColumnElement[bool]:
    """A pairing's game is ``project`` (or one of its forms)."""
    forms = [project] if isinstance(project, str) else list(project)
    return col(PromptOutput.project).in_(forms)


class Pairing(TypedDict):
    """One output to pair with a saved prompt."""

    prompt_id: str
    kind: str
    project: str
    item_id: str
    media: str | None
    text: str
    # Whether the words were the prompt's own; None reads it from the prompt as it is now.
    exact: bool | None
    link: str
    source: str


class Output(TypedDict):
    """A thing made from a prompt, as the routes answer it."""

    kind: str
    project: str | None
    id: str
    media: str | None
    text: str
    exact: bool
    link: str
    source: str
    made_at: str


class PromptBehind(TypedDict):
    """The saved prompt an output was made from, with how it was."""

    prompt_id: str
    label: str
    prompt: str
    text: str
    exact: bool
    link: str
    source: str
    made_at: str


def _output(row: PromptOutput, games: GameKeys) -> Output:
    return {
        "kind": row.kind,
        "project": games.folder(row.project) or None,
        "id": row.item_id,
        "media": row.media,
        "text": row.text,
        "exact": row.exact,
        "link": row.link,
        "source": row.source,
        "made_at": row.made_at,
    }


class PromptOutputRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        held = catalog_root(session)
        # The games the outputs are held by, between their folders and the ids kept.
        self.games = GameKeys(held.resolve() if held is not None else None)

    # ---- reading -----------------------------------------------------------------------

    def keys_of(self, ids: Iterable[str]) -> dict[str, str]:
        """``{prompt id: its folded text}`` for the ids that are saved prompts."""
        wanted = sorted({i for i in ids if i})
        if not wanted:
            return {}
        rows = self.session.exec(
            select(SavedPrompt.id, SavedPrompt.key).where(col(SavedPrompt.id).in_(wanted))
        ).all()
        return dict(rows)

    def ids_by_key(self, texts: Iterable[str]) -> dict[str, str]:
        """``{folded text: prompt id}`` for the texts a saved prompt has as its own."""
        keys = sorted({same(t) for t in texts if t and t.strip()})
        if not keys:
            return {}
        rows = self.session.exec(
            select(SavedPrompt.key, SavedPrompt.id).where(col(SavedPrompt.key).in_(keys))
        ).all()
        return dict(rows)

    def outputs(self, prompt_id: str) -> list[Output]:
        """What was made from the prompt, newest first."""
        rows = self.session.exec(
            select(PromptOutput)
            .where(PromptOutput.prompt_id == prompt_id)
            .order_by(col(PromptOutput.id).desc())
        ).all()
        return [_output(row, self.games) for row in rows]

    def prompts_of(self, kind: str, project: Project, item_id: str) -> list[PromptBehind]:
        """The saved prompts the output was made from (one, nearly always), newest first."""
        rows = self.session.exec(
            select(PromptOutput, SavedPrompt)
            .join(SavedPrompt, col(SavedPrompt.id) == PromptOutput.prompt_id)
            .where(
                PromptOutput.kind == kind,
                has_project(project),
                PromptOutput.item_id == item_id,
            )
            .order_by(col(PromptOutput.id).desc())
        ).all()
        return [
            {
                "prompt_id": saved.id,
                "label": saved.label,
                "prompt": saved.prompt,
                "text": made.text,
                "exact": made.exact,
                "link": made.link,
                "source": made.source,
                "made_at": made.made_at,
            }
            for made, saved in rows
        ]

    def _held(self, pairing: Pairing) -> bool:
        return (
            self.session.exec(
                select(PromptOutput.id).where(
                    PromptOutput.prompt_id == pairing["prompt_id"],
                    PromptOutput.kind == pairing["kind"],
                    PromptOutput.project == pairing["project"],
                    PromptOutput.item_id == pairing["item_id"],
                )
            ).first()
            is not None
        )

    # ---- writing -----------------------------------------------------------------------

    def record(self, pairings: list[Pairing], at: str) -> int:
        """Pair each output with its prompt; a pairing already held stays as it was first
        recorded, and one whose prompt is gone is passed over. How many were new."""
        keys = self.keys_of(p["prompt_id"] for p in pairings)
        added = 0
        for pairing in pairings:
            key = keys.get(pairing["prompt_id"])
            if key is None or self._held(pairing):
                continue
            self.session.add(
                PromptOutput(
                    prompt_id=pairing["prompt_id"],
                    kind=pairing["kind"],
                    project=pairing["project"],
                    item_id=pairing["item_id"],
                    media=pairing["media"],
                    text=pairing["text"],
                    exact=(
                        same(pairing["text"]) == key
                        if pairing["exact"] is None
                        else pairing["exact"]
                    ),
                    link=pairing["link"],
                    source=pairing["source"],
                    made_at=at,
                )
            )
            self.session.flush()
            added += 1
        return added

    def copy(
        self, origin: tuple[str, Project, str], to: tuple[str, str, str], *, source: str, at: str
    ) -> int:
        """Pair ``to`` with every prompt ``origin`` is paired with (``(kind, project, id)`` each):
        a library entry kept from a render, more of a render. How many were new."""
        kind, project, item_id = origin
        rows = self.session.exec(
            select(PromptOutput).where(
                PromptOutput.kind == kind,
                has_project(project),
                PromptOutput.item_id == item_id,
            )
        ).all()
        to_kind, to_project, to_id = to
        made: list[Pairing] = [
            {
                "prompt_id": row.prompt_id,
                "kind": to_kind,
                "project": to_project,
                "item_id": to_id,
                "media": row.media,
                "text": row.text,
                "exact": row.exact,
                "link": row.link,
                "source": source,
            }
            for row in rows
        ]
        return self.record(made, at)

    def forget(self, kind: str, project: Project, item_ids: Iterable[str]) -> None:
        """The outputs removed for good: their pairings go."""
        ids = sorted(set(item_ids))
        if ids:
            self.session.exec(
                delete(PromptOutput).where(
                    col(PromptOutput.kind) == kind,
                    has_project(project),
                    col(PromptOutput.item_id).in_(ids),
                )
            )

    # ---- pairings recorded before games had ids ------------------------------------------

    def folders(self) -> list[str]:
        """The folders pairings still name a game by (recorded before games had ids)."""
        named = col(PromptOutput.project)
        slashed = or_(func.instr(named, "/") > 0, func.instr(named, "\\") > 0)
        return sorted(set(self.session.exec(select(named).where(slashed).distinct()).all()))

    def adopt(self, ids: Mapping[str, str]) -> None:
        """Name by the game's id every pairing naming it by one of the folders ``ids`` maps. A
        pairing held both ways is kept once, as it was recorded by id."""
        for folder, game_id in ids.items():
            self.session.execute(
                text("UPDATE OR IGNORE prompt_outputs SET project = :id WHERE project = :folder"),
                {"id": game_id, "folder": folder},
            )
            self.session.exec(delete(PromptOutput).where(col(PromptOutput.project) == folder))
        self.session.flush()
