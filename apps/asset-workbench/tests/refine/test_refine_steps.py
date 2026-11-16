"""A refine round's steps act on the loop's own game, whichever game is open while it runs."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from asset_workbench.features.refine import refine_steps


class Library:
    """A library that says which game it was pinned to."""

    def __init__(self, folder: Path | None = None) -> None:
        self.folder = folder

    def pinned(self, folder: Path) -> Library:
        return Library(folder)


def test_describing_the_picture_to_match_reads_the_loops_own_games_library(monkeypatch, tmp_path):
    seen = []

    def described(body, studio, comfy, gallery, *rest, **knobs):
        seen.append((body.library_id, gallery.folder))
        return {"items": [{"label": "hair", "text": "red"}], "reference": None}

    monkeypatch.setattr(refine_steps, "describe_picture", described)
    state = SimpleNamespace(
        gallery=Library(), comfy=None, settings=None, describe=None, progress=None
    )
    studio = SimpleNamespace(folder=tmp_path / "forest")

    answer = refine_steps.RefineSteps(state).describe(
        "job", studio=studio, picture={"kind": "library", "id": "e1"}, question="?", workflow=None
    )

    assert seen == [("e1", tmp_path / "forest")]
    assert answer["items"] == [{"label": "hair", "text": "red"}]
