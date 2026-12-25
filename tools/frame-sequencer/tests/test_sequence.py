"""An order as text: what it names, and what it refuses."""

from __future__ import annotations

from pathlib import Path

import pytest

from frame_sequencer import (
    MAX_LENGTH,
    SequenceError,
    check_sequence,
    names_of,
    own_name,
    parse_sequence,
)


@pytest.mark.parametrize(
    "text, order",
    [
        ("8,10,13,10", [8, 10, 13, 10]),  # the order written, a frame twice
        ("8 10  13\t10", [8, 10, 13, 10]),
        (" 5 ", [5]),
        ("12-15", [12, 13, 14, 15]),
        ("7-13/2", [7, 9, 11, 13]),
        ("7-14/2", [7, 9, 11, 13]),  # an end no step lands on is not reached
        ("15-12", [15, 14, 13, 12]),  # backwards
        ("10-0/4", [10, 6, 2]),
        ("3-3", [3]),
        ("0-4/2,4,4,2-0", [0, 2, 4, 4, 4, 2, 1, 0]),
    ],
)
def test_an_order_is_read_as_written(text, order):
    assert parse_sequence(text) == order


@pytest.mark.parametrize(
    "text, code",
    [
        ("", "sequence.empty"),
        (" , ", "sequence.empty"),
        ("a", "sequence.malformed"),
        ("-3", "sequence.malformed"),
        ("3-", "sequence.malformed"),
        ("1.5", "sequence.malformed"),
        ("4/2", "sequence.malformed"),
        ("1-9/0", "sequence.step"),
        ("0-99999999999", "sequence.too_long"),
    ],
)
def test_what_is_no_order_is_refused_with_its_code(text, code):
    with pytest.raises(SequenceError) as refused:
        parse_sequence(text)
    assert refused.value.code == code


def test_the_longest_order_is_taken_and_one_more_is_not():
    assert len(parse_sequence(f"0-{MAX_LENGTH - 1}")) == MAX_LENGTH
    with pytest.raises(SequenceError):
        parse_sequence(f"0-{MAX_LENGTH - 1},0")


def test_a_frame_the_folder_has_not_is_named():
    assert check_sequence([0, 3, 0], 4) == [0, 3, 0]
    with pytest.raises(SequenceError, match="no frame 4: there are 4, counted from 0") as refused:
        check_sequence([1, 4], 4)
    assert refused.value.params == {"frame": 4, "count": 4}
    with pytest.raises(SequenceError):
        check_sequence([], 4)


def test_a_name_says_its_place_and_gives_back_its_own():
    paths = [Path("a/frame_7.png"), Path("a/frame_8.png")]
    assert names_of(paths, [1, 0, 1]) == ["000_frame_8.png", "001_frame_7.png", "002_frame_8.png"]
    assert own_name("000_frame_8.png") == "frame_8.png"
    assert own_name("001_000_frame_8") == "000_frame_8"
    assert own_name("frame_000008_t0.333s") is None
    # A thousand frames and one need four digits, or the last would sort before the second.
    names = names_of(paths, [0] * 1001)
    assert names[0] == "0000_frame_7.png" and names == sorted(names)
