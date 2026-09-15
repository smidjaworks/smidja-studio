"""The animate stage: the timing arithmetic, and the one real encode."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from sprite_workbench.animate import AnimateStage, animation_args

from conftest import scene


@pytest.fixture()
def frames(tmp_path: Path) -> Path:
    """Four frames of one moving subject: same size, distinct pictures."""
    folder = tmp_path / "frames"
    folder.mkdir()
    for index in range(4):
        scene(index, size=32).save(folder / f"frame_{index:06d}.png")
    return folder


def test_the_default_plan_times_twelve_frames_a_second(frames):
    plan = AnimateStage(frames).plan({})

    assert plan["count"] == 4
    assert plan["order"] == [0, 1, 2, 3]
    assert plan["durations"] == [83, 83, 83, 83]  # 1000/12, rounded
    assert plan["total_ms"] == sum(plan["effective"])
    # 83ms is not a whole gif tick, so every frame moves and the plan says so.
    assert plan["effective"] == [80, 80, 80, 80]
    assert plan["notes"] and "gif stores delays" in plan["notes"][0]


def test_an_exact_tick_plan_has_nothing_to_apologise_for(frames):
    plan = AnimateStage(frames).plan({"duration": 100})

    assert plan["effective"] == [100, 100, 100, 100]
    assert plan["notes"] == []


def test_reverse_and_boomerang_reorder_the_play(frames):
    stage = AnimateStage(frames)

    assert stage.plan({"reverse": True})["order"] == [3, 2, 1, 0]
    assert stage.plan({"boomerang": True})["order"] == [0, 1, 2, 3, 2, 1]
    assert stage.plan({"boomerang": True})["durations"] == [83, 83, 83, 83, 83, 83]


def test_holds_land_on_the_frames_they_name(frames):
    plan = AnimateStage(frames).plan({"fps": 10, "holds": ["last=400", "0=50"]})

    assert plan["durations"] == [50, 100, 100, 400]


def test_mismatched_sizes_want_a_resize(tmp_path):
    folder = tmp_path / "mixed"
    folder.mkdir()
    scene(1, size=32).save(folder / "frame_000000.png")
    scene(2, size=64).save(folder / "frame_000001.png")

    with pytest.raises(ValueError, match="set a resize on the page"):
        AnimateStage(folder).plan({})

    plan = AnimateStage(folder).plan({"resize": "64x64"})
    assert plan["size"] == [64, 64]


def test_the_two_rate_knobs_argue_instead_of_competing(frames):
    with pytest.raises(ValueError, match="only one"):
        animation_args({"fps": 8, "duration": 100})


def test_frames_a_browser_cannot_read_are_re_encoded(tmp_path):
    folder = tmp_path / "assorted"
    folder.mkdir()
    scene(1, size=32).save(folder / "frame_000000.png")
    scene(2, size=32).save(folder / "frame_000001.tga")

    stage = AnimateStage(folder)

    assert stage.frame_bytes(0)[1] == ".png"  # served as written
    body, suffix = stage.frame_bytes(1)
    assert suffix == ".png" and body[:8] == b"\x89PNG\r\n\x1a\n"


def test_save_writes_the_animation_and_manifest_build_animation_would(
    frames, tmp_path
):
    stage = AnimateStage(frames)
    output = tmp_path / "run.gif"

    manifest = stage.save({"fps": 10, "holds": ["last=400"]}, output)

    assert output.is_file()
    sidecar = output.with_suffix(".json")
    assert json.loads(sidecar.read_text()) == manifest
    assert manifest["animation"]["frames"] == 4
    assert manifest["animation"]["duration_ms"] == 700

    with pytest.raises(FileExistsError):
        stage.save({"fps": 10}, output)


def test_the_format_names_the_output_it_wants(frames):
    stage = AnimateStage(frames)
    assert stage.format_of({}) == "gif"
    assert stage.format_of({"format": "apng"}) == "apng"
    with pytest.raises(ValueError, match="format must be one of"):
        stage.format_of({"format": "mp4"})
