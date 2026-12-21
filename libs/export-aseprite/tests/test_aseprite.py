"""The JSON is byte for byte what sprite-packer wrote before the writer moved here (a game
folder's ledger hashes it), and Aseprite's own rules hold."""

import json
from pathlib import Path

import pytest

from export_aseprite import ADAPTER, sheet_json

GOLDEN = Path(__file__).parent / "golden"


def _atlas() -> dict:
    return json.loads((GOLDEN / "atlas.json").read_text(encoding="utf-8"))


def _bare() -> dict:
    atlas = _atlas()
    del atlas["animations"]
    return atlas


@pytest.mark.parametrize(
    ("name", "render"),
    [
        ("fox.aseprite.json", lambda: ADAPTER.sheet.render(_atlas())),
        ("fox_whole.aseprite.json", lambda: ADAPTER.sheet.render(_bare(), fps=8)),
    ],
)
def test_the_file_is_as_it_was(name, render):
    assert render().encode("utf-8") == (GOLDEN / name).read_bytes()


def test_each_animation_lists_its_played_frames_under_its_own_tag():
    data = sheet_json(_atlas())
    tags = data["meta"]["frameTags"]
    assert [(t["name"], t["from"], t["to"]) for t in tags] == [
        ("idle", 0, 2),
        ("run", 3, 6),
        ("hurt", 7, 7),
    ]
    assert tags[2]["repeat"] == "2" and "repeat" not in tags[0]
    assert [f["duration"] for f in data["frames"][3:7]] == [80, 80, 120, 80]


def test_trimming_is_recorded_as_aseprite_does():
    frame = sheet_json(_atlas())["frames"][1]
    assert frame["trimmed"] is True
    assert frame["spriteSourceSize"] == {"x": 6, "y": 2, "w": 20, "h": 28}
    assert frame["sourceSize"] == {"w": 32, "h": 32}


def test_a_windows_path_names_the_file_and_is_written_with_slashes():
    assert ADAPTER.sheet.file_of("C:\\art\\v1.2\\fox.png") == "fox.aseprite.json"
    atlas = _atlas()
    atlas["sheet"]["file"] = "art\\fox.png"
    assert sheet_json(atlas)["meta"]["image"] == "art/fox.png"


def test_the_adapter_writes_beside_the_sheet_and_knows_no_folder():
    assert ADAPTER.sheet.file_of("fox.png") == "fox.aseprite.json"
    assert ADAPTER.recognises is None


def test_a_frame_is_named_by_its_place_as_phaser_looks_it_up():
    # Phaser's createFromAseprite finds a tag's frames by place ("0", "1", ...): Aseprite's
    # item filename "{frame}". A picture that plays twice is two frames, never one name twice.
    frames = sheet_json(_atlas())["frames"]
    assert [f["filename"] for f in frames] == [str(i) for i in range(len(frames))]
