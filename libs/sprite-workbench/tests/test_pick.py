"""The pick stage: measured frames, regrouped on demand, saved by hand."""

from __future__ import annotations

import math
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFilter

import sprite_workbench.pick
from sprite_workbench.pick import PickStage

SIZE = 256
RUNS = 3
PER_RUN = 4
SHARP_AT = 1  # which frame of each run is the one in focus


def shot(seed: int) -> Image.Image:
    blocks = np.random.default_rng(seed).integers(0, 256, size=(16, 16, 3), dtype=np.uint8)
    return Image.fromarray(blocks).resize((SIZE, SIZE), Image.NEAREST)


@pytest.fixture()
def frames(make_frames) -> Path:
    """Two distinct shots, three near-identical frames each."""
    return make_frames([1, 2])


@pytest.fixture(scope="module")
def sharp_frames(tmp_path_factory) -> tuple[Path, list[str]]:
    """Three distinct shots, four near-identical frames each, one sharp per shot."""
    folder = tmp_path_factory.mktemp("frames")
    planted: list[str] = []

    index = 0
    for run in range(RUNS):
        base = shot(run)
        blurred = base.filter(ImageFilter.GaussianBlur(radius=4))
        for position in range(PER_RUN):
            name = f"frame_{index:06d}.png"
            sharp = position == SHARP_AT
            (base if sharp else blurred).save(folder / name)
            if sharp:
                planted.append(name)
            index += 1

    return folder, planted


def test_the_stage_measures_the_whole_folder(frames, tmp_path):
    stage = PickStage(frames, output=tmp_path / "picked")
    assert stage.count == 6
    assert stage.payload()["count"] == 6


def test_the_stage_reports_the_runs_and_their_suggestions(sharp_frames, tmp_path):
    folder, planted = sharp_frames
    stage = PickStage(folder, output=tmp_path / "picked", unique=True, pick="sharpest")
    payload = stage.payload()

    assert payload["count"] == RUNS * PER_RUN
    assert payload["knobs"]["pick"] == "sharpest"
    suggested = [frame["name"] for frame in payload["frames"] if frame["suggested"]]
    assert suggested == planted
    assert all(frame["group_size"] == PER_RUN for frame in payload["frames"])


def test_regrouping_under_new_knobs_rereads_nothing(sharp_frames, tmp_path):
    folder, _ = sharp_frames
    stage = PickStage(folder, output=tmp_path / "picked", unique=True, pick="sharpest")

    stage.regroup(
        unique=True,
        threshold=64,
        compare="last",
        scenes=False,
        scene_threshold=0.25,
        pick="first",
        skip_blur=False,
    )
    payload = stage.payload()

    assert payload["count"] == RUNS * PER_RUN
    assert all(frame["group"] == 0 for frame in payload["frames"])
    assert [frame["name"] for frame in payload["frames"] if frame["suggested"]] == [
        "frame_000000.png"
    ]


def test_a_fresh_stage_never_suggests_a_blurred_frame(sharp_frames, tmp_path):
    """Skipping blur is on by default: `first` lands on each run's frame in focus, not on the
    smeared one that opens it, and the manifest records the ratio the advice used."""
    folder, planted = sharp_frames
    stage = PickStage(folder, output=tmp_path / "picked", unique=True, pick="first")
    payload = stage.payload()

    assert payload["knobs"]["skip_blur"] is True
    assert [frame["name"] for frame in payload["frames"] if frame["suggested"]] == planted

    stage.regroup(
        unique=True,
        threshold=5,
        compare="last",
        scenes=False,
        scene_threshold=0.25,
        pick="first",
        skip_blur=False,
    )
    suggested = [frame["name"] for frame in stage.payload()["frames"] if frame["suggested"]]
    assert suggested == [f"frame_{run * PER_RUN:06d}.png" for run in range(RUNS)]
    manifest = stage.save([1])
    assert manifest["settings"]["suggestions"]["skip_blur"] is None


def test_with_near_duplicates_off_every_frame_is_suggested_blurred_or_not(sharp_frames, tmp_path):
    folder, _ = sharp_frames
    stage = PickStage(folder, output=tmp_path / "picked", unique=False, skip_blur=True)

    assert all(frame["suggested"] for frame in stage.payload()["frames"])
    assert stage.save([0])["settings"]["suggestions"]["skip_blur"] is None


def test_regrouping_refuses_knobs_the_tests_refuse(frames, tmp_path):
    stage = PickStage(frames, output=tmp_path / "picked")
    with pytest.raises(ValueError, match="pick must be"):
        stage.regroup(
            unique=True,
            threshold=5,
            compare="last",
            scenes=False,
            scene_threshold=0.25,
            pick="loveliest",
        )


def test_thumbnails_are_jpeg_and_cached(frames, tmp_path):
    stage = PickStage(frames, output=tmp_path / "picked")

    first = stage.thumbnail(0)
    again = stage.thumbnail(0, 320)

    assert first[:2] == b"\xff\xd8"
    assert again == first


def test_frames_a_browser_cannot_decode_arrive_as_png(tmp_path):
    """TGA and TIFF count as frames but not as anything a lightbox can show,
    so the page gets them re-encoded rather than broken."""
    shot(0).save(tmp_path / "frame_000000.tiff")

    stage = PickStage(tmp_path, output=tmp_path / "picked")

    body, suffix = stage.frame_bytes(0)

    assert suffix == ".png"
    assert body[:8] == b"\x89PNG\r\n\x1a\n"


def test_save_writes_a_manual_manifest(frames, tmp_path):
    stage = PickStage(frames, output=tmp_path / "picked")

    manifest = stage.save([0, 5])

    assert manifest["frames_picked"] == 2
    assert manifest["settings"]["mode"] == "manual"
    assert sorted(p.name for p in (tmp_path / "picked").iterdir()) == [
        "frame_000000.png",
        "frame_000005.png",
        "manifest.json",
    ]


def test_saving_records_the_grouping_as_suggestions(sharp_frames, tmp_path):
    folder, planted = sharp_frames
    stage = PickStage(folder, output=tmp_path / "picked", unique=True, pick="sharpest")

    manifest = stage.save([SHARP_AT, PER_RUN + SHARP_AT])

    assert manifest["settings"]["mode"] == "manual"
    assert manifest["settings"]["suggestions"]["unique"]["kind"] == "hash-distance"
    assert [entry["file"] for entry in manifest["frames"]] == planted[:2]
    assert sorted(p.name for p in (tmp_path / "picked").iterdir()) == [
        *planted[:2],
        "manifest.json",
    ]


def test_saving_refuses_an_index_that_is_not_a_whole_frame(frames, tmp_path):
    stage = PickStage(frames, output=tmp_path / "picked")

    with pytest.raises(ValueError, match="no frame"):
        stage.save([1.5])


def test_a_second_save_is_refused_until_the_stage_is_forced_and_then_replaces_the_picks(
    frames, tmp_path
):
    stage = PickStage(frames, output=tmp_path / "picked")
    stage.save([0])

    with pytest.raises(FileExistsError):
        stage.save([1])

    PickStage(frames, output=tmp_path / "picked", force=True).save([1])
    # Frame 0 was unpicked, so it does not stay behind for edit to read.
    written = sorted(p.name for p in (tmp_path / "picked").glob("frame_*"))
    assert written == ["frame_000001.png"]


GROUPING = {
    "unique": True,
    "threshold": 5,
    "compare": "last",
    "scenes": False,
    "scene_threshold": 0.25,
    "pick": "first",
}


@pytest.fixture
def swinging(tmp_path):
    """A bar swinging there and back, three rounds of twelve frames."""
    folder = tmp_path / "swinging"
    folder.mkdir()
    for index in range(36):
        image = Image.new("RGB", (128, 128), "white")
        x = 64 + round(40 * math.sin(2 * math.pi * index / 12))
        y = 64 + round(24 * math.cos(2 * math.pi * index / 12))
        ImageDraw.Draw(image).rectangle((x - 12, y - 20, x + 12, y + 20), fill="black")
        image.save(folder / f"frame_{index:06d}.png")
    return folder


def suggested_by(payload):
    return [frame["index"] for frame in payload["frames"] if frame["suggested"]]


def test_a_set_number_comes_from_one_round_and_says_what_each_stands_for(swinging, tmp_path):
    stage = PickStage(swinging, output=tmp_path / "picked")
    assert stage.payload()["stretch"] is None
    assert all(frame["stands_for"] is None for frame in stage.payload()["frames"])

    stage.regroup(**GROUPING, by="count", count=6, loop=True)
    payload = stage.payload()
    stretch = payload["stretch"]
    picked = suggested_by(payload)
    assert stretch["source"] == "cycle"
    assert stretch["last"] - stretch["first"] + 1 == 12
    assert len(picked) == 6
    assert all(stretch["first"] <= at <= stretch["last"] for at in picked)
    held = [payload["frames"][at]["stands_for"] for at in picked]
    assert sum(held) == 12

    manifest = stage.save(picked)
    assert manifest["settings"]["suggestions"] == {
        "count": 6,
        "loop": True,
        "range": [stretch["first"], stretch["last"]],
        "range_from": "cycle",
    }


def test_poses_answers_a_set_number_and_leaves_the_suggestions_as_they_were(swinging, tmp_path):
    stage = PickStage(swinging, output=tmp_path / "picked")
    before = suggested_by(stage.payload())

    looped = stage.poses(6, loop=True)

    assert len(looped) == 6 and looped == sorted(looped)
    assert suggested_by(stage.payload()) == before and stage.payload()["stretch"] is None
    assert all(4 <= at <= 9 for at in stage.poses(3, within=(4, 9)))
    stage.regroup(**GROUPING, by="count", count=6, loop=True)
    assert looped == suggested_by(stage.payload())


def test_a_set_number_keeps_to_the_range_given_and_refuses_one_outside(swinging, tmp_path):
    stage = PickStage(swinging, output=tmp_path / "picked")
    stage.regroup(**GROUPING, by="count", count=3, within=(4, 9))
    assert stage.payload()["stretch"] == {"first": 4, "last": 9, "source": "given"}
    assert all(4 <= at <= 9 for at in suggested_by(stage.payload()))

    with pytest.raises(ValueError, match="within the 36 frames") as refused:
        stage.regroup(**GROUPING, by="count", count=3, within=(4, 36))
    assert refused.value.code == "pick.range_outside"
    # The refusal changed nothing.
    assert stage.payload()["stretch"]["first"] == 4


def test_two_ranges_asked_at_once_are_each_answered_with_their_own_picks(
    swinging, tmp_path, monkeypatch
):
    # A range dragged asks again before the last answer came: the slow first one used to write its
    # picks over the second's, which was then answered with them.
    stage = PickStage(swinging, output=tmp_path / "picked")
    poses, is_first_in, may_go_on = (
        sprite_workbench.pick.pick_poses,
        threading.Event(),
        threading.Event(),
    )

    def slow_for_the_first(stats, count, *, loop, stretch):
        if stretch == (20, 35):
            is_first_in.set()
            may_go_on.wait(1)
        return poses(stats, count, loop=loop, stretch=stretch)

    monkeypatch.setattr(sprite_workbench.pick, "pick_poses", slow_for_the_first)
    with ThreadPoolExecutor(2) as pool:
        first = pool.submit(stage.regroup, **GROUPING, by="count", count=3, within=(20, 35))
        assert is_first_in.wait(5)
        second = pool.submit(stage.regroup, **GROUPING, by="count", count=3, within=(4, 9))
        may_go_on.set()
        answers = first.result(5), second.result(5)
    assert [answer["knobs"]["within"] for answer in answers] == [[20, 35], [4, 9]]
    assert all(20 <= at <= 35 for at in suggested_by(answers[0]))
    assert all(4 <= at <= 9 for at in suggested_by(answers[1]))
    assert stage.payload() == answers[1]
