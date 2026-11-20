"""What the catalog's tables say of the library's entries: which ones they link to, and which
pictures a character is drawn from. The assets place reads them (``used:catalog``,
``used:level``, ``character:``; ``features/gallery/assets.py``) without knowing the tables.

A catalog from before one of these tables links nothing from it: only that is forgiven, so a
broken catalog still says so.
"""

from __future__ import annotations

import json

from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlmodel import Session

# The catalog's links to a library entry, as SQL over its tables: what ``used:catalog`` reads.
_LINKS = (
    "SELECT portrait_ref FROM characters WHERE portrait_kind = 'library'",
    "SELECT ref FROM character_refs WHERE kind = 'library'",
    "SELECT source_ref FROM animations WHERE source_kind = 'library'",
    "SELECT sheet_ref FROM animations WHERE sheet_ref IS NOT NULL",
    "SELECT anim_ref FROM animations WHERE anim_ref IS NOT NULL",
    "SELECT source_ref FROM assets WHERE source_kind = 'library'",
    "SELECT source_ref FROM backgrounds WHERE source_kind = 'library'",
    "SELECT source_ref FROM scenes WHERE source_kind = 'library'",
    "SELECT track_ref FROM scene_cues WHERE track_ref IS NOT NULL",
    "SELECT track_ref FROM character_sounds",
)

# A character as ``character_pictures`` reads it: id, name, standing height, variant of.
CharacterRow = tuple[str, str, int | None, str | None]


def _missing_table(error: OperationalError) -> bool:
    return "no such table" in str(error.orig)


def catalog_links(session: Session) -> set[str]:
    """The library entries a catalog entry links to (a portrait, a reference, a slot's source,
    sheet or animation, an asset's, background's or scene's source, a cue's or sound's track)."""
    found: set[str] = set()
    for query in _LINKS:
        try:
            found |= {r[0] for r in session.execute(text(query)) if r[0]}
        except OperationalError as error:
            if not _missing_table(error):
                raise
    return found


def level_pictures(session: Session) -> set[str]:
    """The library entries a level places as a prop."""
    found: set[str] = set()
    try:
        docs = [doc for (doc,) in session.execute(text("SELECT doc FROM levels"))]
    except OperationalError as error:
        if not _missing_table(error):
            raise
        return found
    for doc in docs:
        for prop in (json.loads(doc or "{}") or {}).get("props", []) or []:
            if isinstance(prop, dict) and prop.get("picture"):
                found.add(str(prop["picture"]))
    return found


def character_pictures(session: Session) -> tuple[list[CharacterRow], list[tuple[str, str]]]:
    """The catalog's characters by name, and each one's library pictures (its portrait and
    references) as ``(character id, entry id)``, read once for every character."""
    try:
        characters = list(
            session.execute(
                text("SELECT id, name, standing_height, variant_of FROM characters ORDER BY name")
            )
        )
        pictures = list(
            session.execute(
                text(
                    "SELECT id, portrait_ref FROM characters WHERE portrait_kind = 'library'"
                    " UNION ALL SELECT character_id, ref FROM character_refs"
                    " WHERE kind = 'library'"
                )
            )
        )
    except OperationalError as error:
        if not _missing_table(error):
            raise
        return [], []
    return (
        [(str(cid), str(name), height, base) for cid, name, height, base in characters],
        [(str(cid), str(ref)) for cid, ref in pictures if ref],
    )
