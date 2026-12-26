"""The built-in *walk sheet from a board*: after the clip is kept, the build steps carry on by
themselves (extract, pick, remove the background, clean the strays, one size with the feet on one
line, pack, animate), each through the services the build pages use, and the run ends with a sheet
and an animation in the library."""

from __future__ import annotations

from pathlib import Path

from conftest import MediaComfyClient, get_json, post_json, put_note, render, wait_run
from PIL import Image, ImageDraw


def test_the_sheet_recipes_are_built_in_and_their_steps_are_described(workbench):
    listed = get_json(workbench.base, "/recipes")
    names = [r["name"] for r in listed["recipes"]]
    assert names == [
        "asset from a board",
        "walk sheet from a board",
        "clip to sheet",
        "pixel clip to sheet",
        "picture to game piece",
        "refine a picture",
    ]
    steps = {s["id"]: s for s in listed["steps"]}
    assert steps["extract"]["gives"] == "frameset" and steps["pick"]["takes"] == {
        "frameset": ["frameset"]
    }
    assert steps["pack"]["gives"] == "sheet" and steps["animate"]["takes"] == {"sheet": ["sheet"]}
    assert steps["assign"]["takes"] == {"made": ["sheet", "animation"]}
    clip = next(r for r in listed["recipes"] if r["id"] == "clip-to-sheet")
    assert clip["takes"] == "clip" and [s["step"] for s in clip["steps"]] == [
        "extract",
        "pick",
        "remove_bg",
        "clean",
        "size",
        "pack",
        "animate",
    ]
    assert {"start", "end"} <= set(steps["extract"]["schema"]["properties"])
    assert steps["size"]["takes"] == {"frameset": ["frameset"]}


def test_after_the_clip_is_kept_the_run_builds_the_sheet_and_the_animation(workbench):
    workbench.fakes.comfy = MediaComfyClient
    put_note(workbench.base, "a shy fox girl walks with a lantern")

    status, started = post_json(
        workbench.base,
        "/recipes/walk-sheet-from-board/run",
        {"knobs": {"render": {"pipeline": "flux.json"}, "pick": {"keep": 2}}},
    )
    assert status == 200, started
    run_id = started["run"]["id"]
    parked = wait_run(workbench.base, run_id, "parked", "failed", "done")
    assert parked["state"] == "parked" and parked["parked"]["at"] == "keep", parked
    clips = parked["plan"]["answers"]["render"]["ids"]
    assert parked["plan"]["answers"]["write"]["kind"] == "video"

    post_json(workbench.base, "/recipe-runs/go-on", {"id": run_id, "given": {"kept": clips[:1]}})
    done = wait_run(workbench.base, run_id, "done", "failed")

    assert done["state"] == "done", done["error"]
    answers = done["result"]["answers"]
    assert answers["extract"]["render"] == clips[0] and answers["extract"]["frames"] >= 2
    # The fake clip's frames are all alike: one run, so one frame stands out of the 2 asked for.
    assert 1 <= len(answers["pick"]["indices"]) <= 2
    # The background removed is the picked set's next version (A1), not a set of its own.
    assert answers["key"]["set"] == answers["pick"]["set"] and answers["key"]["version"] == 3
    # The strays cleaned (none on the fake clip: the set stays as it was), then one size.
    assert answers["clean"]["version"] >= 3 and answers["size"]["set"] == answers["key"]["set"]
    assert answers["size"]["version"] == answers["clean"]["version"] + 1
    assert Path(answers["pack"]["sheet"]).is_file() and Path(answers["pack"]["atlas"]).is_file()
    assert answers["animate"]["name"] == "walk" and Path(answers["animate"]["file"]).is_file()
    assert answers["pack"]["entry"] and answers["animate"]["entry"]
    kinds = {e["id"]: e["kind"] for e in get_json(workbench.base, "/library.json")["entries"]}
    assert kinds[answers["pack"]["entry"]] == "sheet"
    assert kinds[answers["animate"]["entry"]] == "animation"


def test_clip_to_sheet_runs_on_a_kept_clip_named_as_what_it_is_made_on(workbench):
    workbench.fakes.comfy = MediaComfyClient
    clip = render(workbench, count=1)[0]["id"]

    status, started = post_json(
        workbench.base,
        "/recipes/clip-to-sheet/run",
        {
            "on": {"render": clip},
            "name": "the clip, as a sheet",
            "knobs": {"pick": {"keep": 2}, "extract": {"start": 0, "end": 1}},
        },
    )

    assert status == 200, started
    done = wait_run(workbench.base, started["run"]["id"], "done", "failed")
    assert done["state"] == "done", done["error"]
    answers = done["result"]["answers"]
    assert answers["extract"]["render"] == clip
    assert Path(answers["pack"]["sheet"]).is_file() and answers["animate"]["name"] == "walk"


def test_a_sheet_recipe_run_twice_on_one_clip_makes_a_set_each_and_leaves_the_open_one(workbench):
    workbench.fakes.comfy = MediaComfyClient
    clip = render(workbench, count=1)[0]["id"]
    before = get_json(workbench.base, "/state.json")["build"]["active"]

    sets = []
    for _ in range(2):
        status, started = post_json(
            workbench.base,
            "/recipes/clip-to-sheet/run",
            {"on": {"render": clip}, "name": "twice", "knobs": {"pick": {"keep": 2}}},
        )
        assert status == 200, started
        done = wait_run(workbench.base, started["run"]["id"], "done", "failed")
        assert done["state"] == "done", done["error"]
        sets.append(done["result"]["answers"]["extract"]["set"])

    assert sets == ["twice", "twice-2"]
    assert get_json(workbench.base, "/state.json")["build"]["active"] == before


GREEN = (0, 255, 0, 255)
RED = (200, 30, 30, 255)


def _run(workbench, recipe, **asked):
    status, started = post_json(workbench.base, f"/recipes/{recipe}/run", asked)
    assert status == 200, started
    done = wait_run(workbench.base, started["run"]["id"], "done", "failed")
    assert done["state"] == "done", done["error"]
    return done["result"]["answers"]


def test_pixel_clip_to_sheet_plays_the_frames_named_each_cut_at_its_place(workbench):
    workbench.fakes.comfy = MediaComfyClient
    clip = render(workbench, count=1)[0]["id"]

    answers = _run(
        workbench,
        "pixel-clip-to-sheet",
        on={"render": clip},
        name="hurt",
        knobs={
            "order": {"frames": "0,1,0"},
            "key": {"color": "#123456", "tolerance": 0},
            "place": {"size": "8x6", "at": "0,0 1,1 0,2"},
            "size": {"to": "16x12"},
            "animate": {"name": "hurt", "loop": False},
        },
    )

    assert answers["order"]["order"] == [0, 1, 0] and answers["order"]["frames"] == 3
    assert answers["place"]["cell"] == [8, 6] and answers["size"]["cell"] == [16, 12]
    # Six columns asked for, three frames there: one row, nothing between the frames.
    with Image.open(answers["pack"]["sheet"]) as sheet:
        assert sheet.height == 12 and sheet.width in (48, 96)
    assert answers["animate"]["name"] == "hurt"


def test_pixel_clip_to_sheet_with_nothing_named_keeps_every_frame_as_the_clip_has_it(workbench):
    workbench.fakes.comfy = MediaComfyClient
    clip = render(workbench, count=1)[0]["id"]
    knobs = {"key": {"color": "#123456", "tolerance": 0}}

    answers = _run(workbench, "pixel-clip-to-sheet", on={"render": clip}, knobs=knobs)

    frames = answers["extract"]["frames"]
    assert answers["order"] == {"set": answers["extract"]["set"], "frames": frames, "version": 1}
    # Neither a place nor a size was asked, so the set stays at the version the cut left it at.
    assert answers["place"]["version"] == answers["edge"]["version"] == answers["size"]["version"]
    assert answers["size"]["frames"] == frames


def test_a_place_with_no_size_and_a_size_said_twice_stop_the_run_and_say_why(workbench):
    workbench.fakes.comfy = MediaComfyClient
    clip = render(workbench, count=1)[0]["id"]
    cases = [
        ({"place": {"at": "0,0"}}, "a place needs both the box's size and where it goes"),
        ({"place": {"at": "0;0", "size": "8x6"}}, "write it as X,Y, not 0;0"),
        ({"size": {"to": "8x6", "width": 4}}, "their width or their height, one of them"),
    ]
    for knobs, why in cases:
        asked = {"on": {"render": clip}, "knobs": {"key": {"color": "#123456"}, **knobs}}
        status, started = post_json(workbench.base, "/recipes/pixel-clip-to-sheet/run", asked)
        assert status == 200, started
        done = wait_run(workbench.base, started["run"]["id"], "done", "failed")
        assert done["state"] == "failed" and why in done["error"], done


def test_picture_to_game_piece_cuts_a_picture_out_and_brings_it_to_its_width(workbench):
    first = render(workbench, count=1)[0]
    picture = Image.new("RGBA", (120, 90), GREEN)
    draw = ImageDraw.Draw(picture)
    draw.rectangle((20, 10, 99, 49), fill=RED)
    draw.rectangle((40, 20, 59, 39), fill=GREEN)  # a gap inside, wide enough to be one
    draw.rectangle((20, 50, 99, 53), fill=(8, 93, 0, 255))  # its shadow
    draw.point((3, 3), fill=RED)  # a loose speck
    picture.save(first["file"])
    on = {"render": first["id"]}

    answers = _run(
        workbench,
        "picture-to-game-piece",
        on=on,
        name="stool",
        knobs={"shadow": {"color": "#085d00"}, "size": {"width": 40}},
    )

    assert answers["picture"]["frames"] == 1 and answers["size"]["cell"] == [40, 20]
    with Image.open(answers["pack"]["sheet"]) as made:
        piece = made.convert("RGBA")
    assert piece.size == (40, 20)
    assert piece.getpixel((0, 0)) == RED and piece.getpixel((39, 19)) == RED
    assert piece.getpixel((15, 10))[3] == 0

    whole = _run(workbench, "picture-to-game-piece", on=on, name="stool")
    assert whole["size"]["cell"] == [80, 44]  # its own size, the shadow still on it
    for size, cell in (({"height": 22}, [40, 22]), ({"to": "50x50", "fit": "stretch"}, [50, 50])):
        made = _run(workbench, "picture-to-game-piece", on=on, name="stool", knobs={"size": size})
        assert made["size"]["cell"] == cell


def test_picture_to_game_piece_reads_the_colour_off_the_top_alone(workbench):
    """A hill standing on the lower edge and the sides: only the sky over it is background."""
    first = render(workbench, count=1)[0]
    picture = Image.new("RGBA", (120, 90), RED)
    ImageDraw.Draw(picture).rectangle((0, 0, 119, 29), fill=GREEN)
    picture.save(first["file"])
    answers = _run(
        workbench,
        "picture-to-game-piece",
        on={"render": first["id"]},
        name="hill",
        knobs={"key": {"sample_from": "top", "halo_width": 1, "halo_tolerance": 90}},
    )
    assert answers["size"]["cell"] == [120, 60]


def test_picture_to_game_piece_lays_a_flat_drawing_in_the_room(workbench):
    first = render(workbench, count=1)[0]
    picture = Image.new("RGBA", (120, 120), GREEN)
    draw = ImageDraw.Draw(picture)
    draw.rectangle((10, 10, 109, 109), fill=RED)
    draw.rectangle((10, 10, 59, 59), fill=(40, 60, 200, 255))
    picture.save(first["file"])
    asked = {"on": {"render": first["id"]}, "name": "rug"}

    lay = {"lay": {"floor": "2x2", "tile": "64x32"}}
    answers = _run(workbench, "picture-to-game-piece", **asked, knobs=lay)
    assert answers["size"]["cell"] == [100, 100] and answers["lay"]["cell"] == [128, 64]
    with Image.open(answers["pack"]["sheet"]) as made:
        piece = made.convert("RGBA")
    # The green round it is gone before it is laid, and its top left quarter lies at the back.
    assert piece.size == (128, 64) and piece.getpixel((64, 8)) == (40, 60, 200, 255)
    assert piece.getpixel((64, 56)) == RED and piece.getpixel((2, 2))[3] == 0
    assert all(pixel[1] <= 60 for _, pixel in piece.getcolors() if pixel[3])

    # Nothing said of a floor or a wall: it goes on as it is.
    plain = _run(workbench, "picture-to-game-piece", **asked)
    assert plain["lay"]["version"] == plain["size"]["version"]

    status, started = post_json(
        workbench.base,
        "/recipes/picture-to-game-piece/run",
        {**asked, "knobs": {"lay": {"floor": "2x2"}}},
    )
    assert status == 200, started
    done = wait_run(workbench.base, started["run"]["id"], "done", "failed")
    assert done["state"] == "failed" and "how large one tile" in done["error"], done


def test_picture_to_game_piece_refuses_a_clip(workbench):
    workbench.fakes.comfy = MediaComfyClient
    clip = render(workbench, count=1)[0]["id"]
    asked = {"on": {"render": clip}}
    status, started = post_json(workbench.base, "/recipes/picture-to-game-piece/run", asked)
    assert status == 200, started
    done = wait_run(workbench.base, started["run"]["id"], "done", "failed")
    assert done["state"] == "failed" and "not a picture" in done["error"], done
