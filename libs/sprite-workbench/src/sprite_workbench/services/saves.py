"""What every save does once its stage has written: re-aim, copy, record, report.

The stage's own `save` does the writing; this is everything after it, so a
save behaves the same however it is reached. For the two endings, pack and
animate, that includes the library: when the host names a library folder,
the finished file and its manifest are copied into it, and `_record` is
handed the result for the host to keep however it keeps its library.
"""

from __future__ import annotations

import re
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from sprite_packer import export_path, write_exports

from ..animate import SUFFIX
from ..chain import Workbench
from ..compose import ComposeStage


class EventSink(Protocol):
    """Anything saves can be recorded in: a host's activity log."""

    def record(self, kind: str, **detail: object) -> object: ...


# Nothing a label can contain that a filename cannot, cross-platform.
_UNSAFE_IN_NAMES = re.compile(r'[<>:"/\\|?*]')


class SaveFlow:
    """The steps after a stage's `save`, one method per stage.

    Every method takes `overwrite`, off by default: a host that has decided a
    save may replace earlier output says so for that one call. The rest is
    the host's to say, each part optional: `library_root` where finished
    sheets and animations are copied (None for nowhere), `label` the name a
    copy is filed under (the frame folder's by default), and `events` the log
    a workbench's saves are recorded in.
    """

    def __init__(
        self,
        *,
        library_root: Callable[[], Path | None] | None = None,
        label: Callable[[Workbench], str] | None = None,
        events: Callable[[Workbench], EventSink] | None = None,
    ) -> None:
        self._library_root = library_root or (lambda: None)
        self._label = label or (lambda workbench: workbench.folder.name)
        self._events = events

    def pick(
        self, workbench: Workbench, indices: list[int], *, overwrite: bool = False
    ) -> dict:
        manifest = workbench.pick.save(indices, force=True if overwrite else None)
        # New picks mean new inputs for everything downstream.
        workbench.note_saved_picks()
        self._log(workbench, "picked", count=manifest["frames_picked"])
        return {
            "written": manifest["frames_picked"],
            "output": str(workbench.pick.output),
        }

    def edit(
        self,
        workbench: Workbench,
        frames: dict | None,
        size: dict | None = None,
        anchors: dict | None = None,
        *,
        overwrite: bool = False,
    ) -> dict:
        summary = workbench.edit.save(
            frames, force=True if overwrite else None, size=size, anchors=anchors
        )
        # New cutouts mean new inputs for both endings.
        workbench.note_saved_edit()
        self._log(workbench, "cutout", count=summary["images"])
        return {
            "output": str(workbench.edit.output),
            "written": summary["images"],
            "keyed": summary["keyed"],
            "edited": summary["edited"],
            "cleared": summary["cleared"],
            "resize": summary["resize"],
            "anchors": summary["anchors"],
        }

    def pack(
        self, workbench: Workbench, knobs: dict, *, overwrite: bool = False
    ) -> dict:
        output = workbench.sheet_output()
        manifest = workbench.pack.save(knobs, output, force=True if overwrite else None)
        extra = self._copy_to_library(workbench, "pack", output, manifest)
        self._record(workbench, "pack", manifest, output, extra)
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
        self._log(workbench, "animated", name=output.name)
        return {
            "output": str(output),
            "animation": manifest["animation"],
            "library_copy": extra["library_copy"],
            "note": extra["note"],
        }

    def compose(
        self, workbench: Workbench, stage: ComposeStage, knobs: dict, *, overwrite: bool = False
    ) -> dict:
        """Save the composed animation and its layers file, next to the plain animation."""
        output = (
            workbench.output_root / "anims"
            / f"{stage.folder.name}-compose{SUFFIX[workbench.animate.format_of(knobs)]}"
        )
        manifest = stage.save(knobs, output, force=True if overwrite else None)
        self._log(workbench, "composed", name=output.name)
        return {
            "output": str(output),
            "layers_file": manifest["layers_file"],
            "animation": manifest["animation"],
        }

    def _copy_to_library(
        self, workbench: Workbench, stage: str, output: Path, manifest: dict | None = None
    ) -> dict:
        """Copy the finished file and its manifest into the library, if any.

        Returns what the caller should say about it: `library_copy` where
        the copy landed, or a `note` when it did not happen -- no library
        named, a file of that name already there, or the disk refusing. A
        collision skips rather than refuses: the project's own output is
        already written, and undoing it now would leave a half-told story.
        """
        extra = {"library_copy": None, "note": None}
        root = self._library_root()
        if root is None:
            return extra

        subfolder = "sheets" if stage == "pack" else "anims"
        name = f"{_UNSAFE_IN_NAMES.sub('_', self._label(workbench))}-{output.name}"
        destination = root / subfolder / name
        if destination.exists():
            extra["note"] = (
                f"{subfolder}/{name} is already in the library, "
                "so this save stayed in the project folder"
            )
            return extra
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            # Copied under another name first, so a library never holds half a sheet.
            partial = destination.with_name(destination.name + ".part")
            shutil.copy2(output, partial)
            partial.replace(destination)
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
        """Keep a finished pack or animate save in the host's library.

        Nothing here: a host with a library overrides this. `extra` says
        where the library copy landed (`library_copy`), or why there is none.
        """

    def _log(self, workbench: Workbench, kind: str, **detail: object) -> None:
        """Note the save in the activity log, when the host keeps one."""
        if self._events is not None:
            self._events(workbench).record(kind, **detail)
