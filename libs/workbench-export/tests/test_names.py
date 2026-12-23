"""The names an export gives: ids from a pattern, slugs, and paths kept inside a folder."""

from __future__ import annotations

import pytest

from workbench_export import inside, make_id, slug, unique

# A host's pattern and tokens: the library knows none of its own.
PATTERN = "{owner}/{animation}_{direction}"


def tokens(owner: str, animation: str, direction: str) -> dict[str, str]:
    return {"owner": owner, "animation": animation, "direction": direction}


@pytest.mark.parametrize(
    ("pattern", "owner", "animation", "direction", "expected"),
    [
        (PATTERN, "Knight", "walk", "down", "knight/walk_down"),
        (PATTERN, "Moss Imp", "Attack 2", "up_right", "moss_imp/attack_2_up_right"),
        # A one-direction character has no direction to hang on the id.
        (PATTERN, "Knight", "idle", "", "knight/idle"),
        ("{owner}_{animation}_{direction}", "Knight", "idle", "", "knight_idle"),
        ("sprites/{animation}", "Knight", "idle", "left", "sprites/idle"),
        # What would climb out of a folder, or is not a plain name, is dropped.
        ("../{owner}/{animation}", "Knight", "idle", "", "knight/idle"),
        ("{owner}:{animation}*", "Knight", "idle", "", "knightidle"),
    ],
)
def test_an_id_is_the_pattern_filled_with_plain_names(
    pattern, owner, animation, direction, expected
):
    assert make_id(pattern, tokens(owner, animation, direction)) == expected


@pytest.mark.parametrize(
    ("group", "expected"), [("Fire form", "snow_fox/fire_form/walk"), ("", "snow_fox/walk")]
)
def test_an_empty_token_leaves_no_folder(group, expected):
    pattern = "{owner}/{group}/{animation}"
    assert make_id(pattern, {"owner": "Snow Fox", "group": group, "animation": "walk"}) == expected


@pytest.mark.parametrize(
    ("pattern", "complaint"),
    [("sheet", "at least one of"), ("{hero}/{animation}", "no {hero}"), ("{}", "no {}")],
)
def test_a_pattern_with_no_token_or_an_unknown_one_is_refused(pattern, complaint):
    with pytest.raises(ValueError, match=complaint):
        make_id(pattern, tokens("Knight", "idle", ""))


def test_a_pattern_that_comes_out_empty_is_refused():
    with pytest.raises(ValueError, match="empty id"):
        make_id("{owner}", tokens("!!!", "idle", ""))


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


def test_a_folder_of_the_game_that_is_a_link_is_written_through(tmp_path):
    game, disk = tmp_path / "game", tmp_path / "disk"
    game.mkdir()
    disk.mkdir()
    try:
        (game / "assets").symlink_to(disk, target_is_directory=True)
    except OSError:
        pytest.skip("this account may not make links")
    assert inside(game, "assets/fox.png") == game.resolve() / "assets" / "fox.png"
    # By the words, never through the link: assets/.. is the game, not what the disk is in.
    assert inside(game, "assets/../fox.png") == game.resolve() / "fox.png"
    assert inside(game, "assets/../../fox.png") is None
