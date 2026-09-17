"""What every save does once its stage has written: re-aim, record, report.

The stage's own `save` does the writing; this is everything after it --
the steps the old routes inlined -- so a save behaves the same however it
is reached.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from .. import gallery
from ..chain import Workbench
from .gallery_service import GalleryService
from .registry import Registry

# Save reporting: the stage, its manifest, and where it landed.
OnSave = Callable[[str, dict, Path], None]


class SaveFlow:
    """The steps after a stage's `save`, one method per stage."""

    def __init__(
        self,
        registry: Registry,
        gallery_service: GalleryService,
        on_save: OnSave | None,
    ) -> None:
        self._registry = registry
        self._gallery = gallery_service
        self._on_save = on_save

    def pick(self, workbench: Workbench, indices: list[int]) -> dict:
        manifest = workbench.pick.save(indices)
        # New picks mean new inputs for everything downstream.
        workbench.note_saved_picks()
        self._report("pick", manifest, workbench.pick.output)
        return {
            "written": manifest["frames_picked"],
            "output": str(workbench.pick.output),
        }

    def edit(self, workbench: Workbench, frames: dict | None) -> dict:
        summary = workbench.edit.save(frames)
        # New cutouts mean new inputs for both endings.
        workbench.note_saved_edit()
        self._report("edit", summary, workbench.edit.output)
        return {
            "output": str(workbench.edit.output),
            "written": summary["images"],
            "keyed": summary["keyed"],
            "edited": summary["edited"],
            "cleared": summary["cleared"],
        }

    def pack(self, workbench: Workbench, knobs: dict) -> dict:
        output = workbench.sheet_output()
        manifest = workbench.pack.save(knobs, output)
        self._record(workbench, "pack", manifest, output)
        self._report("pack", manifest, output)
        return {
            "output": str(output),
            "atlas": str(output.with_suffix(".json")),
            "sheet": manifest["sheet"],
            "occupancy": manifest["occupancy"],
        }

    def animate(self, workbench: Workbench, knobs: dict) -> dict:
        output = workbench.anim_output(workbench.animate.format_of(knobs))
        manifest = workbench.animate.save(knobs, output)
        self._record(workbench, "animate", manifest, output)
        self._report("animate", manifest, output)
        return {"output": str(output), "animation": manifest["animation"]}

    def _record(
        self, workbench: Workbench, stage: str, manifest: dict, output: Path
    ) -> None:
        """Append a gallery entry for a finished pack or animate save."""
        project_id, project_label = self._registry.project_identity(workbench.folder.name)
        entry = gallery.make_entry(
            stage,
            manifest,
            output,
            project_path=workbench.folder,
            project_output_root=workbench.output_root,
            project_label=project_label,
            project_id=project_id,
        )
        self._gallery.append(entry)

    def _report(self, stage: str, manifest: dict, output: Path) -> None:
        if self._on_save is not None:
            self._on_save(stage, manifest, output)
