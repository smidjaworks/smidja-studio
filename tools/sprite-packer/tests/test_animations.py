import json
import re

import pytest
from PIL import Image

from export_aseprite import sheet_json as aseprite_json
from export_godot import sprite_frames as godot_sprite_frames
from sprite_packer import check_animations, set_animations, whole_sheet
from sprite_packer.sheet import write_sheet

IDLE = {"name": "idle", "frames": [0, 1, 2], "durations": [125, 125, 125], "loop": 0}
RUN = {
    "name": "run",
    "frames": [3, 4, 5, 4],
    "durations": [80, 80, 120, 80],
    "loop": 0,
    "knobs": {"fps": 12.5},
}
HURT = {"name": "hurt", "frames": [5], "durations": [300], "loop": 1}


@pytest.fixture
def frames(tmp_path):
    folder = tmp_path / "frames"
    folder.mkdir()
    for i in range(6):
        Image.new("RGBA", (16, 16), (i * 30, 40, 90, 255)).save(folder / f"f_{i}.png")
    return folder


def test_whole_sheet_plays_every_frame_at_the_rate():
    assert whole_sheet(3, "walk", fps=10, loop=False) == {
        "name": "walk",
        "frames": [0, 1, 2],
        "durations": [100, 100, 100],
        "loop": 1,
    }


@pytest.mark.parametrize(
    ("animations", "message"),
    [
        ([{**IDLE, "name": " "}], "needs a name"),
        ([IDLE, IDLE], "two animations are called 'idle'"),
        ([{**IDLE, "frames": []}], "plays no frames"),
        ([{**IDLE, "frames": [0, 1, 6]}], "the sheet does not have"),
        ([{**IDLE, "durations": [100]}], "one duration per played frame"),
        ([{**IDLE, "durations": [100, 0, 100]}], "not above 0"),
        ([{**IDLE, "loop": -1}], "loop is a count"),
    ],
)
def test_animations_that_cannot_be_are_refused(animations, message):
    with pytest.raises(ValueError, match=message):
        check_animations(animations, 6)


def test_a_sheet_keeps_its_animations_and_what_else_they_carry(frames, tmp_path):
    atlas = write_sheet(frames, tmp_path / "fox.png", animations=[IDLE, RUN])
    assert atlas["animations"] == [IDLE, RUN]
    assert json.loads((tmp_path / "fox.json").read_text(encoding="utf-8"))["animations"][1][
        "knobs"
    ] == {"fps": 12.5}


def test_godot_gets_an_entry_per_animation_timed_by_its_most_common_frame(frames, tmp_path):
    atlas = write_sheet(frames, tmp_path / "fox.png", animations=[IDLE, RUN, HURT])
    text = godot_sprite_frames(atlas)

    assert re.findall(r'"name": &"(\w+)"', text) == ["idle", "run", "hurt"]
    assert re.findall(r'"speed": ([\d.]+)', text) == ["8.0", "12.5", "3.333333"]
    assert re.findall(r'"loop": (\w+)', text) == ["true", "true", "false"]
    run = text.split('&"run"')[0].rsplit("[{", 1)[1]
    assert re.findall(r"AtlasTexture_(\d)", run) == ["3", "4", "5", "4"]
    assert re.findall(r'"duration": ([\d.]+)', run) == ["1.0", "1.0", "1.5", "1.0"]
    assert text.count('[sub_resource type="AtlasTexture"') == 6  # shared, not copied per animation


def test_aseprite_lists_each_animation_s_played_frames_under_its_own_tag(frames, tmp_path):
    atlas = write_sheet(frames, tmp_path / "fox.png", animations=[IDLE, RUN, HURT])
    data = aseprite_json(atlas)

    # Named by place, as Phaser's createFromAseprite looks them up: a frame played twice is two.
    assert [f["filename"] for f in data["frames"]] == [str(i) for i in range(8)]
    assert data["frames"][6]["frame"] == data["frames"][4]["frame"]
    assert [f["duration"] for f in data["frames"]] == [125, 125, 125, 80, 80, 120, 80, 300]
    assert data["meta"]["frameTags"] == [
        {"name": "idle", "from": 0, "to": 2, "direction": "forward"},
        {"name": "run", "from": 3, "to": 6, "direction": "forward"},
        {"name": "hurt", "from": 7, "to": 7, "direction": "forward", "repeat": "1"},
    ]


def test_new_animations_are_set_on_a_written_sheet_and_its_exports_follow(frames, tmp_path):
    sheet = tmp_path / "fox.png"
    write_sheet(frames, sheet, exports=["godot", "aseprite"])
    before = sheet.read_bytes()
    assert '"name": &"fox"' in (tmp_path / "fox.tres").read_text(encoding="utf-8")

    atlas = set_animations(tmp_path / "fox.json", [IDLE, RUN])

    assert [a["name"] for a in atlas["animations"]] == ["idle", "run"]
    assert (
        json.loads((tmp_path / "fox.json").read_text(encoding="utf-8"))["animations"]
        == atlas["animations"]
    )
    assert re.findall(r'"name": &"(\w+)"', (tmp_path / "fox.tres").read_text(encoding="utf-8")) == [
        "idle",
        "run",
    ]
    tags = json.loads((tmp_path / "fox.aseprite.json").read_text(encoding="utf-8"))["meta"][
        "frameTags"
    ]
    assert [t["name"] for t in tags] == ["idle", "run"]
    assert sheet.read_bytes() == before
    with pytest.raises(ValueError, match="the sheet does not have"):
        set_animations(tmp_path / "fox.json", [{**IDLE, "frames": [9]}])


def test_cli_takes_the_animations_from_a_file(frames, tmp_path):
    from conftest import run_cli

    spec = tmp_path / "fox-animations.json"
    spec.write_text(json.dumps([IDLE, RUN]), encoding="utf-8")
    result = run_cli(frames, "-o", tmp_path / "fox.png", "--export", "godot", "--animations", spec)

    assert result.returncode == 0, result.stderr
    assert "animations: idle (3), run (4)" in result.stderr
    assert re.findall(r'"name": &"(\w+)"', (tmp_path / "fox.tres").read_text(encoding="utf-8")) == [
        "idle",
        "run",
    ]


def test_cli_refuses_a_whole_sheet_name_beside_an_animations_file(frames, tmp_path):
    from conftest import run_cli

    spec = tmp_path / "a.json"
    spec.write_text("[]", encoding="utf-8")
    result = run_cli(frames, "--animations", spec, "--animation", "walk", "--dry-run")
    assert result.returncode == 2
    assert "--animations already names them" in result.stderr
