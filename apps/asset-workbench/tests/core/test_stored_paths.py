"""Paths as the files keep them (``stored_paths``): relative inside a root, else absolute with
forward slashes; a path made on another system read as that path, never joined under a folder.
Every test holds on any system."""

from __future__ import annotations

import json
from pathlib import Path, PurePosixPath, PureWindowsPath

import pytest
from conftest import make_folder

from asset_workbench import frameset, projects, sources
from asset_workbench.catalog.db import FrameSet
from asset_workbench.catalog.repository.framesets import folder_path, relative_folder
from asset_workbench.features.core.summary import preview_files
from asset_workbench.projectdir import state_file
from asset_workbench.stored_paths import (
    from_stored,
    is_absolute_anywhere,
    is_foreign_absolute,
    to_stored,
)


def _forward(path: Path) -> str:
    return str(path).replace("\\", "/")


# ---- the helper ------------------------------------------------------------------------------


def test_a_path_inside_a_root_is_kept_relative_with_forward_slashes(tmp_path):
    assert to_stored(tmp_path / "renders" / "run-1" / "a.png", tmp_path) == "renders/run-1/a.png"
    assert to_stored(tmp_path, tmp_path) == "."


def test_the_first_root_a_path_is_inside_is_the_one_kept_from(tmp_path):
    game, footage = tmp_path / "game", tmp_path / "footage"
    assert to_stored(footage / "f.png", game, footage) == "f.png"
    assert to_stored(footage / "f.png", None, footage) == "f.png"


def test_a_path_outside_every_root_is_kept_absolute_with_forward_slashes(tmp_path):
    kept = to_stored(tmp_path / "elsewhere" / "x.png", tmp_path / "game")
    assert kept == (tmp_path / "elsewhere" / "x.png").as_posix()
    assert "\\" not in kept
    assert to_stored("C:\\games\\hero\\x.png") == "C:/games/hero/x.png"


@pytest.mark.parametrize(
    "text",
    ["C:/games/x.png", "C:\\games\\x.png", "\\\\server\\share\\x.png", "/home/me/x.png"],
)
def test_a_drive_unc_or_posix_path_is_absolute_on_every_system(tmp_path, text):
    assert is_absolute_anywhere(text)
    read = from_stored(text, tmp_path)
    assert tmp_path not in read.parents  # never joined under the root
    assert _forward(read).endswith("x.png")


def test_a_relative_path_is_read_under_the_root_whichever_separator_it_has(tmp_path):
    assert from_stored("renders/a.png", tmp_path) == tmp_path / "renders" / "a.png"
    assert from_stored("renders\\a.png", tmp_path) == tmp_path / "renders" / "a.png"
    assert from_stored("renders/a.png", None, tmp_path) == tmp_path / "renders" / "a.png"
    assert from_stored("renders/a.png") == Path("renders/a.png")


def test_a_kept_path_reads_back_as_it_was(tmp_path):
    for path in (tmp_path / "game" / "a.png", tmp_path / "other" / "b.png"):
        assert from_stored(to_stored(path, tmp_path / "game"), tmp_path / "game") == path


def test_a_path_of_another_system_says_so():
    assert is_foreign_absolute("C:/games/x.png", PurePosixPath)
    assert is_foreign_absolute("C:\\games\\x.png", PurePosixPath)
    assert is_foreign_absolute("\\\\server\\share\\x.png", PurePosixPath)
    assert is_foreign_absolute("/home/me/x.png", PureWindowsPath)
    assert not is_foreign_absolute("C:/games/x.png", PureWindowsPath)
    assert not is_foreign_absolute("/home/me/x.png", PurePosixPath)
    assert not is_foreign_absolute("renders/x.png", PurePosixPath)
    assert not is_foreign_absolute("renders/x.png", PureWindowsPath)


# ---- where they are kept ---------------------------------------------------------------------


def _sources_json(game: Path) -> list[dict]:
    return json.loads(state_file(game, "sources.json").read_text(encoding="utf-8"))


def test_footage_inside_the_game_is_kept_relative_and_outside_absolute_with_forward_slashes(
    tmp_path,
):
    game = tmp_path / "game"
    inside, outside = game / "footage", tmp_path / "walk"
    inside.mkdir(parents=True)
    outside.mkdir()

    sources.add(game, inside)
    sources.add(game, outside)

    kept = _sources_json(game)
    assert [(r["path"], r["output_root"]) for r in kept[:1]] == [("footage", "footage/out")]
    assert kept[1]["path"] == outside.resolve().as_posix()
    assert not any("\\" in r["path"] + r["output_root"] for r in kept)
    assert [Path(r["path"]) for r in sources.load(game)] == [inside.resolve(), outside.resolve()]


def test_footage_kept_before_natively_still_reads_and_one_of_another_system_stays_missing(tmp_path):
    game, walk = tmp_path / "game", tmp_path / "walk"
    walk.mkdir()
    state_file(game, "sources.json").parent.mkdir(parents=True)
    rows = [{"id": "a", "label": "walk", "path": str(walk)}, {"id": "b", "path": "C:\\gm\\run"}]
    state_file(game, "sources.json").write_text(json.dumps(rows), encoding="utf-8")

    first, second = sources.load(game)

    assert Path(first["path"]) == walk
    assert Path(first["output_root"]) == walk / "out"
    assert _forward(Path(second["path"])) == "C:/gm/run"


def test_the_games_list_keeps_its_folder_absolute_and_its_output_root_relative(tmp_path):
    folder = tmp_path / "game"
    folder.mkdir()
    listing = tmp_path / "projects.json"

    projects.save([projects.make_entry(folder)], listing)

    (kept,) = json.loads(listing.read_text(encoding="utf-8"))
    assert kept["path"] == folder.resolve().as_posix()
    assert kept["output_root"] == "out"
    (read,) = projects.load(listing)
    assert Path(read["path"]) == folder.resolve()
    assert Path(read["output_root"]) == folder.resolve() / "out"


def test_a_games_list_written_before_still_reads(tmp_path):
    folder = tmp_path / "game"
    listing = tmp_path / "projects.json"
    old = {"id": "x", "path": str(folder), "output_root": str(folder / "out")}
    listing.write_text(json.dumps([old]), encoding="utf-8")

    (read,) = projects.load(listing)

    assert Path(read["path"]) == folder
    assert Path(read["output_root"]) == folder / "out"


def test_a_footage_set_row_outside_the_game_is_absolute_with_forward_slashes(tmp_path):
    game, walk = tmp_path / "game", tmp_path / "walk"
    assert relative_folder(game / "frames" / "Fox", game) == "frames/Fox"
    assert relative_folder(walk, game) == walk.resolve().as_posix()
    row = FrameSet(name="walk", folder="C:\\games\\walk")
    assert game not in folder_path(row, game).parents


def test_a_render_index_entry_of_another_system_is_missing_not_joined(tmp_path):
    folder = tmp_path / "game"
    (folder / "renders").mkdir(parents=True)
    (folder / "renders" / "a.png").write_bytes(b"x")
    index = state_file(folder, "images.json")
    index.parent.mkdir(parents=True, exist_ok=True)
    entries = [{"file": "renders/a.png"}, {"file": "C:\\games\\hero\\renders\\a.png"}]
    index.write_text(json.dumps(entries), encoding="utf-8")

    assert preview_files(folder) == [folder / "renders" / "a.png"]


def test_a_sets_source_folder_is_kept_from_the_game_or_absolute_with_forward_slashes(tmp_path):
    from asset_workbench.studio import Studio

    game = tmp_path / "project"
    studio = Studio(game)
    make_folder(game / "incoming", ["f_1.png"])
    make_folder(tmp_path / "pics", ["f_1.png"])

    studio.import_folder(str(game / "incoming"), "inside")
    studio.import_folder(str(tmp_path / "pics"), "outside")

    assert frameset.read_set(game, "inside")["source"]["path"] == "incoming"
    outside = frameset.read_set(game, "outside")["source"]["path"]
    assert outside == (tmp_path / "pics").resolve().as_posix()
