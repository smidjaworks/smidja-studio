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
from sprite_workbench.web.errors import Conflict
from workbench_events import BuildEvent

from ... import frameset, gallery
from ...catalog.db import CatalogUnreadable
from ...catalog.repository import CatalogRepository
from ...services.catalog_database import CatalogDatabase
from ...services.gallery_service import GalleryService
from ...services.library_keeper import LibraryKeeper
from ...services.registry import Registry
from ...services.settings_service import SettingsService
from ...studio import Studio
from ..catalog.catalog_links import same_path

# The build steps a sheet's history names between it and its frame set.
STEP_WORDS = {"pick": "picked", "edit": "cut out"}
# How a kept sheet or animation came from its frame set, by the save that made it.
ROLES = {"pack": "packed from", "animate": "animated from", "compose": "composed from"}


def _composed_on(manifest: dict) -> str | None:
    """The sheet animation a composed animation rides, as its layers file names it."""
    try:
        layers = json.loads(Path(manifest["layers_file"]).read_text(encoding="utf-8"))
    except (OSError, ValueError, KeyError, TypeError):
        return None
    on = layers.get("animation") if isinstance(layers, dict) else None
    return on if isinstance(on, str) else None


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


def own_copy(workbench: Workbench, sheet: Path) -> bool:
    """Whether the library copy ``sheet`` was packed from this workbench's set (its frames, a
    version of them, or its cutouts), by the ``source.dir`` its atlas names: another project's
    sheet of the same name is not this one's."""
    try:
        atlas = json.loads(sheet.with_suffix(".json").read_text(encoding="utf-8"))
        packed_from = (sheet.parent / atlas["source"]["dir"]).resolve()
    except (OSError, ValueError, KeyError, TypeError):
        return False
    own = (
        workbench.folder,
        workbench.cutouts_folder(),
        workbench.output_root / "picked" / workbench.name,
    )
    if packed_from.parent == workbench.versions.root.resolve():
        return True
    return any(packed_from == Path(folder).resolve() for folder in own)


class BuildFlow(SaveFlow):
    """sprite-workbench's save flow, recording into the merged library.

    A save belongs to the game whose set it ran on, not to whichever game is open when it
    ends: a recipe's pack in one game finishing after a switch to another still lands in its
    own game's log, library and catalog.
    """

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
        """Save the composed animation; the answer names its library entry (``library_id``), for
        the page to offer it to the catalog as a scene."""
        try:
            saved = super().compose(workbench, stage, knobs, overwrite=overwrite)
        except FileExistsError as exc:
            raise _reworded(exc) from None
        kept = Path(saved["library_copy"] or saved["output"]).resolve()
        saved["library_id"] = self._gallery.pinned(self._studio(workbench).folder).id_of(kept)
        return saved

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
            label=lambda workbench: self._identity(workbench)[1],
            events=lambda workbench: self._studio(workbench).events,
        )

    def _studio(self, workbench: Workbench) -> Studio:
        """The game ``workbench`` is a set of; refused when that game has been closed."""
        studio = self._registry.studio_holding(workbench)
        if studio is None:
            raise Conflict("project.none_open", "no project open")
        return studio

    def _identity(self, workbench: Workbench) -> tuple[str | None, str]:
        return self._registry.identity_of(self._studio(workbench).folder, workbench.folder.name)

    def _log(self, workbench: Workbench, event: BuildEvent) -> None:
        # Every build event says which frame set it belongs to.
        super()._log(workbench, event.model_copy(update={"set": workbench.folder.name}))

    def _record(
        self, workbench: Workbench, stage: str, manifest: dict, output: Path, extra: dict
    ) -> dict | None:
        """Add the finished sheet or animation to the library, with its lineage. Answers how
        many catalog slots the save filled (``slots_filled``), for the sheet's answer."""
        studio = self._studio(workbench)
        project_id, label = self._identity(workbench)
        recorded = Path(extra["library_copy"]) if extra["library_copy"] else output
        provenance = self._provenance(workbench, stage)
        if stage == "compose":
            # The sheet animation it rides, for the catalog to open it in the scene step again.
            provenance["animation"] = _composed_on(manifest)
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
                "project_path": str(studio.folder),
            },
        )
        # Packed again to the same file: the entry it updates keeps its id, and the link names it.
        entry["id"] = self._gallery.pinned(studio.folder).id_of(entry["file"]) or entry["id"]
        self._keep(studio, entry, provenance)
        if stage == "compose":
            return None  # a scene points at it once the person says which; no slot is filled
        filled = self._fill_catalog(
            studio, entry, provenance["set"], (manifest.get("sheet") or {}).get("animation")
        )
        return {"slots_filled": len(filled)}

    def _fill_catalog(
        self, studio: Studio, entry: dict, set_name: str, anim_name: str | None = None
    ) -> list[str]:
        """Point the catalog slots built from this set at the new sheet, or at the preview of
        the sheet animation ``anim_name`` for the slots that are it, where they point at none
        yet. A home with no catalog file yet has no slots to point. Answers the slots filled."""
        field = "sheet_ref" if entry["kind"] == "sheet" else "anim_ref"
        folder = str(studio.folder)
        filled: list[str] = []
        self._in_catalog(
            studio,
            lambda repo: filled.extend(
                repo.fill_files(
                    lambda path: same_path(path, folder), set_name, field, entry["id"], anim_name
                )
            ),
        )
        return filled

    def _record_animation(self, workbench: Workbench, name: str, previous: str | None) -> None:
        """An animation stored on the sheet: the set's slots of the anim type it is named after
        (or that named it before a rename) now name it, beside the sheet's library entry."""
        studio = self._studio(workbench)
        sheet = self._library_sheet(workbench)
        gallery_here = self._gallery.pinned(studio.folder)
        sheet_id = (
            gallery_here.id_of(sheet.resolve())
            if sheet is not None and sheet.is_file() and own_copy(workbench, sheet)
            else None
        )
        folder = str(studio.folder)
        set_name = self._provenance(workbench, "animate")["set"]
        self._in_catalog(
            studio,
            lambda repo: repo.name_animation(
                lambda path: same_path(path, folder), set_name, sheet_id, name, previous
            ),
        )

    def _in_catalog(self, studio: Studio, change) -> None:
        """``change(repository)`` in a write of ``studio``'s game's catalog, when there is one."""
        if self._catalog is None:
            return
        for_folder = getattr(self._catalog, "for_folder", None)
        db = self._catalog if for_folder is None else for_folder(studio.folder)
        if not db.exists():
            return
        try:
            with db.writing() as session:
                change(CatalogRepository(session))
        except (OSError, CatalogUnreadable):
            pass  # the save stands; only the catalog's pointer is left for the person to set

    def _keep(self, studio: Studio, entry: dict, provenance: dict) -> None:
        """Keep a sheet or animation in ``studio``'s game's library, linked to the frame set it
        was made from and saying which build steps ran between them."""
        done = [STEP_WORDS[s] for s in provenance["steps"] if s in STEP_WORDS]
        op = "pack" if entry["kind"] == "sheet" else provenance["steps"][-1]
        parent = {
            **studio.set_node(provenance["set"]),
            "role": ROLES.get(op, "animated from"),
            "count": entry.get("count"),
        }
        LibraryKeeper(self._gallery.pinned(studio.folder)).keep(
            entry,
            [parent],
            op=op,
            detail=", ".join(done) or None,
            game=studio.folder,
        )

    @staticmethod
    def _provenance(workbench: Workbench, stage: str) -> dict:
        """How this output was made: its set, the renders behind it, the steps."""
        try:
            held = json.loads((workbench.folder / frameset.MANIFEST).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            held = {}
        steps = ["render", "build"]
        made = {v.by for v in workbench.versions.all()}
        steps += [name for name in ("pick", "edit") if name in made]
        steps.append(stage)
        return {
            "set": held.get("name", workbench.folder.name),
            "frames": [
                {key: frame.get(key) for key in ("render_id", "seed", "prompt", "tags")}
                for frame in held.get("frames", [])
            ],
            "steps": steps,
        }
