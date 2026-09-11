"""Deciding which pixels are background.

The rule has two halves. A pixel has to *look* like the key colour, and -- by
default -- it has to be *reachable from the edge of the image* without crossing
anything that does not. The second half is the point of the whole module: key
white out of a character on a white sheet and the whites of their eyes survive,
because the character's outline walls them off from the border.

Everything here works on plain ``(h, w, 4)`` uint8 arrays and returns an alpha
multiplier per pixel, so the compositing decisions stay in one place.
"""

from __future__ import annotations

import numpy as np

DEFAULT_TOLERANCE = 12


def distance(rgb: np.ndarray, color: tuple[int, int, int]) -> np.ndarray:
    """Per-pixel distance from ``color``: the widest single-channel gap.

    Chebyshev rather than Euclidean so a tolerance reads in the same units as
    the colour itself -- 8 means "no channel is more than 8 away" -- instead of
    in a diagonal that stretches to 441.
    """
    key = np.asarray(color, dtype=np.int16)
    return np.abs(rgb.astype(np.int16) - key).max(axis=2)


def edge_connected(near: np.ndarray) -> np.ndarray:
    """Which ``True`` pixels of ``near`` are reachable from the image border.

    A 4-connected flood fill, but run over horizontal *runs* rather than
    pixels: a row of background is found, marked and queued in one step, which
    keeps a large flat background to a few thousand queue entries instead of a
    few million.
    """
    if not near.any():
        return np.zeros_like(near)

    height, width = near.shape

    # A run starts where near turns on, ends where it turns off. Both are
    # computed within a row, so no run ever straddles two rows.
    starts = near.copy()
    starts[:, 1:] &= ~near[:, :-1]
    ends = near.copy()
    ends[:, :-1] &= ~near[:, 1:]

    # run_id[y, x] is the index of the run covering that pixel -- meaningful
    # only where near is True, which is the only place it is ever read.
    run_id = np.cumsum(starts.ravel(), dtype=np.int32).reshape(near.shape) - 1

    first = np.flatnonzero(starts.ravel())
    last = np.flatnonzero(ends.ravel())
    row = first // width
    left = first % width
    right = last % width

    seen = np.zeros(row.size, dtype=bool)
    seeds = np.flatnonzero(
        (row == 0) | (row == height - 1) | (left == 0) | (right == width - 1)
    )
    seen[seeds] = True
    stack = [int(seed) for seed in seeds]

    while stack:
        run = stack.pop()
        y, a, b = int(row[run]), int(left[run]), int(right[run]) + 1
        for neighbour in (y - 1, y + 1):
            if not 0 <= neighbour < height:
                continue
            span = near[neighbour, a:b]
            if not span.any():
                continue
            for touched in np.unique(run_id[neighbour, a:b][span]):
                if not seen[touched]:
                    seen[touched] = True
                    stack.append(int(touched))

    reached = np.zeros_like(near)
    for run in np.flatnonzero(seen):
        reached[row[run], left[run] : right[run] + 1] = True
    return reached


def background_mask(
    rgba: np.ndarray,
    color: tuple[int, int, int],
    *,
    tolerance: int = DEFAULT_TOLERANCE,
    soft: int = 0,
    edges: bool = True,
) -> np.ndarray:
    """An alpha multiplier per pixel: 0 to erase, 1 to keep, between to fade.

    ``tolerance`` is how far a pixel may stray from ``color`` and still be
    erased outright. ``soft`` extends that by a band in which the pixel only
    fades -- an anti-aliased outline sits in exactly that band, so a soft edge
    keeps its shape instead of turning into a staircase of keyed and unkeyed
    pixels.
    """
    if tolerance < 0 or soft < 0:
        raise ValueError("tolerance and soft must be >= 0")

    gap = distance(rgba[..., :3], color)
    # Already-transparent pixels have no colour worth trusting, and they are
    # background whatever they claim to be -- so let a fill travel through them.
    gap = np.where(rgba[..., 3] == 0, 0, gap)

    near = gap <= tolerance + soft
    if edges:
        near = edge_connected(near)

    if soft:
        faded = np.clip((gap - tolerance) / soft, 0.0, 1.0)
    else:
        faded = (gap > tolerance).astype(np.float32)
    return np.where(near, faded, 1.0).astype(np.float32)


def unmix(
    rgb: np.ndarray,
    alpha: np.ndarray,
    color: tuple[int, int, int],
    where: np.ndarray,
) -> np.ndarray:
    """Take the key colour back out of the pixels it bled into.

    A half-transparent edge pixel is a blend of the sprite and the background
    that was behind it, so keying it without correction leaves a fringe in the
    background's colour -- the green rim of a bad chroma key. Undoing the blend
    (``observed = a*fg + (1-a)*key``) recovers the sprite's own colour.

    ``alpha`` is the *new* coverage, 0..1.
    """
    faded = alpha[..., None]
    key = np.asarray(color, dtype=np.float32)
    safe = np.where(faded == 0, 1.0, faded)
    recovered = (rgb.astype(np.float32) - (1.0 - faded) * key) / safe

    out = rgb.copy()
    np.copyto(out, np.clip(recovered, 0, 255).astype(np.uint8), where=where[..., None])
    return out
