"""Resizing, flattening, and the two ways of reordering the frames."""

from pathlib import Path

import pytest
from PIL import Image

from animation_builder.frames import (
    Frame,
    boomerang_frames,
    flatten,
    load,
    repeat_frames,
    resize_frames,
    reverse_frames,
    target_size,
)
from animation_builder.timing import Repeat


def make(count, size=(8, 8)):
    """``count`` frames in memory, each a flat colour, kept tellable apart.

    Nothing is written to disk. Reordering and resizing have no interest in the
    filesystem, and the transforms only ever read a frame's path for its name.
    """
    return [
        Frame(
            Path(f"frame_{index}.png"),
            Image.new("RGBA", size, (index * 10, 0, 0, 255)),
            index,
        )
        for index in range(count)
    ]


# --- frame order ----------------------------------------------------------


def test_reverse_plays_the_frames_back_to_front():
    frames = make(4)
    played, durations = reverse_frames(frames, [10, 20, 30, 40])

    assert [f.source_index for f in played] == [3, 2, 1, 0]
    assert durations == [40, 30, 20, 10]


def test_a_boomerang_turns_round_without_repeating_either_end():
    frames = make(4)
    played, durations = boomerang_frames(frames, [10, 20, 30, 40])

    assert [f.source_index for f in played] == [0, 1, 2, 3, 2, 1]
    assert durations == [10, 20, 30, 40, 30, 20]


def test_a_boomerang_carries_each_frames_own_duration_back_with_it():
    _, durations = boomerang_frames(make(3), [10, 999, 30])
    assert durations == [10, 999, 30, 999]


@pytest.mark.parametrize("count", [1, 2])
def test_a_boomerang_of_one_or_two_frames_has_no_return_leg(count):
    frames = make(count)
    played, durations = boomerang_frames(frames, [10] * count)

    assert len(played) == count
    assert durations == [10] * count


def test_reverse_and_boomerang_compose_into_a_bounce_from_the_end():
    frames, durations = reverse_frames(make(4), [10, 20, 30, 40])
    played, _ = boomerang_frames(frames, durations)
    assert [f.source_index for f in played] == [3, 2, 1, 0, 1, 2]


def test_a_repeated_frame_plays_again_where_it_stands():
    played, durations = repeat_frames(make(3), [10, 20, 30], [Repeat(1, 1, 3)])

    assert [f.source_index for f in played] == [0, 1, 1, 1, 2]
    assert durations == [10, 20, 20, 20, 30]


def test_each_copy_of_a_repeated_frame_carries_the_duration_with_it():
    played, durations = repeat_frames(make(2), [10, 999], [Repeat(1, 1, 2)])

    assert [f.source_index for f in played] == [0, 1, 1]
    assert durations == [10, 999, 999]


def test_a_repeated_frame_is_the_same_frame_twice_over():
    played, _ = repeat_frames(make(2), [10, 10], [Repeat(0, 0, 2)])

    assert [f.name for f in played] == ["frame_0", "frame_0", "frame_1"]


def test_a_repeat_range_expands_every_frame_it_names():
    played, durations = repeat_frames(make(3), [10, 20, 30], [Repeat(0, 1, 2)])

    assert [f.source_index for f in played] == [0, 0, 1, 1, 2]
    assert durations == [10, 10, 20, 20, 30]


def test_no_repeats_leave_the_sequence_as_it_was():
    played, durations = repeat_frames(make(2), [10, 20], [])

    assert [f.source_index for f in played] == [0, 1]
    assert durations == [10, 20]


def test_repeat_then_reverse_plays_the_copies_back_to_front():
    frames, durations = repeat_frames(make(3), [10, 20, 30], [Repeat(2, 2, 2)])
    played, _ = reverse_frames(frames, durations)

    assert [f.source_index for f in played] == [2, 2, 1, 0]


# --- sizes ----------------------------------------------------------------


def test_a_scale_multiplies_both_sides():
    assert target_size((100, 50), scale=2) == (200, 100)


def test_a_scale_never_rounds_a_side_away_to_nothing():
    assert target_size((10, 10), scale=0.01) == (1, 1)


def test_resize_is_taken_exactly_as_given():
    assert target_size((100, 50), resize=(64, 64)) == (64, 64)


def test_no_scale_and_no_resize_leaves_the_size_alone():
    assert target_size((100, 50)) == (100, 50)


def test_scale_and_resize_together_are_refused():
    with pytest.raises(ValueError, match="mutually exclusive"):
        target_size((10, 10), scale=2, resize=(4, 4))


@pytest.mark.parametrize("scale", [0, -1])
def test_a_scale_of_zero_or_less_is_refused(scale):
    with pytest.raises(ValueError, match="greater than 0"):
        target_size((10, 10), scale=scale)


def test_resizing_puts_every_frame_on_the_same_canvas():
    frames = make(2) + make(1, size=(4, 4))
    assert {f.size for f in resize_frames(frames, (16, 16))} == {(16, 16)}


def test_nearest_keeps_a_doubled_pixel_square(tmp_path):
    source = Image.new("RGBA", (2, 2), (0, 0, 0, 255))
    source.putpixel((0, 0), (255, 0, 0, 255))
    source.save(tmp_path / "one.png")

    doubled = resize_frames([load(tmp_path / "one.png")], (4, 4))[0].image
    assert doubled.getpixel((1, 1)) == (255, 0, 0, 255)
    assert doubled.getpixel((2, 2)) == (0, 0, 0, 255)


# --- compositing ----------------------------------------------------------


def test_flattening_puts_the_background_behind_the_art(tmp_path):
    image = Image.new("RGBA", (2, 2), (0, 0, 0, 0))
    image.putpixel((0, 0), (255, 0, 0, 255))
    image.save(tmp_path / "hole.png")

    flat = flatten([load(tmp_path / "hole.png")], (0, 0, 255, 255))[0].image
    assert flat.getpixel((0, 0)) == (255, 0, 0, 255)
    assert flat.getpixel((1, 1)) == (0, 0, 255, 255)


def test_flattening_leaves_no_transparency_behind(tmp_path):
    Image.new("RGBA", (4, 4), (0, 0, 0, 0)).save(tmp_path / "empty.png")
    flat = flatten([load(tmp_path / "empty.png")], (255, 255, 255, 255))[0].image
    assert flat.getchannel("A").getextrema() == (255, 255)


# --- loading --------------------------------------------------------------


def test_a_frame_remembers_where_it_came_from(tmp_path):
    Image.new("RGB", (4, 4)).save(tmp_path / "shot.png")
    frame = load(tmp_path / "shot.png", 3)

    assert frame.name == "shot"
    assert frame.source_index == 3
    assert frame.image.mode == "RGBA"
