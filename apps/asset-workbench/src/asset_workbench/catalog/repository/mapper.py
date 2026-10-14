"""Rows to the dictionaries the routes answer with, and the link shape both ways."""

from __future__ import annotations

from sqlmodel import SQLModel

from ..vocab import LINK_KINDS


def link_of(kind: str | None, ref: str | None) -> dict | None:
    return {"kind": kind, "ref": ref} if kind and ref else None


def link_fields(link, prefix: str) -> dict:
    """``{"kind", "ref"}`` (or None) to the two columns a row keeps it in."""
    if link in (None, {}, ""):
        return {f"{prefix}_kind": None, f"{prefix}_ref": None}
    if not isinstance(link, dict) or link.get("kind") not in LINK_KINDS or not str(link.get("ref") or "").strip():
        raise ValueError(f"a link is {{kind: {' or '.join(LINK_KINDS)}, ref}}")
    return {f"{prefix}_kind": link["kind"], f"{prefix}_ref": str(link["ref"]).strip()}


def row(item: SQLModel, link: str | None = None, **extra) -> dict:
    """An entity as a dict; ``link`` names the prefix of its kind/ref columns, folded into one key."""
    data = item.model_dump()
    if link:
        data[link] = link_of(data.pop(f"{link}_kind", None), data.pop(f"{link}_ref", None))
    data.update(extra)
    return data
