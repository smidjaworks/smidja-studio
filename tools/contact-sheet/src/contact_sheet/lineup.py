"""Lay figures out at one scale, their soles on one line, beside the one they are measured against.

A tile scales each picture to fit it, so two figures of different height look equally tall. A
line-up does not: the first figure is drawn ``height`` pixels tall and every other one as tall
beside it as it is said to be. Its height runs as a dashed line through every row, the soles of a
row stand on a solid one.

A figure's height goes from its ``soles`` up to its ``head``, both rows of its picture. Left out,
they are the lowest and the highest row anything shows in, which is right for one standing with
nothing over its head: a hat, a jump or a blade below the feet are told by hand. How ``tall`` it is
beside the first is a share (1.25: a quarter taller); left out, the picture is as large as it was
drawn, at the first one's scale.
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import TypedDict

from PIL import Image, ImageDraw

from .images import find_images
from .sheet import (
    DEFAULT_COLUMNS,
    DEFAULT_TILE,
    FAINT,
    GAP,
    MAX_COLUMNS,
    PAPER,
    TILE_RANGE,
    Tile,
    build_manifest,
    cut_short,
    drawable,
    fonts,
    readable,
    refuse_a_picture_read,
    seen_from,
)

LAYOUTS = ("grid", "one-scale")
# What may stand under a figure: the prompt and the seed are the grid's.
LINE_UP_CAPTIONS = ("auto", "name", "none")

# The dashed line at the first figure's height, and its name.
MARK = (200, 75, 44)
DASH, DASH_GAP = 6, 6
# Room between two figures, and between a row's soles and the names under them.
BETWEEN = 2 * GAP
UNDER = 8
TALL_RANGE = (0.05, 20.0)
# A picture with nothing more see-through than this has its background still. Not 255: image
# models save whole pictures a shade under it.
SEE_THROUGH = 128
# Alpha up to this shows nothing: a haze round a figure is not its height. The same floor
# frame-sizer measures by.
ALPHA_FLOOR = 8
# A sheet larger than this a side, or in all, is a mistake in a height, not a line-up.
MAX_SIDE = 16384
MAX_PIXELS = 100_000_000


class FigureError(ValueError):
    """A picture that cannot stand in a line-up; ``name`` is the picture's, ``why`` which way:
    ``uncut`` (it has its background still), ``empty`` or ``height``."""

    def __init__(self, name: str, why: str, message: str) -> None:
        super().__init__(message)
        self.name, self.why = name, why


class SheetTooLarge(ValueError):
    """A line-up no sheet should hold; ``size`` is what it would be."""

    def __init__(self, size: tuple[int, int]) -> None:
        super().__init__(f"the sheet would be {size[0]}x{size[1]}; make the figures smaller")
        self.size = size


@dataclass(frozen=True)
class Stand:
    """What is told of a figure: the rows of its head and its soles, and how tall it is beside
    the first. What is None is found."""

    head: int | None = None
    soles: int | None = None
    tall: float | None = None


@dataclass(frozen=True)
class Figure:
    """A cut picture to line up, its name, and what is told of it."""

    file: Path
    name: str
    stand: Stand = Stand()


class Measured(TypedDict):
    """A figure as it stands on the sheet: its rows, how tall it is beside the first (a share),
    and what its picture was scaled by."""

    name: str
    head: int
    soles: int
    tall: float
    scale: float


# Where anything shows in a picture: left, top, right, bottom.
Box = tuple[int, int, int, int]


@dataclass(frozen=True)
class _Placed:
    """A figure's place worked out, its picture not yet scaled: what is cut out of the picture, how
    large that is on the sheet, and how far it reaches over and under its soles."""

    figure: Figure
    box: Box
    width: int
    height: int
    above: int
    below: int
    share: str  # what stands after its name


def shown_in(picture: Image.Image, name: str) -> Box:
    """The box anything shows in, the figure called ``name`` in a refusal."""
    alpha = picture.convert("RGBA").getchannel("A")
    if not any(alpha.histogram()[:SEE_THROUGH]):
        raise FigureError(
            name, "uncut", f"{name} has its background still; cut it out before it is lined up"
        )
    box = alpha.point([255 * (value > ALPHA_FLOOR) for value in range(256)]).getbbox()
    if box is None:
        raise FigureError(name, "empty", f"nothing shows in {name}")
    return box


def _stands(figures: Sequence[Figure], height: int) -> Iterator[tuple[Figure, Box, Measured]]:
    """Every figure's rows, its height beside the first, and its scale on a sheet where the first
    is ``height`` pixels tall; one picture open at a time."""
    first = None
    for figure in figures:
        with Image.open(figure.file) as opened:
            box, rows = shown_in(opened, figure.name), opened.height
        stand = figure.stand
        head = box[1] if stand.head is None else stand.head
        soles = box[3] if stand.soles is None else stand.soles
        if not 0 <= head < soles <= rows:
            raise FigureError(
                figure.name,
                "height",
                f"the head of {figure.name} (row {head}) must be above its soles (row {soles}), "
                f"both in its {rows} rows",
            )
        drawn = soles - head
        if first is None:
            first, tall = height / drawn, 1.0
        else:
            tall = drawn * first / height if stand.tall is None else stand.tall
        if not TALL_RANGE[0] <= tall <= TALL_RANGE[1]:
            raise FigureError(
                figure.name,
                "height",
                f"{figure.name} would be {tall * 100:.0f} % as tall as the first; "
                f"it takes {TALL_RANGE[0] * 100:.0f} to {TALL_RANGE[1] * 100:.0f} %",
            )
        scale = height * tall / drawn
        yield (
            figure,
            box,
            {"name": figure.name, "head": head, "soles": soles, "tall": tall, "scale": scale},
        )


def line_up(
    figures: Sequence[Figure],
    *,
    columns: int,
    height: int,
    names: bool = True,
    on_progress: Callable[[int, int], None] | None = None,
) -> tuple[Image.Image, list[Measured]]:
    """The sheet for ``figures``, ``columns`` in a row, and where each stands. The first is the
    one the others are measured against, and stands first. The sheet's size is known, and refused,
    before anything is scaled."""
    if not 1 <= columns <= MAX_COLUMNS:
        raise ValueError(f"columns must be 1 to {MAX_COLUMNS}")
    if not TILE_RANGE[0] <= height <= TILE_RANGE[1]:
        raise ValueError(f"the height must be {TILE_RANGE[0]} to {TILE_RANGE[1]} pixels")
    if not figures:
        raise ValueError("there are no images to lay out")
    _, small, line = fonts(height)
    placed: list[_Placed] = []
    stands: list[Measured] = []
    for figure, box, stand in _stands(figures, height):
        placed.append(_placed(figure, box, stand, is_first=not placed))
        stands.append(stand)
    rows = [placed[at : at + columns] for at in range(0, len(placed), columns)]
    label = line + 2
    tops = [max(height + label, *(one.above for one in row)) for row in rows]
    feet = [max(one.below for one in row) + UNDER + (line if names else 0) for row in rows]
    wide = max(_row_width(row, small, names) for row in rows) + 2 * GAP
    high = GAP + sum(tops) + sum(feet) + GAP * len(rows)
    if max(wide, high) > MAX_SIDE or wide * high > MAX_PIXELS:
        raise SheetTooLarge((wide, high))
    sheet = Image.new("RGB", (wide, high), PAPER)
    draw = ImageDraw.Draw(sheet)
    top, stood = GAP, 0
    for row, above, below in zip(rows, tops, feet):
        floor = top + above
        _lines(draw, floor, height, wide)
        for _ in _stand(sheet, draw, row, floor, wide, small, names):
            stood += 1
            if on_progress is not None:
                on_progress(stood, len(figures))
        if names and row is rows[0]:
            # Its own height, said once. Over what is drawn already, its ground kept round it: a
            # hat may reach this high.
            said = cut_short(drawable(figures[0].name), small, wide - 2 * GAP)
            draw.text(
                (GAP, floor - height - label),
                said,
                font=small,
                fill=MARK,
                stroke_width=2,
                stroke_fill=PAPER,
            )
        top = floor + below + GAP
    return sheet, stands


def _placed(figure: Figure, box: Box, stand: Measured, *, is_first: bool) -> _Placed:
    scale = stand["scale"]
    width = max(1, round((box[2] - box[0]) * scale))
    height = max(1, round((box[3] - box[1]) * scale))
    below = max(0, round((box[3] - stand["soles"]) * scale))
    over = round((stand["soles"] - box[3]) * scale)  # soles below what shows: it is in the air
    share = "" if is_first else f" · {round(stand['tall'] * 100)} %"
    return _Placed(figure, box, width, height, height + max(0, over) - below, below, share)


def _scaled(one: _Placed) -> Image.Image:
    with Image.open(one.figure.file) as opened:
        picture = opened.convert("RGBA").crop(one.box)
    size = (one.width, one.height)
    if max(one.width / picture.width, one.height / picture.height) > 1:
        # Whole steps first, so every pixel stays a square; then smoothly down to the size.
        step = math.ceil(max(one.width / picture.width, one.height / picture.height))
        picture = picture.resize(
            (picture.width * step, picture.height * step), Image.Resampling.NEAREST
        )
    if picture.size != size:
        picture = picture.resize(size, Image.Resampling.LANCZOS)
    return picture


def _slot(one: _Placed, font, names: bool) -> int:
    """The room a figure takes in its row: its picture's, or its name's when that is longer."""
    said = math.ceil(font.getlength(drawable(one.figure.name) + one.share)) if names else 0
    return max(one.width, min(said, 2 * one.width))


def _row_width(row: Sequence[_Placed], font, names: bool) -> int:
    return sum(_slot(one, font, names) for one in row) + BETWEEN * (len(row) + 1)


def _lines(draw: ImageDraw.ImageDraw, floor: int, height: int, wide: int) -> None:
    for x in range(GAP, wide - GAP, DASH + DASH_GAP):
        end = min(x + DASH, wide - GAP)
        draw.line((x, floor - height, end, floor - height), fill=MARK)
    draw.line((GAP, floor, wide - GAP, floor), fill=FAINT, width=2)


def _stand(
    sheet: Image.Image,
    draw: ImageDraw.ImageDraw,
    row: Sequence[_Placed],
    floor: int,
    wide: int,
    font,
    names: bool,
) -> Iterator[_Placed]:
    """The row's figures on their line one after another, the room left over shared out between
    them. A name too long is cut short, never how tall its figure is."""
    slots = [_slot(one, font, names) for one in row]
    room = (wide - 2 * GAP - sum(slots)) / (len(row) + 1)
    x = GAP + room
    under = floor + max(one.below for one in row) + UNDER
    for one, slot in zip(row, slots):
        picture = _scaled(one)
        sheet.paste(picture, (round(x + (slot - one.width) / 2), floor - one.above), picture)
        if names:
            left = round(slot + room / 2 - font.getlength(one.share))
            said = cut_short(drawable(one.figure.name), font, max(0, left)) + one.share
            middle = x + slot / 2 - font.getlength(said) / 2
            draw.text((middle, under), said, font=font, fill=FAINT)
        x += slot + room
        yield one


def stand_of(told: object, name: str) -> Stand:
    """What is told of a figure as an object: ``head`` and ``soles`` in rows, ``tall`` in percent
    of the first one's height."""
    if not isinstance(told, Mapping):
        raise ValueError(f"what is told of {name} must be an object, not {told!r}")
    unknown = [str(key) for key in told if key not in ("head", "soles", "tall")]
    if unknown:
        raise ValueError(f"{name} has no {', '.join(unknown)}; it takes head, soles, tall")
    rows = [told.get("head"), told.get("soles")]
    for row in rows:
        if row is not None and (isinstance(row, bool) or not isinstance(row, int) or row < 0):
            raise ValueError(f"the head and soles of {name} are whole rows, not {row!r}")
    tall = told.get("tall")
    if tall is not None and (isinstance(tall, bool) or not isinstance(tall, (int, float))):
        raise ValueError(f"how tall {name} is is a percentage, not {tall!r}")
    return Stand(rows[0], rows[1], None if tall is None else tall / 100)


def read_stands(path: str | Path) -> dict[str, Stand]:
    """What a JSON file tells of the figures, by name: ``{"emperor": {"head": 103, "tall": 125}}``."""
    path = Path(path)
    try:
        told = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as wrong:
        raise ValueError(f"{path} is not JSON: line {wrong.lineno}: {wrong.msg}") from None
    if not isinstance(told, dict):
        raise ValueError(f"{path} must hold an object, a picture's name and what is told of it")
    return {str(name): stand_of(stand, str(name)) for name, stand in told.items()}


def _without_ending(name: str) -> str:
    return str(PurePosixPath(name).with_suffix(""))


def _named(name: str, tiles: Sequence[Tile]) -> Tile:
    """The picture called ``name``, its ending given or not."""
    exact = [tile for tile in tiles if tile.name == name]
    found = exact or [tile for tile in tiles if _without_ending(tile.name) == name]
    if len(found) == 1:
        return found[0]
    if found:
        raise ValueError(f"{len(found)} pictures are called {name}; give its ending too")
    raise ValueError(f"there is no picture called {name} in the folder")


def _told(stands: Mapping[str, Stand], tiles: Sequence[Tile]) -> dict[Path, Stand]:
    """What is told of the figures, by their files. ``tiles`` has the measure first."""
    told: dict[Path, Stand] = {}
    for name, stand in stands.items():
        tile = _named(name, tiles)
        if tile.file in told:
            raise ValueError(f"{tile.name} is told of twice, once as {name}")
        if tile is tiles[0] and stand.tall not in (None, 1):
            raise ValueError(
                f"{tile.name} is the one the others are measured against, so it is 100 % tall"
            )
        told[tile.file] = stand
    return told


def told_with(images: Iterable[dict[str, object]], stands: Iterable[Measured]) -> None:
    """Write where each figure stood into its entry of a sheet's manifest."""
    for image, one in zip(images, stands):
        image["head"], image["soles"] = one["head"], one["soles"]
        image["tall"] = round(one["tall"] * 100, 1)


def write_line_up(
    folder: str | Path,
    output: str | Path,
    *,
    against: str | None = None,
    stands: Mapping[str, Stand] | None = None,
    columns: int = DEFAULT_COLUMNS,
    height: int = DEFAULT_TILE,
    caption: str = "auto",
    recursive: bool = False,
    sort: str = "natural",
    dry_run: bool = False,
    on_progress: Callable[[int, int], None] | None = None,
) -> dict[str, object]:
    """Line ``folder``'s figures up on one sheet at ``output``, with a ``.json`` sidecar.

    ``against`` is the one the others are measured against (the first when left out) and
    ``stands`` what is told of some, by name. A dry run draws the sheet to know its size, and
    writes nothing.
    """
    if caption not in LINE_UP_CAPTIONS:
        raise ValueError(
            f"a line-up's caption is one of {', '.join(LINE_UP_CAPTIONS)}, not {caption}"
        )
    folder, output = Path(folder), Path(output)
    paths = find_images(folder, recursive=recursive, sort=sort)
    if not paths:
        raise ValueError(f"no images found in {folder}")
    refuse_a_picture_read(output, paths)
    tiles, skipped = readable([Tile(p, label=p.relative_to(folder).as_posix()) for p in paths])
    if not tiles:
        raise ValueError(f"none of the images in {folder} could be read")
    if against is not None:
        first = _named(against, tiles)
        tiles = [first, *(tile for tile in tiles if tile is not first)]
    told = _told(stands or {}, tiles)
    figures = [
        Figure(tile.file, _without_ending(tile.name), told.get(tile.file, Stand()))
        for tile in tiles
    ]
    shown = "none" if caption == "none" else "name"
    sheet, measures = line_up(
        figures, columns=columns, height=height, names=shown == "name", on_progress=on_progress
    )
    result = build_manifest(
        tiles,
        skipped,
        sheet_file=output.name,
        size=sheet.size,
        source=seen_from(folder, output.parent),
        settings={
            "layout": "one-scale",
            "against": tiles[0].name,
            "columns": columns,
            "tile": height,
            "caption": shown,
            "captions_from": None,
            "sort": sort,
            "recursive": recursive,
            "dry_run": dry_run,
        },
    )
    told_with(result["images"], measures)
    if not dry_run:
        output.parent.mkdir(parents=True, exist_ok=True)
        sheet.save(output)
        output.with_suffix(".json").write_text(
            json.dumps(result, indent=2), encoding="utf-8", newline="\n"
        )
    return result
