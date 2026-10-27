"""The pack stage: the packer's geometry, the preview, and the real write."""

from __future__ import annotations

import json
from io import BytesIO
from pathlib import Path

import pytest
from conftest import scene
from PIL import Image

from sprite_packer import set_animations
from sprite_workbench.pack import PackStage, pack_settings, parse_cell, parse_color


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
        ({"exports": "godot"}, TypeError, "exports must be a list"),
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
    assert snapped[-1] == (False, 8, 5, False)
    assert (False, None, None, False) in stage._sources  # the plain frames stay
