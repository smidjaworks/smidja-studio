"""A program kept running beside the workbench, with no window of its own: what every system's
``run_beside`` starts; each adds how."""

from __future__ import annotations

import subprocess
from collections.abc import Mapping
from pathlib import Path

# How long a program asked to end has before it is killed.
LEAVES_S = 5.0


class Beside:
    """A program that runs until it is stopped, or ends by itself."""

    def __init__(self, process: subprocess.Popen[bytes]) -> None:
        self._process = process

    def has_ended(self) -> bool:
        return self._process.poll() is not None

    def stop(self) -> None:
        """End it, and wait until it is gone."""
        self._process.terminate()
        try:
            self._process.wait(LEAVES_S)
        except subprocess.TimeoutExpired:
            self._process.kill()
            self._process.wait()


def start_beside(
    command: list[str], *, cwd: Path, env: Mapping[str, str], says: Path, creationflags: int = 0
) -> Beside:
    """Start ``command``; what it prints goes to the file ``says``, written anew."""
    with says.open("wb") as printed:
        process = subprocess.Popen(
            command,
            cwd=cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=printed,
            stderr=subprocess.STDOUT,
            creationflags=creationflags,
        )
    return Beside(process)
