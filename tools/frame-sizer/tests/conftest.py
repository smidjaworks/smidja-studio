"""Helpers the test modules share."""

import subprocess
import sys

from PIL import Image

BODY = (200, 110, 50, 255)


def run_cli(*args, cwd=None):
    """Run ``python -m frame_sizer`` with ``args``, whatever their types."""
    return subprocess.run(
        [sys.executable, "-m", "frame_sizer", *[str(a) for a in args]],
        capture_output=True,
        text=True,
        check=False,  # the exit code is what several of these tests assert on
        cwd=cwd,
    )


def figure(height: int, *, cell: int = 96, foot: int = 90, width: int = 20) -> Image.Image:
    """A cutout: an opaque figure ``height`` tall standing on row ``foot``, in a clear cell."""
    image = Image.new("RGBA", (cell, cell), (0, 0, 0, 0))
    left = (cell - width) // 2
    image.paste(BODY, (left, foot - height, left + width, foot))
    return image
