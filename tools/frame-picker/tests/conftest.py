"""Helpers the test modules share."""

from __future__ import annotations

import numpy as np
from PIL import Image


def scene(seed: int, size: int = 256) -> Image.Image:
    """A deterministic blocky picture, big enough to survive downscaling."""
    blocks = np.random.default_rng(seed).integers(0, 256, size=(16, 16, 3), dtype=np.uint8)
    return Image.fromarray(blocks).resize((size, size), Image.NEAREST)
