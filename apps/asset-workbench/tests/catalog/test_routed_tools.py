"""The agent-only tools that ask the app's own routes (``board_tools/routed.py``) and those beside
them in ``outside.py``: the catalog read and written, the export planned, prompts and palettes
saved, pictures and sets changed, files brought in, a failed job retried."""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import pytest
from conftest import FakeComfyClient, get_json, post_json, refused, render
from PIL import Image

from asset_workbench.agent_tools import described
from asset_workbench.features.core.board_tools import TOOLS, caller_on
from asset_workbench.features.frames import recolour
from asset_workbench.features.frames.recolour import Looks
from asset_workbench.features.make.render_asks import RenderAsks
from asset_workbench.uploads import MB
from asset_workbench.web.wire import MAX_UPLOAD_BYTES
from sprite_workbench.web.errors import Invalid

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


def test_an_asset_says_the_slot_it_usually_goes_in(workbench):
    slots = {row["name"]: row["id"] for row in _rows(workbench, "slots")}
    blade = {"name": "Lantern blade", "slot_id": slots["main hand"], "usually": "attached"}
    assert post_json(workbench.base, "/catalog/assets/save", blade)[0] == 200
    assert post_json(workbench.base, "/catalog/assets/save", {"name": "Cloak"})[0] == 200

    rows = {row["name"]: row for row in _rows(workbench, "assets")}

    assert rows["Lantern blade"]["slot"] == "main hand"
    assert rows["Lantern blade"]["usually"] == "attached"
    assert not {"slot", "slot_id", "usually"} & set(rows["Cloak"])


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


@pytest.mark.parametrize("picture", [{"library_id": "nope"}, {"render_id": "nope"}])
def test_a_picture_that_is_not_there_changes_nothing_of_the_character(workbench, picture):
    render_id = render(workbench, count=1)[0]["id"]
    _ok(workbench, "create_character", {"name": "Fox", "description": "a red fox"})
    asked = {"character": "Fox", "description": "a blue fox"}
    asked["pictures"] = [{"render_id": render_id}, picture]
    status, _ = _tool(workbench, "edit_character", asked)
    assert status == 404
    (fox,) = get_json(workbench.base, "/catalog.json")["characters"]
    assert (fox["description"], fox["references"]) == ("a red fox", [])
    assert get_json(workbench.base, "/library.json")["entries"] == []  # nor was the render kept


def test_a_render_whose_file_is_gone_changes_nothing_of_the_character(workbench):
    first, gone, *_ = render(workbench)
    Path(gone["file"]).unlink()
    _ok(workbench, "create_character", {"name": "Fox", "description": "a red fox"})
    asked = {"character": "Fox", "description": "a blue fox"}
    asked["pictures"] = [{"render_id": first["id"]}, {"render_id": gone["id"]}]
    _no(workbench, "render.file_gone", "edit_character", asked)
    (fox,) = get_json(workbench.base, "/catalog.json")["characters"]
    assert (fox["description"], fox["references"]) == ("a red fox", [])
    assert get_json(workbench.base, "/library.json")["entries"] == []


def test_a_name_and_a_description_as_long_as_an_edit_takes_are_taken_at_the_start(workbench):
    long = {"name": "F" * 120, "description": "a fox. " * 570}
    _ok(workbench, "create_character", long)
    _no(workbench, "agent.bad_args", "create_character", {"name": "F" * 121})


def test_an_item_two_things_are_called_is_given_by_its_id(workbench):
    _ok(workbench, "create_character", {"name": "Fox"})
    staffs = [
        _ok(workbench, "save_catalog_entry", {"kind": "asset", "name": "Staff"})["id"]
        for _ in range(2)
    ]
    give = {"character": "Fox", "slot": "main hand", "item": "staff"}
    said = _no(workbench, "agent.bad_args", "give_item", give)
    assert all(staff in said for staff in staffs)
    _ok(workbench, "give_item", {**give, "item": staffs[1]})
    (fox,) = get_json(workbench.base, "/catalog.json")["characters"]
    assert [item["asset_id"] for item in fox["items"]] == [staffs[1]]


def test_an_item_and_a_tie_are_taken_back(workbench):
    for name in ("Fox", "Owl"):
        _ok(workbench, "create_character", {"name": name})
    _ok(workbench, "save_catalog_entry", {"kind": "asset", "name": "Lantern"})
    _ok(workbench, "give_item", {"character": "Fox", "slot": "main hand", "item": "Lantern"})
    _ok(workbench, "take_back", {"character": "Fox", "slot": "Main hand"})
    held = get_json(workbench.base, "/catalog.json")["characters"]
    assert all(not character["items"] for character in held)
    _no(workbench, "agent.bad_args", "take_back", {"character": "Fox", "slot": "main hand"})

    ends = {
        "from_id": held[0]["id"],
        "to_id": held[1]["id"],
        "kind": "ally",
        "note": "since the war",
    }
    assert post_json(workbench.base, "/catalog/relations/save", ends)[0] == 200
    (tie,) = _rows(workbench, "ties")
    assert {tie["from"], tie["to"]} == {"Fox", "Owl"} and tie["note"] == "since the war"
    (read,) = _ok(workbench, "list_characters", {"character": "Fox"})["characters"]
    assert [each["note"] for each in read["ties"]] == ["since the war"]
    assert _ok(workbench, "take_back", {"character": "owl", "tied_to": "fox"})["taken"] == 1
    assert _rows(workbench, "ties") == []


def test_an_export_writes_nothing_until_it_is_told_to(workbench, tmp_path):
    folder = tmp_path / "godot"
    folder.mkdir()
    planned = _ok(workbench, "export_game", {"folder": str(folder)})
    assert planned == {"wrote": False, "sheets": [], "left_out": 0}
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


def test_a_saved_prompt_changes_whole_or_not_at_all(workbench):
    base = _ok(workbench, "save_prompt", {"prompt": "a fox"})["id"]
    held = _ok(workbench, "save_prompt", {"prompt": "an owl", "tags": [f"t{n}" for n in range(8)]})
    asked = {"id": held["id"], "prompt": "a blue owl", "label": "owl", "parent_id": base}
    before = _ok(workbench, "list_saved", {"what": "prompts"})

    # Too long for the tool; then five more than the twelve a prompt can have.
    _no(workbench, "agent.bad_args", "save_prompt", {**asked, "tags": ["x" * 25]})
    more = [f"m{n}" for n in range(5)]
    _no(workbench, "tag.too_many", "save_prompt", {**asked, "tags": more})
    _no(workbench, "prompts.missing", "save_prompt", {**asked, "parent_id": "nope"})
    assert _ok(workbench, "list_saved", {"what": "prompts"}) == before

    _ok(workbench, "save_prompt", {**asked, "tags": more[:4]})
    (row,) = _ok(workbench, "list_saved", {"what": "prompts", "q": "blue"})["rows"]
    assert (row["label"], row["parent_id"], len(row["tags"])) == ("owl", base, 12)


def test_what_an_agent_writes_of_a_character_it_reads_back(workbench):
    _ok(workbench, "create_character", {"name": "Fox"})
    wrote = {"notes": "Limps.", "artist": "Ana", "license": "CC0", "standing_height": 48}
    _ok(workbench, "edit_character", {"character": "Fox", **wrote})

    status, whole = _tool(workbench, "list_characters", {"character": "fox"})
    assert status == 200, whole
    (row,) = whole["result"]["characters"]
    assert {name: row[name] for name in wrote} == wrote
    assert "notes · Limps." in whole["text"] and "standing_height · 48" in whole["text"]
    (listed,) = _ok(workbench, "list_characters", {})["characters"]
    assert not wrote.keys() & listed.keys()  # the list stays short


def test_what_an_agent_writes_of_an_asset_it_reads_back(workbench, picture):
    credit = {"artist": "Ana", "license": "CC0"}
    lantern = {"kind": "asset", "name": "Lantern", "picture": {"library_id": picture}, **credit}
    _ok(workbench, "save_catalog_entry", {**lantern, "notes": " ".join(["Always lit."] * 30)})
    (row,) = _rows(workbench, "assets")
    assert row["picture"] == {"library_id": picture}
    assert {name: row[name] for name in credit} == credit
    assert row["notes"].endswith("lit.") and "source" not in row

    for n in range(5):
        _ok(workbench, "save_catalog_entry", {"kind": "asset", "name": f"Rope {n}"})
    cut = next(row for row in _rows(workbench, "assets") if row["name"] == "Lantern")
    assert "narrow with q" in cut["notes"] and len(cut["notes"]) < 260
    (again,) = _rows(workbench, "assets", q="lantern")
    assert again == row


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
    done = _ok(workbench, "import_files", {"files": files})
    rows = done["files"]
    assert [row["outcome"] for row in rows] == ["refused", "refused", "held"]
    assert all(row["why"] for row in rows[:2])
    assert done["refused"] == files[:2]
    assert "refused" not in _ok(workbench, "import_files", {"files": files[2:]})


def test_a_file_brought_in_may_weigh_what_any_picture_may(workbench, tmp_path):
    at_most, over = tmp_path / "at most.png", tmp_path / "over.png"
    for file, size in ((at_most, 21 * MB), (over, MAX_UPLOAD_BYTES + 1)):
        Image.new("RGB", (8, 8)).save(file)
        with file.open("r+b") as out:
            out.truncate(size)
    done = _ok(workbench, "import_files", {"files": [str(at_most), str(over)], "dry_run": True})
    assert [row["outcome"] for row in done["files"]] == ["new", "refused"]
    assert "64 MB" in done["files"][1]["why"]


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


def test_an_edit_that_fails_twice_is_retried_with_the_seed_it_had(workbench):
    render_id = render(workbench, count=1)[0]["id"]
    workbench.fakes.comfy = lambda: FakeComfyClient(fail={2, 3})
    asked = {"way": "edit", "render_id": render_id, "instruction": "red", "seeds": 4, "seed": 10}
    job = _ok(workbench, "queue_render", asked)["job_id"]
    _ended(workbench, job)
    workbench.fakes.comfy = lambda: FakeComfyClient(fail={2})
    second = _ok(workbench, "retry_render", {"job_id": job})["job_id"]
    assert [i["seed"] for i in _ended(workbench, second)["items"]] == [11, 12]
    workbench.fakes.comfy = FakeComfyClient
    third = _ok(workbench, "retry_render", {"job_id": second})["job_id"]
    assert [i["seed"] for i in _ended(workbench, third)["items"]] == [12]


@pytest.mark.parametrize("kind", ["items", "edit"])
def test_a_stopped_job_that_made_everything_is_not_retried(kind):
    made = {"image_index": 0, "seed": 5, "status": "done", "prompt": "p", "prompt_index": 0}
    entry = {"state": "stopped", "kind": kind, "items": [made], "plan": {}, "body": {}}
    asks = RenderAsks.__new__(RenderAsks)
    line = SimpleNamespace(get=lambda _job: entry)
    asks.studio = SimpleNamespace(renders=line)  # pyright: ignore[reportAttributeAccessIssue] -- a fake
    refused("render.nothing_failed", asks.retry, "j")


def test_more_calls_at_once_than_the_server_has_threads_are_all_answered(workbench):
    def one(_at):
        return _tool(workbench, "list_saved", {"what": "palettes"})[0]

    with ThreadPoolExecutor(60) as pool:
        assert list(pool.map(one, range(60))) == [200] * 60


def test_a_mirror_flips_the_frames_the_set_is_at(workbench, frames):
    _ok(workbench, "make_frame_set", {"name": "walk", "folder": str(frames)})
    _ok(workbench, "pick_frames", {"set": "walk", "indices": [0, 2]})
    mirror = {"set": "walk", "action": "mirror", "to": " walk-left "}
    made = _ok(workbench, "change_frame_set", mirror)
    assert (made["set"], made["frames"]) == ("walk-left", 2)


def test_a_look_never_takes_the_place_of_one_the_set_has(workbench, frames):
    _ok(workbench, "make_frame_set", {"name": "walk", "folder": str(frames)})
    group = _ok(workbench, "read_colour_groups", {"set": "walk"})["table"]["groups"][0]["id"]
    for hue in (60, 90, 90):
        look = {"name": "blue", "groups": {group: {"hue": hue}}}
        _ok(workbench, "change_frame_set", {"set": "walk", "action": "recolour", "look": look})
    kept = Looks(workbench.project).of("walk", [])
    assert [look["name"] for look in kept][:2] == ["blue", "blue 2"]
    assert kept[0]["groups"][group]["hue"] == 60


def test_a_look_that_made_no_set_is_not_kept(workbench, frames, monkeypatch):
    _ok(workbench, "make_frame_set", {"name": "walk", "folder": str(frames)})
    group = _ok(workbench, "read_colour_groups", {"set": "walk"})["table"]["groups"][0]["id"]

    def fails(*_args, **_named):
        raise Invalid("frameset.no_images", "there are no images to build a set from")

    monkeypatch.setattr(recolour, "derive_sets", fails)
    look = {"name": "blue", "groups": {group: {"hue": 60}}}
    change = {"set": "walk", "action": "recolour", "look": look}
    _no(workbench, "frameset.no_images", "change_frame_set", change)
    assert Looks(workbench.project).of("walk", []) == []


def test_a_long_prompt_is_whole_in_a_short_list_and_said_to_be_cut_in_a_long_one(workbench):
    long = "a fox " * 60 + "end"
    _ok(workbench, "save_prompt", {"prompt": long})
    assert _tool(workbench, "list_saved", {"what": "prompts"})[1]["text"].endswith("end")
    for at in range(5):
        _ok(workbench, "save_prompt", {"prompt": f"owl {at}"})
    text = _tool(workbench, "list_saved", {"what": "prompts"})[1]["text"]
    assert "end" not in text
    assert f"cut: {len(long)} characters" in text


def test_a_parent_there_is_not_is_refused_and_nothing_saved(workbench):
    _no(workbench, "prompts.missing", "save_prompt", {"prompt": "a fox", "parent_id": "nope"})
    assert _ok(workbench, "list_saved", {"what": "prompts"})["total"] == 0


def test_the_catalog_is_searched_by_what_it_says_not_by_its_fields(workbench):
    _ok(workbench, "save_catalog_entry", {"kind": "area", "name": "Forest"})
    assert _rows(workbench, "areas", q="name") == []
    assert len(_rows(workbench, "areas", q="forest")) == 1


def test_renders_are_put_aside_and_brought_back(workbench):
    render_id = render(workbench, count=1)[0]["id"]
    said = _ok(workbench, "keep_pictures", {"render_ids": [render_id], "state": "dropped"})
    assert said == {"kept": [], "new": 0, "state": "dropped", "changed": 1}
    _ok(workbench, "keep_pictures", {"render_ids": [render_id], "state": "to_review"})
