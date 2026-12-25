"""The animate stage: the timing arithmetic, and the one real encode."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import scene

from sprite_workbench.animate import AnimateStage, animation_args
from sprite_workbench.refusals import Invalid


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


def test_a_repeated_frame_plays_again_where_it_stands(frames):
    plan = AnimateStage(frames).plan({"duration": 100, "repeats": ["1=3"]})

    assert plan["count"] == 4
    assert plan["played"] == 6
    assert plan["order"] == [0, 1, 1, 1, 2, 3]
    assert plan["durations"] == [100] * 6


def test_repeats_compose_with_reverse_and_boomerang(frames):
    stage = AnimateStage(frames)

    plan = stage.plan({"duration": 100, "repeats": ["1=2"], "reverse": True})
    assert plan["order"] == [3, 2, 1, 1, 0]

    plan = stage.plan({"duration": 100, "repeats": ["1=2"], "boomerang": True})
    assert plan["order"] == [0, 1, 1, 2, 3, 2, 1, 1]


def test_a_repeat_past_the_last_frame_is_refused(frames):
    with pytest.raises(Invalid, match="past the last frame") as refused:
        AnimateStage(frames).plan({"duration": 100, "repeats": ["9=2"]})
    assert refused.value.code == "animate.repeat_outside"


def test_thumbnails_are_jpegs_and_come_back_cached(frames):
    stage = AnimateStage(frames)

    first = stage.thumbnail(0, 96)
    assert first[:2] == b"\xff\xd8"
    assert stage.thumbnail(0, 96) is first

    with pytest.raises(IndexError):
        stage.thumbnail(99, 96)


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


def test_save_writes_the_animation_and_manifest_build_animation_would(frames, tmp_path):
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


def test_save_passes_repeats_through_to_the_writer(frames, tmp_path):
    stage = AnimateStage(frames)
    output = tmp_path / "run.png"

    manifest = stage.save({"duration": 100, "repeats": ["2=2"], "format": "apng"}, output)

    assert manifest["animation"]["frames"] == 5
    assert manifest["settings"]["repeats"] == ["2=2"]
    assert [f["source_index"] for f in manifest["frames"]] == [0, 1, 2, 2, 3]


def test_the_format_names_the_output_it_wants(frames):
    stage = AnimateStage(frames)
    assert stage.format_of({}) == "gif"
    assert stage.format_of({"format": "apng"}) == "apng"
    with pytest.raises(ValueError, match="format must be one of"):
        stage.format_of({"format": "mp4"})


def _dots(folder: Path, xs: list[int]) -> Path:
    from PIL import Image, ImageDraw

    folder.mkdir()
    for i, x in enumerate(xs):
        image = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
        ImageDraw.Draw(image).ellipse((x - 12, 36, x + 12, 60), fill=(220, 80, 40, 255))
        image.save(folder / f"f_{i}.png")
    return folder


def test_the_plan_says_when_the_loop_jumps_where_it_starts_again(tmp_path):
    stage = AnimateStage(_dots(tmp_path / "slide", [14 + 9 * i for i in range(8)]))
    seam = stage.plan({})["seam"]
    assert seam["jumps"] is True
    assert (seam["from"], seam["to"]) == (7, 0)
    # Played there and back, the loop closes.
    assert stage.plan({"boomerang": True})["seam"]["jumps"] is False


def test_a_loop_that_closes_does_not_jump_and_reversing_moves_the_seam(tmp_path):
    xs = [48, 56, 64, 56, 48, 40, 32, 40]  # out and back: the last is one step from the first
    stage = AnimateStage(_dots(tmp_path / "sway", xs))
    assert stage.plan({})["seam"]["jumps"] is False
    assert (
        stage.plan({"reverse": True})["seam"]["from"],
        stage.plan({"reverse": True})["seam"]["to"],
    ) == (0, 7)


def test_a_run_plays_its_frames_again_one_pass_after_another(frames):
    plan = AnimateStage(frames).plan(
        {"duration": 100, "runs": [{"start": 1, "end": 2, "times": 3}]}
    )

    assert plan["order"] == [0, 1, 2, 1, 2, 1, 2, 3]
    assert plan["passes"] == [None, [0, 1], [0, 1], [0, 2], [0, 2], [0, 3], [0, 3], None]
    assert plan["parts"] is None


def test_a_run_takes_its_frames_repeats_and_holds_along(frames):
    plan = AnimateStage(frames).plan(
        {
            "duration": 100,
            "repeats": ["1=2"],
            "holds": ["2=300"],
            "runs": [{"start": 1, "end": 2, "times": 2}],
        }
    )

    assert plan["order"] == [0, 1, 1, 2, 1, 1, 2, 3]
    assert plan["durations"] == [100, 100, 100, 300, 100, 100, 300, 100]


def test_a_run_until_the_game_says_splits_the_animation_in_parts(frames):
    plan = AnimateStage(frames).plan(
        {"runs": [{"start": 0, "end": 0, "times": 2}, {"start": 1, "end": 3, "times": 0}]}
    )

    assert plan["order"] == [0, 0, 1, 2, 3]
    assert plan["parts"] == {"start": 2, "loop": 3, "end": 0}
    # The seam is the loop part's own: its last frame back to its first.
    assert (plan["seam"]["from"], plan["seam"]["to"]) == (3, 1)


@pytest.mark.parametrize(
    ("runs", "knobs", "match"),
    [
        ("3-4", {}, "runs must be a list"),
        ([{"start": 2, "end": 1, "times": 2}], {}, "a run is a start"),
        ([{"start": 0, "end": 1, "times": 100}], {}, "a run is a start"),
        ([{"start": 2, "end": 4, "times": 2}], {}, "goes past the animation's 4 frames"),
        (
            [{"start": 0, "end": 1, "times": 2}, {"start": 1, "end": 2, "times": 2}],
            {},
            "share a frame",
        ),
        (
            [{"start": 0, "end": 0, "times": 0}, {"start": 2, "end": 2, "times": 0}],
            {},
            "only one run",
        ),
        ([{"start": 1, "end": 2, "times": 0}], {"boomerang": True}, "plays forwards"),
    ],
)
def test_runs_that_cannot_play_are_refused(frames, runs, knobs, match):
    from sprite_workbench.refusals import Invalid

    with pytest.raises(Invalid, match=match):
        AnimateStage(frames).plan({**knobs, "runs": runs})
