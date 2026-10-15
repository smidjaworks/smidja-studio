"""Helpers the test modules share."""

import subprocess
import sys


def run_cli(*args):
    """Run ``python -m frame_extractor`` with ``args``, whatever their types."""
    return subprocess.run(
        [sys.executable, "-m", "frame_extractor", *[str(a) for a in args]],
        capture_output=True,
        text=True,
        check=False,  # the exit code is what several of these tests assert on
    )
