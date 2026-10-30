import json

import pytest
from PIL import Image

from sprite_packer.animations import set_animations
from sprite_packer.mirror import mirror_frames, packed_count
from sprite_packer.sheet import write_sheet


@pytest.fixture
def sheet(tmp_path):
    """Three 10x20 frames, each a 4x10 bar on its left half (trimmed to it), packed in a row."""
    folder = tmp_path / "frames"
    folder.mkdir()
    for i in range(3):
        frame = Image.new("RGBA", (10, 20), (0, 0, 0, 0))
        frame.paste((60 * (i + 1), 40, 200, 255), (1, 5, 5, 15))
        frame.save(folder / f"run_{i}.png")
    out = tmp_path / "run.png"
    write_sheet(folder, out, trim=True, mode="packed", padding=1, exports=["godot"])
    return out


def cut(sheet_path, entry):
    """A frame as it plays: its box put back at its offset in its source size."""
    with Image.open(sheet_path) as opened:
        image = opened.convert("RGBA")
    box = image.crop((entry["x"], entry["y"], entry["x"] + entry["w"], entry["y"] + entry["h"]))
    canvas = Image.new("RGBA", (entry["source"]["w"], entry["source"]["h"]), (0, 0, 0, 0))
    canvas.paste(box, (entry["source"]["offset_x"], entry["source"]["offset_y"]))
    return canvas


def test_mirrored_copies_play_as_the_frames_flipped_and_come_after_the_packed(sheet):
    atlas_path = sheet.with_suffix(".json")
    before = json.loads(atlas_path.read_text())
    atlas = mirror_frames(atlas_path, [(2, "h"), (0, "h"), (0, "v")])

    assert packed_count(atlas) == 3 and len(atlas["frames"]) == 6
    assert atlas["frames"][:3] == before["frames"]
    assert atlas["mirrored"] == {"0~h": 3, "0~v": 4, "2~h": 5}
    copy = atlas["frames"][3]
    assert (copy["mirror_of"], copy["flip"], copy["name"]) == (0, "h", "run_0~h")
    original = cut(sheet, atlas["frames"][0])
    flipped = original.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    assert cut(sheet, copy).tobytes() == flipped.tobytes()
    upside = original.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    assert cut(sheet, atlas["frames"][4]).tobytes() == upside.tobytes()
    with Image.open(sheet) as opened:
        assert opened.size == (atlas["sheet"]["width"], atlas["sheet"]["height"])
        assert opened.height > before["sheet"]["height"]


def test_asked_again_the_sheet_carries_only_the_copies_last_asked_for(sheet):
    atlas_path = sheet.with_suffix(".json")
    before = json.loads(atlas_path.read_text())
    mirror_frames(atlas_path, [(0, "h"), (1, "h"), (2, "h")])
    atlas = mirror_frames(atlas_path, [(1, "v")])
    assert [f.get("mirror_of") for f in atlas["frames"]] == [None, None, None, 1]
    # Asked for none, the sheet is the packed one again.
    atlas = mirror_frames(atlas_path, [])
    assert atlas["frames"] == before["frames"] and atlas["sheet"] == before["sheet"]
    with Image.open(sheet) as opened:
        assert opened.size == (before["sheet"]["width"], before["sheet"]["height"])


def test_an_animation_plays_the_copies_and_the_engine_files_get_them(sheet):
    atlas_path = sheet.with_suffix(".json")
    atlas = mirror_frames(atlas_path, [(i, "h") for i in range(3)])
    left = [atlas["mirrored"][f"{i}~h"] for i in range(3)]
    set_animations(
        atlas_path,
        [
            {"name": "run", "frames": [0, 1, 2], "durations": [80] * 3, "loop": 0},
            {"name": "run_left", "frames": left, "durations": [80] * 3, "loop": 0},
        ],
    )
    tres = sheet.with_suffix(".tres").read_text(encoding="utf-8")
    assert '&"run_left"' in tres and 'SubResource("AtlasTexture_5")' in tres


def test_a_frame_the_sheet_lacks_or_a_flip_it_does_not_know_is_refused(sheet):
    atlas_path = sheet.with_suffix(".json")
    with pytest.raises(ValueError, match="no frame 3"):
        mirror_frames(atlas_path, [(3, "h")])
    with pytest.raises(ValueError, match="h or v"):
        mirror_frames(atlas_path, [(0, "x")])
