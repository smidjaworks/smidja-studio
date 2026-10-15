"""Shared input-drawing: the suites generate everything they feed on."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from PIL import Image


def scene(seed: int, size: int = 64) -> Image.Image:
    """A distinct shot: random blocks, so hashes and histograms differ."""
    blocks = np.random.default_rng(seed).integers(0, 256, size=(8, 8, 3))
    return Image.fromarray(blocks.astype(np.uint8)).resize(
        (size, size), Image.NEAREST
    )


def runs_of_frames(folder: Path, seeds: list[int], per_run: int = 3) -> list[Path]:
    """A folder of frames: `per_run` identical copies of each shot."""
    paths = []
    index = 0
    for seed in seeds:
        for _ in range(per_run):
            path = folder / f"frame_{index:06d}.png"
            scene(seed).save(path)
            paths.append(path)
            index += 1
    return paths


@pytest.fixture
def make_frames(tmp_path):
    """A factory for a folder of frames under tmp_path: ``make_frames([1, 2], per_run=3)``."""

    def make(seeds: list[int], per_run: int = 3, name: str = "frames") -> Path:
        folder = tmp_path / name
        folder.mkdir()
        runs_of_frames(folder, seeds, per_run)
        return folder

    return make
