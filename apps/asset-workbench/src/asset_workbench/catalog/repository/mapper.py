"""Rows to the dictionaries the routes answer with, and the link shape both ways."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import TYPE_CHECKING, NotRequired, Protocol, TypedDict, cast

from sqlmodel import SQLModel

from sprite_workbench.web.errors import Invalid

from ..vocab import LINK_KINDS

if TYPE_CHECKING:
    from .framesets import SetLinks


class LinkRow(TypedDict):
    """A link as the catalog answers it: a library entry, or a frame set by its id (``set_id``,
    and a ``version`` when one is named) with its name and folder as they are now, or by its name
    and project folder (a set of another project, or a link from before ids that matched none)."""

    kind: str
    ref: str
    project: str | None
    set_id: NotRequired[str | None]
    version: NotRequired[int | None]
    removed: NotRequired[bool]


class Placed(Protocol):
    position: int


def next_position(rows: Iterable[Placed]) -> int:
    """Where a new row goes after ``rows``: past the last one (0 when there are none). Not their
    count: once a row is removed the count is a place a row already holds, or one before it."""
    return max((r.position for r in rows), default=-1) + 1


def link_of(
    kind: str | None,
    ref: str | None,
    project: str | None = None,
    set_id: str | None = None,
    version: int | None = None,
) -> LinkRow | None:
    if not (kind and ref):
        return None
    if kind != "frameset" or not (set_id or version):
        return {"kind": kind, "ref": ref, "project": project}
    return {"kind": kind, "ref": ref, "project": project, "set_id": set_id, "version": version}


LINK_COLUMNS = ("kind", "ref", "project", "set", "version")


def link_fields(link: object, prefix: str, sets: SetLinks) -> dict[str, str | int | None]:
    """A link sent (``{kind, ref, project}``, or a frame set's ``{kind, set_id, version}``; or
    None) as the five columns a row keeps it in.

    A frame set is kept by its id (``sets.columns``): one named by its name and project folder
    is read as the game's set of that name, and only a set the game does not have (another
    project's) stays a name and a folder. A library entry has no project.
    """
    if link in (None, {}, ""):
        return {f"{prefix}_{c}": None for c in LINK_COLUMNS}
    held = cast("Mapping[str, object]", link) if isinstance(link, dict) else {}
    frameset = held.get("kind") == "frameset"
    named = str(held.get("ref") or "").strip() or (frameset and held.get("set_id"))
    if not held or held.get("kind") not in LINK_KINDS or not named:
        raise Invalid(
            "catalog.link_malformed",
            "a link is {{kind: {kinds}, ref}}",
            kinds=" or ".join(LINK_KINDS),
        )
    if not frameset:
        values = (str(held["kind"]), str(held["ref"]).strip(), None, None, None)
        return {f"{prefix}_{c}": v for c, v in zip(LINK_COLUMNS, values, strict=True)}
    project = str(held.get("project") or "").strip() or None
    if not held.get("set_id") and project is None:
        raise Invalid("catalog.link_no_project", "a frame-set link names the project its set is in")
    kept = sets.columns(held, project)
    values = ("frameset", kept["ref"], kept["project"], kept["set_id"], kept["version"])
    return {f"{prefix}_{c}": v for c, v in zip(LINK_COLUMNS, values, strict=True)}


def row(
    item: SQLModel, link: str | None = None, sets: SetLinks | None = None, **extra: object
) -> dict:
    """An entity as a dict; ``link`` names the prefix of its link columns, folded into one key
    (a frame set kept by id answered as it is now, through ``sets``)."""
    data = item.model_dump()
    if link:
        held = link_of(
            data.pop(f"{link}_kind", None),
            data.pop(f"{link}_ref", None),
            data.pop(f"{link}_project", None),
            data.pop(f"{link}_set", None),
            data.pop(f"{link}_version", None),
        )
        data[link] = sets.fill(held) if held is not None and sets is not None else held
    data.update(extra)
    return data
