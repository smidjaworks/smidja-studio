"""Names every system takes as files, and animations that would be one file on Windows."""

from __future__ import annotations

from pathlib import Path

import pytest

from sprite_workbench.chain import Workbench
from sprite_workbench.names import name_problem, portable_name, portable_part, same_name
from sprite_workbench.refusals import Invalid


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


@pytest.fixture
def stage(make_frames, tmp_path: Path):
    workbench = Workbench(make_frames([1, 2, 3], name="capture"), output_root=tmp_path / "out")
    workbench.pack.save({"columns": 3}, workbench.sheet_output())
    workbench.note_saved_sheet()
    workbench.animate.store("Walk", {"frames": [0, 1, 2]})
    return workbench.animate


def test_an_animation_named_as_another_but_for_case_is_refused(stage):
    with pytest.raises(Invalid) as refused:
        stage.store("walk", {"frames": [1, 2]})
    assert refused.value.code == "animate.name_taken"
    assert refused.value.params == {"name": "Walk"}
    with pytest.raises(Invalid, match="'Walk'"):
        stage.store_flip("WALK", "Walk")


def test_an_animation_may_take_another_case_of_its_own_name(stage):
    names = [a["name"] for a in stage.store("walk", {"frames": [0, 1]}, previous="Walk")]

    assert names == ["walk"]


def test_a_device_name_is_no_animation_name(stage):
    with pytest.raises(Invalid) as refused:
        stage.store("nul", {"frames": [0]})
    assert refused.value.code == "animate.name_reserved"
