"""The frame sets a layer can be attached from: the project's other sets, as their stages left them.

sprite-workbench's compose stage names a set and asks where its finished frames are, and where its
saved sheet is (whose animations a layer may play); this answers for the open project. A set's
finished frames are the cutouts when it has been through edit, else its picks, else the set
itself, which is where `Workbench` aims the pack stage too.
No bench is built for it: that measures every frame, and a layer only needs to read them.
"""

from __future__ import annotations

from pathlib import Path

from sprite_workbench.web.errors import Missing

from ...studio import Studio


def _has_files(folder: Path) -> bool:
    return folder.is_dir() and any(folder.iterdir())


class StudioLayers:
    def __init__(self, studio: Studio) -> None:
        self._studio = studio

    def names(self) -> list[str]:
        """Every set but the open one, which is the base."""
        return [s["name"] for s in self._studio.sets() if s["name"] != self._studio.active_set]

    def folder(self, name: str) -> Path:
        source = self._studio._folder_of(name)  # KeyError when there is no such set
        root = self._studio.output_root_of(name)
        for stage in ("cutouts", "picked"):
            held = root / stage / source.resolve().name
            if _has_files(held):
                return held
        return source

    def sheet(self, name: str) -> Path:
        """The set's saved sheet, named as `Workbench` names it: after the folder pack reads.
        KeyError when it has none, so its animations are not offered."""
        sheet = self._studio.output_root_of(name) / "sheets" / f"{self.folder(name).name}.png"
        if not (sheet.is_file() and sheet.with_suffix(".json").is_file()):
            raise Missing("sheet.missing", "frame set {name} has no saved sheet", name=name)
        return sheet
