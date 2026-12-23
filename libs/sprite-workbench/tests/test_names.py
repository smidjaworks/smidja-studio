"""Animations that would be one file on Windows, or none (the names: workbench-fs)."""

from __future__ import annotations

from pathlib import Path

import pytest

from sprite_workbench.chain import Workbench
from sprite_workbench.refusals import Invalid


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
