"""Names that move between systems: sets, sheets and presets the same on Windows and Linux."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import make_set
from PIL import Image

from asset_workbench import frameset
from asset_workbench.services import set_admin, sheets
from asset_workbench.services.comfy_service import workflow_files
from sprite_workbench.outputs import ignores_case
from sprite_workbench.web.errors import Exists, Invalid


def _file(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix.lower() == ".png":
        Image.new("RGBA", (4, 4)).save(path)
    else:
        path.write_text("{}", encoding="utf-8")


@pytest.mark.parametrize("name", ["CON", "nul.walk", "Aux", "walk."])
def test_a_set_name_windows_takes_for_something_else_is_refused(name):
    with pytest.raises(Invalid) as refused:
        frameset.clean_name(name)
    assert refused.value.code == "frameset.name_reserved"


def test_a_set_named_as_another_but_for_case_is_refused(tmp_path):
    make_set(tmp_path, "Hero")
    render = tmp_path / "render.png"
    _file(render)

    for mode in ("new", "add", "replace"):
        with pytest.raises(Exists) as refused:
            frameset.build_set(tmp_path, [{"file": str(render), "id": "r"}], "hero", mode=mode)
        assert refused.value.code == "frameset.exists"
    make_set(tmp_path, "villain")
    with pytest.raises(Exists):
        frameset.rename_set(tmp_path, "villain", "HERO")
    assert frameset.free_name(tmp_path, "hero") == "hero-2"
    assert sorted(s["name"] for s in frameset.list_sets(tmp_path)) == ["Hero", "villain"]


def test_a_set_renamed_to_another_case_of_its_name_takes_its_outputs_along(tmp_path):
    make_set(tmp_path, "Hero")
    out = tmp_path / "out"
    for held in ("sheets/Hero.png", "sheets/Hero.json", "anims/Hero.walk.gif"):
        _file(out / held)

    answer = set_admin.rename(tmp_path, out, "Hero", "hero")

    assert answer["name"] == "hero"
    assert [s["name"] for s in frameset.list_sets(tmp_path)] == ["hero"]
    assert sorted(p.name for p in (out / "sheets").iterdir()) == ["hero.json", "hero.png"]
    assert [p.name for p in (out / "anims").iterdir()] == ["hero.walk.gif"]


def test_a_case_only_rename_is_refused_when_another_file_holds_the_new_name(tmp_path):
    if ignores_case(tmp_path):
        pytest.skip("one file holds both names where case is not told apart")
    make_set(tmp_path, "Hero")
    out = tmp_path / "out"
    _file(out / "sheets" / "Hero.png")
    _file(out / "sheets" / "hero.png")  # an earlier set's, left behind

    with pytest.raises(Exists) as refused:
        set_admin.rename(tmp_path, out, "Hero", "hero")

    assert refused.value.code == "frameset.outputs_taken"
    assert [s["name"] for s in frameset.list_sets(tmp_path)] == ["Hero"]


def test_a_sheet_named_as_another_but_for_case_is_not_free(tmp_path):
    out = tmp_path / "out"
    _file(out / "sheets" / "Forest.png")
    sheets.record_owner(out, "Meadow", "walk")

    assert not sheets.free(out, "forest")
    assert not sheets.free(out, "MEADOW")
    assert sheets.free(out, "forest-2")


def test_pictures_and_presets_in_upper_case_are_found(tmp_path):
    out = tmp_path / "out"
    _file(out / "sheets" / "Fox.PNG")
    _file(out / "sheets" / "fox.png")
    presets = tmp_path / "presets"
    for name in ("b.JSON", "a.json", "notes.txt"):
        _file(presets / name)

    assert "Fox" in sheets.names(out)
    assert [p.name for p in workflow_files(presets)] == ["a.json", "b.JSON"]
