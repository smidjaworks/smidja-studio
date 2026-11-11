import json

import pytest

from contact_sheet.captions import find_manifest, read_captions


def test_an_export_manifest_and_a_frame_set_both_give_captions(tmp_path):
    (tmp_path / "manifest.json").write_text(
        json.dumps(
            {"images": [{"file": "001_deer.png", "prompt": "a deer", "seed": 7, "tags": ["x"]}]}
        )
    )
    assert read_captions(find_manifest(tmp_path)) == {
        "001_deer.png": {"prompt": "a deer", "seed": 7}
    }

    frames = tmp_path / "set"
    frames.mkdir()
    (frames / "frameset.json").write_text(
        json.dumps({"frames": [{"file": "frame_000.png", "prompt": "", "seed": None}]})
    )
    assert read_captions(find_manifest(frames)) == {"frame_000.png": {"prompt": None, "seed": None}}


def test_no_manifest_is_none_and_a_bad_one_is_refused(tmp_path):
    assert find_manifest(tmp_path) is None
    (tmp_path / "manifest.json").write_text("{}")
    with pytest.raises(ValueError, match="lists no images"):
        read_captions(tmp_path / "manifest.json")
    (tmp_path / "manifest.json").write_text("not json")
    with pytest.raises(ValueError, match="cannot read"):
        read_captions(tmp_path / "manifest.json")


def test_a_comfy_batch_manifest_gives_captions_by_saved_as_or_filename(tmp_path):
    (tmp_path / "manifest.json").write_text(
        json.dumps(
            {
                "images": [
                    {"saved_as": "renders\\p00_s7_00.png", "filename": "C_1.png", "seed": 7},
                    {"filename": "C_2.png", "prompt": "a fox", "seed": 8},
                ]
            }
        )
    )
    assert read_captions(tmp_path / "manifest.json") == {
        "p00_s7_00.png": {"prompt": None, "seed": 7},
        "C_2.png": {"prompt": "a fox", "seed": 8},
    }
