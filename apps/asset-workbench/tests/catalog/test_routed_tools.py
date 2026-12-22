"""The agent-only tools that ask the app's own routes (``board_tools/routed.py``) and those beside
them in ``outside.py``: the catalog read and written, the export planned, prompts and palettes
saved, pictures and sets changed, files brought in, a failed job retried."""

from __future__ import annotations

import time

import pytest
from conftest import FakeComfyClient, get_json, post_json, refused, render
from PIL import Image

from asset_workbench.agent_tools import described
from asset_workbench.features.core.board_tools import TOOLS, caller_on

ROUTED = {
    "read_catalog",
    "edit_character",
    "save_catalog_entry",
    "take_back",
    "export_game",
    "list_saved",
    "save_prompt",
    "save_palette",
    "rename_board",
    "read_colour_groups",
    "edit_picture",
    "import_files",
    "retry_render",
    "change_frame_set",
}


def _tool(workbench, name, args):
    return post_json(workbench.base, f"/agent/tools/{name}", args)


def _ok(workbench, name, args):
    status, answer = _tool(workbench, name, args)
    assert status == 200, answer
    return answer["result"]


def _no(workbench, code, name, args):
    status, answer = _tool(workbench, name, args)
    assert status >= 400, answer
    assert answer["code"] == code, answer
    return answer["message"]


def _rows(workbench, what, **more):
    return _ok(workbench, "read_catalog", {"what": what, **more})["rows"]


@pytest.fixture
def picture(workbench, tmp_path):
    """A two-coloured picture brought into the assets; its library id."""
    file = tmp_path / "fox.png"
    image = Image.new("RGBA", (32, 16), (200, 60, 20, 255))
    image.paste((30, 60, 200, 255), (16, 0, 32, 16))
    image.save(file)
    (row,) = _ok(workbench, "import_files", {"files": [str(file)], "tags": ["fox"]})["files"]
    assert row["outcome"] == "new"
    return row["library_id"]


@pytest.fixture
def frames(tmp_path):
    folder = tmp_path / "frames in"
    folder.mkdir()
    for i in range(3):
        frame = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
        frame.paste((200, 60, 20, 255), (4 + i, 4, 12 + i, 20))
        frame.save(folder / f"f{i}.png")
    return folder


class _Live:
    client = "chat-1"


def test_the_chat_is_offered_none_of_them():
    chat = caller_on(_Live(), renders=object(), sprites=object())  # pyright: ignore[reportArgumentType] -- fakes
    offered = {tool["name"] for tool in TOOLS.tools(chat)}
    assert {tool["name"] for tool in described() if tool.get("mcpOnly")} >= ROUTED
    assert offered.isdisjoint(ROUTED)
    refused("agent.no_part", TOOLS.call, "rename_board", {"board": "1", "name": "x"}, chat)


def test_the_catalog_is_filled_read_and_changed(workbench, picture):
    area = _ok(workbench, "save_catalog_entry", {"kind": "area", "name": "Forest", "type": "biome"})
    assert area["new"]
    hills = {"kind": "background", "name": "Hills", "area": "forest", "type": "parallax"}
    made = _ok(workbench, "save_catalog_entry", {**hills, "picture": {"library_id": picture}})
    (row,) = _rows(workbench, "backgrounds")
    assert (row["id"], row["area"], row["type"]) == (made["id"], "Forest", "parallax")
    assert [gap["what"] for gap in _rows(workbench, "gaps", q="hills")] == ["Hills"]

    change = {"kind": "background", "entry": "hills", "status": "approved"}
    assert not _ok(workbench, "save_catalog_entry", change)["new"]
    assert _rows(workbench, "backgrounds")[0]["type"] == "parallax"
    assert _rows(workbench, "gaps", q="hills") == []


def test_an_entry_says_what_it_lacks_and_what_its_kind_has_not(workbench):
    save = "save_catalog_entry"
    assert "needs a name" in _no(workbench, "agent.bad_args", save, {"kind": "asset"})
    said = _no(workbench, "agent.bad_args", save, {"kind": "background", "name": "Hills"})
    assert "needs its area" in said
    said = _no(workbench, "agent.bad_args", save, {"kind": "area", "name": "A", "w": 3})
    assert "has no w" in said
    said = _no(workbench, "agent.bad_args", save, {"kind": "asset", "entry": "no such"})
    assert "read_catalog" in said


def test_a_routes_own_refusal_is_the_tools(workbench):
    said = _no(workbench, "board.missing", "rename_board", {"board": "nope", "name": "x"})
    assert "nope" in said


def test_a_character_is_changed_and_given_a_render_as_its_portrait(workbench):
    render_id = render(workbench, count=1)[0]["id"]
    _ok(workbench, "create_character", {"name": "Fox"})
    done = _ok(
        workbench,
        "edit_character",
        {
            "character": "fox",
            "description": "a red fox",
            "pictures": [{"render_id": render_id}],
            "portrait": 0,
        },
    )
    assert done["changed"] == ["description", "pictures", "portrait"]
    (fox,) = get_json(workbench.base, "/catalog.json")["characters"]
    assert fox["description"] == "a red fox"
    assert fox["portrait"]["ref"] == fox["references"][0]["ref"]
    _no(workbench, "agent.bad_args", "edit_character", {"character": "fox"})


def test_an_item_and_a_tie_are_taken_back(workbench):
    for name in ("Fox", "Owl"):
        _ok(workbench, "create_character", {"name": name})
    _ok(workbench, "save_catalog_entry", {"kind": "asset", "name": "Lantern"})
    _ok(workbench, "give_item", {"character": "Fox", "slot": "main hand", "item": "Lantern"})
    _ok(workbench, "take_back", {"character": "Fox", "slot": "Main hand"})
    held = get_json(workbench.base, "/catalog.json")["characters"]
    assert all(not character["items"] for character in held)
    _no(workbench, "agent.bad_args", "take_back", {"character": "Fox", "slot": "main hand"})

    ends = {"from_id": held[0]["id"], "to_id": held[1]["id"], "kind": "ally"}
    assert post_json(workbench.base, "/catalog/relations/save", ends)[0] == 200
    (tie,) = _rows(workbench, "ties")
    assert {tie["from"], tie["to"]} == {"Fox", "Owl"}
    assert _ok(workbench, "take_back", {"character": "owl", "tied_to": "fox"})["taken"] == 1
    assert _rows(workbench, "ties") == []


def test_an_export_writes_nothing_until_it_is_told_to(workbench, tmp_path):
    folder = tmp_path / "godot"
    folder.mkdir()
    planned = _ok(workbench, "export_game", {"folder": str(folder)})
    assert planned == {"wrote": False, "sheets": []}
    assert list(folder.iterdir()) == []


def test_prompts_and_palettes_are_saved_and_listed(workbench):
    first = _ok(workbench, "save_prompt", {"prompt": "a fox", "label": "fox", "tags": ["idle"]})
    assert first["new"]
    assert _ok(workbench, "save_prompt", {"prompt": "a fox"}) == {"id": first["id"], "new": False}
    _ok(workbench, "save_prompt", {"id": first["id"], "prompt": "a red fox", "tags": ["walk"]})
    (row,) = _ok(workbench, "list_saved", {"what": "prompts", "q": "red"})["rows"]
    assert row["prompt"] == "a red fox"
    assert set(row["tags"]) == {"idle", "walk"}

    palette = {"name": "ember", "colours": [{"hex": "#c83c14"}, {"hex": "#1e3cc8", "name": "sky"}]}
    saved = _ok(workbench, "save_palette", palette)
    (row,) = _ok(workbench, "list_saved", {"what": "palettes", "q": "emb"})["rows"]
    assert (row["id"], len(row["colours"])) == (saved["id"], 2)


def test_a_board_is_renamed(workbench):
    board = _ok(workbench, "list_boards", {})["boards"][0]["id"]
    _ok(workbench, "rename_board", {"board": board, "name": "fox ideas"})
    assert _ok(workbench, "list_boards", {})["boards"][0]["name"] == "fox ideas"


def test_a_picture_is_turned_and_recoloured_as_new_ones(workbench, picture):
    turned = _ok(workbench, "edit_picture", {"library_id": picture, "steps": [{"op": "left"}]})
    assert turned["library_id"] != picture
    groups = _ok(workbench, "read_colour_groups", {"library_id": picture})["table"]["groups"]
    assert len(groups) == 2
    look = {"name": "green", "groups": {groups[0]["id"]: {"target": "#20c040"}}}
    green = _ok(workbench, "edit_picture", {"library_id": picture, "look": look})
    assert "green" in green["label"]
    _no(workbench, "agent.bad_args", "edit_picture", {"library_id": picture})


def test_files_brought_in_one_by_one_a_bad_one_stopping_none(workbench, picture, tmp_path):
    text = tmp_path / "notes.png"
    text.write_text("not a picture", encoding="utf-8")
    files = [str(text), str(tmp_path / "gone.png"), str(tmp_path / "fox.png")]
    rows = _ok(workbench, "import_files", {"files": files})["files"]
    assert [row["outcome"] for row in rows] == ["refused", "refused", "held"]
    assert all(row["why"] for row in rows[:2])


def test_a_set_is_copied_mirrored_recoloured_and_renamed_the_open_one_left_open(workbench, frames):
    _ok(workbench, "make_frame_set", {"name": "walk", "folder": str(frames)})
    before = get_json(workbench.base, "/state.json").get("active_set")
    change = "change_frame_set"
    assert _ok(workbench, change, {"set": "walk", "action": "copy", "to": "walk-b"})["frames"] == 3
    _ok(workbench, change, {"set": "walk", "action": "mirror", "to": "walk-left"})
    groups = _ok(workbench, "read_colour_groups", {"set": "walk"})["table"]["groups"]
    look = {"name": "green", "groups": {groups[0]["id"]: {"target": "#20c040"}}}
    green = _ok(workbench, change, {"set": "walk", "action": "recolour", "look": look})
    _ok(workbench, change, {"set": "walk-b", "action": "rename", "to": "stroll"})
    names = {row["name"] for row in _ok(workbench, "list_frame_sets", {})["sets"]}
    assert names >= {"walk", "walk-left", "stroll", green["set"]}
    assert "walk-b" not in names
    assert get_json(workbench.base, "/state.json").get("active_set") == before
    _no(workbench, "agent.bad_args", change, {"set": "walk", "action": "rename"})


def _ended(workbench, job_id):
    for _ in range(200):
        entries = get_json(workbench.base, "/renders")["entries"]
        entry = next(e for e in entries if e["id"] == job_id)
        if entry["state"] not in ("waiting", "running"):
            return entry
        time.sleep(0.05)
    raise AssertionError(f"{job_id} never ended")


def test_only_what_a_job_did_not_make_is_retried_with_its_seed(workbench):
    workbench.fakes.comfy = lambda: FakeComfyClient(fail={2})
    job = _ok(workbench, "generate", {"prompt": "a fox", "count": 3, "seed": 5})["job_id"]
    first = _ended(workbench, job)
    workbench.fakes.comfy = FakeComfyClient
    lost = [item for item in first["items"] if item["status"] != "done"]
    assert len(lost) == 1
    again = _ended(workbench, _ok(workbench, "retry_render", {"job_id": job})["job_id"])
    assert again["state"] == "done"
    assert [item["seed"] for item in again["items"]] == [lost[0]["seed"]]
    _no(workbench, "render.nothing_failed", "retry_render", {"job_id": again["id"]})


def test_renders_are_put_aside_and_brought_back(workbench):
    render_id = render(workbench, count=1)[0]["id"]
    said = _ok(workbench, "keep_pictures", {"render_ids": [render_id], "state": "dropped"})
    assert said == {"kept": [], "new": 0, "state": "dropped"}
    _ok(workbench, "keep_pictures", {"render_ids": [render_id], "state": "to_review"})
