"""Helpers the test modules share."""

import subprocess
import sys

from PIL import Image

BODY = (200, 110, 50, 255)


def run_cli(*args, cwd=None):
    """Run ``python -m frame_placer`` with ``args``, whatever their types."""
    return subprocess.run(
        [sys.executable, "-m", "frame_placer", *[str(a) for a in args]],
        capture_output=True,
        text=True,
        check=False,  # the exit code is what several of these tests assert on
        cwd=cwd,
    )


def figure(top: int, *, size: tuple[int, int] = (40, 100), tall: int = 20) -> Image.Image:
    """A tall clear frame with an opaque figure 10 wide and ``tall`` high, its head on row ``top``."""
    image = Image.new("RGBA", size, (0, 0, 0, 0))
    image.paste(BODY, (15, top, 25, top + tall))
    return image
