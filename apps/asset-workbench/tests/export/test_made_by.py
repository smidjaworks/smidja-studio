"""What made an exported file: by its path, by the file itself, and on each row of a sync's plan
(exports/made_by.py)."""

from __future__ import annotations

import base64
import shutil
from urllib.parse import quote

from conftest import get_json, post_json
from stand_in_voice import speaking

from asset_workbench.features.catalog.catalog_service import SoundsRead
from asset_workbench.features.catalog.exports import godot_sync, marks
from asset_workbench.features.catalog.exports.made_by import Names
from export.test_godot_sync import _approved_idle, _godot, _open, _rows
from export.test_sound_export import _used_door


def _synced(wb, tmp_path):
    folder = _godot(tmp_path)
    _open(wb, folder)
    _approved_idle(wb, tmp_path, folder / "smidja")
    status, done = post_json(wb.base, "/catalog/export/godot", {})
    assert status == 200, done
    return folder, done


def _asked(wb, path):
    return get_json(wb.base, "/catalog/made-by.json?path=" + quote(str(path)))


def _refused(wb, path):
    # get_json raises on a refusal; post_json's reader answers the status.
    import urllib.error

    try:
        _asked(wb, path)
    except urllib.error.HTTPError as error:
        return error.code
    return 200


def test_each_synced_file_names_its_slot_and_the_manifest_names_none(bare_workbench, tmp_path):
    _, done = _synced(bare_workbench, tmp_path)
    rows = _rows(done)

    character = get_json(bare_workbench.base, "/catalog.json")["characters"][0]
    for ending in ("png", "json", "tres"):
        hit = rows[f"res://art/moss_imp/idle.{ending}"]["made_by"]
        assert (hit["kind"], hit["id"]) == ("character", character["id"])
        assert hit["label"].lower() == "moss imp · idle" and hit["detail"] == "animation · approved"
    assert rows["res://art/assets.json"]["made_by"] is None


def test_a_file_is_found_by_its_path_moved_or_saved_without_its_ids(bare_workbench, tmp_path):
    folder, _ = _synced(bare_workbench, tmp_path)
    art = folder / "art/moss_imp"

    here = _asked(bare_workbench, "res://art/moss_imp/idle.png")
    assert here["path"] == "res://art/moss_imp/idle.png"
    assert [hit["kind"] for hit in here["hits"]] == ["character", "frameset"]
    assert here["hits"][1]["label"] == "idle-set"
    assert _asked(bare_workbench, art / "idle.png") == here

    (folder / "elsewhere").mkdir()
    shutil.move(art / "idle.tres", folder / "elsewhere/renamed.tres")
    assert _asked(bare_workbench, "res://elsewhere/renamed.tres")["hits"] == here["hits"]

    # A program that dropped the ids: the path the sync wrote it at still says it.
    (art / "idle.png").write_bytes(b"not a picture any more")
    assert marks.read(art / "idle.png") == {}
    assert _asked(bare_workbench, "res://art/moss_imp/idle.png")["hits"] == here["hits"]


def test_a_file_that_says_nothing_has_no_hits_and_a_path_outside_is_no_file(
    bare_workbench, tmp_path
):
    folder, _ = _synced(bare_workbench, tmp_path)
    (folder / "mine.tres").write_text("[resource]\n", encoding="utf-8")
    (tmp_path / "secret.json").write_text("{}", encoding="utf-8")

    assert _asked(bare_workbench, "res://mine.tres")["hits"] == []
    for bad in ("res://gone.png", "res://../secret.json", "art/idle.png", "//host/share/a.png"):
        assert _refused(bare_workbench, bad) == 404, bad


def test_a_file_handed_in_is_found_by_its_ids_and_another_kind_is_refused(bare_workbench, tmp_path):
    folder, _ = _synced(bare_workbench, tmp_path)

    def hand(name, data):
        return post_json(
            bare_workbench.base,
            "/catalog/made-by",
            {"name": name, "data": base64.b64encode(data).decode()},
        )

    for name in ("idle.png", "idle.tres", "idle.json"):
        status, found = hand(name, (folder / "art/moss_imp" / name).read_bytes())
        assert status == 200, (name, found)
        assert found["hits"][0]["label"].lower() == "moss imp · idle", name
    status, refused = hand("notes.txt", b"hello")
    assert status == 400 and refused["code"] == "made_by.not_a_game_file"


def test_a_file_of_another_game_answers_that_game(bare_workbench, tmp_path):
    folder, _ = _synced(bare_workbench, tmp_path)
    other = _godot(tmp_path, "forest-run")
    _open(bare_workbench, other)
    shutil.copy(folder / "art/moss_imp/idle.png", other / "crate.png")

    (hit,) = _asked(bare_workbench, "res://crate.png")["hits"]
    assert hit["kind"] == "project" and hit["label"] == "knight-quest"


def test_a_sync_writes_the_sounds_unless_the_game_says_no_and_each_file_is_found(
    bare_workbench, tmp_path, monkeypatch
):
    speaking(monkeypatch)
    folder = _godot(tmp_path)
    _open(bare_workbench, folder)
    _used_door(bare_workbench)
    plan = "/catalog/export/godot/plan"
    info = "/catalog/export/godot.json"
    assert get_json(bare_workbench.base, info)["sounds"] is True

    def keep(**options) -> None:
        """What the export dialog and the Godot tab remember."""
        post_json(bare_workbench.base, "/preferences", {"values": {"export.game": options}})

    keep(sounds=False)
    assert get_json(bare_workbench.base, info)["sounds"] is False
    assert post_json(bare_workbench.base, plan, {})[1]["rows"] == []
    keep(which="approved")
    _, done = post_json(bare_workbench.base, "/catalog/export/godot", {})
    creak = "res://art/sounds/game/door_creak"
    rows = _rows(done)
    assert {path: row["what"] for path, row in rows.items()} == {
        "res://art/sounds.json": "manifest",
        f"{creak}.tres": "sound",
        f"{creak}_1.wav": "take",
    }
    text = (folder / "art/sounds/game/door_creak.tres").read_text(encoding="utf-8")
    assert f'path="{creak}_1.wav"' in text

    hit = rows[f"{creak}.tres"]["made_by"]
    assert (hit["kind"], hit["label"]) == ("library", "door creak")
    assert rows[f"{creak}_1.wav"]["made_by"] == hit
    # The take cannot say it itself: the path the sync wrote it at does.
    assert _asked(bare_workbench, f"{creak}_1.wav")["hits"][0] == hit
    _, again = post_json(bare_workbench.base, plan, {})
    assert again["counts"] == {"new": 0, "update": 0, "unchanged": 3, "changed": 0}


def test_a_line_held_back_says_its_words_and_who_says_them():
    row = {
        "id": "voices/dialogs/gate/d1",
        "state": "recorded before a change",
        "said": {"state": "stale", "params": {}},
        "owner": "Fox · Fire",
        "words": "Only me.",
        "dialog": "At the gate",
    }
    held = godot_sync.held_sound(row)
    assert (held["words"], held["speaker"], held["dialog"]) == (
        "Only me.",
        "Fox · Fire",
        "At the gate",
    )
    creak = {k: v for k, v in row.items() if k not in ("words", "dialog")}
    assert not {"words", "speaker", "dialog"} & set(godot_sync.held_sound(creak))


def _names(lines=()) -> Names:
    snapshot = {
        "characters": [{"id": "fox", "name": "Fox"}],
        "anim_types": [{"id": "t-jump", "name": "jump"}],
    }
    return Names(snapshot, lambda _id: None, None, lambda: SoundsRead([], [], list(lines)))


def test_a_sound_and_a_line_are_their_characters():
    line = {"id": "l1", "name": "greet", "dialog": ""}
    said = {"id": "d1", "name": "", "dialog": "At the gate"}
    names = _names([line, said])
    own = {"game": "a1b2", "character": "fox"}
    jump = names.main({**own, "kind": "sound", "action": "t-jump"})
    assert (jump["kind"], jump["id"], jump["label"]) == ("character", "fox", "Fox · jump")
    greet = names.main({**own, "kind": "line", "line": "l1"})
    assert (greet["label"], greet["detail"]) == ("Fox · greet", "spoken line")
    assert names.main({**own, "kind": "line", "line": "d1"})["label"] == "Fox · At the gate"
    # A line taken out since is still the character's; one gone with its sound is nothing's.
    assert names.main({**own, "kind": "line", "line": "x"})["label"] == "Fox"
    assert names.main({"game": "a1b2", "kind": "sound", "sound": "gone"}) is None
