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
    seeds = np.flatnonzero((row == 0) | (row == height - 1) | (left == 0) | (right == width - 1))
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


def _grow(mask: np.ndarray) -> np.ndarray:
    """``mask`` with every 4-neighbour of a ``True`` pixel switched on too."""
    out = mask.copy()
    out[1:] |= mask[:-1]
    out[:-1] |= mask[1:]
    out[:, 1:] |= mask[:, :-1]
    out[:, :-1] |= mask[:, 1:]
    return out


def _layers(kept: np.ndarray, width: int) -> list[np.ndarray]:
    """``layers[i]`` is the kept pixels ``i + 1`` steps in from the removed region."""
    layers: list[np.ndarray] = []
    reached = ~kept
    for _ in range(width):
        layer = _grow(reached) & kept & ~reached
        if not layer.any():
            break
        layers.append(layer)
        reached = reached | layer
    return layers


def _neighbours(array: np.ndarray, fill) -> list[np.ndarray]:
    """``array`` shifted one step each way, with ``fill`` where the shift ran off the edge."""
    out = []
    for axis, step in ((0, 1), (0, -1), (1, 1), (1, -1)):
        shifted = np.roll(array, step, axis=axis)
        edge: list[slice | int] = [slice(None)] * array.ndim
        edge[axis] = 0 if step == 1 else -1
        shifted[tuple(edge)] = fill
        out.append(shifted)
    return out


def checker_mask(
    rgba: np.ndarray,
    colors: tuple[tuple[int, int, int], tuple[int, int, int]],
    *,
    tolerance: int = DEFAULT_TOLERANCE,
    edges: bool = True,
) -> np.ndarray:
    """An alpha multiplier of 0 or 1 that takes both squares of a checkerboard.

    Image models asked for a transparent background often paint the editor's
    grey-and-white checkerboard instead. Either colour is background, and the
    reachability rule still guards a matching colour walled inside the sprite.
    """
    if tolerance < 0:
        raise ValueError("tolerance must be >= 0")
    gap = np.minimum(distance(rgba[..., :3], colors[0]), distance(rgba[..., :3], colors[1]))
    near = np.where(rgba[..., 3] == 0, 0, gap) <= tolerance
    if edges:
        near = edge_connected(near)
    return np.where(near, 0.0, 1.0).astype(np.float32)


DEFAULT_OUTLINE_DARK = 60
DEFAULT_OUTLINE_GAP = 1


def luma(rgb: np.ndarray) -> np.ndarray:
    """Perceived brightness, 0..255 (Rec. 601 weights)."""
    return rgb[..., :3].astype(np.float32) @ np.array([0.299, 0.587, 0.114], dtype=np.float32)


def outline_mask(
    rgba: np.ndarray,
    *,
    dark: int = DEFAULT_OUTLINE_DARK,
    gap: int = DEFAULT_OUTLINE_GAP,
) -> np.ndarray:
    """An alpha multiplier of 0 or 1 keeping the dark outline and all it encloses.

    The background's colour plays no part, so a gradient or a busy backdrop goes
    as readily as a flat one -- provided the sprite has a closed dark outline.
    ``gap`` closes breaks in it up to about twice that wide: the wall is grown
    before the flood so the fill cannot slip through, and the flood is grown
    back afterwards so the pixels the wall borrowed return to the background.
    """
    if not 0 <= dark <= 255:
        raise ValueError("outline darkness must be between 0 and 255")
    if gap < 0:
        raise ValueError("outline gap must be >= 0")

    wall = (luma(rgba) <= dark) & (rgba[..., 3] > 0)
    closed = wall
    for _ in range(gap):
        closed = _grow(closed)
    outside = edge_connected(~closed)
    for _ in range(gap):
        outside = _grow(outside) & ~wall
    return np.where(outside, 0.0, 1.0).astype(np.float32)


DEFAULT_HALO_WIDTH = 2
DEFAULT_HALO_TOLERANCE = 128


def restroke(
    rgb: np.ndarray,
    alpha: np.ndarray,
    color: tuple[int, int, int],
    *,
    width: int = DEFAULT_HALO_WIDTH,
    tolerance: int = DEFAULT_HALO_TOLERANCE,
) -> tuple[np.ndarray, int]:
    """Repaint the pale rim a hard key leaves, in the sprite's own colours.

    An image model paints the outline of pixel art a little toward the
    background, so after the key a ring of near-background pixels survives on
    the cut. In the ``width`` rows of kept pixels next to the cut, every pixel
    within ``tolerance`` of the key is halo. Innermost first, each takes the
    colour of its kept, non-halo neighbour farthest from the key -- a colour the
    sprite already has, never a blend, so the palette stays the palette. Alpha
    is untouched: the silhouette keeps its shape.

    Returns the new ``rgb`` and how many pixels were repainted.
    """
    if width < 0 or tolerance < 0:
        raise ValueError("halo width and tolerance must be >= 0")
    out = rgb.copy()
    kept = alpha > 0
    layers = _layers(kept, width)
    if not layers:
        return out, 0

    rim = np.zeros_like(kept)
    for layer in layers:
        rim |= layer
    halo = rim & (distance(rgb, color) <= tolerance)
    clean = kept & ~halo
    repainted = 0

    for layer in reversed(layers):
        todo = layer & halo
        # A halo pixel walled in by other halo pixels of its own layer waits for
        # one of them to be repainted, so go round until the layer stops moving.
        while todo.any():
            far = distance(out, color).astype(np.int32)
            best = np.full(kept.shape, -1, dtype=np.int32)
            colour = np.zeros_like(out)
            for near_ok, near_far, near_rgb in zip(
                _neighbours(clean, False),
                _neighbours(far, -1),
                _neighbours(out, 0),
            ):
                better = todo & near_ok & (near_far > best)
                best = np.where(better, near_far, best)
                colour[better] = near_rgb[better]
            done = todo & (best >= 0)
            if not done.any():
                break
            out[done] = colour[done]
            clean |= done
            todo &= ~done
            repainted += int(np.count_nonzero(done))
    return out, repainted


# Below this per-channel gap the sprite colour is too close to the key to tell
# a blend from the real thing, so a white eye next to a white sheet is left be.
MIN_CONTRAST = 24


def defringe(
    rgb: np.ndarray,
    was: np.ndarray,
    now: np.ndarray,
    color: tuple[int, int, int],
    width: int,
) -> tuple[np.ndarray, np.ndarray]:
    """Clear the rim of background colour left on pixels the key kept.

    A pixel on the sprite's outline is a blend, ``a*fg + (1-a)*key``, that was
    too far from the key to be erased and so survives fully opaque and tinted.
    For the ``width`` rows of kept pixels next to the removed region, the true
    sprite colour ``fg`` is borrowed from the pixels just inside them, and the
    blend is solved for ``a``. The pixel gets that coverage and ``fg`` back.

    ``was`` and ``now`` are the alpha before and after the key (0..255);
    returns the new ``rgb`` and alpha.
    """
    out_rgb = rgb.copy()
    out_alpha = now.copy()
    if width <= 0:
        return out_rgb, out_alpha

    kept = now > 0
    layers = _layers(kept, width)
    if not layers:
        return out_rgb, out_alpha

    colour = rgb.astype(np.float32)
    key = np.asarray(color, dtype=np.float32)
    clean = kept.copy()
    for layer in layers:
        clean &= ~layer

    # Innermost layer first, so each one borrows from pixels already corrected.
    for layer in reversed(layers):
        total = np.zeros_like(colour)
        count = np.zeros(kept.shape, dtype=np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            shifted = np.roll(clean, (dy, dx), axis=(0, 1))
            if dy == 1:
                shifted[0] = False
            elif dy == -1:
                shifted[-1] = False
            if dx == 1:
                shifted[:, 0] = False
            elif dx == -1:
                shifted[:, -1] = False
            total += np.roll(colour, (dy, dx), axis=(0, 1)) * shifted[..., None]
            count += shifted

        usable = layer & (count > 0)
        fg = total / np.where(count == 0, 1.0, count)[..., None]
        gap = fg - key
        span = (gap * gap).sum(axis=2)
        usable &= np.abs(gap).max(axis=2) >= MIN_CONTRAST

        coverage = ((colour - key) * gap).sum(axis=2) / np.where(span == 0, 1.0, span)
        coverage = np.clip(coverage, 0.0, 1.0)

        out_alpha = np.where(usable, np.minimum(out_alpha, was * coverage), out_alpha)
        colour = np.where(usable[..., None], fg, colour)
        clean |= layer

    np.copyto(out_rgb, np.clip(colour, 0, 255).astype(np.uint8), where=(out_alpha > 0)[..., None])
    return out_rgb, out_alpha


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
