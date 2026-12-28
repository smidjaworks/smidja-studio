"""A game made before moved into a Godot project (ADR 0006): its work into smidja/, its entry and
the paths its catalog keeps following, refused while it works or where a game already is."""

from __future__ import annotations

import threading
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest
from catalog.test_catalog_routes import _walker_set, enemy
from conftest import get_json, open_game, post_json
from export.test_godot_sync import _godot, _open

from asset_workbench import game_keys, lineage, projects
from asset_workbench.busy import Busy
from asset_workbench.events import EventLog
from asset_workbench.services import carried, godot_move
from asset_workbench.services.catalog_database import for_project
from asset_workbench.services.registry import Registry
from sprite_workbench.web.errors import Conflict
from workbench_events import Removed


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
    _, state = open_game(bare_workbench, entry["id"])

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


@pytest.fixture
def registry(tmp_path, monkeypatch):
    monkeypatch.setenv("ASSET_WORKBENCH_HOME", str(tmp_path / "home"))
    made = Registry(tmp_path / "projects.json")
    monkeypatch.setattr(lineage, "_known", made.games)
    return made


def _knight(registry: Registry, tmp_path: Path) -> tuple[str, Path]:
    """A listed game with a file in each folder that moves, its state, its catalog and the home's
    log all naming its folder."""
    folder = (tmp_path / "knight").resolve()
    for name in (
        "renders",
        "frames",
        "out",
        "references",
        "voices",
        "sound-takes",
        ".asset-workbench",
    ):
        (folder / name).mkdir(parents=True)
        (folder / name / "kept.json").write_text(f'"{(folder / name).as_posix()}"', "utf-8")
    with for_project(folder).writing():
        pass
    EventLog(folder).record(Removed(set="walk", frames=2))
    return registry.add(folder)["id"], folder


def _held(folder: Path) -> dict[str, str]:
    return {
        f.relative_to(folder).as_posix(): f.read_text("utf-8") for f in folder.rglob("kept.json")
    }


def _refused_at(monkeypatch, step: str) -> None:
    """The move fails at ``step``: a folder that cannot be moved, the home's paths, or the list."""
    if step == "out":
        whole = carried._carry

        def carry(source: Path, target: Path) -> bool:
            if source.name == "out":
                raise PermissionError(13, "open in another program", str(source))
            return whole(source, target)

        monkeypatch.setattr(carried, "_carry", carry)
        return

    def refuse(*_args):
        raise PermissionError(13, "open in another program")

    if step == "list":
        monkeypatch.setattr(projects, "save", refuse)
    else:
        rewrite, asked = godot_move.rewrite_catalog, []

        def once(db, rename):
            asked.append(db)
            return refuse() if len(asked) == 2 else rewrite(db, rename)

        monkeypatch.setattr(godot_move, "rewrite_catalog", once)


@pytest.mark.parametrize("step", ["out", "home", "list"])
def test_a_move_that_fails_leaves_the_game_where_it_was_and_can_be_asked_again(
    registry, tmp_path, monkeypatch, step
):
    game, old = _knight(registry, tmp_path)
    project = _godot(tmp_path, "knight-quest")
    before = _held(old)

    with monkeypatch.context() as broken:
        _refused_at(broken, step)
        with pytest.raises(PermissionError):
            godot_move.move(registry, game, str(project))

    assert _held(old) == before
    assert not list((project / "smidja").rglob("kept.json"))
    assert registry.entry(game)["path"] == str(old)
    assert len(EventLog(old).recent()) == 1
    assert registry.busy() is None

    godot_move.move(registry, game, str(project))
    work = project / "smidja"
    assert set(_held(work)) == set(before) and not _held(old)
    assert (work / "out").as_posix() in _held(work)["out/kept.json"]
    assert len(EventLog(work).recent()) == 1


def test_a_game_being_moved_is_refused_and_the_others_are_served(registry, tmp_path):
    game, _ = _knight(registry, tmp_path)
    (tmp_path / "fox").mkdir()
    fox = registry.add(tmp_path / "fox")["id"]
    said = {}

    def moving():
        # Asked from another thread, as a request is: this one may hold what it likes.
        def ask():
            said["fox"] = registry.reach(fox)
            said["busy"] = registry.busy()
            try:
                registry.reach(game)
            except Conflict as refused:
                said["code"] = refused.code

        asked = threading.Thread(target=ask, daemon=True)
        asked.start()
        asked.join(5)
        return nullcontext()

    registry.relocate(game, {"label": "Sir Knight"}, moving)

    assert said["fox"].folder.name == "fox"
    assert (said["busy"], said["code"]) == ("a game is being moved", "project.moving")
    assert registry.reach(game) and registry.entry(game)["label"] == "Sir Knight"


def test_a_write_that_asks_a_games_key_does_not_lock_up_with_a_move(registry, tmp_path):
    game, old = _knight(registry, tmp_path)
    writing, moving = threading.Event(), threading.Event()

    def write():
        with for_project(old).writing():
            writing.set()
            moving.wait(5)
            game_keys.key_of(tmp_path)

    def move():
        writing.wait(5)
        moving.set()
        registry.relocate(game, {}, nullcontext)

    threads = [threading.Thread(target=run, daemon=True) for run in (write, move)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(10)

    assert not any(thread.is_alive() for thread in threads)
