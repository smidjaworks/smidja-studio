"""Where each stage reads and writes: the chain, held in one place.

The pick stage reads the folder the workbench was opened on. The edit
stage reads whatever the pick stage has written -- a folder left by an
earlier session counts, and so does a save from the page, which re-aims the
rest of the chain on the spot. The pack and animate stages read the edit
stage's cutouts the same way, falling back to the picks, and then to the
raw folder. Outputs land under one root with the same names the command
line chain uses: ``<root>/picked/<name>/``, ``<root>/cutouts/<name>/``,
``<root>/sheets/<name>.png`` and ``<root>/anims/<name>.<suffix>``.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from .animate import SUFFIX, AnimateStage
from .edit import EditStage
from .pack import PackStage
from .pick import PickStage

Progress = Callable[[int, int], None]


def _has_files(folder: Path) -> bool:
    return folder.is_dir() and any(folder.iterdir())


class Workbench:
    """One folder of frames, and the four stages it flows through."""

    def __init__(
        self,
        folder: str | Path,
        *,
        output_root: str | Path = "out",
        recursive: bool = False,
        sort: str = "natural",
        force: bool = False,
        on_progress: Progress | None = None,
    ) -> None:
        self.folder = Path(folder)
        self.recursive = recursive
        self.sort = sort
        self.force = force
        self.output_root = Path(output_root)
        self._on_progress = on_progress

        name = self.folder.resolve().name
        pick_output = self.output_root / "picked" / name
        edit_output = self.output_root / "cutouts" / name
        # A picked folder left by an earlier run counts, so the later stages
        # open on it rather than re-reading frames already thinned; a cutouts
        # folder likewise, ahead of the picks it was cut from.
        after_pick = pick_output if _has_files(pick_output) else self.folder
        after_edit = edit_output if _has_files(edit_output) else after_pick

        self.pick = PickStage(
            self.folder,
            output=pick_output,
            recursive=recursive,
            sort=sort,
            force=force,
            on_progress=on_progress,
        )
        self.edit = EditStage(
            after_pick, output=edit_output, recursive=recursive, sort=sort, force=force
        )
        self.pack = PackStage(after_edit, recursive=recursive, sort=sort, force=force)
        self.animate = AnimateStage(after_edit, recursive=recursive, sort=sort, force=force)

    def _aim_endings(self, folder: Path) -> None:
        """Re-aim the pack and animate stages at ``folder``."""
        self.pack = PackStage(
            folder, recursive=self.recursive, sort=self.sort, force=self.force
        )
        self.animate = AnimateStage(
            folder, recursive=self.recursive, sort=self.sort, force=self.force
        )

    def note_saved_picks(self) -> None:
        """Re-aim the edit, pack and animate stages at the new picks."""
        self.edit = EditStage(
            self.pick.output,
            output=self.edit.output,
            recursive=self.recursive,
            sort=self.sort,
            force=self.force,
        )
        self._aim_endings(self.pick.output)

    def note_saved_edit(self) -> None:
        """Re-aim the pack and animate stages at the new cutouts."""
        self._aim_endings(self.edit.output)

    def sheet_output(self) -> Path:
        return self.output_root / "sheets" / f"{self.pack.folder.name}.png"

    def anim_output(self, fmt: str) -> Path:
        return self.output_root / "anims" / f"{self.animate.folder.name}{SUFFIX[fmt]}"

    def state(self) -> dict:
        """The whole workbench as the page sees it."""
        return {
            "input": str(self.folder),
            "output_root": str(self.output_root),
            "stages": {
                "pick": {
                    "input": str(self.pick.folder),
                    "output": str(self.pick.output),
                    "count": self.pick.count,
                },
                "edit": {
                    "input": str(self.edit.folder),
                    "output": str(self.edit.output),
                    "count": self.edit.count,
                },
                "pack": {
                    "input": str(self.pack.folder),
                    "output": str(self.sheet_output()),
                    "count": self.pack.count,
                },
                "animate": {
                    "input": str(self.animate.folder),
                    "count": self.animate.count,
                },
            },
        }
