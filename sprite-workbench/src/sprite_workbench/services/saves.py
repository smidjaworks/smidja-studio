"""What every save does once its stage has written: re-aim, record, report.

The stage's own `save` does the writing; this is everything after it -- the
steps the old routes inlined -- so a save behaves the same however it is
reached. For the two endings, pack and animate, that includes the library:
when the settings point at one, the finished file and its manifest are
copied into it and the library entry records the copy.
"""

from __future__ import annotations

import re
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from sprite_packer import export_path, write_exports

from .. import gallery
from ..chain import Workbench
from .gallery_service import GalleryService
from .registry import Registry
from .settings_service import SettingsService

# Save reporting: the stage, its manifest, where it landed, and what the
# library made of it -- `library_copy` the file the copy wrote (or None),
# `note` a remark when the copy could not happen.
OnSave = Callable[[str, dict, Path, dict], None]


class EventSink(Protocol):
    """Anything saves can be recorded in: sprite's own log, or a host's."""

    def record(self, kind: str, **detail: object) -> object: ...

# Nothing a label can contain that a filename cannot, cross-platform.
_UNSAFE_IN_NAMES = re.compile(r'[<>:"/\\|?*]')


class SaveFlow:
    """The steps after a stage's `save`, one method per stage.

    Every method takes `overwrite`, off by default: a host that has decided a
    save may replace earlier output says so for that one call, instead of the
    whole process being restarted with `--force`. `events`, when given, turns
    a workbench into the log its saves are recorded in.
    """

    def __init__(
        self,
        registry: Registry,
        gallery_service: GalleryService,
        settings: SettingsService,
        on_save: OnSave | None,
        events: Callable[[Workbench], EventSink] | None = None,
    ) -> None:
        self._registry = registry
        self._gallery = gallery_service
        self._settings = settings
        self._on_save = on_save
        self._events = events

    def pick(
        self, workbench: Workbench, indices: list[int], *, overwrite: bool = False
    ) -> dict:
        manifest = workbench.pick.save(indices, force=True if overwrite else None)
        # New picks mean new inputs for everything downstream.
        workbench.note_saved_picks()
        self._report("pick", manifest, workbench.pick.output, {})
        self._log(workbench, "picked", count=manifest["frames_picked"])
        return {
            "written": manifest["frames_picked"],
            "output": str(workbench.pick.output),
        }

    def edit(
        self, workbench: Workbench, frames: dict | None, *, overwrite: bool = False
    ) -> dict:
        summary = workbench.edit.save(frames, force=True if overwrite else None)
        # New cutouts mean new inputs for both endings.
        workbench.note_saved_edit()
        self._report("edit", summary, workbench.edit.output, {})
        self._log(workbench, "cutout", count=summary["images"])
        return {
            "output": str(workbench.edit.output),
            "written": summary["images"],
            "keyed": summary["keyed"],
            "edited": summary["edited"],
            "cleared": summary["cleared"],
        }

    def pack(
        self, workbench: Workbench, knobs: dict, *, overwrite: bool = False
    ) -> dict:
        output = workbench.sheet_output()
        manifest = workbench.pack.save(knobs, output, force=True if overwrite else None)
        extra = self._copy_to_library(workbench, "pack", output, manifest)
        self._record(workbench, "pack", manifest, output, extra)
        self._report("pack", manifest, output, extra)
        self._log(workbench, "packed", name=output.name)
        return {
            "output": str(output),
            "atlas": str(output.with_suffix(".json")),
            "sheet": manifest["sheet"],
            "occupancy": manifest["occupancy"],
            "exports": [
                {"engine": e["engine"], "file": str(output.with_name(e["file"]))}
                for e in manifest.get("exports", [])
            ],
            "library_copy": extra["library_copy"],
            "note": extra["note"],
        }

    def animate(
        self, workbench: Workbench, knobs: dict, *, overwrite: bool = False
    ) -> dict:
        output = workbench.anim_output(workbench.animate.format_of(knobs))
        manifest = workbench.animate.save(
            knobs, output, force=True if overwrite else None
        )
        extra = self._copy_to_library(workbench, "animate", output)
        self._record(workbench, "animate", manifest, output, extra)
        self._report("animate", manifest, output, extra)
        self._log(workbench, "animated", name=output.name)
        return {
            "output": str(output),
            "animation": manifest["animation"],
            "library_copy": extra["library_copy"],
            "note": extra["note"],
        }

    def _copy_to_library(
        self, workbench: Workbench, stage: str, output: Path, manifest: dict | None = None
    ) -> dict:
        """Copy the finished file and its manifest into the library, if any.

        Returns what the caller should say about it: `library_copy` where
        the copy landed, or a `note` when it did not happen -- no library
        set, a file of that name already there, or the disk refusing. A
        collision skips rather than refuses: the project's own output is
        already written, and undoing it now would leave a half-told story.
        """
        extra = {"library_copy": None, "note": None}
        root = self._settings.library_root()
        if root is None:
            return extra

        subfolder = "sheets" if stage == "pack" else "anims"
        _, label = self._registry.project_identity(workbench.folder.name)
        name = f"{_UNSAFE_IN_NAMES.sub('_', label)}-{output.name}"
        destination = root / subfolder / name
        if destination.exists():
            extra["note"] = (
                f"{subfolder}/{name} is already in the library, "
                "so this save stayed in the project folder"
            )
            return extra
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(output, destination)
            sidecar = output.with_suffix(".json")
            if sidecar.is_file():
                shutil.copy2(sidecar, destination.with_suffix(".json"))
            self._export_copy(manifest, destination)
        except OSError as exc:
            extra["note"] = f"could not copy into the library: {exc}"
            return extra
        extra["library_copy"] = str(destination)
        return extra

    @staticmethod
    def _export_copy(manifest: dict | None, destination: Path) -> None:
        """Write a sheet's engine exports again beside its library copy.

        Copied as they are, they would name the project's sheet; the copy is
        renamed `<project>-<sheet>`, so each is written again for that name.
        """
        if not manifest or not manifest.get("exports"):
            return
        engines = [e["engine"] for e in manifest["exports"]]
        if any(export_path(destination, e).exists() for e in engines):
            return
        renamed = {**manifest, "sheet": {**manifest["sheet"], "file": destination.name}}
        animation = manifest.get("animation") or {}
        write_exports(
            renamed,
            destination,
            engines,
            animation=animation.get("name"),
            fps=animation.get("fps", 12.0),
            loop=animation.get("loop", True),
        )

    def _record(
        self,
        workbench: Workbench,
        stage: str,
        manifest: dict,
        output: Path,
        extra: dict,
    ) -> None:
        """Append a library entry for a finished pack or animate save.

        The entry records the library copy when one was made -- the durable
        location, which survives the project folder being deleted -- with
        its paths relative to the library root, and the project's own file
        otherwise.
        """
        project_id, project_label = self._registry.project_identity(workbench.folder.name)
        library_root = self._settings.library_root()
        recorded = (
            Path(extra["library_copy"])
            if extra["library_copy"]
            else output
        )
        entry = gallery.make_entry(
            stage,
            manifest,
            recorded,
            project_path=workbench.folder,
            project_output_root=workbench.output_root,
            project_label=project_label,
            project_id=project_id,
            library_root=library_root if extra["library_copy"] else None,
        )
        self._gallery.append(entry)

    def _log(self, workbench: Workbench, kind: str, **detail: object) -> None:
        """Note the save in the activity log, when the host keeps one."""
        if self._events is not None:
            self._events(workbench).record(kind, **detail)

    def _report(self, stage: str, manifest: dict, output: Path, extra: dict) -> None:
        if self._on_save is not None:
            self._on_save(stage, manifest, output, extra)
