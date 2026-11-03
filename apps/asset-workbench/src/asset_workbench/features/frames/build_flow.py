"""What a build save does after its stage has written: the library and the log.

sprite-workbench's `SaveFlow` runs pick, edit, pack and animate saves and copies
the endings into a library folder; this tells it which folder and under what
name, and keeps the record. An animation is stored in its sheet's atlas; what
reaches the library as one is a preview file of it. A sheet or that file goes into asset-workbench's
one library as an entry of its own kind, carrying where it came from, and
every save lands in the project's activity log beside the renders and the
keeps.
"""

from __future__ import annotations

import json
from pathlib import Path

from sprite_workbench import SaveFlow, Workbench
from workbench_events import BuildEvent

from ... import frameset, gallery, lineage
from ...catalog.db import CatalogUnreadable
from ...catalog.repository import CatalogRepository
from ...services.catalog_database import CatalogDatabase
from ...services.catalog_links import same_path
from ...services.gallery_service import GalleryService
from ...services.registry import Registry
from ...services.settings_service import SettingsService

# The build steps a sheet's history names between it and its frame set.
STEP_WORDS = {"pick": "picked", "edit": "cut out"}


def _reworded(exc: FileExistsError) -> FileExistsError:
    """A refusal as this app should say it: the page asks, or has a switch for it.

    Only the English changes: a coded refusal (``save.exists``, ``save.not_empty``)
    keeps its code and params, which is what the page asks on and translates from.
    """
    base = str(exc).split("; save with overwrite on")[0]
    message = f"{base}; turn on 'replace without asking' to overwrite it"
    if hasattr(exc, "code"):
        exc.message = message
        exc.args = (message,)
        return exc
    return FileExistsError(message)


class _Overwriting:
    """The same flow, with every save allowed to replace earlier output.

    What a request carrying ``X-Overwrite: 1`` is handed, so sprite-workbench's
    routes (which know nothing of it) can stay as they are.
    """

    def __init__(self, flow: BuildFlow) -> None:
        self._flow = flow

    def pick(self, workbench: Workbench, indices: list[int]) -> dict:
        return self._flow.pick(workbench, indices, overwrite=True)

    def edit(
        self,
        workbench: Workbench,
        frames: dict | None,
        size: dict | None = None,
        anchors: dict | None = None,
    ) -> dict:
        return self._flow.edit(workbench, frames, size, anchors, overwrite=True)

    def pack(self, workbench: Workbench, knobs: dict, *, layers=None) -> dict:
        return self._flow.pack(workbench, knobs, overwrite=True, layers=layers)

    # Storing or removing an animation edits the sheet's atlas, which is always allowed.
    def animate(
        self,
        workbench: Workbench,
        name: str,
        knobs: dict,
        *,
        previous: str | None = None,
        flip_of: str | None = None,
        flip: str = "h",
    ) -> dict:
        return self._flow.animate(
            workbench, name, knobs, previous=previous, flip_of=flip_of, flip=flip
        )

    def remove_animation(self, workbench: Workbench, name: str) -> dict:
        return self._flow.remove_animation(workbench, name)

    def order_animations(self, workbench: Workbench, names: list[str]) -> dict:
        return self._flow.order_animations(workbench, names)

    def export_animation(self, workbench: Workbench, name: str, knobs: dict) -> dict:
        return self._flow.export_animation(workbench, name, knobs, overwrite=True)

    def compose(self, workbench: Workbench, stage, knobs: dict) -> dict:
        return self._flow.compose(workbench, stage, knobs, overwrite=True)


class BuildFlow(SaveFlow):
    """sprite-workbench's save flow, recording into the merged library."""

    def overwriting(self) -> _Overwriting:
        return _Overwriting(self)

    def pick(self, workbench: Workbench, indices: list[int], *, overwrite: bool = False) -> dict:
        try:
            return super().pick(workbench, indices, overwrite=overwrite)
        except FileExistsError as exc:
            raise _reworded(exc) from None

    def edit(
        self,
        workbench: Workbench,
        frames: dict | None,
        size: dict | None = None,
        anchors: dict | None = None,
        *,
        overwrite: bool = False,
    ) -> dict:
        try:
            return super().edit(workbench, frames, size, anchors, overwrite=overwrite)
        except FileExistsError as exc:
            raise _reworded(exc) from None

    def pack(
        self, workbench: Workbench, knobs: dict, *, overwrite: bool = False, layers=None
    ) -> dict:
        try:
            return super().pack(workbench, knobs, overwrite=overwrite, layers=layers)
        except FileExistsError as exc:
            raise _reworded(exc) from None

    def export_animation(
        self, workbench: Workbench, name: str, knobs: dict, *, overwrite: bool = False
    ) -> dict:
        try:
            return super().export_animation(workbench, name, knobs, overwrite=overwrite)
        except FileExistsError as exc:
            raise _reworded(exc) from None

    def compose(self, workbench: Workbench, stage, knobs: dict, *, overwrite: bool = False) -> dict:
        try:
            return super().compose(workbench, stage, knobs, overwrite=overwrite)
        except FileExistsError as exc:
            raise _reworded(exc) from None

    def __init__(
        self,
        registry: Registry,
        gallery_service: GalleryService,
        settings: SettingsService,
        catalog: CatalogDatabase | None = None,
    ) -> None:
        self._registry = registry
        self._gallery = gallery_service
        self._catalog = catalog
        super().__init__(
            library_root=settings.library_root,
            label=lambda workbench: registry.project_identity(workbench.folder.name)[1],
            events=lambda _workbench: registry.active().events,
        )

    def _log(self, workbench: Workbench, event: BuildEvent) -> None:
        # Every build event says which frame set it belongs to.
        super()._log(workbench, event.model_copy(update={"set": workbench.folder.name}))

    def _record(
        self, workbench: Workbench, stage: str, manifest: dict, output: Path, extra: dict
    ) -> None:
        """Add the finished sheet or animation to the library, with its lineage."""
        project_id, label = self._registry.project_identity(workbench.folder.name)
        recorded = Path(extra["library_copy"]) if extra["library_copy"] else output
        provenance = self._provenance(workbench, stage)
        entry = gallery.make_build_entry(
            stage,
            manifest,
            recorded,
            project_label=label,
            provenance={
                **provenance,
                "project_id": project_id,
                # By path as well: a project opened from the command line
                # has no id to reopen it by, but can always be added again.
                "project_path": str(self._registry.active().folder),
            },
        )
        # Packed again to the same file: the entry it updates keeps its id, and the link names it.
        entry["id"] = self._gallery.id_of(entry["file"]) or entry["id"]
        origin = self._link(entry, provenance)
        if origin is not None:
            entry["origin"] = origin
        self._gallery.append([entry])
        self._fill_catalog(entry, provenance["set"], (manifest.get("sheet") or {}).get("animation"))

    def _fill_catalog(self, entry: dict, set_name: str, anim_name: str | None = None) -> None:
        """Point the catalog slots built from this set at the new sheet, or at the preview of
        the sheet animation ``anim_name`` for the slots that are it, where they point at none
        yet. A home with no catalog file yet has no slots to point."""
        field = "sheet_ref" if entry["kind"] == "sheet" else "anim_ref"
        folder = str(self._registry.active().folder)
        self._in_catalog(
            lambda repo: repo.fill_files(
                lambda path: same_path(path, folder), set_name, field, entry["id"], anim_name
            )
        )

    def _record_animation(self, workbench: Workbench, name: str, previous: str | None) -> None:
        """An animation stored on the sheet: the set's slots of the anim type it is named after
        (or that named it before a rename) now name it, beside the sheet's library entry."""
        sheet = self._library_sheet(workbench)
        sheet_id = (
            self._gallery.id_of(sheet.resolve()) if sheet is not None and sheet.is_file() else None
        )
        folder = str(self._registry.active().folder)
        set_name = self._provenance(workbench, "animate")["set"]
        self._in_catalog(
            lambda repo: repo.name_animation(
                lambda path: same_path(path, folder), set_name, sheet_id, name, previous
            )
        )

    def _in_catalog(self, change) -> None:
        """``change(repository)`` in a catalog write, when there is a catalog to write."""
        if self._catalog is None or not self._catalog.exists():
            return
        try:
            with self._catalog.writing() as session:
                change(CatalogRepository(session))
        except (OSError, CatalogUnreadable):
            pass  # the save stands; only the catalog's pointer is left for the person to set

    def _link(self, entry: dict, provenance: dict) -> dict | None:
        """Link a sheet or animation to the frame set it was made from, saying which
        build steps ran between them; the origin the library entry carries."""
        studio = self._registry.active()
        done = [STEP_WORDS[s] for s in provenance["steps"] if s in STEP_WORDS]
        child = lineage.node(
            lineage.ref("library", None, entry["id"]),
            file=entry["file"],
            label=entry.get("label"),
            prompt=entry.get("prompt"),
            media=entry["kind"],
        )
        role = "packed from" if entry["kind"] == "sheet" else "animated from"
        try:
            return lineage.default(studio.folder).record(
                child,
                [{**studio.set_node(provenance["set"]), "role": role, "count": entry.get("count")}],
                op="pack" if entry["kind"] == "sheet" else "animate",
                detail=", ".join(done) or None,
            )
        except OSError:
            return None  # the entry is recorded either way; only the link back is lost

    @staticmethod
    def _provenance(workbench: Workbench, stage: str) -> dict:
        """How this output was made: its set, the renders behind it, the steps."""
        try:
            held = json.loads((workbench.folder / frameset.MANIFEST).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            held = {}
        steps = ["render", "build"]
        for name, output in (("pick", workbench.pick.output), ("edit", workbench.edit.output)):
            if output.is_dir() and any(output.iterdir()):
                steps.append(name)
        steps.append(stage)
        return {
            "set": held.get("name", workbench.folder.name),
            "frames": [
                {key: frame.get(key) for key in ("render_id", "seed", "prompt", "tags")}
                for frame in held.get("frames", [])
            ],
            "steps": steps,
        }
