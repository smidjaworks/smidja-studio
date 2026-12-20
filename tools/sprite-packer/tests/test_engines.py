import json
import re

import pytest
from conftest import run_cli
from PIL import Image

from export_aseprite import sheet_json as aseprite_json
from export_godot import sprite_frames as godot_sprite_frames
from export_unity import texture_meta as unity_meta
from sprite_packer.engines import export_path, write_exports
from sprite_packer.sheet import write_sheet

SIZE = 16


@pytest.fixture
def frames(tmp_path):
    """Six 16x16 squares, named so natural order matters."""
    folder = tmp_path / "frames"
    folder.mkdir()
    for i in range(1, 7):
        Image.new("RGBA", (SIZE, SIZE), (i * 30, 40, 90, 255)).save(folder / f"walk_{i}.png")
    return folder


@pytest.fixture
def wandering(tmp_path):
    """Two 16x16 frames whose 4x4 dot sits off-centre, for trimming."""
    folder = tmp_path / "wander"
    folder.mkdir()
    for i, (x, y) in enumerate([(2, 3), (9, 10)], start=1):
        image = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
        image.paste((200, 50, 50, 255), (x, y, x + 4, y + 4))
        image.save(folder / f"dot_{i}.png")
    return folder


# --- where each engine's file goes ---------------------------------------------


def test_every_engine_writes_beside_the_sheet_under_its_own_name(tmp_path):
    sheet = tmp_path / "deer.png"
    assert export_path(sheet, "godot") == tmp_path / "deer.tres"
    assert export_path(sheet, "aseprite") == tmp_path / "deer.aseprite.json"
    assert export_path(sheet, "unity") == tmp_path / "deer.png.meta"
    with pytest.raises(ValueError, match="engine must be one of"):
        export_path(sheet, "gamemaker")


# --- godot ----------------------------------------------------------------------


def test_godot_gets_one_atlas_texture_per_frame_and_one_animation(frames, tmp_path):
    atlas = write_sheet(frames, tmp_path / "deer.png", columns=3)
    text = godot_sprite_frames(atlas, animation="walk", fps=10)

    assert text.startswith('[gd_resource type="SpriteFrames" load_steps=8 format=3]')
    assert '[ext_resource type="Texture2D" path="deer.png" id="1"]' in text
    regions = re.findall(r"region = Rect2\((\d+), (\d+), (\d+), (\d+)\)", text)
    assert [tuple(map(int, r)) for r in regions] == [
        (f["x"], f["y"], f["w"], f["h"]) for f in atlas["frames"]
    ]
    assert text.count('SubResource("AtlasTexture_') == 6
    assert '"name": &"walk"' in text
    assert '"speed": 10.0' in text
    assert '"loop": true' in text
    assert "margin" not in text  # nothing was trimmed


def test_godot_pads_a_trimmed_frame_back_to_where_it_was_drawn(wandering, tmp_path):
    atlas = write_sheet(wandering, tmp_path / "dots.png", trim=True, mode="packed")
    text = godot_sprite_frames(atlas, animation="dots", loop=False)

    margins = re.findall(r"margin = Rect2\((\d+), (\d+), (\d+), (\d+)\)", text)
    by_name = {f["name"]: f for f in atlas["frames"]}
    assert by_name["dot_1"]["source"]["offset_x"] == 2
    assert ("2", "3", "12", "12") in margins
    assert ("9", "10", "12", "12") in margins
    assert '"loop": false' in text


# --- aseprite -------------------------------------------------------------------


def test_aseprite_json_lists_every_frame_with_a_duration_and_one_tag(frames, tmp_path):
    atlas = write_sheet(frames, tmp_path / "deer.png")
    data = aseprite_json(atlas, animation="walk", fps=8)

    assert [f["filename"] for f in data["frames"]] == [str(i) for i in range(6)]
    assert {f["duration"] for f in data["frames"]} == {125}
    assert data["frames"][1]["frame"] == {"x": 16, "y": 0, "w": 16, "h": 16}
    assert data["frames"][0]["trimmed"] is False
    assert data["meta"]["image"] == "deer.png"
    assert data["meta"]["size"] == {"w": atlas["sheet"]["width"], "h": atlas["sheet"]["height"]}
    assert data["meta"]["frameTags"] == [
        {"name": "walk", "from": 0, "to": 5, "direction": "forward"}
    ]


def test_aseprite_records_what_trimming_took_off(wandering, tmp_path):
    atlas = write_sheet(wandering, tmp_path / "dots.png", trim=True)
    first = aseprite_json(atlas, animation="dots", loop=False)
    assert first["frames"][0]["trimmed"] is True
    assert first["frames"][0]["spriteSourceSize"] == {"x": 2, "y": 3, "w": 4, "h": 4}
    assert first["frames"][0]["sourceSize"] == {"w": 16, "h": 16}
    assert first["meta"]["frameTags"][0]["repeat"] == "1"


# --- unity ----------------------------------------------------------------------


def test_unity_meta_measures_rects_from_the_bottom_and_keeps_its_guid(frames, tmp_path):
    atlas = write_sheet(frames, tmp_path / "deer.png", columns=3)
    text = unity_meta(atlas)

    assert "spriteMode: 2" in text and "textureType: 8" in text
    names = re.findall(r"^      name: (.+)$", text, re.M)
    assert names == [f"walk_{i}" for i in range(1, 7)]
    ys = [int(y) for y in re.findall(r"^        y: (\d+)$", text, re.M)]
    # Two rows of 16: the first row is the top one, which Unity calls y=16.
    assert ys == [16, 16, 16, 0, 0, 0]
    assert "alignment: 0" in text and "pivot: {x: 0.5, y: 0.5}" in text
    assert unity_meta(atlas) == text  # the same sheet, the same GUIDs


def test_unity_pivots_a_trimmed_frame_on_its_untrimmed_centre(wandering, tmp_path):
    atlas = write_sheet(wandering, tmp_path / "dots.png", trim=True)
    text = unity_meta(atlas)
    # dot_1 was 4x4 at (2, 3) in a 16x16 frame: the centre (8, 8) is at
    # x = (8 - 2) / 4 = 1.5 and, from the bottom, y = (4 - (8 - 3)) / 4 = -0.25.
    assert "pivot: {x: 1.5, y: -0.25}" in text
    assert "alignment: 9" in text


def test_unity_gives_frames_that_share_a_name_names_of_their_own(tmp_path):
    for sub in ("a", "b"):
        (tmp_path / "in" / sub).mkdir(parents=True)
        Image.new("RGBA", (8, 8), (255, 0, 0, 255)).save(tmp_path / "in" / sub / "f.png")
    atlas = write_sheet(tmp_path / "in", tmp_path / "s.png", recursive=True)
    assert re.findall(r"^      name: (.+)$", unity_meta(atlas), re.M) == ["f", "f_1"]


# --- writing them with the sheet ----------------------------------------------


def test_write_sheet_writes_each_export_and_lists_it_in_the_atlas(frames, tmp_path):
    out = tmp_path / "deer.png"
    atlas = write_sheet(
        frames, out, exports=["godot", "aseprite", "unity"], animation="walk", fps=6
    )

    assert atlas["exports"] == [
        {"engine": "godot", "file": "deer.tres"},
        {"engine": "aseprite", "file": "deer.aseprite.json"},
        {"engine": "unity", "file": "deer.png.meta"},
    ]
    assert atlas["animations"] == [
        {"name": "walk", "frames": [0, 1, 2, 3, 4, 5], "durations": [167] * 6, "loop": 0}
    ]
    assert (tmp_path / "deer.tres").is_file()
    assert (
        json.loads((tmp_path / "deer.aseprite.json").read_text(encoding="utf-8"))["meta"]["image"]
        == "deer.png"
    )
    assert (
        (tmp_path / "deer.png.meta").read_text(encoding="utf-8").startswith("fileFormatVersion: 2")
    )
    assert (
        json.loads((tmp_path / "deer.json").read_text(encoding="utf-8"))["exports"]
        == atlas["exports"]
    )


def test_without_exports_the_atlas_is_as_it_always_was(frames, tmp_path):
    atlas = write_sheet(frames, tmp_path / "deer.png")
    assert "exports" not in atlas and "animation" not in atlas
    assert sorted(p.name for p in tmp_path.iterdir()) == ["deer.json", "deer.png", "frames"]


def test_a_dry_run_lists_the_exports_and_writes_none(frames, tmp_path):
    atlas = write_sheet(frames, tmp_path / "out" / "deer.png", exports=["godot"], dry_run=True)
    assert atlas["exports"] == [{"engine": "godot", "file": "deer.tres"}]
    assert not (tmp_path / "out").exists()


def test_an_unknown_engine_or_a_bad_fps_writes_nothing(frames, tmp_path):
    with pytest.raises(ValueError, match="engine must be one of"):
        write_sheet(frames, tmp_path / "a.png", exports=["flash"])
    with pytest.raises(ValueError, match="fps"):
        write_sheet(frames, tmp_path / "a.png", exports=["godot"], fps=0)
    assert not (tmp_path / "a.png").exists()


def test_exports_can_be_written_later_from_the_atlas_alone(frames, tmp_path):
    out = tmp_path / "deer.png"
    write_sheet(frames, out)
    atlas = json.loads((tmp_path / "deer.json").read_text(encoding="utf-8"))
    written = write_exports(atlas, out, ["aseprite", "aseprite"])
    assert written == [{"engine": "aseprite", "file": "deer.aseprite.json"}]
    data = json.loads((tmp_path / "deer.aseprite.json").read_text(encoding="utf-8"))
    assert data["meta"]["frameTags"][0]["name"] == "deer"  # named after the sheet


# --- the command line -----------------------------------------------------------


def test_cli_exports_for_several_engines(frames, tmp_path):
    out = tmp_path / "deer.png"
    result = run_cli(
        frames,
        "-o",
        out,
        "--export",
        "godot",
        "--export",
        "unity",
        "--fps",
        "10",
        "--animation",
        "walk",
    )

    assert result.returncode == 0, result.stderr
    assert f"godot: wrote {tmp_path / 'deer.tres'}" in result.stderr
    assert f"unity: wrote {tmp_path / 'deer.png.meta'}" in result.stderr
    assert '"speed": 10.0' in (tmp_path / "deer.tres").read_text(encoding="utf-8")


def test_cli_refuses_to_overwrite_an_export_without_force(frames, tmp_path):
    (tmp_path / "deer.tres").write_text("mine", encoding="utf-8")
    result = run_cli(frames, "-o", tmp_path / "deer.png", "--export", "godot")

    assert result.returncode == 2
    assert "deer.tres already exists" in result.stderr
    assert not (tmp_path / "deer.png").exists()
    assert (
        run_cli(frames, "-o", tmp_path / "deer.png", "--export", "godot", "--force").returncode == 0
    )


def test_cli_dry_run_says_what_it_would_export(frames, tmp_path):
    result = run_cli(frames, "-o", tmp_path / "deer.png", "--export", "aseprite", "--dry-run")
    assert result.returncode == 0
    assert "aseprite: would write" in result.stderr
    assert list(tmp_path.iterdir()) == [frames]


def test_the_atlas_and_engine_files_are_written_with_lf_on_every_system(frames, tmp_path):
    out = tmp_path / "deer.png"
    write_sheet(frames, out, exports=["godot", "unity", "aseprite"])
    for name in ("deer.json", "deer.tres", "deer.png.meta", "deer.aseprite.json"):
        assert b"\r\n" not in (tmp_path / name).read_bytes(), name
