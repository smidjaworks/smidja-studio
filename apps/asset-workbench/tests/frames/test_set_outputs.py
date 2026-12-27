"""What a set owns on disk: its own sheet and the sheets started from it, never a set's whose
name starts with its name and a dot."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from PIL import Image

from asset_workbench import frameset
from asset_workbench.features.core import prune
from asset_workbench.services import set_admin, sheets
from frames.test_framesets_place import make_set


def _file(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix == ".png":
        Image.new("RGBA", (4, 4)).save(path)
    else:
        path.write_text("{}", encoding="utf-8")


def _game(folder: Path) -> Path:
    """fox with its sheet (and Godot's files) and an animation, a sheet ``forest`` started from
    it with one of its own; fox.2 with its sheet and an animation of the same name."""
    make_set(folder, "fox")
    make_set(folder, "fox.2")
    out = folder / "out"
    for held in (
        "sheets/fox.png",
        "sheets/fox.json",
        "sheets/fox.tres",
        "anims/fox.walk.gif",
        "sheets/forest.png",
        "sheets/forest.json",
        "anims/forest.run.gif",
        "sheets/fox.2.png",
        "sheets/fox.2.json",
        "anims/fox.2.walk.gif",
    ):
        _file(out / held)
    sheets.record_owner(out, "forest", "fox")
    return out


def _names(paths: list[Path]) -> list[str]:
    return sorted(p.name for p in paths)


def test_a_set_owns_its_sheets_and_their_animations_not_a_dotted_namesakes(tmp_path):
    folder = tmp_path / "game"
    out = _game(folder)

    found = set_admin.outputs(out, "fox", set_admin.set_names(folder))

    assert _names(found["sheets"]) == [
        "forest.json",
        "forest.png",
        "fox.json",
        "fox.png",
        "fox.tres",
    ]
    assert _names(found["animations"]) == ["forest.run.gif", "fox.walk.gif"]
    held = set_admin.footprint(folder, out, "fox")
    assert (held["sheets"], held["animations"]) == (2, 2)
    assert _names(set_admin.outputs(out, "fox.2", ["fox", "fox.2"])["animations"]) == [
        "fox.2.walk.gif"
    ]


def test_removing_a_set_takes_its_sheets_and_leaves_its_namesakes(tmp_path):
    folder = tmp_path / "game"
    out = _game(folder)

    set_admin.remove(folder, out, "fox")

    assert _names(list((out / "sheets").glob("*.*"))) == [
        "fox.2.json",
        "fox.2.png",
        "sheets.json",
    ]
    assert _names(list((out / "anims").iterdir())) == ["fox.2.walk.gif"]
    assert sheets.owners(out) == {}
    # A new set of its name starts with no sheet.
    make_set(folder, "fox")
    assert sheets.of_set(out, "fox") == []


def test_renaming_a_set_leaves_a_dotted_namesake_and_its_started_sheets_in_place(tmp_path):
    folder = tmp_path / "game"
    out = _game(folder)

    set_admin.rename(folder, out, "fox", "wolf")

    assert (out / "sheets" / "wolf.tres").is_file() and (out / "anims" / "wolf.walk.gif").is_file()
    assert (out / "anims" / "fox.2.walk.gif").is_file() and (
        out / "sheets" / "forest.png"
    ).is_file()
    assert json.loads((out / "sheets" / sheets.OWNERS).read_text(encoding="utf-8")) == {
        "forest": "wolf"
    }


def test_a_set_with_only_a_started_sheet_counts_as_built_for_a_prune(tmp_path):
    folder = tmp_path / "game"
    make_set(folder, "walk")
    out = folder / "out"
    for held in ("sheets/forest.png", "sheets/forest.json", "picked/walk/frame_000.png"):
        _file(out / held)
    sheets.record_owner(out, "forest", "walk")
    target = prune.Target(folder=folder, output_root=out, sets=frameset.list_sets(folder))

    (found,) = prune.scan(target)["built-versions"]

    assert found.set == "walk"


@pytest.mark.parametrize("held", ["out/sheets/forest.png", "frames/fox"])
def test_a_set_with_a_file_open_elsewhere_is_removed_whole_or_not_at_all(
    tmp_path, monkeypatch, held
):
    folder = tmp_path / "game"
    out = _game(folder)
    before = {f.relative_to(folder) for f in folder.rglob("*")}
    rename = os.rename

    def refused(source, target):
        if Path(source) == folder / held:
            raise PermissionError(13, "open in another program", str(source))
        return rename(source, target)

    with monkeypatch.context() as open_elsewhere:
        open_elsewhere.setattr(os, "rename", refused)
        with pytest.raises(PermissionError):
            set_admin.remove(folder, out, "fox")

    assert {f.relative_to(folder) for f in folder.rglob("*")} == before
    assert sheets.owners(out) == {"forest": "fox"}

    set_admin.remove(folder, out, "fox")
    assert set_admin.set_names(folder) == {"fox.2"}
    assert _names(list((out / "sheets").glob("*.png"))) == ["fox.2.png"]
    assert not list(out.glob(".removing*"))
