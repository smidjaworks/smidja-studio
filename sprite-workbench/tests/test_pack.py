"""The pack stage: the packer's geometry, the preview, and the real write."""

from __future__ import annotations

import json
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image

from sprite_workbench.pack import PackStage, pack_settings, parse_cell, parse_color

from conftest import scene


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


def test_a_bad_knob_is_refused_rather_than_guessed_at(sprites):
    with pytest.raises(ValueError, match="cell must look like"):
        parse_cell("12")
    with pytest.raises(ValueError, match="not a colour"):
        parse_color("sparkly")
    with pytest.raises(ValueError, match="padding must be >= 0"):
        pack_settings({"padding": -1})
    with pytest.raises(ValueError, match="mode must be one of"):
        pack_settings({"mode": "spiral"})


def test_save_writes_the_sheet_and_atlas_pack_sprites_would(sprites, tmp_path):
    stage = PackStage(sprites)
    output = tmp_path / "out" / "sheet.png"

    atlas = stage.save({"mode": "grid", "columns": 2}, output)

    assert output.is_file()
    sidecar = output.with_suffix(".json")
    assert json.loads(sidecar.read_text()) == atlas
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
    atlas = PackStage(sprites).save(
        {"exports": ["godot", "unity"], "animation": "walk", "fps": 8, "loop": False}, output
    )

    assert [e["file"] for e in atlas["exports"]] == ["sheet.tres", "sheet.png.meta"]
    tres = (tmp_path / "sheet.tres").read_text(encoding="utf-8")
    assert '"name": &"walk"' in tres and '"speed": 8.0' in tres and '"loop": false' in tres
    assert (tmp_path / "sheet.png.meta").is_file()
    assert not (tmp_path / "sheet.aseprite.json").exists()


def test_an_export_already_on_disk_refuses_the_save_before_anything_is_written(sprites, tmp_path):
    output = tmp_path / "sheet.png"
    (tmp_path / "sheet.tres").write_text("mine", encoding="utf-8")

    with pytest.raises(FileExistsError, match="sheet.tres"):
        PackStage(sprites).save({"exports": ["godot"]}, output)
    assert not output.exists()
    PackStage(sprites, force=True).save({"exports": ["godot"]}, output)
    assert (tmp_path / "sheet.tres").read_text(encoding="utf-8") != "mine"


def test_bad_export_knobs_are_refused(sprites):
    with pytest.raises(ValueError, match="exports must be among"):
        pack_settings({"exports": ["flash"]})
    with pytest.raises(TypeError, match="exports must be a list"):
        pack_settings({"exports": "godot"})
    with pytest.raises(ValueError, match="fps must be above 0"):
        pack_settings({"exports": ["godot"], "fps": 0})
    assert pack_settings({"fps": ""}).fps == 12.0
