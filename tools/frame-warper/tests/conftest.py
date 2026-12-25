"""Helpers the test modules share."""

import subprocess
import sys

from PIL import Image

RED, GREEN, BLUE, WHITE = (200, 30, 40, 255), (30, 160, 60, 255), (40, 60, 190, 255), (255,) * 4


def run_cli(*args, cwd=None):
    """Run ``python -m frame_warper`` with ``args``, whatever their types."""
    return subprocess.run(
        [sys.executable, "-m", "frame_warper", *[str(a) for a in args]],
        capture_output=True,
        text=True,
        check=False,  # the exit code is what several of these tests assert on
        cwd=cwd,
    )


def quarters(width: int = 80, height: int = 80) -> Image.Image:
    """An opaque picture with a colour in each quarter: red top left, green top right, blue bottom
    right, white bottom left."""
    image = Image.new("RGBA", (width, height), RED)
    image.paste(GREEN, (width // 2, 0, width, height // 2))
    image.paste(BLUE, (width // 2, height // 2, width, height))
    image.paste(WHITE, (0, height // 2, width // 2, height))
    return image


def opaque(image: Image.Image) -> set[tuple[int, int]]:
    """The pixels that are there."""
    alpha = image.getchannel("A").load()
    assert alpha is not None
    return {(x, y) for y in range(image.height) for x in range(image.width) if alpha[x, y]}
