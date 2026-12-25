"""A game folder: each file planned before it is written, and what was edited there kept."""

from __future__ import annotations

import json

import pytest

from workbench_export import FileSet, GameFolder, Held


def _files(**overrides):
    files = {"levels/cave/cave.tscn": b"scene", "levels/cave/tiles/rock.png": b"rock"}
    files.update(overrides)
    return FileSet(
        files=files, held=[Held("ghost", "its slot is gone")], primary="levels/cave/cave.tscn"
    )


def _states(plan):
    return {r["path"]: r["state"] for r in plan["rows"]}


def test_a_first_write_is_all_new_then_all_unchanged(tmp_path):
    target = GameFolder(tmp_path, ledger="levels/cave/.workbench.json")
    plan = target.plan(_files())
    assert [r["path"] for r in plan["rows"]] == [
        "levels/cave/cave.tscn",
        "levels/cave/tiles/rock.png",
    ]
    assert plan["counts"] == {"new": 2, "update": 0, "unchanged": 0, "changed": 0}
    assert (
        plan["held"] == [{"name": "ghost", "why": "its slot is gone"}]
        and not (tmp_path / "levels").exists()
    )

    done = target.write(_files())
    assert done["stopped"] is False and sorted(done["written"]) == [
        "levels/cave/cave.tscn",
        "levels/cave/tiles/rock.png",
    ]
    assert (tmp_path / "levels/cave/cave.tscn").read_bytes() == b"scene"
    ledger = json.loads((tmp_path / "levels/cave/.workbench.json").read_text(encoding="utf-8"))
    assert set(ledger["files"]) == set(done["written"])

    again = target.write(_files())
    assert again["written"] == [] and again["counts"]["unchanged"] == 2


def test_what_was_written_last_is_an_update_and_what_was_edited_is_changed(tmp_path):
    target = GameFolder(tmp_path)
    target.write(_files())
    (tmp_path / "levels/cave/cave.tscn").write_bytes(b"scene + a node added in Godot")
    plan = target.plan(_files(**{"levels/cave/tiles/rock.png": b"rock 2"}))
    assert _states(plan) == {
        "levels/cave/cave.tscn": "changed",
        "levels/cave/tiles/rock.png": "update",
    }
    assert all(r["recorded"] for r in plan["rows"])


def test_ask_stops_keep_leaves_the_edit_and_replace_writes_over_it(tmp_path):
    target = GameFolder(tmp_path)
    target.write(_files())
    scene = tmp_path / "levels/cave/cave.tscn"
    scene.write_bytes(b"edited")
    newer = _files(**{"levels/cave/cave.tscn": b"scene 2", "levels/cave/tiles/rock.png": b"rock 2"})

    asked = target.write(newer)
    assert asked["stopped"] is True and asked["written"] == [] and scene.read_bytes() == b"edited"
    kept = target.write(newer, "keep")
    assert kept["written"] == ["levels/cave/tiles/rock.png"] and scene.read_bytes() == b"edited"
    # Kept, the edit stays changed: the ledger still holds what the workbench wrote.
    assert _states(target.plan(newer))["levels/cave/cave.tscn"] == "changed"
    replaced = target.write(newer, "replace")
    assert replaced["written"] == ["levels/cave/cave.tscn"] and scene.read_bytes() == b"scene 2"


def test_a_file_the_workbench_never_wrote_is_changed_and_not_recorded(tmp_path):
    (tmp_path / "hero.png").write_bytes(b"made by hand")
    row = GameFolder(tmp_path).plan(FileSet(files={"hero.png": b"packed"}))["rows"][0]
    assert row["state"] == "changed" and row["recorded"] is False


def test_the_same_bytes_already_there_are_unchanged_and_recorded_on_write(tmp_path):
    (tmp_path / "hero.png").write_bytes(b"packed")
    target = GameFolder(tmp_path)
    assert target.write(FileSet(files={"hero.png": b"packed"}))["written"] == []
    assert "hero.png" in target.recorded()


def test_planned_without_the_new_bytes_a_file_there_is_an_update_or_changed(tmp_path):
    target = GameFolder(tmp_path)
    target.write(FileSet(files={"a.png": b"a", "b.png": b"b"}))
    (tmp_path / "b.png").write_bytes(b"edited")
    plan = target.plan(FileSet(files={"a.png": b"", "b.png": b"", "c.png": b""}), compare=False)
    assert _states(plan) == {"a.png": "update", "b.png": "changed", "c.png": "new"}
    assert {r["size"] for r in plan["rows"]} == {None}


def test_a_file_to_copy_is_read_from_disk(tmp_path):
    source = tmp_path / "source.png"
    source.write_bytes(b"picture")
    game = tmp_path / "game"
    game.mkdir()
    done = GameFolder(game).write(FileSet(files={"art/source.png": source}))
    assert done["rows"][0]["size"] == 7 and (game / "art/source.png").read_bytes() == b"picture"


def test_a_path_that_climbs_out_is_held_back_never_written(tmp_path):
    game = tmp_path / "game"
    game.mkdir()
    done = GameFolder(game).write(FileSet(files={"../escape.png": b"x", "ok.png": b"y"}))
    assert (
        done["written"] == ["ok.png"]
        and {"name": "../escape.png", "why": "outside the folder"} in done["held"]
    )
    assert not (tmp_path / "escape.png").exists()


def test_a_ledger_from_before_is_read_and_an_unreadable_one_is_empty(tmp_path):
    (tmp_path / "a.png").write_bytes(b"a")
    ledger = tmp_path / ".workbench.json"
    # The level export's ledger as it has been written into games since it was built.
    ledger.write_text(
        json.dumps(
            {"files": {"a.png": "ca978112ca1bbdcafac231b39a23dc4da786eff8147c4e72b9807785afee48bb"}}
        ),
        encoding="utf-8",
    )
    assert GameFolder(tmp_path).plan(FileSet(files={"a.png": b"b"}))["rows"][0]["state"] == "update"
    ledger.write_text("{not json", encoding="utf-8")
    assert GameFolder(tmp_path).recorded() == {}


def test_a_ledger_refused_for_now_stops_the_write_and_stays_as_it_was(tmp_path, monkeypatch):
    target = GameFolder(tmp_path)
    target.write(FileSet(files={"a.txt": b"a", "b.txt": b"b"}))
    before = target.ledger.read_bytes()

    def refuse(path):
        raise PermissionError(13, "held", str(path))

    monkeypatch.setattr("workbench_export.target.read_text_shared", refuse)
    with pytest.raises(PermissionError):
        target.write(FileSet(files={"c.txt": b"c"}))
    assert target.ledger.read_bytes() == before and not (tmp_path / "c.txt").exists()


def test_a_missing_folder_a_ledger_outside_and_an_unknown_choice_are_refused(tmp_path):
    with pytest.raises(ValueError, match="is not a folder"):
        GameFolder(tmp_path / "nowhere")
    with pytest.raises(ValueError, match="outside"):
        GameFolder(tmp_path, ledger="../.workbench.json")
    with pytest.raises(ValueError, match="conflicts is one of ask, keep, replace"):
        GameFolder(tmp_path).write(FileSet(), "maybe")


def test_a_write_that_fails_halfway_still_records_what_it_wrote(tmp_path):
    target = GameFolder(tmp_path, ledger="levels/cave/.workbench.json")
    # A folder where the second file goes: that file cannot be written.
    (tmp_path / "levels/cave/tiles/rock.png").mkdir(parents=True)

    with pytest.raises(OSError):
        target.write(_files())

    assert (tmp_path / "levels/cave/cave.tscn").read_bytes() == b"scene"
    assert list(target.recorded()) == ["levels/cave/cave.tscn"]
    # Written again, the scene is the workbench's own: an update, never a file changed in the game.
    (tmp_path / "levels/cave/tiles/rock.png").rmdir()
    assert (
        _states(target.plan(_files(**{"levels/cave/cave.tscn": b"scene 2"})))[
            "levels/cave/cave.tscn"
        ]
        == "update"
    )
