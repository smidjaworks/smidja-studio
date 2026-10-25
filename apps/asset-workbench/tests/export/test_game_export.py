"""The ids an export gives its sheets."""

from __future__ import annotations

import pytest

from asset_workbench.services.game_export import DEFAULT_PATTERN, make_id


@pytest.mark.parametrize(
    ("pattern", "owner", "animation", "direction", "expected"),
    [
        (DEFAULT_PATTERN, "Knight", "walk", "down", "knight/walk_down"),
        (DEFAULT_PATTERN, "Moss Imp", "Attack 2", "up_right", "moss_imp/attack_2_up_right"),
        # A one-direction character has no direction to hang on the id.
        (DEFAULT_PATTERN, "Knight", "idle", "", "knight/idle"),
        ("{character}_{animation}_{direction}", "Knight", "idle", "", "knight_idle"),
        ("sprites/{animation}", "Knight", "idle", "left", "sprites/idle"),
        # What would climb out of a folder, or is not a plain name, is dropped.
        ("../{character}/{animation}", "Knight", "idle", "", "knight/idle"),
        ("{character}:{animation}*", "Knight", "idle", "", "knightidle"),
    ],
)
def test_an_id_is_the_pattern_filled_with_plain_names(pattern, owner, animation, direction, expected):
    assert make_id(pattern, owner, animation, direction) == expected


@pytest.mark.parametrize(
    ("pattern", "complaint"),
    [("sheet", "at least one of"), ("{hero}/{animation}", "no {hero}"), ("{}", "no {}")],
)
def test_a_pattern_with_no_token_or_an_unknown_one_is_refused(pattern, complaint):
    with pytest.raises(ValueError, match=complaint):
        make_id(pattern, "Knight", "idle", "")


def test_a_pattern_that_comes_out_empty_is_refused():
    with pytest.raises(ValueError, match="empty id"):
        make_id("{character}", "!!!", "idle", "")
