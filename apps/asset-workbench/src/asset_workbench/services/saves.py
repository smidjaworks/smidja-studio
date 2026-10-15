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

        root = self._settings.library_root()
        _, label = self._registry.project_identity(studio.folder.name)
        safe_label = _UNSAFE_IN_NAMES.sub("_", label)

        entries: list[dict] = []
        notes: list[str] = []
        saved = 0
        for image in kept:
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
            saved += 1

        if entries:
            self._gallery.append(entries)
        if self._on_save is not None:
            self._on_save("keep", saved, root)
        return {"saved": saved, "library": str(root) if root else None, "notes": notes}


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
