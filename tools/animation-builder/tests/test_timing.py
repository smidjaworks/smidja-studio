"""The duration maths, which needs no images at all."""

import pytest

from animation_builder.timing import (
    Hold,
    Repeat,
    frame_durations,
    parse_durations,
    parse_hold,
    parse_repeat,
    quantize_gif,
    repeat_counts,
    timeline,
)

# --- a uniform rate -------------------------------------------------------


def test_the_default_rate_is_twelve_frames_a_second():
    assert frame_durations(3) == [83, 83, 83]


@pytest.mark.parametrize(
    ("fps", "expected"), [(24, 42), (12, 83), (10, 100), (8, 125), (2, 500)]
)
def test_fps_becomes_milliseconds_a_frame(fps, expected):
    assert frame_durations(2, fps=fps) == [expected, expected]


def test_a_duration_is_taken_as_written():
    assert frame_durations(3, duration=250) == [250, 250, 250]


def test_the_three_base_settings_cannot_be_combined():
    with pytest.raises(ValueError, match="mutually exclusive"):
        frame_durations(3, fps=12, duration=100)


@pytest.mark.parametrize("fps", [0, -1])
def test_a_rate_of_zero_or_less_is_refused(fps):
    with pytest.raises(ValueError, match="fps must be greater than 0"):
        frame_durations(3, fps=fps)


def test_an_empty_folder_has_nothing_to_time():
    with pytest.raises(ValueError, match="no frames to time"):
        frame_durations(0)


# --- duration patterns ----------------------------------------------------


def test_a_duration_list_expands_its_repeat_counts():
    assert parse_durations("100x3,500,100x2") == [100, 100, 100, 500, 100, 100]


def test_whitespace_around_the_commas_is_ignored():
    assert parse_durations(" 80 , 200 ") == [80, 200]


def test_a_list_that_divides_into_the_frame_count_tiles():
    assert frame_durations(8, durations=[80, 200]) == [80, 200] * 4


def test_a_list_the_length_of_the_folder_is_used_as_it_stands():
    assert frame_durations(3, durations=[60, 70, 80]) == [60, 70, 80]


def test_a_list_that_does_not_fit_is_refused():
    with pytest.raises(ValueError, match="does not fit 7 frames"):
        frame_durations(7, durations=[80, 200])


@pytest.mark.parametrize("spec", ["abc", "100x", "1.5", "100xx3", "", "-5"])
def test_anything_that_is_not_a_pattern_is_refused(spec):
    with pytest.raises(ValueError, match="whole milliseconds"):
        parse_durations(spec)


def test_a_repeat_count_of_zero_is_refused():
    with pytest.raises(ValueError, match="repeat count must be at least 1"):
        parse_durations("100x0")


def test_a_frame_cannot_last_no_time_at_all():
    with pytest.raises(ValueError, match="at least 1ms"):
        parse_durations("0")


# --- holds ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("3=200", Hold(3, 3, 200)),
        ("4-7=200", Hold(4, 7, 200)),
        ("first=200", Hold(0, 0, 200)),
        ("last=200", Hold(-1, -1, 200)),
        ("LAST=200", Hold(-1, -1, 200)),
    ],
)
def test_holds_are_parsed_from_their_written_form(text, expected):
    assert parse_hold(text) == expected


def test_a_hold_replaces_one_frame():
    assert frame_durations(4, duration=100, holds=[Hold(1, 1, 500)]) == [
        100,
        500,
        100,
        100,
    ]


def test_a_hold_range_is_inclusive_at_both_ends():
    assert frame_durations(5, duration=100, holds=[Hold(1, 3, 500)]) == [
        100,
        500,
        500,
        500,
        100,
    ]


def test_last_holds_the_final_frame():
    assert frame_durations(3, duration=100, holds=[parse_hold("last=400")]) == [
        100,
        100,
        400,
    ]


def test_a_later_hold_wins_over_an_earlier_one():
    holds = [Hold(0, 2, 500), Hold(1, 1, 900)]
    assert frame_durations(3, duration=100, holds=holds) == [500, 900, 500]


def test_a_hold_past_the_last_frame_is_refused():
    with pytest.raises(ValueError, match="past the last frame"):
        frame_durations(7, duration=100, holds=[Hold(9, 9, 200)])


def test_a_hold_range_that_runs_backwards_is_refused():
    with pytest.raises(ValueError, match="runs backwards"):
        parse_hold("7-4=200")


@pytest.mark.parametrize("text", ["x=1", "3=", "=200", "3-4", "3=0"])
def test_a_malformed_hold_is_refused(text):
    with pytest.raises(ValueError):
        parse_hold(text)


def test_holds_are_applied_over_whatever_the_base_decided():
    durations = frame_durations(4, durations=[60, 90], holds=[Hold(0, 0, 300)])
    assert durations == [300, 90, 60, 90]


# --- repeats ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("3=2", Repeat(3, 3, 2)),
        ("4-7=2", Repeat(4, 7, 2)),
        ("first=3", Repeat(0, 0, 3)),
        ("last=3", Repeat(-1, -1, 3)),
        ("LAST=3", Repeat(-1, -1, 3)),
    ],
)
def test_repeats_are_parsed_from_their_written_form(text, expected):
    assert parse_repeat(text) == expected


def test_a_repeat_count_is_how_many_times_the_frame_plays_in_total():
    assert parse_repeat("3=2").times == 2


def test_a_repeat_of_zero_plays_is_refused():
    with pytest.raises(ValueError, match="repeat count must be at least 1"):
        parse_repeat("3=0")


def test_a_repeat_range_that_runs_backwards_is_refused():
    with pytest.raises(ValueError, match="runs backwards"):
        parse_repeat("7-4=2")


@pytest.mark.parametrize("text", ["x=2", "3=", "=2", "3-4", "3=-1"])
def test_a_malformed_repeat_is_refused(text):
    with pytest.raises(ValueError):
        parse_repeat(text)


def test_repeats_leave_the_frames_they_do_not_name_alone():
    assert repeat_counts(4, [Repeat(1, 1, 3)]) == [1, 3, 1, 1]


def test_a_repeat_range_is_inclusive_at_both_ends():
    assert repeat_counts(5, [Repeat(1, 3, 2)]) == [1, 2, 2, 2, 1]


def test_last_repeats_the_final_frame():
    assert repeat_counts(3, [parse_repeat("last=3")]) == [1, 1, 3]


def test_a_later_repeat_wins_over_an_earlier_one():
    repeats = [Repeat(0, 2, 2), Repeat(1, 1, 4)]
    assert repeat_counts(3, repeats) == [2, 4, 2]


def test_a_repeat_past_the_last_frame_is_refused():
    with pytest.raises(ValueError, match="past the last frame"):
        repeat_counts(7, [Repeat(9, 9, 2)])


# --- the floor ------------------------------------------------------------


def test_durations_are_floored_at_ten_milliseconds():
    assert frame_durations(2, fps=1000) == [10, 10]


# --- what gif can store ---------------------------------------------------


@pytest.mark.parametrize(
    ("asked", "stored"), [(83, 80), (85, 90), (42, 40), (45, 50), (100, 100), (10, 20)]
)
def test_gif_rounds_to_hundredths_and_never_goes_under_twenty(asked, stored):
    assert quantize_gif([asked]) == [stored]


def test_gif_rounding_breaks_a_tie_upwards_rather_than_to_even():
    # round() would make this 80, which is the quiet lie this function avoids.
    assert quantize_gif([85]) == [90]


# --- the timeline ---------------------------------------------------------


def test_start_times_accumulate():
    assert timeline([100, 250, 50]) == [0, 100, 350]


def test_an_empty_timeline_is_empty():
    assert timeline([]) == []
