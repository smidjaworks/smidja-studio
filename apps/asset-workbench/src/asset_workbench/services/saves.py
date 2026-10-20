"""What saving the kept images does: copy them out, record them, report.

The kept images already sit in the project's ``renders/`` folder. Saving copies
each into the library folder (when one is set) under a project-labelled name and
records a library entry; with no library folder the render itself is what the
entry points at. A name collision skips with a note rather than refusing -- the
render is already on disk, so nothing is lost.
"""

from __future__ import annotations

import re
import shutil
from collections.abc import Callable
from pathlib import Path

from .. import gallery, lineage
from ..studio import Studio
from .gallery_service import GalleryService
from .registry import Registry
from .settings_service import SettingsService

# The stage, how many were kept, and where they landed.
OnSave = Callable[[str, int, Path | None], None]

_UNSAFE_IN_NAMES = re.compile(r'[<>:"/\\|?*]')


class SaveFlow:
    """The steps after the review stage picks what to keep."""

    def __init__(
        self,
        registry: Registry,
        gallery_service: GalleryService,
        settings: SettingsService,
        on_save: OnSave | None = None,
    ) -> None:
        self._registry = registry
        self._gallery = gallery_service
        self._settings = settings
        self._on_save = on_save

    def keep(self, studio: Studio) -> dict:
        """Copy the kept images to the library and record them."""
        kept = studio.review.kept_images(studio.generate.snapshot())
        if not kept:
            raise ValueError("nothing is kept")
        entries, notes = self._copy_in(studio, kept)
        return self._record(entries, notes)

    def library_entries(self, studio: Studio, render_ids: list[str]) -> list[dict]:
        """The library entry of each render, in order; one not there yet is saved first.

        A character is drawn from library entries, which outlive the render and the server.
        """
        here = str(studio.folder.resolve())
        held = {
            (e["render_id"], e["project_path"]): e
            for e in self._gallery.annotated_entries() if e.get("render_id") and e.get("project_path")
        }
        found: dict[str, dict] = {}
        missing: list[dict] = []
        for render_id in dict.fromkeys(render_ids):
            entry = held.get((render_id, here))
            if entry is not None:
                found[render_id] = entry
                continue
            try:
                missing.append(studio.generate.image(render_id))
            except KeyError:
                raise KeyError(f"render {render_id} is no longer held") from None
        if missing:
            entries, notes = self._copy_in(studio, missing)
            if len(entries) != len(missing):
                raise ValueError(notes[0] if notes else "could not save the images to the library")
            self._record(entries, notes)
            found.update({e["render_id"]: e for e in entries})
        return [found[render_id] for render_id in render_ids]

    def _copy_in(self, studio: Studio, images: list[dict]) -> tuple[list[dict], list[str]]:
        """Copy ``images`` into the library folder and make their entries (not yet recorded)."""
        root = self._settings.library_root()
        _, label = self._registry.project_identity(studio.folder.name)
        safe_label = _UNSAFE_IN_NAMES.sub("_", label)

        entries: list[dict] = []
        notes: list[str] = []
        for image in images:
            source = Path(image["file"])
            recorded = source
            if root is not None:
                # Every run reuses names like prompt-000_0.png, so the run folder
                # is part of the name or a second run's image would read as a duplicate.
                run = source.parent.name if source.parent.name.startswith("run-") else None
                stem = f"{safe_label}-{run}-" if run else f"{safe_label}-"
                destination = root / f"{stem}{source.name}"
                if destination.exists():
                    notes.append(f"{destination.name} is already in the library")
                    continue
                try:
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    # Via a temp name, so a crash never leaves a partial file that
                    # every later save would then read as "already in the library".
                    partial = destination.with_name(destination.name + ".part")
                    shutil.copy2(source, partial)
                    partial.replace(destination)
                except OSError as exc:
                    notes.append(f"could not copy {source.name}: {exc}")
                    continue
                recorded = destination
            entry = gallery.make_entry(image, recorded, project_label=label, project_path=studio.folder)
            origin = _kept_from(studio, image, entry)
            if origin is not None:
                entry["origin"] = origin
            entries.append(entry)
        return entries, notes

    def _record(self, entries: list[dict], notes: list[str]) -> dict:
        root = self._settings.library_root()
        if entries:
            self._gallery.append(entries)
        if self._on_save is not None:
            self._on_save("keep", len(entries), root)
        return {"saved": len(entries), "library": str(root) if root else None, "notes": notes}


def _kept_from(studio: Studio, image: dict, entry: dict) -> dict | None:
    """Link a library entry to the render it was kept from; the origin it carries."""
    child = lineage.node(
        lineage.ref("library", None, entry["id"]),
        file=entry["file"], label=entry.get("label"), prompt=entry.get("prompt"), seed=entry.get("seed"),
        workflow=(entry.get("params") or {}).get("workflow"), media=entry["kind"],
    )
    try:
        return lineage.default().record(
            child, [{**studio.generate.history_node(image), "role": "kept from"}], op="keep"
        )
    except OSError:
        return None  # the entry is kept either way; only the link back is lost
