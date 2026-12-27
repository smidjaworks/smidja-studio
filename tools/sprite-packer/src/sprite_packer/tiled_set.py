"""Tilesets and a project for Tiled, made from a list (``tiled_list.py``) into one folder: a strip
of grounds (``<name>.png``) with its ``<name>.tsj``, a ``.tsj`` over pictures where they lie, and the
types in ``<project>.tiled-project``.

Maps point at a tile by its id, and an id once given never means another tile. So every tileset
keeps all the ids it ever gave, by the tiles' names (a ground's own, a picture's path and
rectangle), and that alone says which tile is which: one still in the list keeps its id, one put
back gets its old one, and a new one gets an id nothing ever had. How the files are written, and
what stays of the ones there, is ``export_tiled``'s.

:func:`plan_tiled_set` works everything out and writes nothing, so that what is wrong shows before
the first file is touched, a file in the way that is not this command's own among it;
:func:`write_tiled_set` then writes what differs from what is there.
"""

from __future__ import annotations

import os
from collections.abc import Hashable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from io import BytesIO
from pathlib import Path
from typing import TypedDict

from PIL import Image

from export_tiled import (
    Collection,
    Earlier,
    EarlierTile,
    Merged,
    PictureTile,
    Rect,
    Strip,
    StripTile,
    Value,
    collection_text,
    named_picture,
    picture_name,
    project_text,
    read_tileset,
    strip_text,
)

from .atomic import write_together
from .images import load
from .tiled_list import Ground, ListError, Thing, TiledList, Tileset, file_key

# A picture wider than this is one no program can be asked to draw; past WIDE many graphics cards
# take none.
MOST_WIDE = 65535
WIDE = 16384
# How many tiles a refusal names.
MOST_TOLD = 8


class TilesetMade(TypedDict):
    """What became of a tileset: how many tiles it has now, and by name which are new, which are
    back under the id they had before, and which went. ``replaced`` is what the file said, set in
    Tiled most likely, and no longer does."""

    name: str
    file: str
    tiles: int
    new: list[str]
    back: list[str]
    taken_away: list[str]
    replaced: list[str]


class TiledSetMade(TypedDict):
    """What became of a list; ``written`` are the files that differ from what was there."""

    output: str
    written: list[str]
    unchanged: list[str]
    tilesets: list[TilesetMade]
    project: str | None
    enums: int
    types: int
    project_replaced: list[str]


@dataclass(frozen=True)
class Planned:
    """A file as it will be; ``there`` when there is one already."""

    path: Path
    data: bytes
    there: bool


@dataclass(frozen=True)
class Plan:
    output: Path
    files: tuple[Planned, ...]
    tilesets: tuple[TilesetMade, ...]
    project: str | None
    enums: int
    types: int
    project_replaced: tuple[str, ...] = ()
    wide: tuple[str, ...] = ()  # strips wider than WIDE


@dataclass
class _Seen:
    """What shows on the way: what is wrong with the list, the files in the way that this command
    did not write, and strips wider than ``WIDE``."""

    problems: list[str] = field(default_factory=list[str])
    strange: list[str] = field(default_factory=list[str])
    wide: list[str] = field(default_factory=list[str])


@dataclass(frozen=True)
class _Ids:
    """The ids of the list's tiles, in their order, and all that were ever given, by name."""

    given: Sequence[int]
    ever: Mapping[str, int]


# ---- working it out ------------------------------------------------------------------------


def plan_tiled_set(listed: TiledList, output: str | Path | None = None) -> Plan:
    """What ``listed`` makes in ``output`` (the list's own folder when left out). A
    :class:`ListError` when a picture cannot be cut or would be written over; a ValueError when a
    file is in the way that this command did not write, or one whose ids would be lost."""
    into = Path(output) if output else listed.source.parent
    if into.exists() and not into.is_dir():
        raise ValueError(f"{into} is not a folder")
    _refuse_read(listed, into)
    seen = _Seen()
    parts = [_tileset(tileset, into, seen) for tileset in listed.tilesets]
    if seen.problems:
        raise ListError(seen.problems)
    if seen.strange:
        raise ValueError(
            f"in {into} are files that are not this command's own, and it never writes over "
            "those, not even with --force; move them away, or give the tileset another name:\n  "
            + "\n  ".join(seen.strange)
        )
    files = [file for written, _ in parts for file in written]
    project, replaced = None, ()
    if listed.project is not None:
        planned, replaced = _project(listed, into / f"{listed.project}.tiled-project")
        files.append(planned)
        project = planned.path.name
    return Plan(
        output=into,
        files=tuple(files),
        tilesets=tuple(done for _, done in parts),
        project=project,
        enums=len(listed.enums),
        types=len(listed.types),
        project_replaced=replaced,
        wide=tuple(seen.wide),
    )


def _refuse_read(listed: TiledList, into: Path) -> None:
    """Refuses a strip that would be written over a file the list reads, or into a folder whose
    every picture it takes: it would be one of them the next time. Links are followed: a folder is
    the same one by whatever name it is reached."""
    read = {listed.source, *(one.picture for each in listed.tilesets for one in each.grounds)}
    read |= {one.picture for each in listed.tilesets for one in each.things}
    read_there = {_real(path) for path in read}
    folders = {_real(folder): each.place for each in listed.tilesets for folder in each.folders}
    problems: list[str] = []
    for tileset in listed.tilesets:
        strip = into / f"{tileset.name}.png"
        if tileset.tile is None:
            continue
        if _real(into) in folders:
            problems.append(
                f"{tileset.place}: {strip.name} would be one of the pictures "
                f"{folders[_real(into)]} takes from {into}; write into another folder"
            )
        elif _real(strip) in read_there or _is_one_of(strip, read):
            problems.append(
                f"{tileset.place}: {strip.name} would be written over a picture it reads"
            )
    if problems:
        raise ListError(problems)


def _real(path: Path) -> str:
    return file_key(path.resolve())


def _is_one_of(path: Path, others: Iterable[Path]) -> bool:
    """Whether ``path`` is the same file as one of ``others`` under another name (a hard link)."""
    return path.exists() and any(other.exists() and path.samefile(other) for other in others)


def _tileset(tileset: Tileset, into: Path, seen: _Seen) -> tuple[list[Planned], TilesetMade]:
    """A tileset's files and its row. A file in the way that is not this command's own goes into
    ``seen``, and so does a picture that cannot be cut."""
    path = into / f"{tileset.name}.tsj"
    earlier = _earlier(path)
    if earlier is not None and earlier.ids is None:
        seen.strange.append(
            f"{path.name}: {earlier.strange}. If it was deleted in Tiled, bring back an older "
            "copy of the file: the ids maps use are in it"
        )
        earlier = None
    if tileset.tile is None:
        text, done = _collection(tileset, into, earlier)
        return [Planned(path, text.encode("utf-8"), path.exists())], done
    strip, text, done = _strip(tileset, tileset.tile, into, earlier)
    picture = into / strip.image
    data = _drawn(tileset, strip, seen.problems)
    if not _is_own(picture, data, earlier, into):
        seen.strange.append(f"{picture.name}: no tileset of this command's names it")
    if strip.places * strip.tile[0] > WIDE:
        seen.wide.append(picture.name)
    planned = Planned(picture, data, picture.exists())
    return [planned, Planned(path, text.encode("utf-8"), path.exists())], done


def _is_own(picture: Path, data: bytes, earlier: Earlier | None, into: Path) -> bool:
    """Whether a strip may be written to ``picture``: over the one the tileset there names, or
    over just what it is to be, which a run that was stopped has left."""
    if not picture.exists():
        return True
    named = None if earlier is None or earlier.image is None else into / earlier.image
    if named is not None and file_key(named) == file_key(picture):
        return True
    return picture.is_file() and picture.read_bytes() == data


def _earlier(path: Path) -> Earlier | None:
    """The tileset that is there, None when there is none."""
    text = _text_of(path)
    if text is None:
        return None
    try:
        return read_tileset(text)
    except ValueError as wrong:
        raise ValueError(
            f"{path} cannot be read as a tileset, and the ids maps know its tiles by would be "
            f"lost; mend it or move it away: {wrong}"
        ) from None


def _text_of(path: Path) -> str | None:
    if not path.exists():
        return None
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError(f"{path} is not a text file in UTF-8; mend it or move it away") from None


def _strip(
    tileset: Tileset, tile: tuple[int, int], into: Path, earlier: Earlier | None
) -> tuple[Strip, str, TilesetMade]:
    names = [ground.name for ground in tileset.grounds]
    known = _known(earlier)
    by_name: dict[Hashable, int] = {**known}
    ids = _ids(names, [(names, by_name)], known, earlier)
    tiles = {
        tile_id: StripTile(ground.name, ground.collision)
        for tile_id, ground in zip(ids.given, tileset.grounds, strict=True)
    }
    strip = Strip(tileset.name, tile, f"{tileset.name}.png", tiles, ids.ever, tileset.align)
    if strip.places * tile[0] > MOST_WIDE:
        raise ListError(
            [
                f"{tileset.place}: {strip.image} would be {strip.places * tile[0]} pixels wide, "
                f"and no picture over {MOST_WIDE} can be used: make a second tileset"
            ]
        )
    there = _there(earlier, into)
    text = strip_text(strip, earlier)
    done = _said(tileset, names, ids, known, there)
    done["replaced"] = list(text.replaced)
    if earlier is not None and earlier.strip:
        # Tiled writes nothing at all of a tile whose class was cleared and that has no marks.
        cleared = [tile_id for tile_id in ids.given if tile_id in there - set(earlier.tiles)]
        done["replaced"] += [f'{tiles[tile_id].name}: class was ""' for tile_id in cleared]
    return strip, text.text, done


def _collection(tileset: Tileset, into: Path, earlier: Earlier | None) -> tuple[str, TilesetMade]:
    images = [_seen_from(thing.picture, into) for thing in tileset.things]
    names = [
        picture_name(image, thing.rect) for image, thing in zip(images, tileset.things, strict=True)
    ]
    known = _known(earlier)
    before = {} if earlier is None or earlier.strip else earlier.tiles
    passes = _by_picture(tileset.things, names, into, known, before)
    _refuse_other(f"{tileset.name}.tsj", into, known, before, {*passes[1][0], *passes[2][0]})
    ids = _ids(names, passes, known, earlier)
    if before and not set(ids.given) & set(known.values()):
        raise ValueError(_none_found(f"{tileset.name}.tsj", before))
    tiles = {
        tile_id: PictureTile(
            image, thing.size, thing.rect, thing.kind, _seen_values(thing.properties, into)
        )
        for tile_id, image, thing in zip(ids.given, images, tileset.things, strict=True)
    }
    text = collection_text(Collection(tileset.name, tiles, ids.ever, tileset.align), earlier)
    done = _said(tileset, names, ids, known, _there(earlier, into))
    done["replaced"] = list(text.replaced)
    return text.text, done


# ---- the ids -------------------------------------------------------------------------------


def _known(earlier: Earlier | None) -> dict[str, int]:
    """Every id ever given, by name. A tile that was added in Tiled has one too: its picture's
    name, or its number when it has none or shows a picture that has its id already."""
    if earlier is None or earlier.ids is None:
        return {}
    known = dict(earlier.ids)
    given = set(known.values())
    for tile_id, there in earlier.tiles.items():
        if tile_id in given:
            continue
        name = "" if there.image is None else picture_name(there.image, there.rect)
        if not name or name in known:
            name = f"{name}{_numbered(tile_id)}".strip()
        known[name] = tile_id
    return known


def _numbered(tile_id: int) -> str:
    return f" (tile {tile_id})"


def _ids(
    names: Sequence[str],
    passes: Sequence[tuple[Sequence[Hashable], Mapping[Hashable, int]]],
    known: Mapping[str, int],
    earlier: Earlier | None,
) -> _Ids:
    """An id for each tile. Each of ``passes`` names every tile in its own way beside the ids known
    by such names; the first that knows a tile decides, and an unknown one gets a new id."""
    given: dict[int, int] = {}
    for keys, by_key in passes:
        taken = set(given.values())
        for at, key in enumerate(keys):
            tile_id = by_key.get(key)
            if at not in given and tile_id is not None and tile_id not in taken:
                given[at] = tile_id
                taken.add(tile_id)
    next_id = 0 if earlier is None else earlier.next_id
    for at in range(len(names)):
        if at not in given:
            given[at], next_id = next_id, next_id + 1
    ids = [given[at] for at in range(len(names))]
    now = set(ids)
    ever = {name: tile_id for name, tile_id in known.items() if tile_id not in now}
    ever |= dict(zip(names, ids, strict=True))
    if max(ever.values()) < next_id - 1:  # an empty place nobody named, after the last tile
        ever[_numbered(next_id - 1).strip()] = next_id - 1
    return _Ids(ids, ever)


def _by_picture(
    things: Sequence[Thing],
    names: Sequence[str],
    into: Path,
    known: Mapping[str, int],
    before: Mapping[int, EarlierTile],
) -> list[tuple[Sequence[Hashable], Mapping[Hashable, int]]]:
    """The ways a picture is known by, the surest first: by its name as it is written, by the file
    and the rectangle, and by the file alone where the rectangle is the whole of it. That one Tiled
    leaves out when it saves, and the picture may have grown since."""
    exact: dict[Hashable, int] = {}
    whole: dict[Hashable, int] = {}
    for name, tile_id in known.items():
        image, rect = named_picture(name)
        key = file_key(into / image)
        exact.setdefault((key, rect), tile_id)
        covering = _covering(before.get(tile_id))
        if covering is not None and rect in (None, covering):
            whole.setdefault((key, None), tile_id)
            whole.setdefault((key, covering), tile_id)
    keys = [file_key(thing.picture) for thing in things]
    each = [*zip(keys, things, strict=True)]
    as_told = [(key, thing.rect) for key, thing in each]
    without = [(key, None if thing.whole else thing.rect) for key, thing in each]
    with_all = [(key, (0, 0, *thing.size) if thing.whole else thing.rect) for key, thing in each]
    by_name: dict[Hashable, int] = {**known}
    return [
        (names, by_name),
        (as_told, exact),
        (without, exact),
        (with_all, exact),
        (without, whole),
    ]


def _covering(there: EarlierTile | None) -> Rect | None:
    """The rectangle that was the whole of a tile's picture."""
    return None if there is None or there.size is None else (0, 0, *there.size)


def _refuse_other(
    file: str,
    into: Path,
    known: Mapping[str, int],
    before: Mapping[int, EarlierTile],
    wanted: set[Hashable],
) -> None:
    """Refuses a tileset in which an id shows another picture than the one it was given to. Tiled
    counts from the tiles that are there, so a picture added in it can get the id of one that was
    taken away."""
    by_id = {i: named_picture(name.removesuffix(_numbered(i))) for name, i in known.items()}
    other: list[str] = []
    for tile_id, there in before.items():
        image, rect = by_id[tile_id]
        if there.image is None or _is_same(there, image, rect, into, wanted):
            continue
        other.append(
            f"tile {tile_id} is {picture_name(there.image, there.rect)} in it, and its id is "
            f"that of {picture_name(image, rect)}"
        )
    if other:
        raise ValueError(
            f"{file} shows another picture under an id than the one that has it, and maps would "
            "mix up the two. Remove such a tile from the tileset in Tiled and save it; the list "
            "then gives the picture an id of its own:\n  " + _cut_short(other, "\n  ")
        )


def _is_same(
    there: EarlierTile, image: str, rect: Rect | None, into: Path, wanted: set[Hashable]
) -> bool:
    key = file_key(into / image)
    if there.image is None or file_key(into / there.image) != key:
        return False
    if there.rect == rect or {there.rect, rect} <= {None, _covering(there)}:
        return True
    # Tiled had left the rectangle out, as it was the whole picture, which has grown since.
    return there.rect is None and (key, rect) in wanted and (key, None) not in wanted


def _none_found(file: str, before: Mapping[int, EarlierTile]) -> str:
    names = [picture_name(one.image, one.rect) for one in before.values() if one.image is not None]
    return (
        f"none of the pictures in {file} is in the list, so every tile would get a new id and "
        f"maps would show nothing: {_cut_short(names, ', ')}\n"
        f"If a folder was moved, put its new path for the old one everywhere in {file}, in "
        '"tile_ids" too. To begin anew, move the file away; maps that use it then have to be '
        "laid out again"
    )


def _cut_short(said: Sequence[str], between: str) -> str:
    more = len(said) - MOST_TOLD
    shown = [*said[:MOST_TOLD], *([f"and {more} more"] if more > 0 else [])]
    return between.join(shown)


def _there(earlier: Earlier | None, into: Path) -> set[int]:
    """The tiles a file has. In a strip also those only its picture shows: Tiled writes nothing of
    a tile nothing is said of."""
    if earlier is None:
        return set()
    there = set(earlier.tiles)
    if earlier.image is None or earlier.tile is None:
        return there
    width, height = earlier.tile
    try:
        alpha = load(into / earlier.image).image.getchannel("A")
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return there
    places = range(alpha.width // width)
    boxes = {at: (at * width, 0, (at + 1) * width, height) for at in places}
    return there | {at for at, box in boxes.items() if alpha.crop(box).getbbox()}


def _said(
    tileset: Tileset,
    names: Sequence[str],
    ids: _Ids,
    known: Mapping[str, int],
    there: set[int],
) -> TilesetMade:
    """A tileset's row, but for what was replaced in it."""
    by_id = {tile_id: name for name, tile_id in known.items()}
    each = [*zip(names, ids.given, strict=True)]
    gone = sorted(there - set(ids.given))
    return {
        "name": tileset.name,
        "file": f"{tileset.name}.tsj",
        "tiles": len(names),
        "new": [name for name, tile_id in each if tile_id not in by_id],
        "back": [name for name, tile_id in each if tile_id in by_id and tile_id not in there],
        "taken_away": [by_id[tile_id] for tile_id in gone if tile_id in by_id],
        "replaced": [],
    }


# ---- what is in the files ------------------------------------------------------------------


def _drawn(tileset: Tileset, strip: Strip, problems: list[str]) -> bytes:
    """The strip's picture: each ground in the place of its id, the places of none see-through. A
    picture that cannot be cut goes into ``problems``."""
    width, height = strip.tile
    sheet = Image.new("RGBA", (width * strip.places, height), (0, 0, 0, 0))
    place = {tile.name: tile_id for tile_id, tile in strip.tiles.items()}
    by_picture: dict[Path, list[Ground]] = {}
    for ground in tileset.grounds:
        by_picture.setdefault(ground.picture, []).append(ground)
    for picture, grounds in by_picture.items():
        try:
            image = load(picture).image
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as wrong:
            problems.append(
                f"{grounds[0].place}: picture: {picture.name} cannot be read as a picture: {wrong}"
            )
            continue
        for ground in grounds:
            x, y = ground.at
            cut = image.crop((x, y, x + width, y + height))
            sheet.paste(cut, (place[ground.name] * width, 0))
    out = BytesIO()
    sheet.save(out, "PNG")
    return out.getvalue()


def _project(listed: TiledList, path: Path) -> tuple[Planned, tuple[str, ...]]:
    earlier = _text_of(path)
    types = [
        one if one.fields is None else replace(one, fields=_seen_values(one.fields, path.parent))
        for one in listed.types
    ]
    try:
        made: Merged = project_text(listed.enums, types, earlier)
    except ValueError as wrong:
        raise ValueError(
            f"{path} cannot be read as a Tiled project, and what else is in it would be lost; "
            f"mend it or move it away: {wrong}"
        ) from None
    return Planned(path, made.text.encode("utf-8"), earlier is not None), made.replaced


def _seen_from(path: Path, folder: Path) -> str:
    """``path`` as a file in ``folder`` names it, as Tiled does: relative, unless it is on another
    drive. Links are not followed, since Tiled does not follow them either."""
    try:
        return Path(os.path.relpath(path, folder)).as_posix()
    except ValueError:
        return path.as_posix()


def _seen_values(values: Mapping[str, Value], folder: Path) -> dict[str, Value]:
    """``values`` with the files among them named as a file in ``folder`` names them."""
    return {
        name: replace(value, value=_seen_from(Path(str(value.value)), folder))
        if value.type == "file" and value.value
        else value
        for name, value in values.items()
    }


# ---- writing -------------------------------------------------------------------------------


def write_tiled_set(planned: Plan, *, dry_run: bool = False) -> TiledSetMade:
    """Writes the files that differ from what is there: all are made ready before the first is put
    in place, a strip before the tileset that names it. A dry run only says which."""
    changed = [file for file in planned.files if not (file.there and _same(file))]
    if not dry_run:
        write_together([(file.path, file.data) for file in changed])
    names = {file.path for file in changed}
    return {
        "output": str(planned.output),
        "written": [file.path.name for file in changed],
        "unchanged": [file.path.name for file in planned.files if file.path not in names],
        "tilesets": list(planned.tilesets),
        "project": planned.project,
        "enums": planned.enums,
        "types": planned.types,
        "project_replaced": list(planned.project_replaced),
    }


def _same(file: Planned) -> bool:
    """Whether the file is there as it is to be. Of a text the line ends do not count: git writes
    them its own way."""
    if not file.path.is_file():
        return False
    there = file.path.read_bytes()
    if file.path.suffix != ".png":
        there = there.replace(b"\r\n", b"\n")
    return there == file.data
