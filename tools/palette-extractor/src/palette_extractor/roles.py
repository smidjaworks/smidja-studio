"""Which colours matter: a role and an importance for each palette entry.

Pixel share alone misreads character art. A character's eyes, a gem or a scarf
cover a few pixels and still identify it, while a big shadow tone covers many
and says little. So each colour gets:

- a role: ``dominant`` (the few largest that together cover about half the
  pixels), ``secondary`` (any other colour covering at least 5%), ``accent`` (a
  small colour that is saturated and far from every colour larger than it), or
  ``detail`` (the rest, and anything under 0.1%: shading steps, outlines, edge blends);
- an importance, 0 to 1: mostly its share against the largest colour's, partly
  how much it stands out (its chroma, and its distance from the larger colours).

Distances and chroma are measured in CIELAB, where equal steps look equal.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from .palette import Colour

ROLES = ("dominant", "secondary", "accent", "detail")

# Dominant colours are taken largest first until they cover this much, and never
# more than DOMINANT_MOST of them: a character's main colours are rarely more than
# three (skin, hair, outfit).
DOMINANT_COVER = 0.5
DOMINANT_MOST = 3
# A colour covering at least this share that is not dominant is secondary.
SECONDARY_SHARE = 0.05
# An accent is at least this colourful (CIELAB chroma; a pure red is about 105,
# a muted skin tone about 25) ...
ACCENT_CHROMA = 30.0
# ... covers at least this share, so stray edge pixels are not accents (a 4x4 eye
# on a 128 px sprite's 8000 opaque pixels is 0.2%) ...
ACCENT_MIN_SHARE = 0.001
# ... and is at least this far (CIELAB delta E 1976) from every larger colour, so a
# lighter step of the hair is not mistaken for one.
ACCENT_DISTANCE = 25.0

# Importance = SHARE_WEIGHT * share / largest share + the rest * salience.
SHARE_WEIGHT = 0.6
# Salience is full at this chroma and this distance, in proportion below them.
FULL_CHROMA = 60.0
FULL_DISTANCE = 50.0


def assign_roles(colours: list[Colour]) -> list[Colour]:
    """``colours`` with ``role`` and ``importance`` filled in, largest first."""
    largest = sorted(colours, key=lambda c: (-c.pixels, c.hex))
    if not largest:
        return []
    lab = to_lab(np.array([c.rgb for c in largest], dtype=np.float64))
    chroma = np.hypot(lab[:, 1], lab[:, 2])
    dominant = _dominant_count(largest)
    top = largest[0].share or 1.0
    marked = []
    for rank, colour in enumerate(largest):
        distance = _distance_to_larger(lab, rank)
        role = _role(rank, colour.share, chroma[rank], distance, dominant)
        salience = min(1.0, chroma[rank] / FULL_CHROMA) * min(1.0, distance / FULL_DISTANCE)
        importance = SHARE_WEIGHT * colour.share / top + (1 - SHARE_WEIGHT) * salience
        marked.append(replace(colour, role=role, importance=round(float(min(importance, 1.0)), 4)))
    return marked


def _dominant_count(largest: list[Colour]) -> int:
    """How many of the largest colours are dominant: at least one."""
    covered, count = 0.0, 0
    for colour in largest[:DOMINANT_MOST]:
        if count and covered >= DOMINANT_COVER:
            break
        covered += colour.share
        count += 1
    return count


def _role(rank: int, share: float, chroma: float, distance: float, dominant: int) -> str:
    if rank < dominant:
        return "dominant"
    if share >= SECONDARY_SHARE:
        return "secondary"
    if share >= ACCENT_MIN_SHARE and chroma >= ACCENT_CHROMA and distance >= ACCENT_DISTANCE:
        return "accent"
    return "detail"


def _distance_to_larger(lab: np.ndarray, rank: int) -> float:
    """Delta E from colour ``rank`` to the nearest colour larger than it; the largest is far."""
    if rank == 0:
        return FULL_DISTANCE
    gaps = np.sqrt(((lab[:rank] - lab[rank]) ** 2).sum(axis=1))
    return float(gaps.min())


def to_lab(rgb: np.ndarray) -> np.ndarray:
    """(N, 3) sRGB, 0-255, as CIELAB under D65."""
    srgb = rgb / 255.0
    linear = np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4)
    to_xyz = np.array(
        [
            [0.4124564, 0.3575761, 0.1804375],
            [0.2126729, 0.7151522, 0.0721750],
            [0.0193339, 0.1191920, 0.9503041],
        ]
    )
    xyz = linear @ to_xyz.T / np.array([0.95047, 1.0, 1.08883])
    edge = 216 / 24389
    f = np.where(xyz > edge, np.cbrt(xyz), (24389 / 27 * xyz + 16) / 116)
    return np.stack(
        [116 * f[:, 1] - 16, 500 * (f[:, 0] - f[:, 1]), 200 * (f[:, 1] - f[:, 2])], axis=1
    )
