"""The files are byte for byte what sprite-packer wrote before the writers moved here.

A game folder's ledger hashes them, so a changed byte marks every exported file as an update.
A change made on purpose rewrites the golden file (``tests/golden/``) in the same commit.
"""

import json
from pathlib import Path

import pytest

from export_godot import ADAPTER, level_scene, sprite_frames, tileset

GOLDEN = Path(__file__).parent / "golden"


def _json(name: str) -> dict:
    return json.loads((GOLDEN / name).read_text(encoding="utf-8"))


def _bare() -> dict:
    atlas = _json("atlas.json")
    del atlas["animations"]
    return atlas


def _res(path: str) -> dict:
    atlas = _json("atlas.json")
    atlas["sheet"]["file"] = path
    return atlas


CASES = {
    "fox.tres": lambda: sprite_frames(_json("atlas.json")),
    "fox_whole.tres": lambda: sprite_frames(_bare(), animation="walk", fps=10, loop=False),
    # A sheet synced into a Godot project names its png by res:// path (the app's godot_sync).
    "fox_res.tres": lambda: sprite_frames(_res("res://art/knight/fox.png")),
    "tileset.tres": lambda: tileset("res://t/woods.png", (16, 16), (3, 2), solid=[[0, 0], [2, 1]]),
    "tileset_one_way.tres": lambda: tileset(
        "res://t/woods.png", (16, 8), (2, 1), solid=[[0, 0]], one_way=True
    ),
    "tileset_plain.tres": lambda: tileset("res://t/woods.png", (8, 8), (2, 2)),
    "level.tscn": lambda: level_scene(_json("level.json")),
}


@pytest.mark.parametrize("name", CASES)
def test_the_file_is_as_it_was(name):
    assert CASES[name]().encode("utf-8") == (GOLDEN / name).read_bytes()


def test_the_adapter_writes_the_sheet_beside_it_and_knows_a_project(tmp_path):
    writer = ADAPTER.sheet
    assert writer.file_of("fox.png") == "fox.tres"
    assert writer.render(_json("atlas.json")) == CASES["fox.tres"]()
    assert ADAPTER.recognises(tmp_path) is False
    (tmp_path / "project.godot").write_text("", encoding="utf-8")
    assert ADAPTER.recognises(tmp_path) is True
