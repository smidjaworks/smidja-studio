"""Rows to the dictionaries the routes answer with, and the link shape both ways."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Protocol, TypedDict

from sqlmodel import SQLModel

from sprite_workbench.web.errors import Invalid

from ..vocab import LINK_KINDS


class LinkRow(TypedDict):
    """A link as the catalog answers it: a frame set (with its project) or a library entry."""

    kind: str
    ref: str
    project: str | None


class Placed(Protocol):
    position: int


def next_position(rows: Iterable[Placed]) -> int:
    """Where a new row goes after ``rows``: past the last one (0 when there are none). Not their
    count: once a row is removed the count is a place a row already holds, or one before it."""
    return max((r.position for r in rows), default=-1) + 1


def link_of(kind: str | None, ref: str | None, project: str | None = None) -> LinkRow | None:
    return {"kind": kind, "ref": ref, "project": project} if kind and ref else None


def link_fields(link: object, prefix: str) -> dict[str, str | None]:
    """``{"kind", "ref", "project"}`` (or None) to the three columns a row keeps it in.

    The catalog is shared by every project, so a frame set is named together with the
    project folder it lives in; a library entry is global already and has no project.
    """
    if link in (None, {}, ""):
        return {f"{prefix}_kind": None, f"{prefix}_ref": None, f"{prefix}_project": None}
    if (
        not isinstance(link, dict)
        or link.get("kind") not in LINK_KINDS
        or not str(link.get("ref") or "").strip()
    ):
        raise Invalid(
            "catalog.link_malformed",
            "a link is {{kind: {kinds}, ref}}",
            kinds=" or ".join(LINK_KINDS),
        )
    project = str(link.get("project") or "").strip() or None
    if link["kind"] == "frameset" and project is None:
        raise Invalid("catalog.link_no_project", "a frame-set link names the project its set is in")
    if link["kind"] == "library":
        project = None
    return {
        f"{prefix}_kind": link["kind"],
        f"{prefix}_ref": str(link["ref"]).strip(),
        f"{prefix}_project": project,
    }


def row(item: SQLModel, link: str | None = None, **extra) -> dict:
    """An entity as a dict; ``link`` names the prefix of its link columns, folded into one key."""
    data = item.model_dump()
    if link:
        data[link] = link_of(
            data.pop(f"{link}_kind", None),
            data.pop(f"{link}_ref", None),
            data.pop(f"{link}_project", None),
        )
    data.update(extra)
    return data
