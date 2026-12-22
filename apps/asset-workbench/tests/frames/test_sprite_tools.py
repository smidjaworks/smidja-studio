"""The sprite tools a model may call (agent tools, group ``sprites``): a frame set made of a folder
or a clip, picked, its background removed, its strays cleaned, one size with the feet on one
line, packed into a sheet with its animation, and that animation put into a catalog character's
slot and taken out again. The pixel work is the frames area's (``sprite_work.py``), handed to the
core's tools as the caller's part ``sprites``; the slot is the catalog's."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import MediaComfyClient, get_json, make_character, post_json, refused, render
from PIL import Image, ImageDraw

from asset_workbench.agent_tools import Caller
from asset_workbench.features.core.board_tools import PART, SPRITES, TOOLS, Scratch, caller_on

GREEN = (0, 200, 0)
SPRITE_TOOLS = {
    "list_frame_sets",
    "make_frame_set",
    "pick_frames",
    "remove_background",
    "clean_frames",
    "size_frames",
    "make_sheet",
}


def _tool(workbench, name, args):
    return post_json(workbench.base, f"/agent/tools/{name}", args)


def _ok(workbench, name, args):
    status, answer = _tool(workbench, name, args)
    assert status == 200, answer
    return answer


def _walk(folder: Path, count: int = 8) -> Path:
    """A figure walking on a green backdrop: it moves, bobs (feet 2 px up and down) and grows
    (30 or 36 px tall), and two frames carry a loose dark speck far from it."""
    folder.mkdir(parents=True)
    for i in range(count):
        frame = Image.new("RGB", (64, 64), GREEN)
        draw = ImageDraw.Draw(frame)
        tall, feet = (36, 54) if i % 2 else (30, 52)
        left = 14 + 3 * i
        draw.rectangle((left, feet - tall, left + 12, feet), fill=(120, 40, 160))
        draw.rectangle(
            (left + 3, feet - tall + 4, left + 9, feet - tall + 10), fill=(250, 220, 180)
        )
        if i in (0, 3):
            draw.rectangle((2, 2, 3, 3), fill=(30, 30, 30))
        frame.save(folder / f"frame_{i:03d}.png")
    return folder


@pytest.fixture
def walking(workbench, tmp_path):
    """The workbench with a set ``walk`` made of the walking figure's folder."""
    made = _ok(
        workbench, "make_frame_set", {"folder": str(_walk(tmp_path / "walk")), "name": "walk"}
    )
    assert made["result"] == {"set": "walk", "frames": 8, "made_from": "folder"}
    return workbench


def test_the_sprite_tools_are_described_once_and_listed_for_agents(workbench):
    listed = {t["name"]: t for t in get_json(workbench.base, "/agent/tools")["tools"]}

    assert SPRITE_TOOLS | {"assign_animation", "unassign_animation"} <= set(listed)
    assert all("sprites" in listed[name]["groups"] for name in SPRITE_TOOLS)
    assert {"sprites", "catalog"} <= set(listed["assign_animation"]["groups"])
    assert "sprites" in listed["list_pictures"]["groups"]
    assert "sprites" in listed["list_characters"]["groups"]
    assert listed["list_frame_sets"]["annotations"]["readOnlyHint"] is True
    assert listed["unassign_animation"]["annotations"]["destructiveHint"] is True
    assert listed["make_sheet"]["inputSchema"]["required"] == ["set"]


def test_a_caller_without_the_sprites_part_is_not_offered_the_pixel_work():
    offered = {t["name"] for t in TOOLS.tools(Caller("agent", {PART: None}))}
    assert SPRITE_TOOLS.isdisjoint(offered)
    assert {"assign_animation", "unassign_animation"} <= offered
    offered = {t["name"] for t in TOOLS.tools(Caller("agent", {PART: None, SPRITES: None}))}
    assert offered >= SPRITE_TOOLS


class _Maker:
    """A SpriteMaker that only writes down what it was asked."""

    def __init__(self):
        self.asked = []

    def __getattr__(self, name):
        def ask(*args, **kwargs):
            self.asked.append(name)
            return {}

        return ask


class _Live:
    client = "test"


def test_a_proposed_turn_makes_no_sprite():
    maker = _Maker()
    proposed = caller_on(Scratch(_Live()), sprites=maker)  # pyright: ignore[reportArgumentType] -- fakes
    for name, args in (
        ("make_frame_set", {"render_id": "r1"}),
        ("pick_frames", {"set": "walk"}),
        ("remove_background", {"set": "walk"}),
        ("clean_frames", {"set": "walk"}),
        ("size_frames", {"set": "walk"}),
        ("make_sheet", {"set": "walk"}),
        ("assign_animation", {"library_id": "7", "character": "Fox", "anim_type": "walk"}),
        ("unassign_animation", {"character": "Fox", "anim_type": "walk"}),
    ):
        refused("sprites.ask_first", TOOLS.call, name, args, proposed)
    assert maker.asked == []


def test_a_frame_set_is_made_of_exactly_one_source(workbench, tmp_path):
    for args in ({}, {"render_id": "r1", "folder": str(tmp_path)}):
        status, answer = _tool(workbench, "make_frame_set", args)
        assert (status, answer["code"]) == (400, "sprites.choose_source")
    status, answer = _tool(workbench, "make_frame_set", {"render_id": "gone"})
    assert (status, answer["code"]) == (404, "render.missing")
    status, answer = _tool(workbench, "make_frame_set", {"folder": "//elsewhere/share/walk"})
    assert (status, answer["code"]) == (400, "agent.remote_file")


def test_a_set_the_game_has_not_is_refused_before_any_work(workbench):
    status, answer = _tool(workbench, "pick_frames", {"set": "nowhere"})
    assert (status, answer["code"]) == (404, "frameset.missing")
    status, answer = _tool(workbench, "list_frame_sets", {"set": "nowhere"})
    assert (status, answer["code"]) == (404, "frameset.missing")


def test_a_folder_becomes_a_clean_steady_sheet_in_the_catalog(walking):
    wb = walking
    picked = _ok(wb, "pick_frames", {"set": "walk", "indices": [0, 1, 2, 3, 4, 5]})["result"]
    assert picked == {"set": "walk", "indices": [0, 1, 2, 3, 4, 5], "frames": 6, "version": 2}

    keyed = _ok(wb, "remove_background", {"set": "walk", "method": "smooth"})["result"]
    assert keyed == {"set": "walk", "frames": 6, "version": 3}

    cleaned = _ok(wb, "clean_frames", {"set": "walk"})
    assert cleaned["result"]["strays"] >= 2 and cleaned["result"]["version"] == 4
    # Nothing left to take out: the set stays at the version it was.
    again = _ok(wb, "clean_frames", {"set": "walk"})["result"]
    assert again == {"set": "walk", "frames": 6, "version": 4, "strays": 0}

    sized = _ok(wb, "size_frames", {"set": "walk", "height": 34})["result"]
    assert sized["version"] == 5 and sized["height"] == 34 and len(sized["cell"]) == 2

    sheet = _ok(wb, "make_sheet", {"set": "walk", "animation": "walk", "fps": 10})
    made = sheet["result"]
    assert made["animation"] == "walk" and made["frames"] == 6 and made["fps"] == 10
    assert made["loop"] is True and Path(made["sheet"]).is_file()
    assert made["library_id"] and made["preview_library_id"]
    kinds = {e["id"]: e["kind"] for e in get_json(wb.base, "/library.json")["entries"]}
    assert kinds[made["library_id"]] == "sheet"
    # Made again under the same name, the animation takes its own place.
    assert _ok(wb, "make_sheet", {"set": "walk"})["result"]["animation"] == "walk"

    listed = _ok(wb, "list_frame_sets", {"set": "walk"})["result"]["sets"]
    assert [s["name"] for s in listed] == ["walk"]
    assert listed[0]["version"] == 5 and listed[0]["frames"] == 6
    assert [v["n"] for v in listed[0]["versions"]] == [5, 4, 3, 2, 1]
    assert listed[0]["sheets"][0]["animations"] == ["walk"]
    assert listed[0]["sheets"][0]["library_id"] == made["library_id"]

    _assigned_and_taken_out(wb, made["library_id"])


def _assigned_and_taken_out(wb, library_id):
    make_character(wb.base, "Fox")
    args = {"library_id": library_id, "character": "fox", "anim_type": "sneak"}
    status, answer = _tool(wb, "assign_animation", args)
    assert (status, answer["code"]) == (404, "catalog.missing")

    made = _ok(
        wb,
        "assign_animation",
        {**args, "create": {"category": "movement", "loops": True, "fps": 10}},
    )["result"]
    assert made["character"] == "Fox" and made["anim_type"] == "sneak"
    assert made["created_type"] is True and made["animation"] == "walk"
    assert len(made["slots"]) == 1
    # The type is there now: a second assign of the same sheet makes none.
    assert _ok(wb, "assign_animation", args)["result"]["created_type"] is False

    taken = _ok(wb, "unassign_animation", {"character": "Fox", "anim_type": "Sneak"})["result"]
    assert [slot["id"] for slot in taken["removed"]] == [made["slots"][0]["id"]]
    status, answer = _tool(wb, "unassign_animation", {"character": "Fox", "anim_type": "sneak"})
    assert (status, answer["code"]) == (404, "animation.not_assigned")
    assert answer["params"] == {"anim_type": "sneak"}


def test_poses_with_a_loop_keep_a_set_number_and_a_spread_pick_keeps_at_most_keep(walking):
    poses = _ok(walking, "pick_frames", {"set": "walk", "keep": 4, "way": "poses", "loop": True})
    assert len(poses["result"]["indices"]) == 4
    spread = _ok(walking, "pick_frames", {"set": "walk", "keep": 3})["result"]
    assert 1 <= len(spread["indices"]) <= 3 and spread["version"] == 3


def test_a_clip_span_is_decoded_into_a_set_and_the_open_set_stays_open(workbench):
    workbench.fakes.comfy = MediaComfyClient
    clip = render(workbench, count=1)[0]["id"]
    before = get_json(workbench.base, "/state.json")["build"]["active"]

    made = _ok(
        workbench,
        "make_frame_set",
        {"render_id": clip, "name": "clip walk", "start": 0, "end": 1, "max_frames": 2},
    )["result"]

    assert made["set"] == "clip walk" and made["render_id"] == clip and made["made_from"] == "clip"
    assert 1 <= made["frames"] <= 2
    assert get_json(workbench.base, "/state.json")["build"]["active"] == before
    again = _ok(workbench, "make_frame_set", {"render_id": clip, "name": "clip walk"})
    assert again["result"]["set"] == "clip walk-2"
