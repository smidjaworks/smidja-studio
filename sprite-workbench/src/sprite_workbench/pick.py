"""The pick stage: frame-picker's session, pointed at a workbench output.

The measuring, grouping and suggestion engine is frame-picker's own
:class:`~frame_picker.PickerSession`; the workbench adds nothing to it, only
where a selection lands and the flags a save is allowed to write with.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path

from frame_picker import PickerSession


class PickStage:
    """A :class:`PickerSession`, saving into the workbench's output tree."""

    def __init__(
        self,
        folder: str | Path,
        *,
        output: str | Path,
        recursive: bool = False,
        sort: str = "natural",
        force: bool = False,
        on_progress: Callable[[int, int], None] | None = None,
    ) -> None:
        self.folder = Path(folder)
        self.output = Path(output)
        self.force = force
        self.session = PickerSession(
            folder, recursive=recursive, sort=sort, on_progress=on_progress
        )

    @property
    def count(self) -> int:
        """How many frames the stage measured."""
        return len(self.session.stats)

    def save(self, indices: Iterable[int]) -> dict:
        """Write the clicked frames and their manifest, as pick-frames would."""
        return self.session.save(indices, self.output, force=self.force)
