"""One project and the three stages it flows through.

A project is a workspace folder. Prompts are written to it as ``prompts.json``,
renders land under ``<folder>/renders/``, and the kept images are copied out to
the library. Building a Studio is cheap -- it only reads a prompts.json if one is
already there -- so a folder is opened on demand and kept alive for the session.
"""

from __future__ import annotations

from pathlib import Path

from .events import EventLog
from .generate_stage import GenerateStage
from .prompts_stage import PromptsStage
from .review_stage import ReviewStage


class Studio:
    """One workspace folder, and its prompts / generate / review stages."""

    def __init__(self, folder: str | Path, *, output_root: str | Path | None = None) -> None:
        self.folder = Path(folder)
        self.output_root = Path(output_root) if output_root else self.folder / "out"
        self.prompts = PromptsStage(self.folder)
        self.generate = GenerateStage(self.folder)
        self.review = ReviewStage()
        self.events = EventLog(self.folder)

    def state(self) -> dict:
        """The whole studio as the page sees it."""
        return {
            "folder": str(self.folder),
            "output_root": str(self.output_root),
            "stages": {
                "prompts": {"count": self.prompts.count},
                "generate": {"count": self.generate.count},
                "gallery": {"count": self.generate.count, "kept": self.review.count},
            },
        }
