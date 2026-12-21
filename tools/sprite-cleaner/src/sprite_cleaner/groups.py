"""Groups of touching pixels in a mask."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Groups:
    """The groups of a mask: ``label`` is 0 off it and 1..n on it; ``sizes[0]`` is always 0."""

    label: np.ndarray
    sizes: np.ndarray

    def touching(self, mask: np.ndarray) -> np.ndarray:
        """Per label, whether any pixel of the group lies on ``mask``."""
        hit = np.zeros(self.sizes.size, dtype=bool)
        hit[np.unique(self.label[mask])] = True
        hit[0] = False
        return hit


def find_groups(mask: np.ndarray, *, diagonal: bool = True) -> Groups:
    """Label the groups of ``mask``, pixels touching at a corner counting when ``diagonal``.

    Works on horizontal runs rather than pixels: each run gets an id, the ids
    that touch across two rows are joined, and only those joins are a Python loop.
    """
    starts = mask.copy()
    starts[:, 1:] &= ~mask[:, :-1]
    run = np.cumsum(starts.ravel()).reshape(mask.shape) * mask  # 1..n, 0 off the mask
    parent = list(range(int(starts.sum()) + 1))

    def root(of: int) -> int:
        while parent[of] != of:
            parent[of] = parent[parent[of]]
            of = parent[of]
        return of

    for above, below in _touching_runs(run, diagonal):
        a, b = root(above), root(below)
        if a != b:
            parent[max(a, b)] = min(a, b)

    roots = np.array([root(i) for i in range(len(parent))])
    _, compact = np.unique(roots, return_inverse=True)  # 0 stays 0: it is the smallest root
    label = compact[run]
    sizes = np.bincount(label.ravel(), minlength=int(compact.max()) + 1)
    sizes[0] = 0
    return Groups(label, sizes)


def _touching_runs(run: np.ndarray, diagonal: bool) -> list[tuple[int, int]]:
    """Every pair of run ids that touch across two neighbouring rows, once each."""
    upper, lower = run[:-1], run[1:]
    sides = [(upper, lower)]
    if diagonal:
        sides += [(upper[:, :-1], lower[:, 1:]), (upper[:, 1:], lower[:, :-1])]
    width = int(run.max()) + 1
    codes = [(a.astype(np.int64) * width + b)[(a > 0) & (b > 0)] for a, b in sides]
    return [(int(code // width), int(code % width)) for code in np.unique(np.concatenate(codes))]


def grow(mask: np.ndarray) -> np.ndarray:
    """``mask`` and every pixel touching it, corners included."""
    padded = np.pad(mask, 1)
    height, width = mask.shape
    out = np.zeros_like(mask)
    for dy in range(3):
        for dx in range(3):
            out |= padded[dy : dy + height, dx : dx + width]
    return out
