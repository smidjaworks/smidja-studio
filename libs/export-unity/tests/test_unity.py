"""The meta is byte for byte its golden file (a game folder's ledger hashes it), and Unity's own
rules hold."""

import json
import re
from pathlib import Path

from export_unity import ADAPTER, texture_meta

GOLDEN = Path(__file__).parent / "golden"


def _atlas() -> dict:
    return json.loads((GOLDEN / "atlas.json").read_text(encoding="utf-8"))


def _frame(name, x, y, w, h, sw, sh, ox, oy):
    return {
        "name": name,
        "x": x,
        "y": y,
        "w": w,
        "h": h,
        "source": {"w": sw, "h": sh, "offset_x": ox, "offset_y": oy},
    }


def test_the_meta_is_as_it_was():
    assert texture_meta(_atlas()).encode("utf-8") == (GOLDEN / "fox.png.meta").read_bytes()


def test_point_filtering_sits_where_unity_keeps_it():
    # Straight under TextureImporter Unity ignores these keys and filters bilinearly.
    lines = texture_meta(_atlas()).splitlines()
    at = lines.index("  textureSettings:")
    assert lines[at + 1 : at + 5] == [
        "    serializedVersion: 2",
        "    filterMode: 0",
        "    wrapU: 1",
        "    wrapV: 1",
    ]


def test_same_named_sheets_in_two_folders_share_no_guid():
    ids = []
    for file in ("knight/walk.png", "bat/walk.png"):
        atlas = _atlas()
        atlas["sheet"]["file"] = file
        ids += re.findall(r"(?:guid|spriteID): (\w+)", texture_meta(atlas))
    assert len(ids) == len(set(ids))


def test_rects_are_measured_from_the_bottom_and_the_guid_stays():
    atlas = {
        "sheet": {"file": "s.png", "width": 32, "height": 32},
        "frames": [_frame("a", 0, 0, 16, 16, 16, 16, 0, 0)],
    }
    text = texture_meta(atlas)
    assert "        y: 16" in text.splitlines()
    assert texture_meta(atlas) == text


def test_a_trimmed_frame_pivots_on_its_untrimmed_centre():
    atlas = {
        "sheet": {"file": "s.png", "width": 8, "height": 8},
        "frames": [_frame("a", 0, 0, 4, 4, 16, 16, 2, 3)],
    }
    assert "      alignment: 9" in texture_meta(atlas)
    assert "      pivot: {x: 1.5, y: -0.25}" in texture_meta(atlas)


def test_frames_that_share_a_name_get_names_of_their_own():
    names = re.findall(r"^      name: (.+)$", texture_meta(_atlas()), re.M)
    assert names == ["walk_1", "walk_2", "walk_3", "walk_3_1", "walk_2~h"]


def test_a_counted_name_never_takes_a_name_a_later_frame_holds():
    atlas = _atlas()
    for frame, name in zip(atlas["frames"], ["a", "a", "a_1"]):
        frame["name"] = name
    atlas["frames"] = atlas["frames"][:3]
    names = re.findall(r"^      name: (.+)$", texture_meta(atlas), re.M)
    assert names == ["a", "a_2", "a_1"]


def test_the_adapter_writes_beside_the_sheet_and_knows_a_project(tmp_path):
    assert ADAPTER.sheet.file_of("fox.png") == "fox.png.meta"
    assert ADAPTER.sheet.render(_atlas(), animation="x", fps=3) == texture_meta(_atlas())
    assert ADAPTER.recognises(tmp_path) is False
    (tmp_path / "Assets").mkdir()
    (tmp_path / "ProjectSettings").mkdir()
    assert ADAPTER.recognises(tmp_path) is True
