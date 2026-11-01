"""Compose: which layer frame shows where, where it stands, and the frames it draws."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from PIL import Image

from sprite_workbench import compose


def sheet_of(folder: Path, count: int, size=(20, 40), colour=(200, 80, 40, 255)) -> Path:
    folder.mkdir(parents=True)
    for n in range(count):
        Image.new("RGBA", size, colour).save(folder / f"f_{n}.png")
    return folder


def anchored(folder: Path, hands: dict[int, list[int]]) -> None:
    frames = {f"f_{n}": {"points": {"hand": at}} for n, at in hands.items()}
    (folder / "anchors.json").write_text(
        json.dumps({"version": 1, "points": ["hand"], "frames": frames})
    )


class Sets:
    def __init__(self, **folders: Path) -> None:
        self.found = folders

    def names(self):
        return list(self.found)

    def folder(self, name):
        return self.found[name]

    def sheet(self, name):
        return self.sheets[name]

    sheets: dict = {}


@pytest.fixture()
def world(tmp_path):
    base = sheet_of(tmp_path / "base", 6)
    anchored(base, {n: [18, 20 + n] for n in range(6)})
    sword = sheet_of(tmp_path / "sword", 4, size=(6, 20), colour=(180, 190, 210, 255))
    return compose.ComposeStage(
        base, tmp_path / "out" / "compose.json", tmp_path / "out" / "cache", Sets(sword=sword)
    )


def layer(**over) -> dict:
    return {"id": "sword", "set": "sword", "to": "hand", **over}


def test_a_layer_is_checked_against_the_frames_and_the_sets(world):
    with pytest.raises(ValueError, match="no frame set"):
        world.set_document({"layers": [layer(set="axe")]})
    with pytest.raises(ValueError, match="no base frame"):
        world.set_document({"layers": [layer(frames={"nope": {"dx": 1}})]})
    with pytest.raises(ValueError, match="mode"):
        world.set_document({"layers": [layer(mode="spin")]})
    state = world.set_document({"layers": [layer(frames={"f_2": {"dx": 3, "dy": -2, "rot": 32}})]})
    assert state["document"]["layers"][0]["frames"]["f_2"] == {"dx": 3, "dy": -2, "rot": 32}
    assert world.store.is_file()
    assert world.set_document({"layers": []})["document"]["layers"] == []
    assert not world.store.exists()


def test_fit_spreads_the_four_frames_over_six_positions():
    assert compose.schedule({"mode": "fit"}, 6, 4) == ([0, 0, 1, 2, 2, 3], 6)


def test_runs_on_its_own_until_the_cycles_meet_again():
    layer_ = {"mode": "runs", "speed": 1, "start": 0}
    shown, length = compose.schedule(layer_, 6, 4)
    assert length == 12
    assert shown == [0, 1, 2, 3] * 3
    assert compose.schedule(layer_, 4, 4)[1] == 4


def test_time_plays_the_layer_at_its_own_milliseconds_against_the_bases():
    layer_ = {"mode": "time", "speed": 1, "start": 0}
    # The base shows a frame every 100ms; the layer's frames last 50, 50 and 100.
    assert compose.schedule(layer_, 4, 3, [100] * 4, [50, 50, 100]) == ([0, 2, 0, 2], 4)
    # 300ms of base against 200ms of layer: two base cycles before both start together again.
    assert compose.schedule(layer_, 3, 2, [100] * 3, [100, 100]) == ([0, 1, 0, 1, 0, 1], 6)
    assert compose.schedule({**layer_, "start": 1}, 4, 3, [100] * 4, [50, 50, 100])[0] == [
        1,
        2,
        1,
        2,
    ]
    # Without both timings it runs a frame a position.
    assert compose.schedule(layer_, 4, 2) == compose.schedule({**layer_, "mode": "runs"}, 4, 2)


def test_once_rests_before_and_after():
    layer_ = {"mode": "once", "at": 2, "speed": 1, "before": "first", "after": "hidden"}
    assert compose.schedule(layer_, 6, 3)[0] == [0, 0, 0, 1, 2, None]
    assert compose.schedule({**layer_, "before": "hidden", "after": "last"}, 6, 3)[0] == [
        None,
        None,
        0,
        1,
        2,
        2,
    ]


def test_pin_names_each_position():
    shown, _ = compose.schedule({"mode": "pin", "pin": {"1": 3, "2": None}}, 4, 4)
    assert shown == [0, 3, None, 3]


def test_the_grip_lands_on_the_hand_and_a_key_moves_it(world):
    world.set_document({"layers": [layer(frames={"f_2": {"dx": 3, "dy": -2}})]})
    rows = world.state()["plan"]["layers"]["sword"]
    # No pivot on the sword: it is held by the middle of its bottom edge, (3, 20).
    assert (rows[0]["x"], rows[0]["y"]) == (18 - 3, 20 - 20)
    assert (rows[2]["x"], rows[2]["y"]) == (18 + 3 - 3, 22 - 2 - 20)
    assert rows[2]["keyed"] and not rows[0]["keyed"]


def test_between_two_keys_a_frame_is_worked_out(world):
    keys = {"f_1": {"dx": 0}, "f_3": {"dx": 10}}
    for between, expected in (("linear", 5), ("hold", 0), ("ease", 5)):
        world.set_document({"layers": [layer(between=between, frames=keys)]})
        assert world.state()["plan"]["layers"]["sword"][2]["x"] == 18 - 3 + expected
    # Outside the keys it follows the hand with the layer's own offset.
    world.set_document({"layers": [layer(dx=1, frames=keys)]})
    assert world.state()["plan"]["layers"]["sword"][5]["x"] == 18 + 1 - 3


def test_a_frame_without_the_point_holds_works_it_out_or_hides(world):
    marks = json.loads((world.folder / "anchors.json").read_text())
    del marks["frames"]["f_1"]
    (world.folder / "anchors.json").write_text(json.dumps(marks))
    held = world.set_document({"layers": [layer()]})["plan"]
    assert (
        held["layers"]["sword"][1]["hand"] == [18.0, 20.0] and held["layers"]["sword"][1]["missing"]
    )
    assert any("#1 have no hand point" in n for n in held["notes"])
    worked = world.set_document({"layers": [layer(missing="interpolate")]})["plan"]
    assert worked["layers"]["sword"][1]["hand"] == [18.0, 21.0]
    assert (
        world.set_document({"layers": [layer(missing="hide")]})["plan"]["layers"]["sword"][1]
        is None
    )


def test_a_base_with_no_point_at_all_holds_the_layer_at_the_middle(world):
    (world.folder / "anchors.json").unlink()
    plan = world.set_document({"layers": [layer()]})["plan"]
    assert plan["layers"]["sword"][0]["hand"] == [10.0, 20.0]
    assert any("no hand point" in n for n in plan["notes"])


def test_the_canvas_grows_to_hold_a_sword_that_hangs_out(world):
    plan = world.set_document({"layers": [layer(dx=40)]})["plan"]
    assert plan["canvas"]["size"][0] > 20
    plan = world.set_document({"layers": [layer(dx=-40)]})["plan"]
    assert plan["canvas"]["origin"][0] > 0


def test_the_composed_frames_are_drawn_behind_and_in_front_and_encoded(world, tmp_path):
    world.set_document({"layers": [layer(dx=-6, frames={"f_3": {"z": "behind"}})]})
    stage = world.plan({})
    assert stage["animate"]["count"] == 6 and stage["layout"]["length"] == 6
    drawn = sorted(world.cache.glob("*.png"))
    assert len(drawn) == 6
    front = Image.open(drawn[0]).convert("RGBA")
    behind = Image.open(drawn[3]).convert("RGBA")
    # Where they overlap, the pale blade covers the base in front and the base covers it behind.
    spot = (10, 10)
    assert front.getpixel(spot) != behind.getpixel(spot)
    out = tmp_path / "out" / "comp.gif"
    saved = world.save({"format": "gif"}, out)
    assert out.is_file()
    sockets = json.loads(Path(saved["layers_file"]).read_text())
    assert sockets["layers"][0]["frames"] == [{"frame": "f_3", "z": "behind"}]
    with pytest.raises(FileExistsError):
        world.save({"format": "gif"}, out, force=False)


def test_the_layers_are_one_stack_with_the_base_between_behind_and_front(world, tmp_path):
    sword = layer(id="sword", dx=-6)
    axe = layer(id="axe", order="behind")
    knife = layer(id="knife", order="behind", frames={"f_1": {"z": "front"}})
    # A document from before the stack mixes the two sides; it reads as one stack.
    world.store.parent.mkdir(parents=True, exist_ok=True)
    world.store.write_text(json.dumps({"version": 1, "layers": [sword, axe, knife]}))
    assert [entry["id"] for entry in world.document()["layers"]] == ["axe", "knife", "sword"]
    cleaned = world.set_document({"layers": [sword, axe, knife]})["document"]["layers"]
    assert [entry["id"] for entry in cleaned] == ["axe", "knife", "sword"]
    # The page's order stands within a side: knife under axe, and a key's z still crosses over.
    state = world.set_document({"layers": [knife, axe, sword]})
    assert [entry["id"] for entry in state["document"]["layers"]] == ["knife", "axe", "sword"]
    assert state["plan"]["layers"]["knife"][1]["z"] == "front"
    assert state["plan"]["layers"]["knife"][0]["z"] == "behind"


def test_a_layer_keeps_its_name_and_lock_and_the_id_stays_its_key(world):
    named = layer(name="  Iron sword  ", lock=True)
    kept = world.set_document({"layers": [named]})["document"]["layers"][0]
    assert kept["id"] == "sword" and kept["name"] == "Iron sword" and kept["lock"] is True
    plain = world.set_document({"layers": [layer(name="", lock=0)]})["document"]["layers"][0]
    assert "name" not in plain and plain["lock"] is False
    long = world.set_document({"layers": [layer(name="x" * 90)]})["document"]["layers"][0]
    assert long["name"] == "x" * compose.MAX_NAME
    assert compose.read(world.store)["layers"][0]["name"] == "x" * compose.MAX_NAME


def test_a_removed_set_leaves_the_layer_in_the_document_and_out_of_the_plan(world):
    world.set_document({"layers": [layer()]})
    world.layers = Sets()
    state = world.state()
    assert state["gone"] == ["sword"] and state["plan"]["layers"] == {}


def test_a_window_keeps_some_of_a_sets_frames_and_counts_from_its_first(world):
    document = world.set_document({"layers": [layer(use=[1, 2], mode="pin", pin={"1": 1})]})[
        "document"
    ]
    assert document["layers"][0]["use"] == [1, 2]
    rows = world.state()["plan"]["layers"]["sword"]
    assert [r["child"] for r in rows[:3]] == [0, 1, 1]
    assert [r["file"] for r in rows[:3]] == [1, 2, 2]
    for bad in ([2, 1], [0, 4], [0], "x"):
        with pytest.raises(ValueError, match="use"):
            world.set_document({"layers": [layer(use=bad)]})
    # the whole set is no window
    assert "use" not in world.set_document({"layers": [layer(use=[0, 3])]})["document"]["layers"][0]


def test_pictures_imported_for_a_layer_become_a_set_of_their_own(world, tmp_path):
    from io import BytesIO

    def png(colour):
        out = BytesIO()
        Image.new("RGB", (8, 12), colour).save(out, format="PNG")
        return out.getvalue()

    stage = compose.ComposeStage(
        world.folder,
        tmp_path / "out" / "compose.json",
        tmp_path / "out" / "cache",
        world.layers,
        images=tmp_path / "out" / "pics",
    )
    assert stage.add_image("axe", png("red")) == {"set": "image:axe", "count": 1}
    assert stage.add_image("axe", png("blue"))["count"] == 2
    state = stage.set_document({"layers": [layer(id="axe", set="image:axe")]})
    assert {"name": "image:axe", "count": 2, "points": [], "kind": "pictures"} in state["sets"]
    assert state["plan"]["layers"]["axe"][0]["size"] == [8, 12]
    with pytest.raises(ValueError, match="not a picture"):
        stage.add_image("axe", b"nope")
    with pytest.raises(ValueError, match="lowercase"):
        stage.add_image("../x", png("red"))


def test_a_hold_stretches_one_composed_position_and_nothing_else(world):
    with pytest.raises(ValueError, match="not a position"):
        world.set_document({"layers": [layer()], "holds": {"x": 200}})
    with pytest.raises(ValueError, match="hold on position 2"):
        world.set_document({"layers": [layer()], "holds": {"1": 5}})
    kept = world.set_document({"layers": [layer()], "holds": {"2": 400, "40": 300}})["document"]
    assert kept["holds"] == {"2": 400, "40": 300}
    assert compose.read(world.store)["holds"] == {"2": 400, "40": 300}

    planned = world.plan({"fps": 10})["animate"]
    # Position 2 plays 400ms; the hold on 40 is past the six positions and plays nowhere.
    assert planned["durations"] == [100, 100, 400, 100, 100, 100]
    assert world.set_document({"layers": [layer()]})["document"].get("holds") is None


def test_the_layers_file_says_how_long_each_composed_position_plays(world, tmp_path):
    world.set_document({"layers": [layer()], "holds": {"0": 250}})
    saved = world.save({"fps": 10, "format": "gif"}, tmp_path / "anims" / "base-compose.gif")
    kept = json.loads(Path(saved["layers_file"]).read_text())
    assert kept["durations"] == [250, 100, 100, 100, 100, 100]
    world.save({"fps": 10, "format": "gif", "boomerang": True}, tmp_path / "anims" / "back.gif")
    assert "durations" not in json.loads((tmp_path / "anims" / "back.layers.json").read_text())


def test_an_animation_of_frames_another_set_brought_plays_them_from_that_set(tmp_path):
    # Canvas C2: a sheet carries another set's frames after its own; compose reads them from there.
    own = tmp_path / "fox"
    run = tmp_path / "fox-run"
    for folder, count in ((own, 2), (run, 2)):
        folder.mkdir()
        for i in range(count):
            Image.new("RGBA", (4, 4)).save(folder / f"frame_{i}.png")
    sheet = tmp_path / "fox.png"
    Image.new("RGBA", (16, 4)).save(sheet)
    atlas = {
        "frames": [{"name": f"frame_{i % 2}", "file": f"frame_{i % 2}.png"} for i in range(4)],
        "sets": [
            {"set": "fox", "first": 0, "count": 2, "folder": str(own)},
            {"set": "fox-run", "first": 2, "count": 2, "folder": str(run)},
        ],
    }
    sheet.with_suffix(".json").write_text(json.dumps(atlas), encoding="utf-8")

    files, durations, _ = compose.played(
        own, sheet, {"frames": [3, 2, 0], "durations": [80, 80, 80], "loop": 0}
    )

    assert files == [run / "frame_1.png", run / "frame_0.png", own / "frame_0.png"]
    assert durations == [80, 80, 80]


def test_a_layer_laid_on_by_add_lightens_and_by_multiply_darkens(world):
    # The base is (200, 80, 40); the blade (180, 190, 210) covers it at (18, 10) in front.
    spot = (18, 10)
    seen = {}
    for blend in ("normal", "add", "multiply"):
        world.set_document({"layers": [layer(blend=blend)]})
        world.plan({})
        seen[blend] = (
            Image.open(sorted(world.cache.glob("*.png"))[0]).convert("RGBA").getpixel(spot)
        )
    assert seen["normal"] == (180, 190, 210, 255)
    assert seen["add"] == (255, 255, 250, 255)
    assert seen["multiply"] == (141, 60, 33, 255)
    sockets = compose.layers_file(world.document(), world.base(), world.state()["plan"])
    assert sockets["layers"][0]["blend"] == "multiply"


def test_opacity_is_keyed_like_a_place_and_worked_out_between_keys(world):
    keys = {"f_1": {"opacity": 100}, "f_3": {"opacity": 0}}
    rows = world.set_document({"layers": [layer(opacity=40, frames=keys)]})["plan"]["layers"]
    assert [row["opacity"] for row in rows["sword"]] == [40, 100, 50, 0, 40, 40]
    world.plan({})
    drawn = sorted(world.cache.glob("*.png"))
    # Unseen on the fourth position, the base shows through where the blade was.
    assert Image.open(drawn[3]).convert("RGBA").getpixel((18, 10)) == (200, 80, 40, 255)
    with pytest.raises(ValueError):
        world.set_document({"layers": [layer(opacity=120)]})


def test_a_shadow_stands_under_the_feet_and_shrinks_as_they_rise(tmp_path):
    base = tmp_path / "base"
    base.mkdir()
    # A 10 px wide figure standing on y=40, then jumping 20 px.
    for n, lift in enumerate((0, 20)):
        frame = Image.new("RGBA", (40, 60), (0, 0, 0, 0))
        frame.paste((90, 90, 200, 255), (15, 20 - lift, 25, 40 - lift))
        frame.save(base / f"f_{n}.png")
    stage = compose.ComposeStage(base, tmp_path / "c.json", tmp_path / "cache", Sets())
    shadow = {"id": "shadow", "set": compose.SHADOW, "order": "behind", "softness": 0}
    rows = stage.set_document({"layers": [shadow]})["plan"]["layers"]["shadow"]
    # Two thirds of the figure's 10 px, on the ground line of the lowest frame, centred under it.
    assert rows[0]["shadow"]["width"] == 7 and rows[0]["hand"] == [20.0, 40.0]
    assert (
        rows[0]["x"] + rows[0]["size"][0] / 2 == 20 and rows[0]["y"] + rows[0]["size"][1] / 2 == 40
    )
    assert rows[1]["hand"] == [20.0, 40.0] and rows[1]["shadow"]["width"] < 7
    still = stage.set_document({"layers": [{**shadow, "shrink": False}]})["plan"]
    assert still["layers"]["shadow"][1]["shadow"]["width"] == 7
    stage.plan({})
    drawn = Image.open(sorted(stage.cache.glob("*.png"))[0]).convert("RGBA")
    ox, oy = still["canvas"]["origin"]
    # Dark and see-through under the feet, clear beside them.
    assert drawn.getpixel((20 + ox, 40 + oy))[3] == compose.SHADOW_ALPHA
    assert drawn.getpixel((5 + ox, 40 + oy))[3] == 0
