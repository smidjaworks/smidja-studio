"""A game made elsewhere (canvas "A game made elsewhere", A): a listed game whose folder is not
found here is listed as missing, chosen again where it is now (the same game only), and every path
it kept under its old folder follows; a footage folder likewise."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from conftest import frames, get_json, post_json

from asset_workbench import game_ids, projects
from asset_workbench.projectdir import DIRNAME
from asset_workbench.services import game_relocate
from asset_workbench.services.godot_move import renamer
from asset_workbench.services.registry import Registry
from asset_workbench.stored_paths import is_foreign_absolute
from sprite_workbench.web.errors import Invalid


def _game(tmp_path: Path, name: str = "hero") -> Path:
    """A game's folder with its state folder and a file there naming a render by its full path."""
    folder = (tmp_path / "old" / name).resolve()
    (folder / DIRNAME).mkdir(parents=True)
    (folder / "renders").mkdir()
    _write(folder / DIRNAME / "notes.json", {"render": str(folder / "renders" / "a.png")})
    return folder


def _write(file: Path, value: object) -> None:
    file.write_text(json.dumps(value), encoding="utf-8")


def _read(file: Path) -> object:
    return json.loads(file.read_text(encoding="utf-8"))


@pytest.fixture
def registry(tmp_path, monkeypatch):
    monkeypatch.setenv("ASSET_WORKBENCH_HOME", str(tmp_path / "home"))
    return Registry(tmp_path / "projects.json")


def _moved(folder: Path, tmp_path: Path) -> Path:
    """``folder`` moved to another place, as a copy to another drive would leave it."""
    to = (tmp_path / "new" / folder.name).resolve()
    to.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(folder), str(to))
    return to


def test_a_listed_game_whose_folder_is_gone_is_listed_as_missing(registry, tmp_path):
    folder = _game(tmp_path)
    entry = registry.add(folder)

    assert registry.entry(entry["id"])["missing"] is False
    _moved(folder, tmp_path)
    assert registry.entry(entry["id"])["missing"] is True


def test_the_same_game_found_elsewhere_is_listed_there_and_its_paths_follow(registry, tmp_path):
    folder = _game(tmp_path)
    entry = registry.add(folder)
    game_ids.of(folder, entry["id"])
    new = _moved(folder, tmp_path)

    answer = game_relocate.relocate_game(registry, entry["id"], str(new))

    assert answer["checked"] == "id" and answer["moved"] == 1
    assert answer["sources_missing"] == 0 and answer["files_missing"] == 0
    listed = registry.entry(entry["id"])
    assert listed["path"] == str(new) and listed["missing"] is False
    assert listed["output_root"] == str(new / "out")
    assert _read(new / DIRNAME / "notes.json") == {"render": str(new / "renders" / "a.png")}


def test_a_folder_holding_another_game_or_none_is_refused(registry, tmp_path):
    folder = _game(tmp_path)
    entry = registry.add(folder)
    game_ids.of(folder, entry["id"])
    other = _game(tmp_path, "other")
    game_ids.of(other, "someoneelse")
    empty = tmp_path / "empty"
    empty.mkdir()

    for chosen, code in (
        (other, "project.not_that_game"),
        (empty, "project.not_a_game"),
        (tmp_path / "nowhere", "project.no_folder"),
    ):
        with pytest.raises(Invalid) as refused:
            game_relocate.relocate_game(registry, entry["id"], str(chosen))
        assert refused.value.code == code
    assert registry.entry(entry["id"])["path"] == str(folder)


def test_a_game_made_before_ids_is_taken_by_its_state_folder_and_keeps_an_id_after(
    registry, tmp_path
):
    folder = _game(tmp_path)
    entry = registry.add(folder)
    new = _moved(folder, tmp_path)
    assert game_ids.read(new) is None

    answer = game_relocate.relocate_game(registry, entry["id"], str(new))

    assert answer["checked"] == "looks"
    assert game_ids.read(new) == entry["id"]


def test_a_game_made_on_another_system_moves_every_way_its_paths_were_written(registry, tmp_path):
    old = next(p for p in ("C:/games/hero", "/home/me/hero") if is_foreign_absolute(p))
    back = old.replace("/", "\\")
    new = (tmp_path / "hero").resolve()
    (new / DIRNAME).mkdir(parents=True)
    _write(
        new / DIRNAME / "notes.json",
        {"a": old + "/renders/a.png", "b": back + "\\renders\\b.png", "c": old + "-2/x.png"},
    )
    projects.save([{**projects.make_entry(new), "path": old}], registry.projects_path)
    entry = registry.entries()[0]
    assert entry["missing"] is True

    answer = game_relocate.relocate_game(registry, entry["id"], str(new))

    assert answer["moved"] == 2 and answer["checked"] == "looks"
    notes = _read(new / DIRNAME / "notes.json")
    assert isinstance(notes, dict)
    assert Path(notes["a"].replace("\\", "/")) == new / "renders" / "a.png"
    assert Path(notes["b"].replace("\\", "/")) == new / "renders" / "b.png"
    assert notes["c"] == old + "-2/x.png"


def test_footage_kept_outside_and_not_found_here_is_counted(registry, tmp_path):
    folder = _game(tmp_path)
    gone = tmp_path / "clips" / "run"
    _write(
        folder / DIRNAME / "sources.json",
        [{"id": "s1", "label": "run", "path": gone.as_posix(), "output_root": ""}],
    )
    entry = registry.add(folder)
    new = _moved(folder, tmp_path)

    answer = game_relocate.relocate_game(registry, entry["id"], str(new))

    assert answer["sources_missing"] == 1


def test_a_path_is_renamed_once_where_the_new_folder_is_inside_the_old():
    rename = renamer(Path("/games/hero"), Path("/games/hero/smidja"))

    assert rename("/games/hero/frames").endswith("/games/hero/smidja/frames")
    assert rename.count == 1
    assert rename("/x/games/hero/frames") == "/x/games/hero/frames"


def test_the_projects_listing_says_which_games_are_missing(bare_workbench, tmp_path):
    folder = _game(tmp_path)
    _, entry = post_json(bare_workbench.base, "/projects/add", {"path": str(folder)})
    game_ids.of(folder, entry["id"])
    new = _moved(folder, tmp_path)

    listed = get_json(bare_workbench.base, "/projects.json")["entries"]
    status, moved = post_json(
        bare_workbench.base, "/projects/relocate", {"id": entry["id"], "folder": str(new)}
    )
    opened, _ = post_json(bare_workbench.base, "/projects/open", {"id": entry["id"]})

    assert [e["missing"] for e in listed if e["id"] == entry["id"]] == [True]
    assert status == 200, moved
    assert moved["entry"]["path"] == str(new) and moved["entry"]["missing"] is False
    assert moved["checked"] == "id" and moved["moved"] >= 1
    assert opened == 200


def test_relocating_into_another_game_is_refused_over_http(bare_workbench, tmp_path):
    folder = _game(tmp_path)
    _, entry = post_json(bare_workbench.base, "/projects/add", {"path": str(folder)})
    game_ids.of(folder, entry["id"])
    other = _game(tmp_path, "other")
    game_ids.of(other, "someoneelse")

    status, refused = post_json(
        bare_workbench.base, "/projects/relocate", {"id": entry["id"], "folder": str(other)}
    )

    assert status == 400 and refused["code"] == "project.not_that_game"


def test_a_footage_folder_not_found_is_listed_missing_and_read_from_its_new_place(
    workbench, tmp_path
):
    footage = frames(tmp_path / "clips" / "sleeping")
    _, added = post_json(workbench.base, "/sources/add", {"path": str(footage)})
    source = added["source"]
    _write(
        Path(workbench.project) / DIRNAME / "footage-notes.json",
        {"folder": str(footage.resolve() / "frame_000.png")},
    )
    new = (tmp_path / "elsewhere" / "sleeping").resolve()
    new.parent.mkdir()
    shutil.move(str(footage), str(new))

    listed = get_json(workbench.base, "/sources.json")["sources"]
    status, answer = post_json(
        workbench.base, "/sources/relocate", {"id": source["id"], "path": str(new)}
    )

    assert [s["missing"] for s in listed] == [True]
    assert status == 200, answer
    assert answer["source"]["path"] == str(new) and answer["moved"] >= 1
    assert [s["missing"] for s in answer["sources"]] == [False]
    assert answer["source"]["output_root"] == str(new / "out")
    notes = _read(Path(workbench.project) / DIRNAME / "footage-notes.json")
    assert notes == {"folder": str(new / "frame_000.png")}


def test_a_footage_folder_is_refused_a_folder_that_is_not_there_or_an_unknown_id(
    workbench, tmp_path
):
    footage = frames(tmp_path / "clips" / "sleeping")
    _, added = post_json(workbench.base, "/sources/add", {"path": str(footage)})

    nowhere = post_json(
        workbench.base,
        "/sources/relocate",
        {"id": added["source"]["id"], "path": str(tmp_path / "nowhere")},
    )
    unknown = post_json(workbench.base, "/sources/relocate", {"id": "nope", "path": str(footage)})

    assert nowhere[0] == 400 and nowhere[1]["code"] == "source.folder_missing"
    assert unknown[0] == 404 and unknown[1]["code"] == "source.missing"
