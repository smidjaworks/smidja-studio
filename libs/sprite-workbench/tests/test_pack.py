"""The pack stage: the packer's geometry, the preview, and the real write."""

from __future__ import annotations

import json
from io import BytesIO
from pathlib import Path

import pytest
from conftest import scene
from PIL import Image

from sprite_packer import set_animations
from sprite_workbench.pack import (
    PackStage,
    _stamped,
    pack_settings,
    parse_cell,
    parse_color,
    sheet_sets,
)
from sprite_workbench.refusals import Invalid


@pytest.fixture()
def sprites(tmp_path: Path) -> Path:
    """Four opaque 32x32 squares and two with wide transparent borders."""
    folder = tmp_path / "sprites"
    folder.mkdir()
    for index in range(4):
        scene(index, size=32).save(folder / f"solid_{index:02d}.png")
    for index in range(2):
        padded = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
        padded.paste(scene(10 + index, size=16), (8, 8))
        padded.save(folder / f"padded_{index:02d}.png")
    return folder


def test_the_default_layout_aims_for_a_near_square_sheet(sprites):
    stage = PackStage(sprites)
    atlas = stage.layout({})

    assert stage.count == 6
    assert atlas["sheet"]["layout"] == "grid"
    assert atlas["sheet"]["columns"] == 3
    assert atlas["sheet"]["rows"] == 2
    assert atlas["sheet"]["cell"] == {"width": 32, "height": 32}
    assert len(atlas["frames"]) == 6


def test_columns_and_padding_shape_the_sheet(sprites):
    stage = PackStage(sprites)
    atlas = stage.layout({"mode": "grid", "columns": 2, "padding": 2})

    assert atlas["sheet"]["columns"] == 2
    assert atlas["sheet"]["rows"] == 3
    assert atlas["sheet"]["width"] == 2 * 32 + 2  # two cells, one gap


def test_trim_crops_the_padded_sprites_into_smaller_boxes(sprites):
    stage = PackStage(sprites)

    loose = {f["name"]: f for f in stage.layout({"mode": "packed"})["frames"]}
    trimmed = {f["name"]: f for f in stage.layout({"mode": "packed", "trim": True})["frames"]}

    assert loose["padded_00"]["w"] == 32
    assert trimmed["padded_00"]["w"] == 16
    assert trimmed["padded_00"]["source"] == {"w": 32, "h": 32, "offset_x": 8, "offset_y": 8}


def test_the_preview_is_a_png_no_wider_than_the_page_needs(tmp_path):
    folder = tmp_path / "wide"
    folder.mkdir()
    for index in range(4):
        scene(index, size=900).save(folder / f"wide_{index:02d}.png")

    body = PackStage(folder).preview({})
    assert body[:8] == b"\x89PNG\r\n\x1a\n"
    with Image.open(BytesIO(body)) as preview:
        assert preview.width == 1280


def test_a_cell_or_colour_that_cannot_be_read_is_refused():
    with pytest.raises(ValueError, match="cell must look like"):
        parse_cell("12")
    with pytest.raises(ValueError, match="not a colour"):
        parse_color("sparkly")


@pytest.mark.parametrize(
    "knobs, error, complaint",
    [
        ({"padding": -1}, ValueError, "padding must be >= 0"),
        ({"mode": "spiral"}, ValueError, "mode must be one of"),
        ({"exports": ["flash"]}, ValueError, "exports must be among"),
        ({"exports": "godot"}, ValueError, "exports must be among"),
        ({"pixel_snap": True, "pixel_size": 0}, ValueError, "pixel size must be >= 1"),
        ({"pixel_snap": True, "colors": 999}, ValueError, "colors must be 256 or fewer"),
    ],
)
def test_a_bad_knob_is_refused_rather_than_guessed_at(knobs, error, complaint):
    with pytest.raises(error, match=complaint):
        pack_settings(knobs)


def test_save_writes_the_sheet_and_atlas_pack_sprites_would(sprites, tmp_path):
    stage = PackStage(sprites)
    output = tmp_path / "out" / "sheet.png"

    atlas = stage.save({"mode": "grid", "columns": 2}, output)

    assert output.is_file()
    sidecar = output.with_suffix(".json")
    assert json.loads(sidecar.read_text()) == {
        k: v for k, v in atlas.items() if k != "animations_changed"
    }
    assert atlas["animations"] == [] and atlas["animations_changed"] == []
    with Image.open(output) as sheet:
        assert sheet.size == (64, 96)

    with pytest.raises(FileExistsError):
        stage.save({}, output)


def test_forced_save_writes_over_the_earlier_sheet(sprites, tmp_path):
    output = tmp_path / "sheet.png"
    PackStage(sprites).save({}, output)

    PackStage(sprites, force=True).save({"mode": "grid", "columns": 1}, output)

    with Image.open(output) as sheet:
        assert sheet.size == (32, 192)


def test_a_save_also_writes_the_engine_exports_it_is_asked_for(sprites, tmp_path):
    output = tmp_path / "sheet.png"
    atlas = PackStage(sprites).save({"exports": ["godot", "unity"]}, output)

    assert [e["file"] for e in atlas["exports"]] == ["sheet.tres", "sheet.png.meta"]
    # With no animations made yet, the engine files play the whole sheet under its name.
    tres = (tmp_path / "sheet.tres").read_text(encoding="utf-8")
    assert '"name": &"sheet"' in tres
    assert (tmp_path / "sheet.png.meta").is_file()
    assert not (tmp_path / "sheet.aseprite.json").exists()


def test_packing_again_keeps_the_animations_and_the_exports_carry_them(sprites, tmp_path):
    output = tmp_path / "sheet.png"
    PackStage(sprites).save({}, output)
    set_animations(
        output.with_suffix(".json"),
        [
            {"name": "idle", "frames": [0, 1], "durations": [100, 100], "loop": 0},
            {"name": "tail", "frames": [4, 5], "durations": [100, 300], "loop": 1},
            {"name": "end", "frames": [5], "durations": [300], "loop": 1},
        ],
    )
    fewer = tmp_path / "fewer"
    fewer.mkdir()
    for path in sorted(sprites.iterdir())[:5]:
        (fewer / path.name).write_bytes(path.read_bytes())

    atlas = PackStage(fewer, force=True).save({"exports": ["godot"]}, output)

    # Frame 5 is gone: "tail" loses it, "end" has nothing left and goes.
    assert [(a["name"], a["frames"], a["durations"]) for a in atlas["animations"]] == [
        ("idle", [0, 1], [100, 100]),
        ("tail", [4], [100]),
    ]
    assert atlas["animations_changed"] == ["tail", "end"]
    tres = (tmp_path / "sheet.tres").read_text(encoding="utf-8")
    assert '&"idle"' in tres and '&"tail"' in tres and '&"end"' not in tres


def test_an_export_already_on_disk_refuses_the_save_before_anything_is_written(sprites, tmp_path):
    output = tmp_path / "sheet.png"
    (tmp_path / "sheet.tres").write_text("mine", encoding="utf-8")

    with pytest.raises(FileExistsError, match=r"sheet\.tres"):
        PackStage(sprites).save({"exports": ["godot"]}, output)
    assert not output.exists()
    PackStage(sprites, force=True).save({"exports": ["godot"]}, output)
    assert (tmp_path / "sheet.tres").read_text(encoding="utf-8") != "mine"


def painted(folder, count=2, block=8):
    """Pixel art the way an image model paints it: 8x8 blocks, soft at the edges."""
    from PIL import ImageFilter

    folder.mkdir()
    for n in range(count):
        art = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
        for y in range(4, 20):
            for x in range(5, 19):
                art.putpixel(
                    (x, y),
                    [(30, 30, 30, 255), (190, 120, 60, 255), (240, 220, 190, 255)][
                        (x * 7 + y * 3 + n) % 3
                    ],
                )
        big = art.resize((24 * block, 24 * block), Image.NEAREST)
        big.filter(ImageFilter.GaussianBlur(0.8)).save(folder / f"walk_{n}.png")
    return folder


def test_pixel_snap_lays_out_the_frames_at_their_true_size(tmp_path):
    stage = PackStage(painted(tmp_path / "painted"))
    plain = stage.layout({})
    snapped = stage.layout({"pixel_snap": True, "colors": 3})

    assert plain["frames"][0]["w"] == 192
    assert snapped["frames"][0]["w"] <= 24
    assert snapped["pixel_snap"]["size"] == 8 and snapped["pixel_snap"]["detected"] is True
    assert len(snapped["pixel_snap"]["palette"]) <= 3
    assert "pixel_snap" not in plain
    # Colours without snapping on are not applied: the switch governs the section.
    assert "pixel_snap" not in stage.layout({"colors": 3})


def test_the_snap_preview_shows_one_frame_before_and_after(tmp_path):
    stage = PackStage(painted(tmp_path / "painted"))
    with Image.open(
        BytesIO(stage.snap_preview({"pixel_snap": True, "pixel_size": 8}, 1, height=96))
    ) as pair:
        # Both halves 96 tall and square, with an 8 px gap between them.
        assert pair.size == (96 + 8 + 96, 96)


def test_a_snapped_save_writes_the_small_sheet(tmp_path):
    stage = PackStage(painted(tmp_path / "painted"))
    output = tmp_path / "sheet.png"
    atlas = stage.save(
        {"pixel_snap": True, "keep_size": True, "trim": True, "mode": "packed"}, output
    )
    assert atlas["pixel_snap"]["keep_size"] is True
    with Image.open(output) as sheet:
        assert sheet.width < 2 * 192  # trimmed on the clean pixels


def test_a_blank_pixel_size_means_auto_and_is_off_unless_switched_on():
    assert pack_settings({"pixel_snap": True, "pixel_size": ""}).pixel_size == "auto"
    assert pack_settings({"pixel_size": 8}).pixel_size is None  # off unless switched on


def test_only_the_latest_snapped_sets_are_kept_in_memory(tmp_path):
    from sprite_workbench.pack import SNAPPED_KEPT

    stage = PackStage(painted(tmp_path / "painted"))
    for colors in (2, 3, 4, 5):
        stage.layout({"pixel_snap": True, "pixel_size": 8, "colors": colors})
    snapped = [key for key, info in stage._snapped.items() if info is not None]
    assert len(snapped) == SNAPPED_KEPT
    assert snapped[-1][:4] == (False, 8, 5, False)  # then the frames it was snapped from
    assert (False, None, None, False, _stamped(stage.paths)) in stage._sources  # the plain stay


# ---- other sets on the sheet (a character atlas) -----------------------------------------


class Found:
    """The host's other frame sets, as compose's Layers names them."""

    def __init__(self, **folders: Path) -> None:
        self.found = folders

    def names(self):
        return list(self.found)

    def folder(self, name):
        return self.found[name]


def a_set(root: Path, name: str, count: int, seed: int) -> Path:
    folder = root / name
    folder.mkdir()
    for index in range(count):
        scene(seed + index, size=32).save(folder / f"frame_{index + 1:04d}.png")
    return folder


def test_other_sets_follow_the_open_ones_frames(sprites, tmp_path):
    run = a_set(tmp_path, "fox-run", 3, 40)
    stage = PackStage(sprites)

    atlas = stage.layout(
        {"sets": [{"set": "fox-run", "animation": "run"}]}, Found(**{"fox-run": run})
    )

    assert len(atlas["frames"]) == 9
    assert atlas["sets"] == [
        {"set": "sprites", "animation": "sprites", "first": 0, "count": 6, "own": True},
        {"set": "fox-run", "animation": "run", "first": 6, "count": 3, "own": False},
    ]


def test_a_joined_sets_frame_written_over_is_read_again(sprites, tmp_path):
    # Another set on the sheet is edited in its own tab: the same names, new pixels. The preview
    # and the save must pack the new ones, not the ones read before.
    run = a_set(tmp_path, "fox-run", 2, 40)
    found = Found(**{"fox-run": run})
    knobs = {"columns": 8, "sets": [{"set": "fox-run", "animation": "run"}]}
    stage = PackStage(sprites)
    before = stage.preview(knobs, found)

    scene(99, size=32).save(run / "frame_0001.png")

    assert stage.preview(knobs, found) != before


def test_a_saved_sheet_gets_an_animation_per_set_and_remembers_them(sprites, tmp_path):
    run = a_set(tmp_path, "fox-run", 3, 40)
    hop = a_set(tmp_path, "fox-hop", 2, 50)
    found = Found(**{"fox-run": run, "fox-hop": hop})
    out = tmp_path / "sheets" / "sprites.png"
    knobs = {
        "own_animation": "idle",
        "sets": [{"set": "fox-run", "animation": "run"}, {"set": "fox-hop", "animation": "hop"}],
        "exports": ["godot"],
    }

    PackStage(sprites).save(knobs, out, layers=found)

    atlas = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
    played = {a["name"]: a["frames"] for a in atlas["animations"]}
    assert played == {"idle": [0, 1, 2, 3, 4, 5], "run": [6, 7, 8], "hop": [9, 10]}
    assert [s["set"] for s in atlas["sets"]] == ["sprites", "fox-run", "fox-hop"]
    assert atlas["sets"][1]["folder"] == str(run)
    assert '&"run"' in out.with_suffix(".tres").read_text(encoding="utf-8")
    from sprite_workbench.pack import sheet_sets

    assert sheet_sets(out.with_suffix(".json")) == [
        {"set": "sprites", "animation": "idle", "first": 0, "count": 6, "own": True},
        {"set": "fox-run", "animation": "run", "first": 6, "count": 3, "own": False},
        {"set": "fox-hop", "animation": "hop", "first": 9, "count": 2, "own": False},
    ]


def test_the_open_sets_frames_may_sit_after_another_sets(sprites, tmp_path):
    # Sets dragged into another order (sheet canvas, O1): the open set's own frames moved second.
    run = a_set(tmp_path, "fox-run", 3, 40)
    hop = a_set(tmp_path, "fox-hop", 2, 50)
    found = Found(**{"fox-run": run, "fox-hop": hop})
    out = tmp_path / "sprites.png"
    both = [{"set": "fox-run", "animation": "run"}, {"set": "fox-hop", "animation": "hop"}]
    PackStage(sprites).save({"sets": both, "own_animation": "idle"}, out, layers=found)

    result = PackStage(sprites).save(
        {"sets": both, "own_animation": "idle", "own_at": 1}, out, force=True, layers=found
    )

    played = {a["name"]: a["frames"] for a in result["animations"]}
    assert played == {"idle": [3, 4, 5, 6, 7, 8], "run": [0, 1, 2], "hop": [9, 10]}
    from sprite_workbench.pack import sheet_sets

    assert sheet_sets(out.with_suffix(".json")) == [
        {"set": "fox-run", "animation": "run", "first": 0, "count": 3, "own": False},
        {"set": "sprites", "animation": "idle", "first": 3, "count": 6, "own": True},
        {"set": "fox-hop", "animation": "hop", "first": 9, "count": 2, "own": False},
    ]
    with pytest.raises(ValueError, match="own_at must be from 0 to 2"):
        PackStage(sprites).layout({"sets": both, "own_at": 3}, found)


def test_a_sheet_saved_before_the_open_set_could_move_has_it_first(tmp_path):
    from sprite_workbench.pack import sheet_sets

    atlas = tmp_path / "old.json"
    atlas.write_text(
        json.dumps(
            {
                "sets": [
                    {"set": "a", "animation": "a", "first": 0, "count": 2},
                    {"set": "b", "animation": "b", "first": 2, "count": 1},
                ]
            }
        ),
        encoding="utf-8",
    )

    assert [s["own"] for s in sheet_sets(atlas)] == [True, False]


def test_an_animation_moves_with_its_set_when_the_sheet_is_packed_again(sprites, tmp_path):
    run = a_set(tmp_path, "fox-run", 3, 40)
    hop = a_set(tmp_path, "fox-hop", 2, 50)
    found = Found(**{"fox-run": run, "fox-hop": hop})
    out = tmp_path / "sprites.png"
    both = [{"set": "fox-run", "animation": "run"}, {"set": "fox-hop", "animation": "hop"}]
    PackStage(sprites).save({"sets": both}, out, layers=found)
    # Retimed in the animations view: the hop plays its last frame twice, slower.
    set_animations(
        out.with_suffix(".json"),
        [
            {"name": "sprites", "frames": [0, 1], "durations": [80, 80], "loop": 0},
            {"name": "hop", "frames": [9, 10, 10], "durations": [100, 200, 200], "loop": 0},
        ],
    )

    result = PackStage(sprites).save({"sets": both[1:]}, out, force=True, layers=found)

    played = {a["name"]: (a["frames"], a["durations"]) for a in result["animations"]}
    assert played["hop"] == ([6, 7, 7], [100, 200, 200])
    assert played["sprites"] == ([0, 1], [80, 80])
    assert "run" not in played
    assert result["animations_changed"] == []


def test_frame_data_waits_for_a_sheet_of_one_set(sprites, tmp_path):
    run = a_set(tmp_path, "fox-run", 3, 40)

    with pytest.raises(ValueError, match="one set's frames"):
        PackStage(sprites).layout(
            {"frame_data": True, "sets": [{"set": "fox-run"}]}, Found(**{"fox-run": run})
        )


def test_a_set_that_is_not_there_or_named_twice_is_refused(sprites, tmp_path):
    run = a_set(tmp_path, "fox-run", 3, 40)
    stage = PackStage(sprites)

    with pytest.raises(KeyError):
        stage.layout({"sets": [{"set": "fox-gone"}]}, Found(**{"fox-run": run}))
    with pytest.raises(ValueError, match="twice"):
        stage.layout(
            {"sets": [{"set": "fox-run"}, {"set": "fox-run", "animation": "again"}]},
            Found(**{"fox-run": run}),
        )
    with pytest.raises(ValueError, match="called run"):
        stage.layout(
            {"own_animation": "run", "sets": [{"set": "fox-run", "animation": "run"}]},
            Found(**{"fox-run": run}),
        )


# ---- one picture on the sheet (sheet canvas 2026-11-03, M3) -----------------------------------


def a_picture(colour=(240, 120, 30, 255), size=(24, 20)) -> bytes:
    buffer = BytesIO()
    Image.new("RGBA", size, colour).save(buffer, "PNG")
    return buffer.getvalue()


def test_a_picture_is_kept_by_its_file_name_and_joins_the_sheet_as_one_cell(sprites, tmp_path):
    stage = PackStage(sprites, pictures=tmp_path / "pictures")
    kept = stage.keep_picture("Fire ball!.png", a_picture())
    assert kept == {"picture": "Fire ball", "width": 24, "height": 20}
    # The same pixels answer the name they have; other pixels take the next free one.
    assert stage.keep_picture("Fire ball!.png", a_picture())["picture"] == "Fire ball"
    other = stage.keep_picture("Fire ball.png", a_picture((0, 0, 0, 255)))
    assert other["picture"] == "Fire ball-2"

    out = tmp_path / "sheets" / "sprites.png"
    result = stage.save({"sets": [{"picture": "Fire ball"}]}, out)

    atlas = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
    assert len(atlas["frames"]) == 7
    assert atlas["sets"][1] == {
        "set": "picture:Fire ball",
        "picture": "Fire ball",
        "animation": "Fire ball",
        "folder": str(tmp_path / "pictures"),
        "own": False,
        "first": 6,
        "count": 1,
    }
    played = {a["name"]: a["frames"] for a in result["animations"]}
    assert played["Fire ball"] == [6]
    from sprite_workbench.pack import sheet_sets

    assert sheet_sets(out.with_suffix(".json"))[1]["picture"] == "Fire ball"


def test_a_picture_that_is_not_kept_or_not_a_picture_is_refused(sprites, tmp_path):
    stage = PackStage(sprites, pictures=tmp_path / "pictures")
    with pytest.raises(KeyError):
        stage.layout({"sets": [{"picture": "gone"}]})
    with pytest.raises(KeyError):
        stage.layout({"sets": [{"picture": "../sprites/solid_00", "animation": "x"}]})
    with pytest.raises(ValueError, match="not a picture"):
        stage.keep_picture("x.png", b"not a png")
    with pytest.raises(ValueError, match="cannot keep pictures"):
        PackStage(sprites).keep_picture("x.png", a_picture())


# ---- the frames' order on the sheet (sheet canvas 2026-11-03, F2a) -----------------------------


def test_frames_sit_on_the_sheet_in_the_order_given_and_the_files_stay(sprites):
    stage = PackStage(sprites)
    order = ["solid_02.png", "padded_00.png"]

    atlas = stage.layout({"frame_order": {"sprites": order}})

    files = [f["file"] for f in atlas["frames"]]
    assert files == [
        "solid_02.png",
        "padded_00.png",
        "padded_01.png",
        "solid_00.png",
        "solid_01.png",
        "solid_03.png",
    ]
    assert atlas["sets"][0]["order"] == files
    assert sorted(p.name for p in sprites.iterdir()) == sorted(files)
    with pytest.raises(ValueError, match="frame_order"):
        stage.layout({"frame_order": {"sprites": "solid_02.png"}})


def test_a_new_order_moves_every_saved_animation_with_its_pictures(sprites, tmp_path):
    out = tmp_path / "sheets" / "sprites.png"
    PackStage(sprites).save({}, out)
    atlas_file = out.with_suffix(".json")
    files = [f["file"] for f in json.loads(atlas_file.read_text(encoding="utf-8"))["frames"]]
    set_animations(
        atlas_file,
        [
            {
                "name": "walk",
                "frames": [4, 5, 5],
                "durations": [100, 100, 100],
                "loop": 0,
                "knobs": {"frames": [4, 5], "runs": [{"start": 1, "end": 1, "times": 2}]},
            },
            {"name": "all", "frames": [0, 1, 2], "durations": [90, 90, 90], "loop": 0},
        ],
    )

    # The last frame put first: every other frame moves a place on.
    order = [files[5], *files[:5]]
    result = PackStage(sprites).save({"frame_order": {"sprites": order}}, out, force=True)

    atlas = json.loads(atlas_file.read_text(encoding="utf-8"))
    assert [f["file"] for f in atlas["frames"]] == order
    by_name = {a["name"]: a for a in result["animations"]}
    assert by_name["walk"]["frames"] == [5, 0, 0]
    assert by_name["walk"]["knobs"]["frames"] == [5, 0]
    assert by_name["walk"]["knobs"]["runs"] == [{"start": 1, "end": 1, "times": 2}]
    assert by_name["all"]["frames"] == [1, 2, 3]
    assert result["animations_changed"] == []
    assert atlas["sets"] == [
        {
            "set": "sprites",
            "animation": "sprites",
            "folder": str(sprites),
            "own": True,
            "first": 0,
            "count": 6,
            "order": order,
        }
    ]
    played = [[atlas["frames"][i]["file"] for i in a["frames"]] for a in atlas["animations"]]
    assert played[0] == [files[4], files[5], files[5]]

    # Back to the files' order: the animations follow again, and the order leaves the atlas.
    result = PackStage(sprites).save({}, out, force=True)
    by_name = {a["name"]: a for a in result["animations"]}
    assert by_name["walk"]["frames"] == [4, 5, 5]
    assert "sets" not in json.loads(atlas_file.read_text(encoding="utf-8"))


# ---- frames taken off the sheet (they stay in their set) ---------------------------------------


def test_frames_left_out_stay_in_the_set_and_off_the_sheet(sprites, tmp_path):
    stage = PackStage(sprites)
    atlas = stage.layout({"left_out": {"sprites": ["solid_01.png", "padded_00.png"]}})

    files = [f["file"] for f in atlas["frames"]]
    assert files == ["padded_01.png", "solid_00.png", "solid_02.png", "solid_03.png"]
    assert atlas["sets"][0]["left_out"] == ["padded_00.png", "solid_01.png"]
    assert "order" not in atlas["sets"][0]
    assert (sprites / "solid_01.png").exists()

    out = tmp_path / "sheets" / "sprites.png"
    PackStage(sprites).save({"left_out": {"sprites": ["solid_01.png"]}}, out)
    saved = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
    assert len(saved["frames"]) == 5
    assert saved["sets"][0]["left_out"] == ["solid_01.png"]
    assert sheet_sets(out.with_suffix(".json"))[0]["left_out"] == ["solid_01.png"]


def test_leaving_out_every_frame_or_a_malformed_list_is_refused(sprites):
    stage = PackStage(sprites)
    every = [p.name for p in sprites.iterdir()]
    with pytest.raises(Invalid) as all_out:
        stage.layout({"left_out": {"sprites": every}})
    assert all_out.value.code == "pack.all_left_out"
    with pytest.raises(Invalid) as bad:
        stage.layout({"left_out": {"sprites": "solid_01.png"}})
    assert bad.value.code == "pack.left_out_malformed"
