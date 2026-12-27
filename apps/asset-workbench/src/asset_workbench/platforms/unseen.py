"""A command run to its end and what it printed, unless its time is up or nobody waits for it any
more: then it is killed. What every system's ``run_unseen`` does; each adds how it starts one."""

from __future__ import annotations

import subprocess
import time
from collections.abc import Callable, Mapping
from pathlib import Path

from . import Stopped

# How often a running command is looked up from, to ask whether anybody still waits.
LOOK_S = 0.5


def run_to_end(
    command: list[str],
    *,
    cwd: Path,
    env: Mapping[str, str],
    timeout: float,
    left: Callable[[], bool],
    creationflags: int = 0,
) -> subprocess.CompletedProcess[str]:
    """``command``'s exit code and output. ``subprocess.TimeoutExpired`` past ``timeout`` seconds,
    :class:`Stopped` once ``left()`` is true, the command killed either way."""
    ends = time.monotonic() + timeout
    with subprocess.Popen(
        command,
        cwd=cwd,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
        errors="replace",
        creationflags=creationflags,
    ) as process:
        try:
            while True:
                try:
                    look = max(min(LOOK_S, ends - time.monotonic()), 0)
                    printed, beside = process.communicate(timeout=look)
                    return subprocess.CompletedProcess(command, process.returncode, printed, beside)
                except subprocess.TimeoutExpired:
                    if left():
                        raise Stopped() from None
                    if time.monotonic() >= ends:
                        raise subprocess.TimeoutExpired(command, timeout) from None
        except BaseException:
            process.kill()  # leaving the ``with`` waits for it to be gone
            raise
