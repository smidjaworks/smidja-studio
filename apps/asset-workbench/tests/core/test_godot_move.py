"""A game made before moved into a Godot project (ADR 0006): its work into smidja/, its entry and
the paths its catalog keeps following, refused while it works or where a game already is."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from catalog.test_catalog_routes import _walker_set, enemy
from conftest import get_json, post_json
from export.test_godot_sync import _godot, _open

from asset_workbench.busy import Busy
from asset_workbench.services import godot_move
from asset_workbench.services.registry import Registry


def _plain_game(wb, tmp_path):
    """Knight, a game of its own folder, with a set and an animation linked to it."""
    folder = tmp_path / "knight"
    folder.mkdir()
    entry, _ = _open(wb, folder)
    _walker_set(SimpleNamespace(base=wb.base), tmp_path, [40, 40], name="idle-set")
    _, character, t = enemy(wb, directions=1)
    post_json(
        wb.base,
        "/catalog/animations/save",
        {
            "character_id": character,
            "anim_type_id": t["idle"],
            "source": {"kind": "frameset", "ref": "idle-set", "project": str(folder)},
        },
    )
    return entry, folder


def test_a_game_moves_into_a_godot_project_and_its_links_follow(bare_workbench, tmp_path):
    entry, old = _plain_game(bare_workbench, tmp_path)
    project = _godot(tmp_path, "knight-quest")

    _, plan = post_json(
        bare_workbench.base,
        "/projects/godot/move/plan",
        {"id": entry["id"], "folder": str(project)},
    )
    status, moved = post_json(
        bare_workbench.base, "/projects/godot/move", {"id": entry["id"], "folder": str(project)}
    )
    _, state = post_json(bare_workbench.base, "/projects/open", {"id": entry["id"]})

    work = project / "smidja"
    assert plan["name"] == "Knight Quest" and plan["work"] == str(work)
    assert {m["name"] for m in plan["moves"]} >= {"frames", ".asset-workbench"}
    assert all(m["bytes"] > 0 for m in plan["moves"]) and plan["bytes"] > 0
    assert status == 200, moved
    assert moved["path"] == str(project) and moved["work_root"] == str(work)
    assert moved["godot"] is True and moved["output_root"] == str(work / "out")
    assert not (old / "frames").exists() and not (old / ".asset-workbench").exists()
    assert (work / ".gdignore").is_file() and (work / "frames" / "idle-set").is_dir()
    assert state["godot"] is True and "idle-set" in {s["name"] for s in state["build"]["sets"]}
    source = get_json(bare_workbench.base, "/catalog.json")["animations"][0]["source"]
    assert source["project"] == str(work) and source["ok"] is True


def test_a_move_is_refused_into_a_folder_that_is_no_project_or_holds_a_game(
    bare_workbench, tmp_path
):
    entry, old = _plain_game(bare_workbench, tmp_path)
    taken = _godot(tmp_path, "taken")
    (taken / "smidja" / ".asset-workbench").mkdir(parents=True)

    for folder, code in ((old, "export.not_engine_project"), (taken, "godot.work_taken")):
        status, refused = post_json(
            bare_workbench.base, "/projects/godot/move", {"id": entry["id"], "folder": str(folder)}
        )
        assert refused["code"] == code and status in (400, 409)
    assert (old / ".asset-workbench").is_dir()


def test_a_godot_game_is_not_moved_again(bare_workbench, tmp_path):
    project = _godot(tmp_path)
    entry, _ = _open(bare_workbench, project)
    other = _godot(tmp_path, "other")

    status, refused = post_json(
        bare_workbench.base, "/projects/godot/move", {"id": entry["id"], "folder": str(other)}
    )

    assert status == 400 and refused["code"] == "godot.already_in_project"


def test_a_game_at_work_is_not_moved(tmp_path, monkeypatch):
    monkeypatch.setenv("ASSET_WORKBENCH_HOME", str(tmp_path / "home"))
    registry = Registry(tmp_path / "projects.json")
    folder = tmp_path / "knight"
    folder.mkdir()
    entry = registry.add(folder)
    studio = registry.open(entry["id"])
    monkeypatch.setattr(studio, "busy", lambda: "a render is running")
    project = _godot(tmp_path, "knight-quest")

    with pytest.raises(Busy):
        godot_move.move(registry, entry["id"], str(project))
    assert registry.entry(entry["id"])["path"] == str(folder.resolve())
    studio.close()


def test_a_path_is_renamed_only_where_it_is_the_work_folder():
    rename = godot_move.renamer(Path("/games/knight"), Path("/games/kq/smidja"))

    assert rename('{"project": "/games/knight"}') == '{"project": "/games/kq/smidja"}'
    assert rename("/games/knight/frames/idle") == "/games/kq/smidja/frames/idle"
    assert rename("/games/knight-2/frames") == "/games/knight-2/frames"
