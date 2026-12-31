"""What a slot draws, read from its sheet's atlas (features/catalog/slot_drawing.py)."""

from __future__ import annotations

import json

from asset_workbench.features.catalog.slot_drawing import drawing, played_name


def test_a_slot_draws_its_animation_from_the_sheets_atlas(tmp_path):
    atlas = {
        "sheet": {"file": "imp.png", "width": 64, "height": 32},
        "frames": [
            {
                "x": 0,
                "y": 0,
                "w": 30,
                "h": 32,
                "source": {"w": 32, "h": 32, "offset_x": 1, "offset_y": 0},
                "data": {"pivot": [16, 31]},
            },
            {
                "x": 32,
                "y": 0,
                "w": 32,
                "h": 32,
                "source": {"w": 32, "h": 32, "offset_x": 0, "offset_y": 0},
            },
        ],
        "animations": [
            {"name": "blink", "frames": [1, 0, 1], "durations": [100, 50, 100], "loop": 0}
        ],
    }
    (tmp_path / "imp.json").write_text(json.dumps(atlas), encoding="utf-8")
    entries = {
        "s1": {"kind": "sheet", "manifest_file": str(tmp_path / "imp.json")},
        "p1": {"kind": "image"},
    }

    drawn = drawing("s1", "blink", entries.get)
    assert (
        drawn["image"] == "/library/image/s1"
        and drawn["durations"] == [100, 50, 100]
        and drawn["loop"] is True
    )
    assert [f["x"] for f in drawn["frames"]] == [32, 0, 32]
    assert drawn["frames"][1]["pivot"] == [16, 31] and drawn["frames"][0]["pivot"] == [16, 32]
    every = drawing("s1", None, entries.get, fps=10)
    assert len(every["frames"]) == 2 and every["durations"] == [100, 100]
    assert drawing("p1", None, entries.get) is None and drawing("gone", None, entries.get) is None


def test_a_slot_of_an_animation_kept_in_parts_plays_its_loop(tmp_path):
    # A run until the game says is kept as walk_start, walk_loop and walk_end; the slot names walk.
    def part(name, part, frames):
        return {"name": f"walk_{part}", "part_of": name, "part": part, "frames": frames}

    atlas = {
        "sheet": {"file": "imp.png", "width": 96, "height": 32},
        "frames": [{"x": 32 * i, "y": 0, "w": 32, "h": 32} for i in range(3)],
        "animations": [
            {**part("walk", "start", [0]), "durations": [100], "loop": 1},
            {**part("walk", "loop", [1, 2]), "durations": [80, 80], "loop": 0},
        ],
    }
    (tmp_path / "imp.json").write_text(json.dumps(atlas), encoding="utf-8")
    entries = {"s1": {"kind": "sheet", "manifest_file": str(tmp_path / "imp.json")}}

    assert played_name(atlas, "walk") == "walk_loop"
    assert played_name(atlas, "walk_start") == "walk_start"
    assert played_name({"animations": atlas["animations"][:1]}, "walk") == "walk_start"
    assert played_name(atlas, "run") == "run"
    drawn = drawing("s1", "walk", entries.get)
    assert [f["x"] for f in drawn["frames"]] == [32, 64] and drawn["durations"] == [80, 80]
