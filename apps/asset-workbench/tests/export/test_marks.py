"""Each exported file says which game, and what in it, it was made from (exports/marks.py)."""

from __future__ import annotations

from io import BytesIO

import pytest
from conftest import get_json, post_json
from PIL import Image

from asset_workbench import game_ids
from asset_workbench.features.catalog.exports import marks
from export.test_godot_sync import _approved_idle, _godot, _open
from export.test_level_export import _game, _level


def _picture(kind: str, **options) -> tuple[bytes, Image.Image]:
    image = Image.effect_noise((9, 7), 80).convert("RGB")
    buffer = BytesIO()
    image.save(buffer, kind, **options)
    return buffer.getvalue(), Image.open(BytesIO(buffer.getvalue())).convert("RGB")


@pytest.mark.parametrize(
    ("kind", "options"),
    [("PNG", {}), ("JPEG", {}), ("WEBP", {}), ("WEBP", {"lossless": True})],
)
def test_a_marked_picture_opens_with_the_same_pixels(tmp_path, kind, options):
    data, before = _picture(kind, **options)
    path = tmp_path / f"a.{kind.lower()}"
    said = marks.made("prop", "g1", asset="ab12")

    path.write_bytes(marks.marked(path.name, data, said))

    with Image.open(path) as after:
        assert after.size == (9, 7) and after.convert("RGB").tobytes() == before.tobytes()
    assert marks.read(path) == {"game": "g1", "kind": "prop", "asset": "ab12"}


def test_a_synced_sheet_s_files_name_their_slot_and_set_and_sync_again_writes_nothing(
    bare_workbench, tmp_path
):
    folder = _godot(tmp_path)
    _open(bare_workbench, folder)
    _approved_idle(bare_workbench, tmp_path, folder / "smidja")

    status, done = post_json(bare_workbench.base, "/catalog/export/godot", {})
    assert status == 200, done

    slot = next(
        a
        for a in get_json(bare_workbench.base, "/catalog.json")["animations"]
        if a["status"] == "approved"
    )
    said = marks.read(folder / "art/moss_imp/idle.png")
    assert said["game"] == game_ids.read(folder / "smidja") and said["kind"] == "sheet"
    assert said["animation"] == slot["id"] and said["set"] == slot["source"]["set_id"]
    assert marks.read(folder / "art/moss_imp/idle.tres") == said
    assert marks.read(folder / "art/moss_imp/idle.json") == said
    # No name and no path, which would write the files again when they change.
    assert not any("/" in value or "imp" in value for value in said.values())
    _, again = post_json(bare_workbench.base, "/catalog/export/godot", {})
    assert again["written"] == []


def test_a_level_s_files_name_the_level_and_what_each_picture_is(workbench, tmp_path):
    game = _game(tmp_path)
    area = _level(workbench)

    status, done = post_json(
        workbench.base, "/levels/export", {"area_id": area, "folder": str(game)}
    )

    assert status == 200, done
    folder = game / "levels/moss_cave"
    scene = marks.read(folder / "moss_cave.tscn")
    assert scene["kind"] == "level" and scene["level"] == area
    tiles, tileset = (
        marks.read(folder / "tiles" / n) for n in ("cave_tiles.png", "cave_tiles_ground.tres")
    )
    assert tiles["kind"] == "tileset" and tiles == tileset and tiles["background"]
    assert marks.read(folder / "backgrounds/sky.png")["kind"] == "background"
    sheet = marks.read(folder / "sprites/moss_imp_anim.png")
    assert sheet["kind"] == "sheet" and sheet["animation"] and sheet["asset"]
    assert marks.read(folder / "sprites/moss_imp_anim.tres") == sheet


def test_a_file_that_says_nothing_or_is_gone_reads_as_nothing(tmp_path):
    for name, text in (
        ("a.json", "[1"),
        ("b.json", "[]"),
        ("c.tres", "[resource]\n"),
        ("d.png", "x"),
    ):
        (tmp_path / name).write_text(text, encoding="utf-8")
        assert marks.read(tmp_path / name) == {}
    assert marks.read(tmp_path / "gone.png") == {} and marks.made("sheet", None, set="x") == {}
