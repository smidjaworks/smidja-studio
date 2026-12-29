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

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import cast

from sprite_workbench import SaveFlow, Workbench, packed_here
from sprite_workbench.remove import FramesRemoved
from sprite_workbench.web.errors import Conflict
from workbench_core.jsonstore import read_json
from workbench_events import BuildEvent

from ... import frameset, gallery
from ...catalog.db import NOT_WRITTEN
from ...catalog.repository import CatalogRepository
from ...services.catalog_database import CatalogDatabase
from ...services.gallery_service import GalleryService
from ...services.library_keeper import LibraryKeeper
from ...services.registry import Registry
from ...services.settings_service import SettingsService
from ...sources import same_path
from ...studio import Studio

# The build steps a sheet's history names between it and its frame set.
STEP_WORDS = {"pick": "picked", "edit": "cut out"}
# How a kept sheet or animation came from its frame set, by the save that made it.
ROLES = {"pack": "packed from", "animate": "animated from"}


def _reworded(exc: FileExistsError) -> FileExistsError:
    """A refusal as this app should say it: the page asks, or has a switch for it.

    Only the English changes: a coded refusal (``save.exists``)
    keeps its code and params, which is what the page asks on and translates from.
    """
    base = str(exc).split("; save with overwrite on")[0]
    message = f"{base}; turn on 'replace without asking' to overwrite it"
    if hasattr(exc, "code"):
        exc.message = message
        exc.args = (message,)
        return exc
    return FileExistsError(message)


@contextmanager
def _say_overwrite() -> Iterator[None]:
    """A save refused for what it would overwrite, said as this app says it (``_reworded``)."""
    try:
        yield
    except FileExistsError as exc:
        raise _reworded(exc) from None


class _Overwriting:
    """The same flow, with every save allowed to replace earlier output.

    What a request carrying ``X-Overwrite: 1`` is handed, so sprite-workbench's
    routes (which know nothing of it) can stay as they are.
    """

    def __init__(self, flow: BuildFlow) -> None:
        self._flow = flow

    # A pick makes the set's next version, which is never refused.
    def pick(self, workbench: Workbench, indices: list[int]) -> dict:
        return self._flow.pick(workbench, indices)

    # So does an edit (``BuildFlow.edit``).
    def edit(
        self,
        workbench: Workbench,
        frames: dict | None,
        size: dict | None = None,
        anchors: dict | None = None,
        made: Mapping[str, object] | None = None,
        replace: bool = False,
    ) -> dict:
        return self._flow.edit(workbench, frames, size, anchors, made=made, replace=replace)

    # ``overwrite`` is taken for a caller that says it itself (a recolour's pack); it is on anyway.
    def pack(
        self,
        workbench: Workbench,
        knobs: dict[str, object],
        *,
        overwrite: bool = True,
        layers: object = None,
    ) -> dict[str, object]:
        return self._flow.pack(workbench, knobs, overwrite=True, layers=layers)

    # Frames taken out make the set's next version, which is never refused either.
    def remove_frames(
        self,
        workbench: Workbench,
        indices: list[int],
        anchors: Mapping[str, object] | None = None,
        *,
        replace: bool = False,
    ) -> FramesRemoved:
        return self._flow.remove_frames(workbench, indices, anchors, replace=replace)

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


class BuildFlow(SaveFlow):
    """sprite-workbench's save flow, recording into the merged library.

    A save belongs to the game whose set it ran on, not to whichever game is open when it
    ends: a recipe's pack in one game finishing after a switch to another still lands in its
    own game's log, library and catalog.
    """

    def overwriting(self) -> _Overwriting:
        return _Overwriting(self)

    def edit(
        self,
        workbench: Workbench,
        frames: dict | None,
        size: dict | None = None,
        anchors: dict | None = None,
        *,
        overwrite: bool = True,
        made: Mapping[str, object] | None = None,
        replace: bool = False,
    ) -> dict:
        """Edit's save, allowed to write over the cutouts unless told not to: every one is the
        set's next version, so those of the save before are kept as theirs."""
        return super().edit(
            workbench, frames, size, anchors, overwrite=overwrite, made=made, replace=replace
        )

    def pack(
        self, workbench: Workbench, knobs: dict, *, overwrite: bool = False, layers=None
    ) -> dict:
        with _say_overwrite():
            return super().pack(workbench, knobs, overwrite=overwrite, layers=layers)

    def export_animation(
        self, workbench: Workbench, name: str, knobs: dict, *, overwrite: bool = False
    ) -> dict:
        with _say_overwrite():
            return super().export_animation(workbench, name, knobs, overwrite=overwrite)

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
        return self._registry.identity_of(self._studio(workbench).folder, workbench.name)

    def _log(self, workbench: Workbench, event: BuildEvent) -> None:
        # Every build event says which frame set it belongs to.
        super()._log(workbench, event.model_copy(update={"set": workbench.name}))

    def _record(
        self, workbench: Workbench, stage: str, manifest: dict, output: Path, extra: dict
    ) -> dict | None:
        """Add the finished sheet or animation to the library, with its lineage. Answers how
        many catalog slots the save filled (``slots_filled``), for the sheet's answer."""
        studio = self._studio(workbench)
        project_id, label = self._identity(workbench)
        recorded = Path(extra["library_copy"]) if extra["library_copy"] else output
        provenance = self._provenance(workbench, stage)
        # The frames' tags are their renders' as their rows carry them now: a tag renamed or
        # removed since the set was built is renamed or gone here too.
        made_from = [frame.get("render_id") for frame in provenance["frames"]]
        held = studio.generate.tags_of([i for i in made_from if isinstance(i, str)])
        entry = gallery.make_build_entry(
            stage,
            manifest,
            recorded,
            tags=gallery.frame_tags(made_from, held),
            project_label=label,
            provenance={
                **provenance,
                # The set by its catalog id and the version packed or animated (ADR 0007): a
                # rename keeps it, a new set of a removed one's name is not it.
                "set_id": studio.set_rows.id_of(provenance["set"]),
                "version": workbench.versions.current,
                "project_id": project_id,
                # By path as well: a project opened from the command line
                # has no id to reopen it by, but can always be added again.
                "project_path": str(studio.folder),
            },
        )
        # Packed again to the same file: the entry it updates keeps its id, and the link names it.
        entry["id"] = self._gallery.pinned(studio.folder).id_of(entry["file"]) or entry["id"]
        self._keep(studio, entry, provenance)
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
            if sheet is not None and sheet.is_file() and packed_here(workbench, sheet)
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
        except NOT_WRITTEN:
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
        held = read_json(workbench.folder / frameset.MANIFEST)
        steps = ["render", "build"]
        made = {v.by for v in workbench.versions.all()}
        steps += [name for name in ("pick", "edit") if name in made]
        steps.append(stage)
        return {
            "set": held.get("name", workbench.name),
            "frames": [
                {key: frame.get(key) for key in ("render_id", "seed", "prompt")}
                for frame in cast("list[dict[str, object]]", held.get("frames") or [])
            ],
            "steps": steps,
        }
