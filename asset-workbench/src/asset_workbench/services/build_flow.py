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


class BuildFlow(SaveFlow):
    """sprite-workbench's save flow, recording into the merged library."""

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

    def _copy_to_library(self, workbench: Workbench, stage: str, output: Path) -> dict:
        """Copy the finished file and its manifest into the library folder.

        As sprite-workbench does, with the same remarks: no library folder,
        a name already taken (the project's own copy stands) or a refusing disk.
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
        except OSError as exc:
            extra["note"] = f"could not copy into the library: {exc}"
            return extra
        extra["library_copy"] = str(destination)
        return extra

    def _record(
        self, workbench: Workbench, stage: str, manifest: dict, output: Path, extra: dict
    ) -> None:
        """Add the finished sheet or animation to the library, with its lineage."""
        _, label = self._registry.project_identity(workbench.folder.name)
        recorded = Path(extra["library_copy"]) if extra["library_copy"] else output
        self._gallery.append(
            [
                gallery.make_build_entry(
                    stage,
                    manifest,
                    recorded,
                    project_label=label,
                    provenance=self._provenance(workbench, stage),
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
