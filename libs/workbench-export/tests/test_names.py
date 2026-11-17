"""The names an export gives: ids from a pattern, slugs, and paths kept inside a folder."""

from __future__ import annotations

import pytest

from workbench_export import DEFAULT_PATTERN, inside, make_id, slug, unique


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
def test_an_id_is_the_pattern_filled_with_plain_names(
    pattern, owner, animation, direction, expected
):
    assert make_id(pattern, owner, animation, direction) == expected


@pytest.mark.parametrize(
    ("pattern", "complaint"),
    [("sheet", "at least one of"), ("{hero}/{animation}", "no {hero}"), ("{}", "no {}")],
)
@pytest.mark.parametrize(
    ("variation", "expected"),
    [("Fire form", "snow_fox/fire_form/walk_down"), ("", "snow_fox/walk_down")],
)
def test_a_variation_is_a_folder_of_its_own_and_none_leaves_no_folder(variation, expected):
    assert make_id(DEFAULT_PATTERN, "Snow Fox", "walk", "down", variation) == expected


def test_a_pattern_with_no_token_or_an_unknown_one_is_refused(pattern, complaint):
    with pytest.raises(ValueError, match=complaint):
        make_id(pattern, "Knight", "idle", "")


def test_a_pattern_that_comes_out_empty_is_refused():
    with pytest.raises(ValueError, match="empty id"):
        make_id("{character}", "!!!", "idle", "")


def test_a_slug_is_lowercase_words_joined_by_underscores_or_the_fallback():
    assert slug("Moss Cave 1-1") == "moss_cave_1_1"
    assert slug("!!!") == "level" and slug("!!!", "prop") == "prop"


def test_a_taken_name_gets_a_number():
    assert unique(set(), "crate") == "crate"
    taken = {"crate", "crate_2"}
    assert unique(taken, "crate") == "crate_3" and unique(taken, "crate") == "crate_4"


@pytest.mark.parametrize("rel", ["../out.png", "a/../../out.png", "/etc/x", "C:/x.png", ""])
def test_a_path_that_leaves_the_folder_is_none(tmp_path, rel):
    assert inside(tmp_path, rel) is None


def test_a_path_inside_the_folder_is_resolved(tmp_path):
    assert inside(tmp_path, "levels/a/../b.tscn") == (tmp_path / "levels/b.tscn").resolve()
