"""A Godot game's work is its project's smidja/ (ADR 0006): what names the game says the project's
name, never the work folder's."""

from __future__ import annotations

import json

import pytest
from conftest import get_json, open_game, post_json, render
from export.test_godot_sync import _godot


@pytest.fixture
def godot_game(bare_workbench, tmp_path):
    """knight-quest, a Godot project's game, open."""
    folder = _godot(tmp_path, "knight-quest")
    entry = post_json(bare_workbench.base, "/projects/add", {"path": str(folder)})[1]
    assert open_game(bare_workbench, entry["id"])[0] == 200
    return bare_workbench


def test_its_own_folder_among_the_sources_has_the_games_name(godot_game):
    main = get_json(godot_game.base, "/sources.json")["main"]
    assert main["label"] == "knight-quest"
    assert main["path"].endswith("smidja")


def test_an_export_and_an_items_history_say_the_games_name(godot_game, tmp_path):
    made = render(godot_game, count=1)[0]["id"]
    # Kept, so the render is in the history as what the kept picture came from.
    assert post_json(godot_game.base, "/assets/state", {"ids": [made], "state": "kept"})[0] == 200

    status, exported = post_json(
        godot_game.base,
        "/generate/export-folder",
        {"ids": [made], "folder": str(tmp_path / "exported")},
    )
    history = get_json(godot_game.base, f"/lineage.json?kind=render&id={made}")

    assert status == 200, exported
    manifest = json.loads((tmp_path / "exported" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["source"] == "knight-quest"
    assert history["item"]["project_name"] == "knight-quest"
