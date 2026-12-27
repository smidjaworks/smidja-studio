"""A tileset as a file of its own (``.tsj``, Tiled 1.10+), which any number of maps name.

Two kinds, as Tiled has them:

* a :class:`Strip`: tiles of one size side by side in one picture, tile 0 the first from the left;
* a :class:`Collection`: every tile a picture of its own, or a rectangle of one, named where it lies.

Maps point at a tile by its id, so an id must never come to mean another tile. A file written here
keeps every id ever given, by the tile's name, in one property of the tileset (``TILE_IDS``), which
Tiled keeps when a person saves it there. Nothing else in the file can say it: a class can be typed
over in Tiled, and of a tile that was taken away nothing is left. The property is also how such a
file is told from one made by hand.

A file that is there already is read (:func:`read_tileset`, also as Tiled saves it) and handed to
the writer, which keeps what a person set in Tiled and it is told nothing of: terrain sets,
animations, probabilities, shapes, a class or properties. What it is told goes in, and what the
file said instead is named (``Merged.replaced``).
"""

from __future__ import annotations

import json
import re
from collections.abc import Container, Mapping
from dataclasses import dataclass
from typing import Literal, cast

from .marks import ONE_WAY, SOLID, solid_box, solid_marks
from .merging import Merged, merged_rows, was
from .values import Value, objects, read_object, whole

TILE_IDS = "tile_ids"
Collision = Literal["solid", "one_way"]
Rect = tuple[int, int, int, int]
_Row = dict[str, object]
# Where a tile placed as an object has its point, in Tiled's words.
ALIGNMENTS = (
    "unspecified",
    "topleft",
    "top",
    "topright",
    "left",
    "center",
    "right",
    "bottomleft",
    "bottom",
    "bottomright",
)

_ENUM = "propertytype"  # how a property names its enum in this file
_NAMED = re.compile(r"(.+) \[(\d+), (\d+), (\d+), (\d+)\]", re.DOTALL)
# What the writer says of a tile; every other key of an earlier file stays.
_TILE_KEYS = frozenset(
    ("id", "type", "class", "properties", "objectgroup", "image", "imagewidth", "imageheight")
) | frozenset(("x", "y", "width", "height"))
# What is only true of a tileset's own kind, and goes when a file becomes one of the other.
_KIND_KEYS = frozenset(
    ("tiles", "tilewidth", "tileheight", "columns", "margin", "spacing", "grid", "image")
) | frozenset(("imagewidth", "imageheight", "transparentcolor"))
# What a person can set of a tileset in Tiled and the writer decides, by the words it is told in.
_DECIDED = {
    "name": "name",
    "objectalignment": "align",
    "image": "image",
    "margin": "margin",
    "spacing": "spacing",
}
# What an object says of itself when it is no box.
_NO_BOX = ("ellipse", "capsule", "point", "polygon", "polyline", "text", "gid", "template")


def picture_name(image: str, rect: Rect | None) -> str:
    """What a picture, or the rectangle of one, is called where tiles are named."""
    return image if rect is None else f"{image} [{', '.join(str(side) for side in rect)}]"


def named_picture(name: str) -> tuple[str, Rect | None]:
    """The picture, and the rectangle of it, that :func:`picture_name` called ``name``."""
    told = _NAMED.fullmatch(name)
    if told is None:
        return name, None
    x, y, width, height = (int(side) for side in told.groups()[1:])
    return told[1], (x, y, width, height)


@dataclass(frozen=True)
class StripTile:
    """A tile of a strip: its name (Tiled's class) and whether something stands on it."""

    name: str
    collision: Collision | None = None


@dataclass(frozen=True)
class Strip:
    """Tiles of the size ``tile`` in the picture ``image``, by their ids. ``ids`` are all that were
    ever given, by name: each has its place, and one no tile has any more is empty. ``align`` is
    None when nothing is said of it."""

    name: str
    tile: tuple[int, int]
    image: str
    tiles: Mapping[int, StripTile]
    ids: Mapping[str, int]
    align: str | None = None

    @property
    def places(self) -> int:
        return max(self.ids.values(), default=-1) + 1


@dataclass(frozen=True)
class PictureTile:
    """A picture (``image``, seen from the tileset's file) of ``size``, or the ``rect`` of it."""

    image: str
    size: tuple[int, int]
    rect: Rect | None = None
    kind: str | None = None  # Tiled's class; None when nothing is said of it
    properties: Mapping[str, Value] | None = None

    @property
    def shown(self) -> tuple[int, int]:
        return self.size if self.rect is None else self.rect[2:]

    @property
    def name(self) -> str:
        return picture_name(self.image, self.rect)


@dataclass(frozen=True)
class Collection:
    """Pictures by their tile ids; ``ids`` and ``align`` as a :class:`Strip` has them."""

    name: str
    tiles: Mapping[int, PictureTile]
    ids: Mapping[str, int]
    align: str | None = None


@dataclass(frozen=True)
class EarlierTile:
    """The picture a file gives a tile; a strip's tiles have none of their own."""

    image: str | None
    size: tuple[int, int] | None
    rect: Rect | None


@dataclass(frozen=True)
class Earlier:
    """A tileset file that is there already. ``ids`` are all it ever gave, by name; None when it
    was not written here, and ``strange`` says how that is told. ``strip`` when its tiles, each of
    the size ``tile``, lie in the one picture ``image``."""

    ids: Mapping[str, int] | None
    strange: str
    strip: bool
    tile: tuple[int, int] | None
    image: str | None
    tiles: Mapping[int, EarlierTile]
    content: Mapping[str, object]

    @property
    def next_id(self) -> int:
        """The first id no tile of it ever had. A strip's places are tiles without a word said."""
        places = (whole(self.content.get("tilecount")) or 0) if self.strip else 0
        given = () if self.ids is None else self.ids.values()
        return max([places, *(tile_id + 1 for tile_id in (*self.tiles, *given))])


def read_tileset(text: str) -> Earlier:
    """The tileset in ``text``, written here or by Tiled. A ValueError when it is none, or when it
    cannot be told what its tile ids are."""
    content = read_object(text)
    if content.get("type") != "tileset":
        raise ValueError('it is no tileset (its "type" is another)')
    tiles: dict[int, EarlierTile] = {}
    for row in objects(content.get("tiles"), "tiles"):
        tile_id = whole(row.get("id"))
        if tile_id is None:
            raise ValueError('one of its tiles has no "id"')
        tiles[tile_id] = _earlier_tile(row)
    ids, strange = _ids_of(content)
    image = content.get("image")
    wide, high = whole(content.get("tilewidth")), whole(content.get("tileheight"))
    return Earlier(
        ids=ids,
        strange=strange,
        strip=isinstance(image, str),
        tile=(wide, high) if wide and high else None,
        image=image if isinstance(image, str) else None,
        tiles=tiles,
        content=content,
    )


def _ids_of(content: Mapping[str, object]) -> tuple[dict[str, int] | None, str]:
    """The ids a tileset keeps, or why it is none written here."""
    rows = objects(content.get("properties"), "properties")
    told = next((row.get("value") for row in rows if row.get("name") == TILE_IDS), None)
    if told is None:
        return None, f'it has no property "{TILE_IDS}"'
    try:
        pairs: object = json.loads(str(told), object_pairs_hook=_Pairs)
    except ValueError:
        pairs = None
    if not isinstance(pairs, _Pairs):
        return None, f'its property "{TILE_IDS}" cannot be read'
    ids = {name: tile_id for name, one in pairs if (tile_id := whole(one)) is not None}
    if len(ids) < len(pairs):
        return None, f'its property "{TILE_IDS}" has a tile without an id, or one twice'
    if len(set(ids.values())) < len(ids):
        return None, f'its property "{TILE_IDS}" gives two tiles one id'
    return ids, ""


class _Pairs(list[tuple[str, object]]):
    """A JSON object with every key it says: of one said twice a dict would keep the last."""


def _earlier_tile(row: Mapping[str, object]) -> EarlierTile:
    image = row.get("image")
    wide, high = whole(row.get("imagewidth")), whole(row.get("imageheight"))
    x, y = whole(row.get("x", 0)), whole(row.get("y", 0))
    width, height = whole(row.get("width")), whole(row.get("height"))
    rect = None
    if x is not None and y is not None and width is not None and height is not None:
        rect = (x, y, width, height)
    return EarlierTile(
        image=image if isinstance(image, str) else None,
        size=None if wide is None or high is None else (wide, high),
        rect=rect,
    )


# ---- writing -------------------------------------------------------------------------------


def strip_text(strip: Strip, earlier: Earlier | None = None) -> Merged:
    """The strip's ``.tsj``; ``earlier`` is the file it is written over."""
    content = _content(earlier, strip=True)
    width, height = strip.tile
    said: dict[str, object] = {
        "name": strip.name,
        "tilewidth": width,
        "tileheight": height,
        "tilecount": strip.places,
        "columns": strip.places,
        "image": strip.image,
        "imagewidth": width * strip.places,
        "imageheight": height,
    }
    drawn = strip.tile if earlier is None or earlier.tile is None else earlier.tile
    before = _tiles_by_id(content)
    replaced: list[str] = []
    tiles: dict[int, dict[str, object]] = {}
    for tile_id, tile in strip.tiles.items():
        tiles[tile_id], told = _strip_tile(tile, strip.tile, drawn, before.get(tile_id))
        replaced += [f"{tile.name}: {one}" for one in told]
    names = {tile_id: tile.name for tile_id, tile in strip.tiles.items()}
    return _text(said, tiles, names, strip, content, replaced)


def _strip_tile(
    tile: StripTile, size: tuple[int, int], drawn: tuple[int, int], before: _Row | None
) -> tuple[dict[str, object], list[str]]:
    """A tile of a strip, and what an earlier one said instead; that one's box was ``drawn``."""
    said: dict[str, object] = {"type": tile.name}
    replaced: list[str] = []
    if before is None:
        before = {}
    elif _kind(before) != tile.name:
        replaced.append(was("class", _kind(before)))
    rows = objects(before.get("properties"), "properties")
    shape = _shape(before)
    if tile.collision is not None:
        rows, shape, told = _made_solid(tile.collision, rows, shape, size, drawn)
        replaced += told
    elif shape is not None and _is_ours(rows, shape, drawn):
        # Just as it is written here: the list had asked for it, and does so no longer.
        rows = [row for row in rows if not _is_mark(row)]
        shape = None
        replaced.append("the collision the list no longer has")
    if rows:
        said["properties"] = rows
    if shape is not None:
        said["objectgroup"] = shape
    return said, replaced


def _made_solid(
    collision: Collision,
    rows: list[_Row],
    shape: _Row | None,
    size: tuple[int, int],
    drawn: tuple[int, int],
) -> tuple[list[_Row], _Row, list[str]]:
    """The properties and the shape of a tile with ``collision``, and what they were instead."""
    marks = solid_marks(one_way=collision == "one_way")
    others = [row for row in rows if _is_mark(row) and row.get("name") not in marks]
    replaced = [was(str(row.get("name")), row.get("value")) for row in others]
    kept = [row for row in rows if row not in others]
    values = {name: Value("bool", value) for name, value in marks.items()}
    made, told = merged_rows(kept, values, _ENUM)
    replaced += told
    if shape is not None and any(_is_box(one, size) for one in _drawn_in(shape)):
        return made, shape, replaced
    if shape is not None and not _is_only_box(shape, drawn):
        replaced.append("a collision shape drawn in Tiled")
    return made, _collision(size), replaced


def _is_ours(rows: list[_Row], shape: _Row, size: tuple[int, int]) -> bool:
    """Whether a tile carries exactly the marks and the box a solid one is given here."""
    marks = {row.get("name"): row.get("value") for row in rows if _is_mark(row)}
    known = (solid_marks(one_way=False), solid_marks(one_way=True))
    return marks in known and _is_only_box(shape, size)


def _is_mark(row: _Row) -> bool:
    return row.get("name") in (SOLID, ONE_WAY)


def _shape(row: _Row) -> _Row | None:
    shape = row.get("objectgroup")
    return cast("_Row", shape) if isinstance(shape, dict) else None


def _drawn_in(shape: _Row) -> list[_Row]:
    return objects(shape.get("objects"), "objects")


def _is_box(one: _Row, size: tuple[int, int]) -> bool:
    place = tuple(one.get(side) for side in ("x", "y", "width", "height"))
    return place == (0, 0, *size) and not one.get("rotation") and not any(k in one for k in _NO_BOX)


def _is_only_box(shape: _Row, size: tuple[int, int]) -> bool:
    """Whether ``shape`` is the box written here and nothing else, with nothing said of it."""
    drawn = _drawn_in(shape)
    return len(drawn) == 1 and _is_box(drawn[0], size) and not (_kind(drawn[0]) or _told(drawn[0]))


def _told(one: _Row) -> object:
    return one.get("name") or one.get("properties")


def _collision(size: tuple[int, int]) -> _Row:
    box = {"name": "", "type": "", "rotation": 0, "visible": True, **solid_box(size)}
    return {
        "type": "objectgroup",
        "draworder": "index",
        "name": "",
        "objects": [box],
        "opacity": 1,
        "visible": True,
        "x": 0,
        "y": 0,
    }


def collection_text(collection: Collection, earlier: Earlier | None = None) -> Merged:
    """The collection's ``.tsj``; ``earlier`` is the file it is written over."""
    content = _content(earlier, strip=False)
    shown = [tile.shown for tile in collection.tiles.values()]
    said: dict[str, object] = {
        "name": collection.name,
        "tilewidth": max((width for width, _ in shown), default=1),
        "tileheight": max((height for _, height in shown), default=1),
        "tilecount": len(collection.tiles),
        # How Tiled lays them out for whoever picks one: a person's to choose.
        "columns": content.get("columns", 0),
        "grid": content.get("grid", {"orientation": "orthogonal", "width": 1, "height": 1}),
    }
    before = _tiles_by_id(content)
    replaced: list[str] = []
    tiles: dict[int, dict[str, object]] = {}
    for tile_id, tile in collection.tiles.items():
        tiles[tile_id], told = _picture_tile(tile, before.get(tile_id, {}))
        replaced += [f"{tile.name}: {one}" for one in told]
    names = {tile_id: tile.name for tile_id, tile in collection.tiles.items()}
    return _text(said, tiles, names, collection, content, replaced)


def _picture_tile(tile: PictureTile, before: _Row) -> tuple[_Row, list[str]]:
    said: dict[str, object] = {
        "image": tile.image,
        "imagewidth": tile.size[0],
        "imageheight": tile.size[1],
    }
    if tile.rect is not None:
        said |= dict(zip(("x", "y", "width", "height"), tile.rect, strict=True))
    kind = _kind(before)
    replaced = [was("class", kind)] if kind and tile.kind not in (None, kind) else []
    if tile.kind or kind:
        said["type"] = tile.kind or kind
    rows = objects(before.get("properties"), "properties")
    rows, told = merged_rows(rows, tile.properties or {}, _ENUM)
    if rows:
        said["properties"] = rows
    if "objectgroup" in before:
        said["objectgroup"] = before["objectgroup"]
    return said, replaced + told


def _kind(row: _Row) -> str:
    return str(row.get("type") or row.get("class") or "")  # Tiled 1.9 called it class


def _content(earlier: Earlier | None, *, strip: bool) -> _Row:
    """What an earlier file says; of one of the other kind, what is true of either."""
    if earlier is None:
        return {}
    if earlier.strip == strip:
        return dict(earlier.content)
    return {key: value for key, value in earlier.content.items() if key not in _KIND_KEYS}


def _tiles_by_id(content: _Row) -> dict[object, _Row]:
    return {row["id"]: row for row in objects(content.get("tiles"), "tiles")}


def _text(
    said: _Row,
    tiles: Mapping[int, _Row],
    names: Mapping[int, str],
    tileset: Strip | Collection,
    content: _Row,
    replaced: list[str],
) -> Merged:
    """The file: what an earlier one says besides (``content``), under what is ``said`` now. Its
    tiles stand as they stood there (a person can lay them out anew in Tiled), the new ones after
    them."""
    said = {**said, "margin": 0, "spacing": 0}
    if tileset.align is not None or not content:
        said["objectalignment"] = tileset.align or ALIGNMENTS[0]
    replaced = [
        *(
            was(word, content[key])
            for key, word in _DECIDED.items()
            if key in said and content.get(key, said[key]) not in (said[key], ALIGNMENTS[0])
        ),
        *replaced,
    ]
    before = _tiles_by_id(content)
    place = {tile_id: at for at, tile_id in enumerate(before)}
    rows: list[_Row] = []
    for tile_id in sorted(tiles, key=lambda one: (place.get(one, len(place)), one)):
        kept = {k: v for k, v in before.get(tile_id, {}).items() if k not in _TILE_KEYS}
        frames = _still_moving(kept, tiles)
        if frames:
            replaced.append(f"{names[tile_id]}: {_counted(frames, 'frame')} of its animation")
        rows.append({**kept, **tiles[tile_id], "id": tile_id})
    if "wangsets" in content:
        terrains = objects(content["wangsets"], "wangsets")
        said["wangsets"] = [_still_there(one, tiles, replaced) for one in terrains]
    ids = json.dumps(tileset.ids, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    properties = objects(content.get("properties"), "properties")
    file: dict[str, object] = {
        "version": "1.10",
        "tiledversion": "1.11.0",
        **content,
        "type": "tileset",
        **said,
        "properties": merged_rows(properties, {TILE_IDS: Value("string", ids)}, _ENUM)[0],
        "tiles": rows,
    }
    text = json.dumps(file, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    return Merged(text, tuple(replaced))


def _still_moving(tile: _Row, tiles: Container[object]) -> int:
    """Takes the frames of tiles that are gone out of ``tile``'s animation, and says how many."""
    frames = objects(tile.get("animation"), "animation")
    left = [frame for frame in frames if frame.get("tileid") in tiles]
    if len(left) < len(frames):
        tile["animation"] = left
        if not left:
            del tile["animation"]
    return len(frames) - len(left)


def _still_there(terrain: _Row, tiles: Container[object], replaced: list[str]) -> _Row:
    """A terrain set without the tiles that are gone, also as the picture it is shown by."""
    rows = objects(terrain.get("wangtiles"), "wangtiles")
    left = [row for row in rows if row.get("tileid") in tiles]
    made = _shown_by(terrain, tiles)
    if len(left) < len(rows):
        made["wangtiles"] = left
        gone = _counted(len(rows) - len(left), "tile")
        replaced.append(f'terrain set "{terrain.get("name")}": {gone}')
    if "colors" in terrain:
        colours = objects(terrain["colors"], "colors")
        made["colors"] = [_shown_by(one, tiles) for one in colours]
    return made


def _shown_by(one: _Row, tiles: Container[object]) -> _Row:
    gone = "tile" in one and one["tile"] not in tiles
    return {**one, "tile": -1} if gone else dict(one)


def _counted(count: int, what: str) -> str:
    return f"{count} {what}{'' if count == 1 else 's'}"
