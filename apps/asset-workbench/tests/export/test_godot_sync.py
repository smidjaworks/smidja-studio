"""A game in a Godot project (ADR 0006): its work in smidja/, and sync writing the sheets and every
level into the project's art folder, planned first, a file changed in Godot kept."""

from __future__ import annotations

import http.client
import json
from types import SimpleNamespace
from urllib.parse import urlencode, urlsplit

from catalog.test_catalog_routes import _walker_set, enemy
from conftest import get_json, open_game, post_json

from asset_workbench.services import updates

PROJECT = """config_version=5

[application]

config/name="Knight Quest"
config/features=PackedStringArray("4.3", "Forward Plus")
"""


def _godot(tmp_path, name="knight-quest"):
    folder = tmp_path / name
    folder.mkdir()
    (folder / "project.godot").write_text(PROJECT, encoding="utf-8")
    return folder


def _open(wb, folder, **extra):
    status, entry = post_json(wb.base, "/projects/add", {"path": str(folder), **extra})
    assert status == 200, entry
    status, state = open_game(wb, entry["id"])
    assert status == 200, state
    return entry, state


def _approve(wb, work, character, kind, ref):
    """The character's animation of type ``kind``, linked to set ``ref`` of the game and approved."""
    status, saved = post_json(
        wb.base,
        "/catalog/animations/save",
        {
            "character_id": character,
            "anim_type_id": kind,
            "status": "approved",
            "source": {"kind": "frameset", "ref": ref, "project": str(work)},
        },
    )
    assert status == 200, saved


def _approved_idle(wb, tmp_path, work):
    """Moss Imp's idle, linked to an even set of the open game and approved."""
    _walker_set(SimpleNamespace(base=wb.base), tmp_path, [40, 40, 40], name="idle-set")
    _, character, t = enemy(wb, directions=1)
    _approve(wb, work, character, t["idle"], "idle-set")
    return character, t


def _approved_with_a_drifting_walk(wb, tmp_path, work):
    """Moss Imp's idle, and a walk and an attack each with one frame 50% taller: only the walk's
    type loops."""
    character, t = _approved_idle(wb, tmp_path, work)
    _walker_set(SimpleNamespace(base=wb.base), tmp_path, [40, 60, 40], name="walk-set")
    _approve(wb, work, character, t["walk"], "walk-set")
    _approve(wb, work, character, t["attack"], "walk-set")
    return character, t


def _rows(plan):
    return {r["path"]: r for r in plan["rows"]}


def test_a_godot_project_keeps_the_game_s_work_in_smidja_which_godot_skips(
    bare_workbench, tmp_path
):
    folder = _godot(tmp_path)

    entry, state = _open(bare_workbench, folder)

    work = folder / "smidja"
    assert entry["godot"] is True and entry["work_root"] == str(work)
    assert entry["output_root"] == str(work / "out") and entry["label"] == "knight-quest"
    assert state["folder"] == str(work) and state["game_folder"] == str(folder)
    assert state["godot"] is True and state["renders_dir"] == str(work / "renders")
    assert (work / ".gdignore").is_file()
    # Nothing is written beside project.godot but smidja/.
    assert sorted(p.name for p in folder.iterdir()) == ["project.godot", "smidja"]
    # Opened again, by its folder or by smidja/ itself, it is the same game.
    _, again = post_json(bare_workbench.base, "/projects/add", {"path": str(work)})
    assert again["id"] == entry["id"]


def test_the_open_dialog_reads_a_project_and_the_gitignore_lines_go_in_only_when_ticked(
    bare_workbench, tmp_path
):
    folder = _godot(tmp_path)
    (folder / ".gitignore").write_text(".godot/\nsmidja/out/", encoding="utf-8")
    plain = tmp_path / "plain"
    plain.mkdir()

    read = get_json(bare_workbench.base, f"/projects/godot.json?path={folder}")
    other = get_json(bare_workbench.base, f"/projects/godot.json?path={plain}")

    assert read == {
        "project": True,
        "folder": str(folder),
        "name": "Knight Quest",
        "version": "4.3",
        "work": str(folder / "smidja"),
        "worked": False,
        "gitignore": ["smidja/renders/", "smidja/frames/"],
    }
    assert other["project"] is False and other["name"] is None and other["worked"] is False
    # Any folder the workbench worked in says so, Godot or not: the open dialog and the system
    # window's open choose "as a game" by it.
    (plain / ".asset-workbench").mkdir()
    assert get_json(bare_workbench.base, f"/projects/godot.json?path={plain}")["worked"] is True
    _open(bare_workbench, folder, gitignore=True)
    assert (folder / ".gitignore").read_text(encoding="utf-8") == (
        ".godot/\nsmidja/out/\nsmidja/renders/\nsmidja/frames/\n"
    )
    (folder / "smidja" / ".asset-workbench").mkdir(exist_ok=True)
    assert get_json(bare_workbench.base, f"/projects/godot.json?path={folder}")["worked"] is True


def _link(wb, folder):
    return get_json(wb.root, "/projects/godot/link?" + urlencode({"folder": str(folder)}))


def test_the_addon_finds_its_project_s_game_by_the_folder_and_nothing_is_listed(
    bare_workbench, tmp_path
):
    folder = _godot(tmp_path, "knight & quest")

    before = _link(bare_workbench, folder)

    assert before == {
        "game": None,
        "label": None,
        "app_version": updates.current_version(),
        "contract": 1,
    }
    assert get_json(bare_workbench.root, "/projects.json")["entries"] == []
    assert [p.name for p in folder.iterdir()] == ["project.godot"]

    entry, _ = _open(bare_workbench, folder, label="Knight Quest")

    # As Godot writes its folder, with a slash at the end, and by the game's own work folder.
    for asked in (folder, f"{folder.as_posix()}/", folder / "smidja"):
        found = _link(bare_workbench, asked)
        assert (found["game"], found["label"]) == (entry["id"], "Knight Quest"), asked
    for other in (tmp_path, folder / "art", tmp_path / "gone", "", " "):
        assert _link(bare_workbench, other)["game"] is None, other


def _as_godot_sends(wb, method, path, body=b""):
    """The status and answer of a request with the headers Godot's HTTPRequest puts on it: the
    address as Host, no Origin and none of a browser's Sec-Fetch-*."""
    at = urlsplit(wb.root)
    connection = http.client.HTTPConnection("127.0.0.1", at.port, timeout=30)
    try:
        connection.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
        connection.putheader("Host", f"127.0.0.1:{at.port}")
        if body:
            connection.putheader("Content-Type", "application/json")
            connection.putheader("Content-Length", str(len(body)))
        connection.putheader("User-Agent", "GodotEngine/4.5.1.stable.official (Windows)")
        connection.putheader("Accept", "*/*")
        connection.endheaders(body or None)
        response = connection.getresponse()
        return response.status, json.loads(response.read())
    finally:
        connection.close()


def test_the_addon_s_requests_pass_the_local_only_guard(bare_workbench, tmp_path):
    folder = _godot(tmp_path)
    entry, _ = _open(bare_workbench, folder)
    query = urlencode({"folder": str(folder)})

    status, link = _as_godot_sends(bare_workbench, "GET", f"/projects/godot/link?{query}")
    assert status == 200 and link["game"] == entry["id"], link

    status, plan = _as_godot_sends(
        bare_workbench, "POST", f"/games/{entry['id']}/catalog/export/godot/plan", b"{}"
    )
    assert status == 200 and "rows" in plan, plan


def test_a_game_that_is_not_a_godot_project_is_refused_sync(workbench):
    for status, answer in (
        post_json(workbench.base, "/catalog/export/godot/plan", {}),
        post_json(workbench.base, "/catalog/export/godot", {}),
    ):
        assert status == 400 and answer["code"] == "export.not_engine_project"
    assert get_json(workbench.base, "/state.json")["godot"] is False


def test_sync_plans_then_writes_the_sheets_into_the_art_folder_by_res_path(
    bare_workbench, tmp_path
):
    folder = _godot(tmp_path)
    _open(bare_workbench, folder)
    _approved_idle(bare_workbench, tmp_path, folder / "smidja")

    info = get_json(bare_workbench.base, "/catalog/export/godot.json")
    _, plan = post_json(bare_workbench.base, "/catalog/export/godot/plan", {})

    assert info["name"] == "Knight Quest" and info["art_ref"] == "res://art/"
    assert info["work_ref"] == "res://smidja/" and info["synced"] is None
    assert {p: r["what"] for p, r in _rows(plan).items()} == {
        "res://art/assets.json": "manifest",
        "res://art/moss_imp/idle.json": "atlas",
        "res://art/moss_imp/idle.png": "sheet",
        "res://art/moss_imp/idle.tres": "SpriteFrames",
    }
    assert plan["counts"]["new"] == 4 and not (folder / "art").exists()  # the plan writes nothing

    status, done = post_json(bare_workbench.base, "/catalog/export/godot", {})

    assert status == 200, done
    assert len(done["written"]) == 4 and done["kept"] == [] and done["synced"]
    tres = (folder / "art" / "moss_imp" / "idle.tres").read_text(encoding="utf-8")
    assert 'path="res://art/moss_imp/idle.png"' in tres
    assert json.loads((folder / "art" / "assets.json").read_text(encoding="utf-8"))["moss_imp"]
    assert get_json(bare_workbench.base, "/catalog/export/godot.json")["written"] == 4
    _, again = post_json(bare_workbench.base, "/catalog/export/godot/plan", {})
    assert again["counts"] == {"new": 0, "update": 0, "unchanged": 4, "changed": 0}


def test_a_sheet_a_sync_leaves_out_is_said_with_its_reason_whatever_the_reason(
    bare_workbench, tmp_path
):
    folder = _godot(tmp_path)
    _open(bare_workbench, folder)
    work = folder / "smidja"
    character, t = _approved_with_a_drifting_walk(bare_workbench, tmp_path, work)
    _approve(bare_workbench, work, character, t["run"], "no-such-set")

    _, plan = post_json(bare_workbench.base, "/catalog/export/godot/plan", {})
    status, done = post_json(bare_workbench.base, "/catalog/export/godot", {})

    assert status == 200, done
    written = {p for p in done["written"] if p.endswith(".png")}
    assert written == {"res://art/moss_imp/idle.png", "res://art/moss_imp/attack.png"}
    assert plan["held"] == done["held"]
    assert {h["name"]: h["why"] for h in done["held"]} == {
        "moss_imp/run": "set gone",
        "moss_imp/walk": "frames stand up to 50% off 40 px",
    }
    # As the export's own rows say it, for the page to put in its words.
    assert {h["name"]: h["said"]["state"] for h in done["held"]} == {
        "moss_imp/run": "set_gone",
        "moss_imp/walk": "height_off",
    }


def test_a_sync_holds_back_a_height_that_drifts_only_when_the_last_export_did(
    bare_workbench, tmp_path
):
    folder = _godot(tmp_path)
    _open(bare_workbench, folder)
    _approved_with_a_drifting_walk(bare_workbench, tmp_path, folder / "smidja")
    # What the export dialog remembers of itself.
    kept = {"engine": "unity", "folder": str(tmp_path), "which": "approved", "hold_drift": False}
    post_json(bare_workbench.base, "/preferences", {"values": {"export.game": kept}})

    _, done = post_json(bare_workbench.base, "/catalog/export/godot", {})

    assert "res://art/moss_imp/walk.png" in done["written"] and done["held"] == []

    # Held back again, its file changed in Godot too: the reason stays the height.
    walk = folder / "art" / "moss_imp" / "walk.tres"
    walk.write_text(walk.read_text(encoding="utf-8") + "\n; edited in Godot\n", encoding="utf-8")
    held = {"export.game": {**kept, "hold_drift": True}}
    post_json(bare_workbench.base, "/preferences", {"values": held})
    _, plan = post_json(bare_workbench.base, "/catalog/export/godot/plan", {})

    assert [(h["name"], h["said"]["state"]) for h in plan["held"]] == [
        ("moss_imp/walk", "height_off")
    ]
    assert walk.is_file()


def test_a_file_changed_in_godot_is_kept_by_sync_and_said(bare_workbench, tmp_path):
    folder = _godot(tmp_path)
    _open(bare_workbench, folder)
    _approved_idle(bare_workbench, tmp_path, folder / "smidja")
    post_json(bare_workbench.base, "/catalog/export/godot", {})
    tres = folder / "art" / "moss_imp" / "idle.tres"
    tres.write_text(tres.read_text(encoding="utf-8") + "\n; edited in Godot\n", encoding="utf-8")

    _, plan = post_json(bare_workbench.base, "/catalog/export/godot/plan", {})
    _, done = post_json(bare_workbench.base, "/catalog/export/godot", {})

    assert _rows(plan)["res://art/moss_imp/idle.tres"]["state"] == "changed"
    assert done["kept"] == ["res://art/moss_imp/idle.tres"] and done["written"] == []
    assert tres.read_text(encoding="utf-8").endswith("; edited in Godot\n")


def test_the_art_folder_is_the_game_s_own_and_a_bad_one_is_refused(bare_workbench, tmp_path):
    folder = _godot(tmp_path)
    _open(bare_workbench, folder)
    _approved_idle(bare_workbench, tmp_path, folder / "smidja")

    for bad in ("", "../out", "smidja/art", "res://"):
        status, refused = post_json(bare_workbench.base, "/catalog/export/godot/art", {"art": bad})
        assert status == 400 and refused["code"] == "godot.bad_art", bad
    _, kept = post_json(
        bare_workbench.base, "/catalog/export/godot/art", {"art": "res://assets/sprites/"}
    )
    post_json(bare_workbench.base, "/catalog/export/godot", {})

    assert kept["art"] == "assets/sprites" and kept["art_ref"] == "res://assets/sprites/"
    assert (folder / "assets" / "sprites" / "moss_imp" / "idle.png").is_file()


def test_the_game_export_into_the_art_folder_writes_what_sync_writes(bare_workbench, tmp_path):
    folder = _godot(tmp_path)
    _open(bare_workbench, folder)
    _approved_idle(bare_workbench, tmp_path, folder / "smidja")

    status, done = post_json(
        bare_workbench.base,
        "/catalog/export/game",
        {"engine": "godot", "folder": str(folder / "art")},
    )
    _, plan = post_json(bare_workbench.base, "/catalog/export/godot/plan", {})

    assert status == 200, done
    tres = (folder / "art" / "moss_imp" / "idle.tres").read_text(encoding="utf-8")
    assert 'path="res://art/moss_imp/idle.png"' in tres
    assert plan["counts"]["unchanged"] == 4


def test_a_saved_level_is_synced_under_the_art_folder_as_its_export_writes_it(
    bare_workbench, tmp_path
):
    from export.test_level_export import _level

    folder = _godot(tmp_path)
    _open(bare_workbench, folder)
    wb = SimpleNamespace(**{**vars(bare_workbench), "project": folder / "smidja"})
    area = _level(wb)

    _, plan = post_json(bare_workbench.base, "/catalog/export/godot/plan", {})
    scene = "res://art/levels/moss_cave/moss_cave.tscn"
    assert _rows(plan)[scene]["what"] == "level"
    post_json(bare_workbench.base, "/catalog/export/godot", {})

    written = (folder / "art" / "levels" / "moss_cave" / "moss_cave.tscn").read_text(
        encoding="utf-8"
    )
    assert 'path="res://art/levels/moss_cave/' in written
    assert (folder / "art" / "levels" / "moss_cave" / ".workbench.json").is_file()
    # The level export into the game's own project plans the same files, unchanged.
    _, again = post_json(
        bare_workbench.base, "/levels/export/plan", {"area_id": area, "folder": str(folder)}
    )
    assert again["scene"] == scene and again["counts"]["new"] == 0
