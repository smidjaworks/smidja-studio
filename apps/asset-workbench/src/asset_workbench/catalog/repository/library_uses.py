"""What the catalog's tables say of the library's entries: which ones they link to, and which
pictures a character is drawn from. The assets place reads them (``used:catalog``,
``used:level``, ``character:``; ``features/gallery/assets.py``) without knowing the tables.

Every table read here is in the catalog's first migration, and a catalog file is brought to the
head before any session reads it (``services/catalog_database.py``), so a missing table is a
broken catalog and says so.
"""

from __future__ import annotations

import json

from sqlalchemy import text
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
    "SELECT library_id FROM voice_takes WHERE picked AND library_id IS NOT NULL",
    "SELECT library_id FROM sound_takes WHERE picked AND library_id IS NOT NULL",
)

# A character as ``character_pictures`` reads it: id, name, standing height, variant of.
CharacterRow = tuple[str, str, int | None, str | None]


def catalog_links(session: Session) -> set[str]:
    """The library entries a catalog entry links to (a portrait, a reference, a slot's source,
    sheet or animation, an asset's, background's or scene's source, a cue's or sound's track, a
    take in use of a spoken line or of a sound that is nobody's)."""
    found: set[str] = set()
    for query in _LINKS:
        found |= {r[0] for r in session.execute(text(query)) if r[0]}
    return found


def level_pictures(session: Session) -> set[str]:
    """The library entries a level places as a prop."""
    found: set[str] = set()
    for (doc,) in session.execute(text("SELECT doc FROM levels")):
        for prop in (json.loads(doc or "{}") or {}).get("props", []) or []:
            if isinstance(prop, dict) and prop.get("picture"):
                found.add(str(prop["picture"]))
    return found


def character_pictures(session: Session) -> tuple[list[CharacterRow], list[tuple[str, str]]]:
    """The catalog's characters by name, and each one's library pictures (its portrait and
    references) as ``(character id, entry id)``, read once for every character."""
    characters = list(
        session.execute(
            text("SELECT id, name, standing_height, variant_of FROM characters ORDER BY name")
        )
    )
    pictures = list(
        session.execute(
            text(
                "SELECT id, portrait_ref FROM characters WHERE portrait_kind = 'library'"
                " UNION ALL SELECT character_id, ref FROM character_refs WHERE kind = 'library'"
            )
        )
    )
    return (
        [(str(cid), str(name), height, base) for cid, name, height, base in characters],
        [(str(cid), str(ref)) for cid, ref in pictures if ref],
    )
