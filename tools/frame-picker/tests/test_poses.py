"""A set number of frames: the N that say a movement best, from one round of it."""

from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFilter

from frame_picker.metrics import stats_for
from frame_picker.pick import pick_count, write_count
from frame_picker.poses import distances, find_cycle, pick_poses

SIZE = 256
ROUND = 16


def figure(leg: float, *, at: int = 128, height: int = 0) -> Image.Image:
    """A small figure on a plain ground: its two arms and legs swing by ``leg``, -1 to 1."""
    image = Image.new("RGB", (SIZE, SIZE), (240, 240, 240))
    draw = ImageDraw.Draw(image)
    top = 90 - height
    draw.rectangle([at - 12, top, at + 12, top + 60], fill=(180, 40, 40))
    swing = round(40 * leg)
    draw.line([at, top + 60, at + swing, top + 110], fill=(40, 40, 160), width=12)
    draw.line([at, top + 60, at - swing, top + 110], fill=(20, 120, 40), width=12)
    return image


def save(folder: Path, pictures: list[Image.Image]) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    for index, picture in enumerate(pictures):
        picture.save(folder / f"frame_{index:06d}.png")
    return folder


def measured(folder: Path):
    return [stats_for(path, index) for index, path in enumerate(sorted(folder.glob("*.png")))]


@pytest.fixture(scope="module")
def walk(tmp_path_factory) -> Path:
    """Three rounds of a walk, ROUND frames each."""
    steps = [figure(math.sin(2 * math.pi * at / ROUND)) for at in range(3 * ROUND)]
    return save(tmp_path_factory.mktemp("walk"), steps)


@pytest.fixture(scope="module")
def jump(tmp_path_factory) -> Path:
    """Stand for ten frames, up and down in nine, stand for ten more."""
    heights = [0] * 10 + [20, 45, 65, 75, 80, 75, 65, 45, 20] + [0] * 10
    return save(tmp_path_factory.mktemp("jump"), [figure(0.3, height=h) for h in heights])


def indices(counted) -> list[int]:
    return [item.index for item in counted.picks]


def test_a_walk_s_round_is_found_and_not_two_of_them_or_half(walk):
    cycle = find_cycle(distances(measured(walk)))
    assert cycle is not None
    assert cycle.length == ROUND


def test_a_loop_gives_the_frames_asked_for_from_one_round(walk):
    counted = pick_count(walk, 8, loop=True)
    assert counted.is_cycle
    assert counted.last - counted.first + 1 == ROUND
    assert len(counted.picks) == 8
    assert all(counted.first <= index <= counted.last for index in indices(counted))
    assert sum(item.group_size for item in counted.picks) == ROUND


def test_a_movement_that_does_not_repeat_has_no_round(jump):
    assert find_cycle(distances(measured(jump))) is None
    counted = pick_count(jump, 4, loop=True)
    assert not counted.is_cycle
    assert (counted.first, counted.last) == (0, 28)


def test_a_one_off_keeps_its_first_pose_its_extreme_and_its_last(jump):
    picks = pick_count(jump, 5).picks
    assert len(picks) == 5
    assert picks[0].index < 10
    assert 13 <= picks[2].index <= 15  # the top is frame 14
    assert picks[-1].index > 18


def test_a_held_pose_is_one_pick_that_stands_for_all_of_it(jump):
    picks = pick_count(jump, 5).picks
    assert picks[0].group_size >= 10
    assert picks[-1].group_size >= 10


def test_fewer_poses_than_asked_for_gives_fewer_and_never_a_repeat(tmp_path):
    folder = save(tmp_path, [figure(-1)] * 6 + [figure(0)] * 6 + [figure(1)] * 6)
    assert len(pick_count(folder, 8).picks) == 3


def test_a_clip_that_stands_still_is_one_frame(tmp_path):
    assert len(pick_count(save(tmp_path, [figure(0)] * 12), 6).picks) == 1


def test_the_range_given_is_the_only_one_picked_from(walk):
    counted = pick_count(walk, 4, loop=True, stretch=(16, 31))
    assert (counted.first, counted.last, counted.is_cycle) == (16, 31, False)
    assert all(16 <= index <= 31 for index in indices(counted))
    assert counted.scanned == 16


def test_a_blurred_frame_loses_to_a_crisp_one_of_the_same_pose(tmp_path):
    soft = ImageFilter.GaussianBlur(radius=1)
    pose = figure(1)
    pictures = [figure(-1)] * 4 + [pose.filter(soft), pose.filter(soft), pose, pose.filter(soft)]
    kept = indices(pick_count(save(tmp_path, pictures), 2))
    assert kept[-1] == 6


def test_a_blurred_frame_alone_in_its_pose_is_kept(tmp_path):
    smear = figure(0, at=190).filter(ImageFilter.GaussianBlur(radius=3))
    folder = save(tmp_path, [figure(-1)] * 5 + [smear] + [figure(1)] * 5)
    assert 5 in indices(pick_count(folder, 3))


def test_a_long_clip_is_thinned_and_its_parts_still_count_every_frame(walk):
    frames = measured(walk) * 10
    picked = pick_poses(frames, 6)
    assert (picked.first, picked.last) == (0, len(frames) - 1)
    total = sum(one.stands_for for one in picked.chosen)
    assert abs(total - len(frames)) <= len(picked.chosen)


@pytest.mark.parametrize("stretch", [(-1, 4), (5, 4), (0, 48)])
def test_a_range_outside_the_folder_is_refused(walk, stretch):
    with pytest.raises(ValueError, match="range must lie within"):
        pick_count(walk, 4, stretch=stretch)


def test_a_count_of_none_is_refused(walk):
    with pytest.raises(ValueError, match="count must be 1 or more"):
        pick_count(walk, 0)


def test_an_empty_folder_picks_nothing(tmp_path):
    assert pick_count(tmp_path, 8, loop=True).picks == []


def test_the_manifest_says_how_many_were_asked_for_and_from_where(walk, tmp_path):
    write_count(walk, tmp_path / "out", 8, loop=True)
    manifest = json.loads((tmp_path / "out" / "manifest.json").read_text(encoding="utf-8"))
    settings = manifest["settings"]
    assert (settings["count"], settings["loop"], settings["range_from"]) == (8, True, "cycle")
    assert settings["range"][1] - settings["range"][0] + 1 == ROUND
    assert manifest["frames_picked"] == 8


def run(*args) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "frame_picker", *map(str, args)], capture_output=True, text=True
    )


def test_the_command_picks_a_count(walk, tmp_path):
    done = run(walk, "--count", 8, "--loop", "-o", tmp_path / "out")
    assert done.returncode == 0, done.stderr
    assert "one round: frames" in done.stderr
    assert len(list((tmp_path / "out").glob("*.png"))) == 8


@pytest.mark.parametrize(
    "flags",
    [
        ["--count", "0"],
        ["--count", "8", "--unique"],
        ["--count", "8", "--pick", "first"],
        ["--count", "8", "--max", "4"],
        ["--loop"],
        ["--range", "1-4"],
        ["--count", "8", "--range", "9-4"],
    ],
)
def test_the_command_refuses_what_does_not_go_together(walk, flags):
    done = run(walk, *flags, "--dry-run")
    assert done.returncode == 2
    assert "error:" in done.stderr
