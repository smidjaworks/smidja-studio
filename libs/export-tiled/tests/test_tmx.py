"""A level as a Tiled map: what Tiled reads of it, read back as XML, and the map byte for byte
(``tests/golden/level.tmx``, the map of ``tests/golden/level.json``; a change on purpose rewrites it)."""

import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from export_tiled import ADAPTER, FLIPPED_H, map_file, render_level
from export_tiled.tmx import cell_size

GOLDEN = Path(__file__).parent / "golden"


def _level() -> dict:
    return json.loads((GOLDEN / "level.json").read_text(encoding="utf-8"))


def _map(level: dict | None = None) -> ET.Element:
    written = render_level(level or _level())
    return ET.fromstring(written.files[written.primary].encode("utf-8"))


def test_the_map_is_as_it_was():
    written = render_level(_level())
    assert written.primary == "levels/moss_cave/moss_cave.tmx" == map_file("levels/moss_cave")
    assert written.files[written.primary].encode("utf-8") == (GOLDEN / "level.tmx").read_bytes()


def test_the_map_is_the_level_in_cells():
    root = _map()
    assert (root.get("tilewidth"), root.get("width"), root.get("height")) == ("32", "20", "10")
    names = [(child.tag, child.get("name")) for child in root if child.tag != "properties"]
    assert names == [
        ("tileset", "ground"),
        ("tileset", "pictures"),
        ("imagelayer", "sky"),
        ("layer", "ground"),
        ("objectgroup", "props"),
        ("objectgroup", "sprites"),
        ("imagelayer", "mist"),
        ("objectgroup", "markers"),
    ]


def test_a_background_scrolls_and_repeats_and_its_pictures_are_named_from_the_map():
    sky = _map().find("imagelayer[@name='sky']")
    assert (sky.get("parallaxx"), sky.get("repeatx")) == ("0.1", "1")
    assert sky.find("image").get("source") == "backgrounds/sky.png"
    assert sky.find("properties/property[@name='scale']").get("value") == "2"


def test_painted_cells_point_at_their_tiles_and_solid_tiles_have_a_box():
    root = _map()
    rows = [row.strip() for row in root.find("layer/data").text.strip().split("\n")]
    assert rows[9].startswith("1,2,0,")  # [0, 9, 0, 0] and [1, 9, 1, 0]: gids 1 and 2
    tileset = root.find("tileset[@name='ground']")
    assert (tileset.get("tilerendersize"), tileset.get("columns")) == ("grid", "4")
    solid = tileset.find("tile[@id='0']")
    assert solid.find("properties/property[@name='one_way']").get("value") == "true"
    assert solid.find("objectgroup/object").get("width") == "16"


def test_a_sprite_shows_its_first_frame_with_its_pivot_on_its_point():
    root = _map()
    imp = root.find("objectgroup[@name='sprites']/object[@name='Moss Imp']")
    first = int(root.find("tileset[@name='pictures']").get("firstgid"))
    assert int(imp.get("gid")) & FLIPPED_H
    # 32 px frame at 1.5, pivot (12, 30) flipped: the frame's left is at 300 - (32 - 12) * 1.5.
    assert (imp.get("x"), imp.get("y"), imp.get("width")) == ("270", "291", "48")
    tile = root.find(
        f"tileset[@name='pictures']/tile[@id='{(int(imp.get('gid')) & ~FLIPPED_H) - first}']"
    )
    assert (tile.get("x"), tile.get("width")) == ("0", "32")
    assert imp.find("properties/property[@name='animation']").get("value") == "idle"


def test_a_prop_stands_on_its_bottom_middle():
    crate = _map().find("objectgroup[@name='props']/object[@name='crate']")
    assert (crate.get("x"), crate.get("y"), crate.get("width")) == ("90", "288", "20")
    assert crate.find("properties/property[@name='solid']").get("value") == "true"


@pytest.mark.parametrize(
    ("change", "cell"),
    [({"tile": 24}, 24), ({}, 32)],
    ids=["the level's cell", "the first tile layer's drawn tile"],
)
def test_the_map_s_cell_is_the_level_s(change, cell):
    level = _level()
    level.pop("tile")
    assert cell_size({**level, **change}) == cell


def test_the_adapter_takes_any_folder_and_names_files_by_their_path():
    assert ADAPTER.recognises is None and not ADAPTER.writes("sheet")
    assert ADAPTER.level.reference("levels/a/a.tmx") == "levels/a/a.tmx"
    assert ".gif" not in ADAPTER.level.pictures
