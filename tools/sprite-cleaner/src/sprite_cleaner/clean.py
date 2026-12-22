"""Finding the pixels a cutout should not have, and taking them out.

Four checks, in this order, each on what the one before left:

- ``leftover``: background the key missed, known by its approximate colour, alone or mixed
  into the sprite's edge;
- ``speck``: a few pixels floating apart from the sprite;
- ``pinhole``: a tiny see-through gap inside it;
- ``odd``: one pixel unlike the eight around it.

Every change is a :class:`Find`, so a caller can show what would go before it goes, and
:func:`clean` leaves alone the ones it is told to keep.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass, field

import numpy as np
from PIL import Image

from .errors import CleanError
from .grid import Grid, detect_grid, from_cells, to_cells
from .groups import Groups, find_groups, grow

RGB = tuple[int, int, int]

KINDS = ("leftover", "speck", "pinhole", "odd")

DEFAULT_SPECK_SIZE = 4
DEFAULT_HOLE_SIZE = 4
DEFAULT_LEFTOVER_SIZE = 16
# The background colour is named by eye and the key took the close matches already, so what is
# left of it sits further off than remove-background's own tolerance (12).
DEFAULT_TOLERANCE = 48
DEFAULT_ODD_TOLERANCE = 64

# A fringe pixel is a mix of the background and the sprite colour beside it: at least this much of
# it is background...
FRINGE_SHARE = 0.4
# ...and the two are at least this far apart in a channel, or any pale pixel would be a mix of them.
FRINGE_APART = 96
# A blurred edge is two pixels wide at most; peeling further would eat the sprite.
FRINGE_DEPTH = 2


@dataclass(frozen=True)
class CleanSettings:
    """What to look for. A size is in pixels (art pixels on a grid); 0 turns its check off."""

    speck_size: int = DEFAULT_SPECK_SIZE
    hole_size: int = DEFAULT_HOLE_SIZE
    background: RGB | None = None  # about the colour that was removed; None skips leftovers
    tolerance: int = DEFAULT_TOLERANCE
    leftover_size: int = DEFAULT_LEFTOVER_SIZE
    fringe: bool = True  # edge pixels the background is mixed into are leftovers too
    enclosed: bool = False  # leftovers walled in by the sprite too, not only those on the cut
    odd: bool = False
    odd_tolerance: int = DEFAULT_ODD_TOLERANCE
    grid: str | int | None = None  # "auto", a cell size, or None for pixel by pixel

    def __post_init__(self) -> None:
        for name in ("speck_size", "hole_size", "leftover_size"):
            if getattr(self, name) < 0:
                raise CleanError("clean.negative", "{field} must be >= 0", field=name)
        for name in ("tolerance", "odd_tolerance"):
            if not 0 <= getattr(self, name) <= 255:
                raise CleanError(
                    "clean.out_of_range", "{field} must be between 0 and 255", field=name
                )
        named = self.grid is not None and self.grid != "auto"
        if named and (not isinstance(self.grid, int) or self.grid < 1):
            raise CleanError("clean.grid", "grid must be 'auto' or a cell size of at least 1")


@dataclass(frozen=True)
class Find:
    """One thing found: its kind, its box in the picture (x, y, width, height), its pixels.

    ``pixels`` counts art pixels on a grid. ``id`` names the find by its kind and place, so it
    is the same find when the same picture is looked at again.
    """

    kind: str
    box: tuple[int, int, int, int]
    pixels: int

    @property
    def id(self) -> str:
        return "-".join([self.kind, *map(str, self.box)])


@dataclass
class Cleaned:
    """A cleaned picture and what was done to it."""

    image: Image.Image
    finds: list[Find] = field(default_factory=list)
    kept: list[Find] = field(default_factory=list)  # found, and left alone as asked
    enclosed: int = 0  # background-coloured patches inside the sprite, left alone
    grid: Grid | None = None
    visible: int = 0  # pixels showing before the clean, in the units of ``pixels``

    def count(self, kind: str) -> int:
        return sum(find.kind == kind for find in self.finds)

    def pixels(self, kind: str) -> int:
        return sum(find.pixels for find in self.finds if find.kind == kind)

    @property
    def cleared(self) -> float:
        """The share of the visible pixels that went."""
        gone = self.pixels("leftover") + self.pixels("speck")
        return gone / self.visible if self.visible else 0.0


def is_cut(image: Image.Image) -> bool:
    """Whether anything in the picture is see-through at all."""
    return bool((np.asarray(image.convert("RGBA"))[..., 3] == 0).any())


def clean(
    image: Image.Image, settings: CleanSettings | None = None, *, keep: Collection[str] = ()
) -> Cleaned:
    """``image`` with its stray pixels taken out. The size never changes.

    ``keep`` holds the ids of finds to leave as they are, from an earlier look at the same
    picture with the same settings.
    """
    settings = settings or CleanSettings()
    source = np.array(image.convert("RGBA"))
    grid = _resolve_grid(source, settings.grid)
    work = _Work(source if grid is None else to_cells(source, grid), grid, image.size, set(keep))
    visible = int((work.rgba[..., 3] > 0).sum())
    enclosed = 0
    if settings.background is not None and settings.leftover_size:
        enclosed = _clear_leftovers(work, settings.background, settings)
    if settings.speck_size:
        _clear_specks(work, settings.speck_size)
    if settings.hole_size:
        _fill_pinholes(work, settings.hole_size)
    if settings.odd:
        _repaint_odd(work, settings.odd_tolerance)
    pixels = work.rgba if grid is None else from_cells(work.rgba, grid, image.size)
    return Cleaned(Image.fromarray(pixels), work.finds, work.kept, enclosed, grid, visible)


def _resolve_grid(rgba: np.ndarray, grid: str | int | None) -> Grid | None:
    if grid is None or grid == 1:
        return None
    found = detect_grid(rgba)
    if grid == "auto":
        return found
    # A named size keeps the detected start when the detection agrees on the size.
    return found if found is not None and found.cell == grid else Grid(int(grid))


@dataclass
class _Work:
    """The picture being cleaned, and what has been found in it so far."""

    rgba: np.ndarray
    grid: Grid | None
    size: tuple[int, int]
    keep: set[str]
    finds: list[Find] = field(default_factory=list)
    kept: list[Find] = field(default_factory=list)

    @property
    def showing(self) -> np.ndarray:
        return self.rgba[..., 3] > 0

    def take(self, kind: str, groups: Groups, wanted: np.ndarray) -> np.ndarray:
        """Record the ``wanted`` groups as finds; the mask of those that are not kept."""
        go = np.zeros(groups.sizes.size, dtype=bool)
        ys, xs = np.nonzero(wanted[groups.label])
        labels = groups.label[ys, xs]
        order = np.argsort(labels, kind="stable")
        ys, xs = ys[order], xs[order]
        found, first = np.unique(labels[order], return_index=True)
        for label, y, x in zip(found, np.split(ys, first[1:]), np.split(xs, first[1:])):
            find = Find(kind, self._box(y, x), int(y.size))
            if find.id in self.keep:
                self.kept.append(find)
            else:
                self.finds.append(find)
                go[label] = True
        return go[groups.label]

    def _box(self, ys: np.ndarray, xs: np.ndarray) -> tuple[int, int, int, int]:
        """The box around some pixels, in the picture's own pixels when they are cells."""
        left, right = self._span(xs, 0)
        top, bottom = self._span(ys, 1)
        return left, top, right - left, bottom - top

    def _span(self, at: np.ndarray, axis: int) -> tuple[int, int]:
        low, high = int(at.min()), int(at.max()) + 1
        if self.grid is None:
            return low, high
        origin = self.grid.y0 if axis else self.grid.x0
        cell = self.grid.cell
        # A grid that starts inside the picture has a cut-short cell before its first whole one.
        shift = origin - cell if origin else 0
        return max(0, low * cell + shift), min(self.size[axis], high * cell + shift)


def _clear_leftovers(work: _Work, background: RGB, settings: CleanSettings) -> int:
    """Clear small patches of about the background's colour, and the fringe it is mixed into; how
    many enclosed patches stayed."""
    key = np.asarray(background, dtype=np.int16)
    gap = np.abs(work.rgba[..., :3].astype(np.int16) - key).max(axis=2)
    groups = find_groups(work.showing & (gap <= settings.tolerance))
    small = (groups.sizes > 0) & (groups.sizes <= settings.leftover_size)
    on_the_cut = groups.touching(grow(~work.showing))
    left = (small if settings.enclosed else small & on_the_cut)[groups.label]
    if settings.fringe:
        left |= _fringe(work.rgba, work.showing & ~left, key, settings.tolerance)
    # Found together and taken once, so keeping one find never changes which others there are.
    found = find_groups(left)
    work.rgba[work.take("leftover", found, found.sizes > 0)] = 0
    return 0 if settings.enclosed else int((small & ~on_the_cut).sum())


def _fringe(rgba: np.ndarray, showing: np.ndarray, key: np.ndarray, tolerance: int) -> np.ndarray:
    """The pixels on the cut that the background is mixed into, as a mask.

    Such a pixel lies between the background's colour and that of *every* sprite pixel it is
    judged by: the ones behind the edge, or, on a tip with none, all it touches. One neighbour
    of its own colour and it is the sprite's, which is what spares a pale coat or a white tail.
    """
    rgb = rgba[..., :3].astype(np.float32)
    gone = np.zeros_like(showing)
    for _ in range(FRINGE_DEPTH):
        left = showing & ~gone
        edge = left & grow(~left)
        ys, xs = np.nonzero(edge)
        behind, has_behind = _mixed_with(rgb, left & ~edge, ys, xs, key, tolerance)
        beside, has_beside = _mixed_with(rgb, left, ys, xs, key, tolerance)
        mixed = np.where(has_behind, behind, beside & has_beside)
        if not mixed.any():
            break
        gone[ys[mixed], xs[mixed]] = True
    return gone


def _mixed_with(
    rgb: np.ndarray, others: np.ndarray, ys: np.ndarray, xs: np.ndarray, key: np.ndarray, off: int
) -> tuple[np.ndarray, np.ndarray]:
    """Per pixel of (ys, xs): whether it is a mix of ``key`` and each of the ``others`` it
    touches, and whether it touches any."""
    height, width = others.shape
    mixed = np.ones(ys.size, dtype=bool)
    touches = np.zeros(ys.size, dtype=bool)
    here = rgb[ys, xs]
    for dy, dx in ((dy, dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if (dy, dx) != (0, 0)):
        y, x = ys + dy, xs + dx
        inside = (y >= 0) & (y < height) & (x >= 0) & (x < width)
        y, x = y.clip(0, height - 1), x.clip(0, width - 1)
        there = inside & others[y, x]
        other = rgb[y, x]
        way = key - other
        share = ((here - other) * way).sum(axis=1) / np.maximum((way * way).sum(axis=1), 1)
        astray = np.abs(here - (other + share.clip(0, 1)[:, None] * way)).max(axis=1)
        far = np.abs(way).max(axis=1) >= FRINGE_APART
        mixed &= ~there | (far & (share >= FRINGE_SHARE) & (astray <= off))
        touches |= there
    return mixed, touches


def _clear_specks(work: _Work, largest: int) -> None:
    """Clear the small groups apart from the sprite. The largest group is the sprite, always."""
    groups = find_groups(work.showing)
    wanted = (groups.sizes > 0) & (groups.sizes <= largest)
    wanted[groups.sizes.argmax()] = False
    work.rgba[work.take("speck", groups, wanted)] = 0


def _fill_pinholes(work: _Work, largest: int) -> None:
    """Fill the small see-through gaps the sprite closes in, from the pixels around them.

    The sprite's pixels touch at corners, so see-through ones do not: a gap that would reach
    outside only through a corner is still closed in.
    """
    groups = find_groups(~work.showing, diagonal=False)
    edge = np.ones(work.showing.shape, dtype=bool)
    edge[1:-1, 1:-1] = False
    wanted = (groups.sizes > 0) & (groups.sizes <= largest) & ~groups.touching(edge)
    empty = work.take("pinhole", groups, wanted)
    while empty.any():
        ring = empty & grow(work.showing)
        _paint(work.rgba, ring)
        empty = empty & ~ring


def _repaint_odd(work: _Work, tolerance: int) -> None:
    """Repaint a pixel unlike the eight around it, when those are alike."""
    groups = find_groups(_odd_pixels(work.rgba, tolerance))
    _paint(work.rgba, work.take("odd", groups, groups.sizes > 0))


def _odd_pixels(rgba: np.ndarray, tolerance: int) -> np.ndarray:
    """The pixels whose eight neighbours are all alike and all unlike them.

    All eight: with one let off, the end of every one-pixel line would count.
    """
    height, width = rgba.shape[:2]
    odd = np.zeros((height, width), dtype=bool)
    if height < 3 or width < 3:
        return odd
    rgb = rgba[..., :3].astype(np.int16)
    showing = rgba[..., 3] > 0
    places = [
        (slice(dy, height - 2 + dy), slice(dx, width - 2 + dx))
        for dy in range(3)
        for dx in range(3)
        if (dy, dx) != (1, 1)
    ]
    near = np.stack([rgb[place] for place in places])
    inside = np.logical_and.reduce([showing[place] for place in places])
    middle = np.median(near, axis=0)
    alike = (np.abs(near - middle).max(axis=3) <= tolerance / 2).all(axis=0)
    apart = np.abs(rgb[1:-1, 1:-1] - middle).max(axis=2) > tolerance
    odd[1:-1, 1:-1] = inside & showing[1:-1, 1:-1] & alike & apart
    return odd


def _paint(rgba: np.ndarray, mask: np.ndarray) -> None:
    """Give each pixel of ``mask`` the commonest colour around it.

    Every colour is read before any is painted, so one repaint never feeds the next.
    """
    places = np.argwhere(mask)
    colours = [_commonest(rgba, int(y), int(x)) for y, x in places]
    for (y, x), colour in zip(places, colours):
        rgba[y, x] = colour


def _commonest(rgba: np.ndarray, y: int, x: int) -> np.ndarray:
    """The neighbour of (y, x) nearest to all the others: a colour of theirs, never a blend."""
    top, left = max(0, y - 1), max(0, x - 1)
    block = rgba[top : y + 2, left : x + 2]
    showing = block[..., 3] > 0
    showing[y - top, x - left] = False
    near = block[showing].astype(np.int16)
    gaps = np.abs(near[:, None] - near[None]).sum(axis=(1, 2))
    return near[gaps.argmin()].astype(np.uint8)
