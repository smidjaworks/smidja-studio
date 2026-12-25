"""The arithmetic: corners onto corners, there and back."""

from __future__ import annotations

import random

import pytest

from frame_warper.quad import after, area, between, goes_round, inverse, landed, rectangle, sides

PULLED = ((12.0, 30.0), (180.0, 4.0), (199.0, 140.0), (30.0, 118.0))


def test_corners_land_on_corners_and_come_back():
    dice = random.Random(7)
    for _ in range(300):
        quad = tuple(
            (x + dice.uniform(0, 300), y + dice.uniform(0, 300))
            for x, y in ((0, 0), (700, 0), (700, 700), (0, 700))
        )
        source = rectangle(dice.randint(8, 2000), dice.randint(8, 2000))
        there = between(source, quad)  # pyright: ignore[reportArgumentType]
        for corner, want in zip(source, quad):
            assert landed(there, corner) == pytest.approx(want, abs=1e-6)
        inside = (source[2][0] * 0.3, source[2][1] * 0.8)
        assert landed(inverse(there), landed(there, inside)) == pytest.approx(inside, abs=1e-6)


def test_a_slanted_rectangle_keeps_its_lines_parallel_and_a_pulled_one_does_not():
    flat = rectangle(100, 100)
    slanted = between(flat, ((60.0, 0.0), (120.0, 30.0), (60.0, 60.0), (0.0, 30.0)))
    assert slanted[6] == slanted[7] == 0
    pulled = between(flat, PULLED)
    middle = landed(pulled, (50, 50))
    # The middle of a picture in perspective is where the diagonals cross, not the corners' mean.
    assert middle != pytest.approx((105.25, 73.0), abs=0.5)
    (ax, ay), _, (cx, cy), _ = PULLED
    assert (middle[0] - ax) * (cy - ay) == pytest.approx((middle[1] - ay) * (cx - ax), abs=1e-6)


def test_two_maps_after_one_another_are_one():
    first, second = between(rectangle(10, 10), PULLED), between(PULLED, rectangle(40, 20))
    assert landed(after(second, first), (5, 5)) == pytest.approx((20, 10), abs=1e-6)


@pytest.mark.parametrize(
    "quad, fine",
    [
        (((0, 0), (9, 0), (9, 9), (0, 9)), True),
        (((0, 0), (9, 9), (9, 0), (0, 9)), False),  # crossed
        (((0, 0), (9, 0), (2, 2), (0, 9)), False),  # dented
        (((0, 0), (0, 9), (9, 9), (9, 0)), False),  # the other way round: mirrored
        (((0, 0), (5, 0), (9, 0), (0, 9)), False),  # three on one line
        (((3, 3), (3, 3), (3, 3), (3, 3)), False),
    ],
)
def test_corners_that_do_not_go_round_are_told(quad, fine):
    assert goes_round(quad) is fine


def test_what_corners_enclose_and_how_long_their_sides_are():
    assert area(((60, 0), (120, 30), (60, 60), (0, 30))) == 3600
    assert sides(rectangle(30, 20)) == (30, 20)
