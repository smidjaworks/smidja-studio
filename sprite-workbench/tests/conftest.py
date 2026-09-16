"""Shared input-drawing: the suites generate everything they feed on."""

from __future__ import annotations

from pathlib import Path

import av
import numpy as np
import pytest
from PIL import Image

VIDEO_FPS = 10
VIDEO_SIZE = 32
VIDEO_FRAMES = 8


def make_video(path: Path) -> Path:
    """A tiny, silent mp4 -- just enough for extract-frames to decode."""
    with av.open(str(path), mode="w") as container:
        stream = container.add_stream("libx264", rate=VIDEO_FPS)
        stream.width = VIDEO_SIZE
        stream.height = VIDEO_SIZE
        stream.pix_fmt = "yuv420p"
        stream.options = {"crf": "0", "preset": "veryfast", "tune": "stillimage"}

        for i in range(VIDEO_FRAMES):
            shade = (i * 255 // VIDEO_FRAMES, 0, 0)
            frame = av.VideoFrame.from_image(
                Image.new("RGB", (VIDEO_SIZE, VIDEO_SIZE), shade)
            )
            container.mux(stream.encode(frame))
        container.mux(stream.encode())

    return path


@pytest.fixture(scope="session")
def video(tmp_path_factory) -> Path:
    return make_video(tmp_path_factory.mktemp("video") / "capture.mp4")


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
