"""The lines of one project, by name: one place that holds every long job.

A line runs one job at a time, so what shares a resource shares a line: ``comfy`` (the render
line, ComfyUI is one GPU) and ``recipes`` (the recipe runs, one at a time per game, each
waiting on the jobs its steps put on the other lines). The studio adds its lines here; closing,
asking what is busy and finding a job by id go through this, not line by line.
"""

from __future__ import annotations

from collections.abc import Iterator

from sprite_workbench.web.errors import Missing

from .line import Line


class Lines:
    """A project's lines of jobs, by name, in the order they were added."""

    def __init__(self) -> None:
        self._lines: dict[str, Line] = {}

    def add(self, name: str, line: Line) -> Line:
        if name in self._lines:
            raise ValueError(f"a line named {name!r} is already there")
        self._lines[name] = line
        return line

    def __getitem__(self, name: str) -> Line:
        return self._lines[name]

    def __iter__(self) -> Iterator[tuple[str, Line]]:
        return iter(list(self._lines.items()))

    def holding(self, entry_id: str) -> Line:
        """The line a job is on; KeyError when no line has it."""
        for _, line in self:
            if line.has(entry_id):
                return line
        raise Missing("job.missing", "no job {id}", id=entry_id)

    def busy(self) -> list[str]:
        """The names of the lines with a job running or waiting its turn."""
        return [name for name, line in self if line.busy]

    def close(self) -> None:
        for _, line in self:
            line.close()

    def join(self, timeout: float = 5.0) -> None:
        for _, line in self:
            line.join(timeout)
