"""Skipping blurred frames: a smeared frame never stands in for a run when a sharp one is near."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import scene
from PIL import Image, ImageFilter

from frame_picker.metrics import stats_for
from frame_picker.pick import blurred_frames, group_frames, pick_frames, write_picks
from frame_picker.unique import HashDistance

BLUR = ImageFilter.GaussianBlur(radius=4)


@pytest.fixture(scope="module")
def move(tmp_path_factory) -> Path:
    """A pose, a quick move, the next pose: the shape footage of a character has.

    Three sharp frames of one pose, one smeared in-between frame that looks like neither
    pose, the new pose still settling (blurred), then three sharp frames of it. The
    in-between frame differs most from its neighbour, so it is a run of its own, and the
    settling frame opens the last run: without skipping blur, both are kept.
    """
    folder = tmp_path_factory.mktemp("move")
    pose_a, passing, pose_b = scene(10), scene(11).filter(BLUR), scene(12)
    shots = [pose_a, pose_a, pose_a, passing, pose_b.filter(BLUR), pose_b, pose_b, pose_b]
    for index, picture in enumerate(shots):
        picture.save(folder / f"frame_{index:06d}.png")
    return folder


def indices(picks) -> list[int]:
    return [item.index for item in picks]


def test_without_it_the_move_s_blurred_frames_are_kept(move):
    assert indices(pick_frames(move, unique=True)) == [0, 3, 4]


def test_a_blurred_frame_loses_to_its_sharp_neighbour(move):
    assert indices(pick_frames(move, unique=True, skip_blur=True)) == [0, 5]


def test_every_way_of_choosing_skips_the_blur(move):
    for pick in ("first", "middle", "sharpest"):
        kept = indices(pick_frames(move, unique=True, pick=pick, skip_blur=True))
        assert 3 not in kept and 4 not in kept, pick
        assert len(kept) == 2, pick


def test_blurred_frames_are_measured_against_the_held_poses_either_side(move):
    stats = [stats_for(path, index) for index, path in enumerate(sorted(move.iterdir()))]
    runs = group_frames(stats, HashDistance())

    assert [len(run) for run in runs] == [3, 1, 4]
    assert blurred_frames(runs, 0.03) == {3, 4}
    # Nothing is more than all of the scale above the crispest; a margin of none is any blur.
    assert blurred_frames(runs, 1.0) == set()
    assert blurred_frames(runs, 0.0) == {3, 4}


def test_every_frame_a_run_of_its_own_has_no_pose_to_be_blurrier_than(tmp_path):
    """A walk of figures of different heights, every frame a look of its own: some have fewer
    edges than others, and none is blurred (the false positive sharpness alone would give)."""
    for index, cells in enumerate([16, 16, 16, 4, 16, 16]):
        picture = scene(40 + index).resize((cells, cells)).resize((256, 256), Image.NEAREST)
        picture.save(tmp_path / f"frame_{index:06d}.png")

    assert len(pick_frames(tmp_path, unique=True, skip_blur=True)) == 6


def test_footage_blurred_throughout_keeps_its_frames(tmp_path):
    """The bar is relative: a soft clip with nothing sharper near is not blur to skip."""
    for index, seed in enumerate([20, 20, 21, 21]):
        scene(seed).filter(BLUR).save(tmp_path / f"frame_{index:06d}.png")

    assert len(pick_frames(tmp_path, unique=True, skip_blur=True)) == 2


def test_a_plainer_shot_beside_a_busy_one_is_not_blur(tmp_path):
    """Runs of two or more are measured against themselves: a cut to a picture with fewer
    edges scores lower, and is no less in focus for it."""
    busy, plain = scene(30), scene(31).resize((4, 4)).resize((256, 256), Image.NEAREST)
    for index, picture in enumerate([busy, busy, busy, plain, plain, plain]):
        picture.save(tmp_path / f"frame_{index:06d}.png")
    stats = [stats_for(path, index) for index, path in enumerate(sorted(tmp_path.iterdir()))]
    assert stats[3].sharpness < 0.5 * stats[0].sharpness  # the fixture is what it says

    assert indices(pick_frames(tmp_path, unique=True, skip_blur=True)) == [0, 3]


def test_the_planted_frame_is_the_first_sharp_one_of_each_run(tmp_path):
    """Six frames a run with one in focus: skipping blur, `first` finds it as `sharpest` does."""
    planted = []
    for run in range(3):
        for position in range(6):
            index = run * 6 + position
            picture = scene(run) if position == 2 else scene(run).filter(BLUR)
            picture.save(tmp_path / f"frame_{index:06d}.png")
            if position == 2:
                planted.append(index)

    assert indices(pick_frames(tmp_path, unique=True, skip_blur=True)) == planted


def test_the_margin_is_refused_outside_nought_to_one(move):
    with pytest.raises(ValueError, match="blur-margin"):
        pick_frames(move, unique=True, skip_blur=True, blur_margin=1.5)


def test_the_manifest_records_the_margin_in_force(move, tmp_path):
    on = write_picks(move, tmp_path / "on", unique=True, skip_blur=True, dry_run=True)
    off = write_picks(move, tmp_path / "off", unique=True, dry_run=True)

    assert on["settings"]["skip_blur"] == 0.03
    assert off["settings"]["skip_blur"] is None


def run_cli(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "frame_picker", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


def test_cli_blur_margin_on_its_own_turns_skipping_on(move, tmp_path):
    result = run_cli(str(move), "--unique", "--blur-margin", "0.05", "-o", "out", cwd=tmp_path)

    assert result.returncode == 0, result.stderr
    manifest = json.loads((tmp_path / "out" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["settings"]["skip_blur"] == 0.05
    assert [entry["index"] for entry in manifest["frames"]] == [0, 5]


def test_cli_refuses_a_silly_blur_margin(move, tmp_path):
    result = run_cli(str(move), "--blur-margin", "2", "--dry-run", cwd=tmp_path)

    assert result.returncode == 2
    assert "--blur-margin" in result.stderr
