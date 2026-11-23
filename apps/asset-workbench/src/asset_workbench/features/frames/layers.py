"""The frame sets a layer can be attached from: the project's other sets, as their stages left them.

sprite-workbench's compose stage names a set and asks where its finished frames are, and where its
saved sheet is (whose animations a layer may play); this answers for the open project. A set's
finished frames are its current version (`current_frames`), which is where `Workbench` aims the
pack stage too.
No bench is built for it: that measures every frame, and a layer only needs to read them.
"""

from __future__ import annotations

from pathlib import Path

from sprite_workbench.chain import current_frames
from sprite_workbench.web.errors import Missing

from ...services import sheets
from ...studio import Studio


class StudioLayers:
    def __init__(self, studio: Studio) -> None:
        self._studio = studio

    def names(self) -> list[str]:
        """Every set but the open one, which is the base."""
        return [s["name"] for s in self._studio.sets() if s["name"] != self._studio.active_set]

    def folder(self, name: str) -> Path:
        source = self._studio._folder_of(name)  # KeyError when there is no such set
        return current_frames(source, self._studio.output_root_of(name))

    def sheet(self, name: str) -> Path:
        """The set's saved sheet: its own (named after it) first, else the first sheet of its
        own name started from it (`services/sheets.py`). Refused when it has none, so its
        animations are not offered."""
        root = self._studio.output_root_of(name)
        for each in sheets.of_set(root, name, self._studio.set_rows.id_of(name)):
            sheet = root / "sheets" / f"{each}.png"
            if sheet.is_file() and sheet.with_suffix(".json").is_file():
                return sheet
        raise Missing("sheet.missing", "frame set {name} has no saved sheet", name=name)
