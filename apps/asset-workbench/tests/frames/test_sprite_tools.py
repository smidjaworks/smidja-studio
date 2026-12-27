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
    "sequence_frames",
    "remove_background",
    "clean_frames",
    "place_frames",
    "size_frames",
    "warp_frames",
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
        ("sequence_frames", {"set": "walk", "frames": "0-3"}),
        ("remove_background", {"set": "walk"}),
        ("clean_frames", {"set": "walk"}),
        ("place_frames", {"set": "walk", "size": "8x8", "at": ["0,0"]}),
        ("warp_frames", {"set": "walk", "floor": "1x1", "tile": "64x32"}),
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


def _frames(workbench, name):
    """The set's current frames, as the files list_frame_sets says they are."""
    made = get_json(workbench.base, "/state.json")["build"]
    folder = next(Path(s["path"]) for s in made["sets"] if s["name"] == name)
    version = _ok(workbench, "list_frame_sets", {"set": name})["result"]["sets"][0]["version"]
    held = folder if version == 1 else next(folder.parents[1].rglob(f"versions/{name}/{version}"))
    return [Image.open(path).convert("RGBA") for path in sorted(held.glob("*.png"))]


def test_frames_play_in_the_order_named_and_are_cleaned_like_any_other(walking, tmp_path):
    wb = walking
    made = _ok(wb, "sequence_frames", {"set": "walk", "frames": "0-6/3,3"})["result"]
    assert made == {"set": "walk", "order": [0, 3, 6, 3], "frames": 4, "version": 2}
    own = [Image.open(tmp_path / "walk" / f"frame_{i:03d}.png") for i in (0, 3, 6, 3)]
    shown = [image.convert("RGB").tobytes() for image in _frames(wb, "walk")]
    assert shown == [image.tobytes() for image in own]

    _ok(wb, "remove_background", {"set": "walk", "method": "pixel", "everywhere": True})
    # Frames 0 and 3 carry a speck of four pixels, and 3 is there twice.
    cleaned = _ok(wb, "clean_frames", {"set": "walk", "speck_size": 1000000, "enclosed": True})
    assert cleaned["result"]["strays"] == 3 and cleaned["result"]["version"] == 4

    status, answer = _tool(wb, "sequence_frames", {"set": "walk", "frames": "2,4"})
    assert (status, answer["code"]) == (400, "sequence.no_frame")
    assert answer["params"] == {"frame": 4, "count": 4}
    status, answer = _tool(wb, "sequence_frames", {"set": "walk", "frames": "first"})
    assert (status, answer["code"]) == (400, "agent.bad_args")


def test_each_frame_is_cut_at_its_own_place(walking):
    wb = walking
    _ok(wb, "remove_background", {"set": "walk"})
    _ok(wb, "clean_frames", {"set": "walk"})
    at = [f"{10 + 3 * i},{(54 if i % 2 else 52) - 39}" for i in range(8)]
    made = _ok(wb, "place_frames", {"set": "walk", "size": "20x40", "at": at})["result"]
    assert made == {"set": "walk", "frames": 8, "version": 4, "cell": [20, 40]}
    # The box went with the figure: it stands on one line in one column, as tall as it was.
    boxes = {image.getbbox() for image in _frames(wb, "walk")}
    assert boxes == {(4, 9, 17, 40), (4, 3, 17, 40)}

    status, answer = _tool(wb, "place_frames", {"set": "walk", "size": "20x40", "at": at[:2]})
    assert (status, answer["code"]) == (400, "place.count")


def test_a_flat_drawing_lies_on_the_floor_hangs_on_a_wall_or_goes_to_four_corners(
    workbench, tmp_path
):
    folder = tmp_path / "rug"
    folder.mkdir()
    rug = Image.new("RGB", (64, 64), (120, 40, 160))
    ImageDraw.Draw(rug).rectangle((0, 0, 31, 31), fill=(240, 200, 60))
    rug.save(folder / "rug_0.png")
    _ok(workbench, "make_frame_set", {"folder": str(folder), "name": "rug"})

    laid = _ok(workbench, "warp_frames", {"set": "rug", "floor": "1.5x1", "tile": "64x32"})
    assert laid["result"] == {"set": "rug", "frames": 1, "version": 2, "cell": [80, 40]}
    assert "laid on the floor over 1.5x1 tiles, 80x40" in laid["text"]
    # The drawing's top left quarter lies at the back, no pixel has a new colour or is half clear.
    piece = _frames(workbench, "rug")[0]
    assert piece.getpixel((32, 4)) == (240, 200, 60, 255)
    assert piece.getpixel((48, 36)) == (120, 40, 160, 255)
    assert {pixel for _, pixel in piece.getcolors()} == {
        (240, 200, 60, 255),
        (120, 40, 160, 255),
        (0, 0, 0, 0),
    }

    corners = ["-8,4", "40.5,0", "40.5,30", "-8,44"]
    pulled = _ok(workbench, "warp_frames", {"set": "rug", "corners": corners})["result"]
    assert pulled["cell"] == [49, 44] and pulled["version"] == 3
    back = {"set": "rug", "from": ["0,4", "48,0", "48,30", "0,44"], "to": "64x64"}
    assert _ok(workbench, "warp_frames", back)["result"]["cell"] == [64, 64]
    hung = _ok(workbench, "warp_frames", {"set": "rug", "wall": "left", "wide": 2, "tile": "64x32"})
    assert hung["result"]["cell"][0] == 64 and "on the left wall, 2 tiles wide" in hung["text"]

    for args, code in (
        ({"floor": "3x3"}, "warp.no_tile"),
        ({"wall": "left", "tile": "64x32"}, "warp.no_width"),
        ({}, "warp.choose_one"),
        ({"corners": ["0,0", "9,9", "9,0", "0,9"]}, "warp.corners_order"),
        ({"floor": "3 by 3", "tile": "64x32"}, "agent.bad_args"),
    ):
        status, answer = _tool(workbench, "warp_frames", {"set": "rug", **args})
        assert (status, answer["code"]) == (400, code), answer


def test_a_set_is_brought_to_an_exact_size_or_cut_to_one_box(walking):
    wb = walking
    _ok(wb, "remove_background", {"set": "walk"})
    whole = {"set": "walk", "to": "128x128", "no_trim": True, "resample": "nearest"}
    made = _ok(wb, "size_frames", whole)["result"]
    assert made == {"set": "walk", "frames": 8, "version": 3, "cell": [128, 128]}
    # Not trimmed: the figure of frame 0 is twice where and as large as it was.
    assert _frames(wb, "walk")[0].getbbox() == (4, 4, 54, 106)

    cut = _ok(wb, "size_frames", {"set": "walk", "crop": "20,20,100,90"})["result"]
    assert cut["cell"] == [100, 90] and cut["version"] == 4 and "height" not in cut
    found = _ok(wb, "size_frames", {"set": "walk", "crop": "character", "room": 0})["result"]
    assert found["cell"][0] < 100
    status, answer = _tool(wb, "size_frames", {"set": "walk", "to": "8x8", "height": 9})
    assert (status, answer["code"]) == (400, "sprites.choose_size")
    assert answer["params"] == {"given": "height, to"}


def test_frames_named_count_in_the_version_the_set_is_at(walking):
    # view_frames numbers the current version's frames; pick chooses from what that was made from.
    wb = walking
    _ok(wb, "pick_frames", {"set": "walk", "indices": [0, 2, 4, 6]})

    kept = _ok(wb, "pick_frames", {"set": "walk", "indices": [1, 3]})["result"]

    assert kept == {"set": "walk", "indices": [1, 3], "frames": 2, "version": 3}
    first = next(
        Path(s["path"])
        for s in get_json(wb.base, "/state.json")["build"]["sets"]
        if s["name"] == "walk"
    )
    wanted = [first / "frame_002.png", first / "frame_006.png"]
    assert [i.tobytes() for i in _frames(wb, "walk")] == [
        Image.open(path).convert("RGBA").tobytes() for path in wanted
    ]
    # The third version has two frames, so there is no frame 2 of it.
    status, answer = _tool(wb, "pick_frames", {"set": "walk", "indices": [2]})
    assert (status, answer["code"]) == (400, "pick.no_frame")


def test_only_a_named_hole_size_fills_a_large_gap(workbench, tmp_path):
    # A ring: clearing every loose piece must leave the gap in it.
    folder = tmp_path / "ring"
    folder.mkdir()
    ring = Image.new("RGB", (48, 48), GREEN)
    draw = ImageDraw.Draw(ring)
    draw.rectangle((10, 10, 37, 37), fill=(120, 40, 160))
    draw.rectangle((18, 18, 29, 29), fill=GREEN)
    ring.save(folder / "ring_0.png")
    _ok(workbench, "make_frame_set", {"folder": str(folder), "name": "ring"})
    _ok(workbench, "remove_background", {"set": "ring", "method": "pixel", "everywhere": True})

    kept = _ok(workbench, "clean_frames", {"set": "ring", "speck_size": 1000000})["result"]
    assert kept["strays"] == 0
    _ok(workbench, "clean_frames", {"set": "ring", "speck_size": 1000000, "hole_size": 200})
    assert _frames(workbench, "ring")[0].getpixel((24, 24))[3] == 255


def test_one_background_is_read_for_the_whole_set_and_answered(workbench, tmp_path):
    # A clip's background drifts: a frame is a little off, and the median of all three is the one.
    folder = tmp_path / "drift"
    folder.mkdir()
    for at, green in enumerate(((0, 250, 0), (2, 252, 4), (9, 240, 30))):
        frame = Image.new("RGB", (40, 40), green)
        ImageDraw.Draw(frame).rectangle((12, 8, 27, 33), fill=(120, 40, 160))
        frame.save(folder / f"drift_{at}.png")
    _ok(workbench, "make_frame_set", {"folder": str(folder), "name": "drift"})

    asked = {"set": "drift", "method": "pixel", "tolerance": 48, "one_color": True}
    answer = _ok(workbench, "remove_background", asked)

    assert answer["result"] == {"set": "drift", "frames": 3, "version": 2, "color": "#02fa04"}
    assert "with background #02fa04" in answer["text"]
    assert {image.getbbox() for image in _frames(workbench, "drift")} == {(12, 8, 28, 34)}
    named = _ok(workbench, "remove_background", {**asked, "color": "#00fa00"})["result"]
    assert named["color"] == "#00fa00"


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


def test_a_clip_cut_off_by_max_frames_says_how_many_there_were(workbench):
    workbench.fakes.comfy = MediaComfyClient  # three frames, 8 a second
    clip = {"render_id": render(workbench, count=1)[0]["id"], "name": "clip walk"}

    cut = _ok(workbench, "make_frame_set", {**clip, "max_frames": 2})
    assert (cut["result"]["frames"], cut["result"]["clip_frames"]) == (2, 3)
    assert "the first 2 of the clip's 3, cut off there by max_frames" in cut["text"]

    span = _ok(workbench, "make_frame_set", {**clip, "start": 0.0, "end": 0.3, "max_frames": 2})
    assert span["result"]["clip_frames"] == 3 and "the part asked for's 3" in span["text"]
    for whole in ({"max_frames": 3}, {"max_frames": 9}, {}):
        assert "clip_frames" not in _ok(workbench, "make_frame_set", {**clip, **whole})["result"]
