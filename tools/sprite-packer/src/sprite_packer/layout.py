"""Where each sprite goes on the sheet.

Pure geometry. These functions take sizes and hand back rectangles, so the
packing can be reasoned about and unit-tested without ever opening an image.

Two arrangements, for two different jobs:

* :func:`grid_layout` -- uniform cells, row by row. What an animation wants:
  every frame lands on the same lattice, so an engine can slice the sheet by
  ``columns`` x ``rows`` without consulting the atlas at all.
* :func:`shelf_layout` -- sprites sorted tall-to-short and laid on shelves.
  Much tighter when the images differ in size, but the result is only
  navigable through the atlas.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

from .parsing import ParseError

DEFAULT_MAX_WIDTH = 2048


@dataclass
class Sprite:
    """One image's geometry, as the packer sees it.

    ``width``/``height`` are the pixels actually drawn. ``cell_width``/
    ``cell_height`` are the source canvas those pixels came from, and
    ``offset_x``/``offset_y`` where they sat inside it. The three are the same
    thing until trimming crops transparent borders away; keeping them apart is
    what lets a trimmed grid stay registered -- every frame keeps its original
    alignment even though the stored pixels no longer share a size.
    """

    width: int
    height: int
    cell_width: int = 0
    cell_height: int = 0
    offset_x: int = 0
    offset_y: int = 0
    name: str = ""

    def __post_init__(self) -> None:
        self.cell_width = self.cell_width or self.width
        self.cell_height = self.cell_height or self.height

    @property
    def label(self) -> str:
        return self.name or f"sprite {self.width}x{self.height}"


@dataclass(frozen=True)
class Box:
    """A sprite's rectangle on the finished sheet."""

    index: int
    x: int
    y: int
    width: int
    height: int


@dataclass(frozen=True)
class Layout:
    """The sheet size and one box per sprite, in input order."""

    width: int
    height: int
    boxes: list[Box]
    mode: str = "grid"
    columns: int | None = None
    rows: int | None = None
    cell: tuple[int, int] | None = None

    @property
    def used_pixels(self) -> int:
        return sum(box.width * box.height for box in self.boxes)

    @property
    def occupancy(self) -> float:
        """Fraction of the sheet covered by sprite pixels."""
        area = self.width * self.height
        return self.used_pixels / area if area else 0.0


def grid_shape(count: int, columns: int | None, rows: int | None) -> tuple[int, int]:
    """Resolve the grid to a (columns, rows) pair.

    With neither given, aim for a near-square sheet. With one given, derive the
    other. With both, the caller has asked for an exact shape, so only check it
    is big enough.
    """
    if count < 1:
        raise ValueError("no sprites to pack")
    if columns is not None and columns < 1:
        raise ValueError("columns must be >= 1")
    if rows is not None and rows < 1:
        raise ValueError("rows must be >= 1")

    if columns is None:
        columns = math.ceil(math.sqrt(count)) if rows is None else math.ceil(count / rows)
    if rows is None:
        rows = math.ceil(count / columns)

    if columns * rows < count:
        raise ParseError(
            "pack.grid_too_small",
            "a {columns}x{rows} grid holds {holds} sprites, but there are {count}",
            columns=columns,
            rows=rows,
            holds=columns * rows,
            count=count,
        )
    return columns, rows


def grid_layout(
    sprites: list[Sprite],
    *,
    columns: int | None = None,
    rows: int | None = None,
    cell: tuple[int, int] | None = None,
    padding: int = 0,
    margin: int = 0,
) -> Layout:
    """Lay the sprites out on a uniform lattice, left to right, top to bottom.

    The cell defaults to the largest source canvas, and smaller sprites are
    centred in it, so a folder of mismatched sizes still produces a sheet an
    engine can slice.
    """
    _check_spacing(padding, margin)
    columns, rows = grid_shape(len(sprites), columns, rows)

    if cell is None:
        cell = (
            max(s.cell_width for s in sprites),
            max(s.cell_height for s in sprites),
        )
    cell_w, cell_h = cell
    if cell_w < 1 or cell_h < 1:
        raise ValueError("cell must be at least 1x1")
    _check_fits(sprites, cell_w, cell_h)

    boxes = []
    for index, sprite in enumerate(sprites):
        col, row = index % columns, index // columns
        origin_x = margin + col * (cell_w + padding)
        origin_y = margin + row * (cell_h + padding)
        # Centre the sprite's source canvas in the cell, then place the drawn
        # pixels where they sat inside that canvas.
        x = origin_x + (cell_w - sprite.cell_width) // 2 + sprite.offset_x
        y = origin_y + (cell_h - sprite.cell_height) // 2 + sprite.offset_y
        boxes.append(Box(index, x, y, sprite.width, sprite.height))

    return Layout(
        width=2 * margin + columns * cell_w + (columns - 1) * padding,
        height=2 * margin + rows * cell_h + (rows - 1) * padding,
        boxes=boxes,
        mode="grid",
        columns=columns,
        rows=rows,
        cell=(cell_w, cell_h),
    )


def shelf_layout(
    sprites: list[Sprite],
    *,
    max_width: int = DEFAULT_MAX_WIDTH,
    padding: int = 0,
    margin: int = 0,
) -> Layout:
    """Pack the sprites onto shelves, tallest first, wrapping at ``max_width``.

    Sorting by height keeps each shelf close to the height of the sprite that
    set it, which is where nearly all of shelf packing's efficiency comes from.
    The boxes come back in input order regardless.
    """
    _check_spacing(padding, margin)
    if not sprites:
        raise ValueError("no sprites to pack")

    usable = max_width - 2 * margin
    if usable < 1:
        raise ParseError(
            "pack.margin_too_wide",
            "a {margin}px margin leaves no room inside {max_width}px",
            margin=margin,
            max_width=max_width,
        )
    for sprite in sprites:
        if sprite.width > usable:
            raise ParseError(
                "pack.sprite_too_wide",
                "{name} is {width}px wide, wider than the {usable}px of usable width; "
                "raise the max width",
                name=sprite.label,
                width=sprite.width,
                usable=usable,
            )

    tallest_first = sorted(
        range(len(sprites)),
        key=lambda i: (-sprites[i].height, -sprites[i].width, i),
    )

    boxes: list[Box | None] = [None] * len(sprites)
    x = y = margin
    shelf_height = 0
    right_edge = margin

    for index in tallest_first:
        sprite = sprites[index]
        if x > margin and x + sprite.width > margin + usable:
            y += shelf_height + padding
            x = margin
            shelf_height = 0
        boxes[index] = Box(index, x, y, sprite.width, sprite.height)
        x += sprite.width + padding
        right_edge = max(right_edge, x - padding)
        shelf_height = max(shelf_height, sprite.height)

    return Layout(
        width=right_edge + margin,
        height=y + shelf_height + margin,
        boxes=boxes,  # type: ignore[arg-type]  every slot was filled above
        mode="packed",
    )


def next_power_of_two(value: int) -> int:
    if value < 1:
        return 1
    return 1 << (value - 1).bit_length()


def expand(layout: Layout, *, pot: bool = False, square: bool = False) -> Layout:
    """Grow the canvas to a power of two and/or a square, keeping every box."""
    width, height = layout.width, layout.height
    if pot:
        width, height = next_power_of_two(width), next_power_of_two(height)
    if square:
        width = height = max(width, height)
    return replace(layout, width=width, height=height)


def _check_spacing(padding: int, margin: int) -> None:
    if padding < 0:
        raise ValueError("padding must be >= 0")
    if margin < 0:
        raise ValueError("margin must be >= 0")


def _check_fits(sprites: list[Sprite], cell_w: int, cell_h: int) -> None:
    for sprite in sprites:
        if sprite.cell_width > cell_w or sprite.cell_height > cell_h:
            raise ParseError(
                "pack.sprite_over_cell",
                "{name} is {width}x{height}, larger than the {cell_width}x{cell_height} cell",
                name=sprite.label,
                width=sprite.cell_width,
                height=sprite.cell_height,
                cell_width=cell_w,
                cell_height=cell_h,
            )
