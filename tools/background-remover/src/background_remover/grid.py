"""Finding the pixel grid an upscaled piece of pixel art was drawn on.

An image model asked for pixel art paints it at full resolution: each art pixel
is a block of 8 or 16 real ones, and the block edges are blurred, noisy, and
tinted by whatever is next to them. Keying that picture pixel by pixel keys the
blur too. Snapping it to its grid first -- one flat colour per block -- leaves
nothing in between for the key to get wrong.

The detection is sprite-packer's (``sprite_packer.pixelsnap``), copied rather
than shared since the tools stand alone, so that a render keyed here and packed
there is read as the same grid. Change one and change the other.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

MAX_CELL = 64

# A peak scoring at least this share of the best one counts; the first such peak is the
# block size (its multiples score about as high, later).
_NEAR_BEST = 0.6

# Below this the edges are not periodic enough to call it a grid at all. Blurred noise
# scores up to about 0.16, painted pixel art 0.27 and up.
_MIN_CONTRAST = 0.2


@dataclass(frozen=True)
class Grid:
    """A pixel grid: square cells of ``cell`` pixels, one starting at ``(x0, y0)``."""

    cell: int
    x0: int = 0
    y0: int = 0

    def __post_init__(self) -> None:
        if self.cell < 1:
            raise ValueError("a grid cell must be at least 1 pixel")
        # Only the phase matters, so keep the origin inside the first cell.
        object.__setattr__(self, "x0", self.x0 % self.cell)
        object.__setattr__(self, "y0", self.y0 % self.cell)


def _edge_profiles(rgba: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """How much colour changes between each column, and between each row."""
    pixels = rgba.astype(np.float32)
    # Transparent pixels' colours are noise; weight colour by coverage.
    alpha = pixels[..., 3:4] / 255.0
    signal = np.concatenate([pixels[..., :3] * alpha, pixels[..., 3:4]], axis=-1)
    across = np.abs(np.diff(signal, axis=1)).sum(axis=(0, 2))
    down = np.abs(np.diff(signal, axis=0)).sum(axis=(1, 2))
    return across, down


def _autocorrelation(profile: np.ndarray, largest: int) -> np.ndarray:
    """How alike the edge profile is to itself shifted by each lag, 1 at lag 0."""
    z = profile - profile.mean()
    power = float((z * z).mean())
    out = np.zeros(largest + 2)
    if power == 0:
        return out
    for lag in range(1, min(largest + 2, len(z))):
        out[lag] = float((z[:-lag] * z[lag:]).mean()) / power
    return out


def _phase_of(profile: np.ndarray, size: int) -> int:
    """Where blocks of ``size`` start: just after the phase the edges gather on."""
    sums = [profile[o::size].mean() if profile[o::size].size else 0.0 for o in range(size)]
    return (int(np.argmax(sums)) + 1) % size


def detect_grid(rgba: np.ndarray, *, max_cell: int = MAX_CELL) -> Grid | None:
    """The grid ``rgba`` was painted on, or None when none shows.

    Edges in pixel art fall on the block boundaries, so the profile of where
    colour changes repeats every cell; its autocorrelation peaks there and at
    each multiple, which noise's chance peaks do not keep up.
    """
    across, down = _edge_profiles(rgba)
    largest = min(max_cell, len(across) // 2, len(down) // 2)
    if largest < 2 or across.sum() == 0 or down.sum() == 0:
        return None
    # Both axes share the block size, so their autocorrelations are averaged.
    ac = (_autocorrelation(across, largest) + _autocorrelation(down, largest)) / 2
    # A peak scores the mean of itself and its next two multiples. One with no
    # multiple in range counts half.
    scores = {}
    for lag in range(2, largest + 1):
        if ac[lag] >= ac[lag - 1] and ac[lag] >= ac[lag + 1] and ac[lag] > 0:
            harmonics = [ac[k * lag] for k in (1, 2, 3) if k * lag <= largest]
            scores[lag] = float(np.mean(harmonics)) if len(harmonics) > 1 else float(ac[lag]) / 2
    if not scores:
        return None
    top = max(scores.values())
    if top < _MIN_CONTRAST:
        return None
    cell = next(lag for lag in sorted(scores) if scores[lag] >= top * _NEAR_BEST)
    return Grid(cell, _phase_of(across, cell), _phase_of(down, cell))


def grid_of_size(rgba: np.ndarray, cell: int) -> Grid:
    """The grid of a size named by hand: only where its cells start is looked for, on each axis,
    and an axis with no edges to tell by starts at 0."""
    x0, y0 = (_phase_of(p, cell) if p.size and p.any() else 0 for p in _edge_profiles(rgba))
    return Grid(cell, x0, y0)


def _cell_index(length: int, origin: int, cell: int) -> np.ndarray:
    """Which cell each pixel along one axis falls in, counting a leading partial cell."""
    index = (np.arange(length) - origin) // cell
    return index - index[0]


def to_cells(rgba: np.ndarray, grid: Grid) -> np.ndarray:
    """One pixel per cell: the colour most of the cell is.

    Colours are binned coarsely so the noise inside a block lands in one bin,
    and only the middle half of the cell counts for much, since the blur and
    the neighbouring block's tint reach a quarter of the way in. The winning
    bin's mean, weighted the same way, is the colour.
    """
    height, width = rgba.shape[:2]
    cx = _cell_index(width, grid.x0, grid.cell)
    cy = _cell_index(height, grid.y0, grid.cell)
    nx, ny = int(cx[-1]) + 1, int(cy[-1]) + 1
    cell_id = (cy[:, None] * nx + cx[None, :]).ravel()

    # An outer pixel still counts a little, so a cell cut down to its outside
    # by the picture's edge has a colour at all.
    outer = _outer(width, grid.x0, grid.cell)[None, :] | _outer(height, grid.y0, grid.cell)[:, None]
    weight = np.where(outer.ravel(), 0.01, 1.0)

    pixels = rgba.reshape(-1, 4).astype(np.int64)
    binned = pixels >> 4
    code = (binned[:, 0] << 12) | (binned[:, 1] << 8) | (binned[:, 2] << 4) | binned[:, 3]
    groups, group_of = np.unique(cell_id * 65536 + code, return_inverse=True)

    count = np.bincount(group_of, weights=weight)
    group_cell = groups // 65536
    # The heaviest group per cell: sort by cell, then by weight, and take each
    # cell's last.
    order = np.lexsort((count, group_cell))
    last = np.r_[group_cell[order][1:] != group_cell[order][:-1], True]
    winner = np.full(nx * ny, -1, dtype=np.int64)
    winner[group_cell[order][last]] = order[last]

    sums = np.stack(
        [
            np.bincount(group_of, weights=pixels[:, c] * weight, minlength=groups.size)
            for c in range(4)
        ],
        axis=1,
    )
    mean = sums[winner] / count[winner][:, None]
    return np.rint(mean).clip(0, 255).astype(np.uint8).reshape(ny, nx, 4)


def _outer(length: int, origin: int, cell: int) -> np.ndarray:
    """Which pixels along one axis sit in the outer quarter of their cell, either side."""
    position = (np.arange(length) - origin) % cell
    margin = cell // 4
    return (position < margin) | (position >= cell - margin)


def from_cells(cells: np.ndarray, grid: Grid, size: tuple[int, int]) -> np.ndarray:
    """``cells`` scaled back up to ``size`` (width, height), each cell a flat block."""
    width, height = size
    cx = _cell_index(width, grid.x0, grid.cell)
    cy = _cell_index(height, grid.y0, grid.cell)
    return cells[cy[:, None], cx[None, :]]
