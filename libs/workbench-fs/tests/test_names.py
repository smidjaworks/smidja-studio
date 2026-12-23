"""Names every system takes as files."""

from __future__ import annotations

import pytest

from workbench_fs import name_problem, portable_name, portable_part, same_name


@pytest.mark.parametrize(
    ("name", "problem"),
    [
        ("walk", None),
        ("Walk 2.final", None),
        ("žluťoučký kůň", None),
        ("", "empty"),
        ("a:b", "character"),
        ("a\tb", "character"),
        ('a"b', "character"),
        ("back\\slash", "character"),
        ("CON", "device"),
        ("nul.png", "device"),
        ("Com1.tar.gz", "device"),
        ("lpt9 .txt", "device"),
        ("COM10", None),
        ("CONSOLE", None),
        ("walk.", "trailing"),
        ("walk ", "trailing"),
        ("a" * 255, None),
        ("a" * 256, "length"),
        ("č" * 128, "length"),  # 256 bytes in UTF-8
    ],
)
def test_a_name_is_refused_for_what_windows_would_take_it_as(name, problem):
    assert name_problem(name) == problem


def test_a_name_is_mended_into_one_every_system_takes():
    assert portable_part("my:game?<1>") == "my_game__1_"
    assert portable_part("tab\there", "") == "tabhere"
    assert portable_name("aux.png") == "_aux.png"
    assert portable_name("walk. . ") == "walk"
    assert portable_name("č" * 200).encode("utf-8") == ("č" * 127).encode("utf-8")
    assert portable_name("...") == ""
    assert all(name_problem(portable_name(n)) is None for n in ("CON", "a?", "x" * 300))


def test_names_differing_only_by_case_are_the_same_name():
    assert same_name("Walk", "walk") and not same_name("walk", "walk_2")
