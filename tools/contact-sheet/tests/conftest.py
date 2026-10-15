"""Helpers the test modules share."""

import subprocess
import sys


def run_cli(*args):
    """Run ``python -m contact_sheet`` with ``args``, whatever their types."""
    return subprocess.run(
        [sys.executable, "-m", "contact_sheet", *[str(a) for a in args]],
        capture_output=True,
        text=True,
        check=False,
    )
