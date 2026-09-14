"""The test that ends a run, stock and home-made."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from frame_picker.metrics import FrameStats
from frame_picker.pick import pick_frames, write_picks
from frame_picker.unique import AnyOf, HashDistance, SceneCut, Uniqueness

SIZE = 128


def stats(index: int, *, value: int = 0, sharpness: float = 1.0) -> FrameStats:
    """A measured frame, without a file behind it.

    A Uniqueness only ever sees FrameStats, so most of this can be tested
    without drawing anything.
    """
    return FrameStats(
        path=Path(f"frame_{index:06d}.png"),
        index=index,
        hash=value,
        sharpness=sharpness,
        histogram=np.zeros((3, 64)),
    )


def scene(seed: int) -> Image.Image:
    blocks = np.random.default_rng(seed).integers(0, 256, size=(16, 16, 3), dtype=np.uint8)
    return Image.fromarray(blocks).resize((SIZE, SIZE), Image.NEAREST)


@pytest.fixture(scope="module")
def frames(tmp_path_factory) -> Path:
    """Twelve frames: three shots of four, in the order they were shot."""
    folder = tmp_path_factory.mktemp("frames")
    index = 0
    for shot in range(3):
        for _ in range(4):
            scene(shot).save(folder / f"frame_{index:06d}.png")
            index += 1
    return folder


class EveryThird(Uniqueness):
    """A run of three, counted rather than measured."""

    def breaks_run(self, frame: FrameStats, run: Sequence[FrameStats]) -> bool:
        return len(run) >= 3


class OddIsARepeat(Uniqueness):
    """Anything landing on an odd index has been seen before."""

    def breaks_run(self, frame: FrameStats, run: Sequence[FrameStats]) -> bool:
        return True

    def repeats(self, frame: FrameStats, kept: Sequence[FrameStats]) -> bool:
        return frame.index % 2 == 1


def test_hash_distance_ends_a_run_when_the_picture_moves():
    test = HashDistance(threshold=2)
    run = [stats(0, value=0b0000)]

    assert not test.breaks_run(stats(1, value=0b0011), run)
    assert test.breaks_run(stats(1, value=0b0111), run)


def test_hash_distance_compares_against_what_it_says_it_does():
    run = [stats(0, value=0b0000), stats(1, value=0b0011)]
    frame = stats(2, value=0b0111)

    # Two bits from its neighbour, three from the frame that opened the run.
    assert not HashDistance(threshold=2, compare="last").breaks_run(frame, run)
    assert HashDistance(threshold=2, compare="first").breaks_run(frame, run)


def test_only_compare_all_calls_anything_a_repeat():
    test = HashDistance(threshold=2, compare="all")
    kept = [stats(0, value=0b0000)]

    assert test.repeats(stats(9, value=0b0001), kept)
    assert not test.repeats(stats(9, value=0b1111), kept)
    assert not HashDistance(threshold=2).repeats(stats(9, value=0b0001), kept)


def test_stock_tests_refuse_nonsense_settings():
    with pytest.raises(ValueError, match="threshold"):
        HashDistance(threshold=99)
    with pytest.raises(ValueError, match="compare"):
        HashDistance(compare="sideways")
    with pytest.raises(ValueError, match="scene-threshold"):
        SceneCut(2.0)


def test_any_of_ends_the_run_on_whichever_notices_first():
    never = EveryThird()
    always = OddIsARepeat()
    run = [stats(0)]

    assert AnyOf(never, always).breaks_run(stats(1), run)
    assert not AnyOf(never, never).breaks_run(stats(1), run)


def test_any_of_describes_every_part_it_holds():
    described = AnyOf(HashDistance(), SceneCut()).describe()

    assert described["kind"] == "any-of"
    assert [part["kind"] for part in described["of"]] == ["hash-distance", "scene-cut"]


def test_a_subclass_only_has_to_write_breaks_run():
    test = EveryThird()

    assert not test.repeats(stats(1), [stats(0)])
    assert test.describe() == {"kind": "EveryThird"}


def test_a_custom_test_groups_the_frames(frames):
    picks = pick_frames(frames, uniqueness=EveryThird())

    assert [item.group_size for item in picks] == [3, 3, 3, 3]
    assert [item.index for item in picks] == [0, 3, 6, 9]


def test_a_custom_test_can_drop_a_run_it_has_seen_before(frames):
    picks = pick_frames(frames, uniqueness=OddIsARepeat())

    assert [item.index for item in picks] == [0, 2, 4, 6, 8, 10]


def test_a_custom_test_cannot_be_combined_with_the_flags(frames):
    with pytest.raises(ValueError, match="not both"):
        pick_frames(frames, unique=True, uniqueness=EveryThird())


def test_the_flags_build_the_stock_tests(frames, tmp_path):
    default = write_picks(frames, tmp_path / "a", unique=True, dry_run=True)
    both = write_picks(frames, tmp_path / "b", unique=True, scenes=True, dry_run=True)
    off = write_picks(frames, tmp_path / "c", dry_run=True)

    assert default["settings"]["unique"] == {
        "kind": "hash-distance",
        "threshold": 5,
        "compare": "last",
    }
    assert both["settings"]["unique"]["kind"] == "any-of"
    assert off["settings"]["unique"] is None


def test_the_manifest_records_the_test_that_was_used(frames, tmp_path):
    manifest = write_picks(frames, tmp_path / "custom", uniqueness=EveryThird(), dry_run=True)

    assert manifest["settings"]["unique"] == {"kind": "EveryThird"}
    assert manifest["frames_picked"] == 4
