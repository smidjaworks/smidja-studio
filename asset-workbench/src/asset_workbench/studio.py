"""One project and the stages it flows through.

A project is a workspace folder. Prompts are written to it as ``prompts.json``,
renders land under ``<folder>/renders/``, and the kept images are copied out to
the library. The build half lives in the same folder: frame sets under
``<folder>/frames/`` and what sprite-workbench's stages write under the
project's output root. Building a Studio is cheap -- it only reads a
prompts.json if one is already there -- so a folder is opened on demand and
kept alive for the session; the build stages are made the first time a frame
set is opened, because measuring a set's frames is not.
"""

from __future__ import annotations

import threading
from pathlib import Path

from . import frameset
from .events import EventLog
from .generate_stage import GenerateStage
from .prompts_stage import PromptsStage
from .review_stage import ReviewStage

_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}


class Studio:
    """One workspace folder: prompts / generate / review, and its frame sets."""

    def __init__(
        self,
        folder: str | Path,
        output_root: str | Path | None = None,
        frames: str | Path | None = None,
    ) -> None:
        self.folder = Path(folder)
        self.output_root = Path(output_root) if output_root else self.folder / "out"
        # A folder of frames that is a frame set in its own right, though it
        # was not built here: how a project that began as a plain folder of
        # frames (sprite-workbench's kind) opens straight into the build half.
        self.frames = Path(frames) if frames else None
        self.prompts = PromptsStage(self.folder)
        self.generate = GenerateStage(self.folder)
        self.review = ReviewStage()
        self.events = EventLog(self.folder)
        self.active_set: str | None = None
        self._benches: dict[str, object] = {}
        self._bench_lock = threading.RLock()

    # ---- the build half ----------------------------------------------------

    def sets(self) -> list[dict]:
        built = frameset.list_sets(self.folder)
        external = self._external()
        if external is not None and external.name not in {s["name"] for s in built}:
            built.append(
                {
                    "name": external.name,
                    "path": str(external),
                    "count": sum(
                        1 for f in external.iterdir() if f.suffix.lower() in _IMAGE_SUFFIXES
                    ),
                    "created": None,
                    "updated": None,
                    "external": True,
                }
            )
        return built

    def _external(self) -> Path | None:
        return self.frames if self.frames is not None and self.frames.is_dir() else None

    def _folder_of(self, name: str) -> Path:
        """Where a set's frames are. KeyError when there is no such set."""
        external = self._external()
        # A plain join, not set_path: the external folder's name need not be a
        # name this app would let anyone give a set.
        if external is not None and name == external.name and not (
            frameset.frames_root(self.folder) / name / frameset.MANIFEST
        ).is_file():
            return external
        frameset.read_set(self.folder, name)
        return frameset.set_path(self.folder, name)

    def build(
        self, render_ids: list[str], name: str, *, order: str = "given", mode: str = "new"
    ) -> dict:
        """Copy the chosen renders into a frame set and open it.

        An unknown render id is a KeyError and nothing is written. The set
        becomes the active one, and any build stages held for an earlier set
        of that name are dropped, because their frames have changed.
        """
        renders = [self.generate.image(render_id) for render_id in render_ids]
        built = frameset.build_set(self.folder, renders, name, order=order, mode=mode)
        with self._bench_lock:
            self._benches.pop(built["name"], None)
        self.active_set = built["name"]
        self.events.record(
            "built", set=built["name"], count=len(built["frames"]), mode=mode
        )
        return built

    def open_set(self, name: str) -> None:
        """Make an existing set the active one. KeyError when there is none."""
        self._folder_of(name)
        self.active_set = name

    def bench(self, name: str | None = None):
        """The build stages for a set (the active one by default).

        Made on first use and kept, since sprite-workbench's `Workbench`
        measures every frame when it is built. KeyError when there is no such
        set, so a route can say 404.
        """
        name = name or self.active_set
        if name is None:
            raise KeyError("no frame set is open")
        with self._bench_lock:
            if name not in self._benches:
                folder = self._folder_of(name)
                # Imported here: the build half is a heavy import that a
                # make-only session never needs.
                from sprite_workbench import Workbench

                self._benches[name] = Workbench(folder, output_root=self.output_root)
            return self._benches[name]

    def state(self) -> dict:
        """The whole studio as the page sees it."""
        return {
            "folder": str(self.folder),
            "renders_dir": str(self.generate.renders_dir),
            "output_root": str(self.output_root),
            "stages": {
                "prompts": {"count": self.prompts.count},
                "generate": {"count": self.generate.count},
                "gallery": {"count": self.generate.count, "kept": self.review.count},
            },
            "build": {"sets": self.sets(), "active": self.active_set},
        }
