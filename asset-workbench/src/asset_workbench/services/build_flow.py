"""What a build save does after its stage has written: the library and the log.

sprite-workbench's `SaveFlow` already runs pick, edit, pack and animate saves;
this keeps all of that and changes only where the results are recorded. A sheet
or animation goes into asset-workbench's one library as an entry of its own
kind, carrying where it came from, and every save lands in the project's
activity log beside the renders and the keeps.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from sprite_workbench import SaveFlow, Workbench

from .. import frameset, gallery
from .gallery_service import GalleryService
from .registry import Registry
from .settings_service import SettingsService

# Nothing a label can contain that a filename cannot, cross-platform.
_UNSAFE_IN_NAMES = re.compile(r'[<>:"/\\|?*]')


def _reworded(exc: FileExistsError) -> FileExistsError:
    """A refusal as this app should say it.

    sprite-workbench tells you to restart with --force, which means nothing
    here: the page asks, or has a switch for it.
    """
    base = str(exc).split("; restart with --force")[0]
    return FileExistsError(f"{base}; turn on 'replace without asking' to overwrite it")


class _Overwriting:
    """The same flow, with every save allowed to replace earlier output.

    What a request carrying ``X-Overwrite: 1`` is handed, so sprite-workbench's
    routes (which know nothing of it) can stay as they are.
    """

    def __init__(self, flow: BuildFlow) -> None:
        self._flow = flow

    def pick(self, workbench: Workbench, indices: list[int]) -> dict:
        return self._flow.pick(workbench, indices, overwrite=True)

    def edit(self, workbench: Workbench, frames: dict | None) -> dict:
        return self._flow.edit(workbench, frames, overwrite=True)

    def pack(self, workbench: Workbench, knobs: dict) -> dict:
        return self._flow.pack(workbench, knobs, overwrite=True)

    def animate(self, workbench: Workbench, knobs: dict) -> dict:
        return self._flow.animate(workbench, knobs, overwrite=True)


class BuildFlow(SaveFlow):
    """sprite-workbench's save flow, recording into the merged library."""

    def overwriting(self) -> _Overwriting:
        return _Overwriting(self)

    def pick(self, workbench: Workbench, indices: list[int], *, overwrite: bool = False) -> dict:
        try:
            return super().pick(workbench, indices, overwrite=overwrite)
        except FileExistsError as exc:
            raise _reworded(exc) from None

    def edit(self, workbench: Workbench, frames: dict | None, *, overwrite: bool = False) -> dict:
        try:
            return super().edit(workbench, frames, overwrite=overwrite)
        except FileExistsError as exc:
            raise _reworded(exc) from None

    def pack(self, workbench: Workbench, knobs: dict, *, overwrite: bool = False) -> dict:
        try:
            return super().pack(workbench, knobs, overwrite=overwrite)
        except FileExistsError as exc:
            raise _reworded(exc) from None

    def animate(self, workbench: Workbench, knobs: dict, *, overwrite: bool = False) -> dict:
        try:
            return super().animate(workbench, knobs, overwrite=overwrite)
        except FileExistsError as exc:
            raise _reworded(exc) from None

    def __init__(
        self,
        registry: Registry,
        gallery_service: GalleryService,
        settings: SettingsService,
    ) -> None:
        super().__init__(
            registry,
            gallery_service,
            settings,
            on_save=None,
            events=lambda _workbench: registry.active().events,
        )

    def _log(self, workbench: Workbench, kind: str, **detail: object) -> None:
        # Every build event says which frame set it belongs to.
        super()._log(workbench, kind, set=workbench.folder.name, **detail)

    def _copy_to_library(
        self, workbench: Workbench, stage: str, output: Path, manifest: dict | None = None
    ) -> dict:
        """Copy the finished file and its manifest into the library folder.

        As sprite-workbench does, with the same remarks: no library folder,
        a name already taken (the project's own copy stands) or a refusing disk.
        A sheet's engine exports are written again for the copy's name.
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

    def _record(
        self, workbench: Workbench, stage: str, manifest: dict, output: Path, extra: dict
    ) -> None:
        """Add the finished sheet or animation to the library, with its lineage."""
        project_id, label = self._registry.project_identity(workbench.folder.name)
        recorded = Path(extra["library_copy"]) if extra["library_copy"] else output
        self._gallery.append(
            [
                gallery.make_build_entry(
                    stage,
                    manifest,
                    recorded,
                    project_label=label,
                    provenance={
                        **self._provenance(workbench, stage),
                        "project_id": project_id,
                        # By path as well: a project opened from the command line
                        # has no id to reopen it by, but can always be added again.
                        "project_path": str(self._registry.active().folder),
                    },
                )
            ]
        )

    @staticmethod
    def _provenance(workbench: Workbench, stage: str) -> dict:
        """How this output was made: its set, the renders behind it, the steps."""
        try:
            held = json.loads(
                (workbench.folder / frameset.MANIFEST).read_text(encoding="utf-8")
            )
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
                {
                    key: frame.get(key)
                    for key in ("render_id", "seed", "prompt", "tags")
                }
                for frame in held.get("frames", [])
            ],
            "steps": steps,
        }
