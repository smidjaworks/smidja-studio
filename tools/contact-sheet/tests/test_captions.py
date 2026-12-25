import json

import pytest

from contact_sheet.captions import captions_of, find_manifest, read_captions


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


def _runs(tmp_path, *names):
    """A folder per run, each holding a ``p_0.png`` of its own."""
    images = []
    for name in names:
        folder = tmp_path / name
        folder.mkdir()
        (folder / "p_0.png").write_bytes(b"")
        images.append(folder / "p_0.png")
    return images


def _write(folder, **manifest):
    (folder / "manifest.json").write_text(json.dumps(manifest))


def test_each_folder_s_own_manifest_captions_its_images(tmp_path):
    idle, walk = _runs(tmp_path, "idle", "walk")
    # As comfy-batch writes it: seen from where the run started, not from the manifest.
    _write(idle.parent, images=[{"saved_as": "renders/idle/p_0.png", "prompt": "IDLE", "seed": 1}])
    _write(walk.parent, images=[{"saved_as": "renders/walk/p_0.png", "prompt": "WALK", "seed": 2}])

    captions, asked = captions_of([idle, walk], tmp_path)

    assert captions[idle] == {"prompt": "IDLE", "seed": 1}
    assert captions[walk] == {"prompt": "WALK", "seed": 2}
    assert asked == [idle.parent / "manifest.json", walk.parent / "manifest.json"]


def test_one_manifest_over_folders_matches_by_path_and_never_guesses_by_a_shared_name(tmp_path):
    idle, walk, jump = _runs(tmp_path, "idle", "walk", "jump")
    only = tmp_path / "jump" / "only.png"
    only.write_bytes(b"")
    _write(
        tmp_path,
        images=[
            {"file": "idle/p_0.png", "prompt": "IDLE", "seed": 1},
            {"file": "walk/p_0.png", "prompt": "WALK", "seed": 2},
            {"file": "elsewhere/p_0.png", "prompt": "LOST", "seed": 3},
            {"file": "elsewhere/only.png", "prompt": "ONLY", "seed": 4},
        ],
    )

    for manifest in (None, tmp_path / "manifest.json"):
        captions, _ = captions_of([idle, walk, jump, only], tmp_path, manifest=manifest)
        assert captions[idle]["prompt"] == "IDLE"
        assert captions[walk]["prompt"] == "WALK"
        assert jump not in captions
        assert captions[only]["prompt"] == "ONLY"


def test_a_name_listed_twice_in_a_manifest_says_nothing(tmp_path):
    (idle,) = _runs(tmp_path, "idle")
    _write(
        tmp_path,
        images=[
            {"file": "a/p_0.png", "prompt": "A", "seed": 1},
            {"file": "b/p_0.png", "prompt": "B", "seed": 2},
        ],
    )
    assert captions_of([idle], tmp_path)[0] == {}


def test_a_manifest_beside_the_images_that_lists_files_gives_no_captions(tmp_path):
    """What sprite-cleaner and frame-sizer write into their folder."""
    (image,) = _runs(tmp_path, "cleaned")
    _write(image.parent, files=[{"file": "p_0.png"}])

    assert captions_of([image], image.parent) == ({}, [])
    with pytest.raises(ValueError, match="lists no images"):
        captions_of([image], image.parent, manifest=image.parent / "manifest.json")
