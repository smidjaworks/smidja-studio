"""Helpers the test modules share."""

import subprocess
import sys

from PIL import Image


def run_cli(*args, cwd=None):
    """Run ``python -m palette_extractor`` with ``args``, whatever their types."""
    return subprocess.run(
        [sys.executable, "-m", "palette_extractor", *[str(a) for a in args]],
        capture_output=True,
        text=True,
        check=False,
        cwd=cwd,
    )


def blocks(colours, size=8, *, transparent=0):
    """An RGBA image of equal vertical bands, one per colour, plus ``transparent`` clear bands."""
    count = len(colours) + transparent
    image = Image.new("RGBA", (size * count, size), (0, 0, 0, 0))
    for index, colour in enumerate(colours):
        rgba = colour if len(colour) == 4 else (*colour, 255)
        image.paste(rgba, (index * size, 0, (index + 1) * size, size))
    return image
