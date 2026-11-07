"""Keeping a file in the library: written whole, linked to what it was made from, appended.

Three places keep things in the library (a kept render, a packed sheet or animation, a level's
picture). Each makes its own entry, since each names it its own way (an assets row's id, the
file's, a new one), and hands it here; writing the file, the link back and the append are the
same for all of them.
"""

from __future__ import annotations

import shutil
from collections.abc import Iterable
from pathlib import Path
from typing import TYPE_CHECKING

from workbench_core.jsonstore import write_atomic_bytes

from .. import lineage

if TYPE_CHECKING:
    from .gallery_service import GalleryService


def write_whole(source: Path | bytes, destination: Path) -> Path:
    """``source`` (a file to copy, or bytes) at ``destination``, never as a partial file: a
    crash leaves no half-written file that a later save would read as already kept."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(source, bytes):
        write_atomic_bytes(destination, source)
        return destination
    partial = destination.with_name(destination.name + ".part")
    shutil.copy2(source, partial)
    partial.replace(destination)
    return destination


def library_node(entry: dict) -> dict:
    """A library entry as it takes part in a link: what the history shows of it."""
    return lineage.node(
        lineage.ref("library", None, entry["id"]),
        file=entry.get("file"),
        label=entry.get("label"),
        prompt=entry.get("prompt"),
        seed=entry.get("seed"),
        workflow=(entry.get("params") or {}).get("workflow"),
        media=entry.get("kind"),
    )


class LibraryKeeper:
    """Links and appends the entries the three keep paths make."""

    def __init__(self, gallery: GalleryService) -> None:
        self._gallery = gallery

    def link(
        self,
        entry: dict,
        parents: Iterable[dict],
        *,
        op: str,
        detail: str | None = None,
        game: str | Path | None = None,
    ) -> dict:
        """``entry`` with the ``origin`` its link to ``parents`` answers, in ``game``'s history
        (the open game's when None). No parents, or a history that cannot be written, leaves it
        without one: the entry is kept either way."""
        parents = list(parents)
        if parents:
            origin = lineage.link(game, library_node(entry), parents, op=op, detail=detail)
            if origin is not None:
                entry["origin"] = origin
        return entry

    def keep(
        self,
        entry: dict,
        parents: Iterable[dict] = (),
        *,
        op: str,
        detail: str | None = None,
        game: str | Path | None = None,
    ) -> dict:
        """Link ``entry`` (:meth:`link`) and append it to the library."""
        self.link(entry, parents, op=op, detail=detail, game=game)
        self._gallery.append([entry])
        return entry
