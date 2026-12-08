#!/usr/bin/env python3
"""Run Smidja Studio from this checkout as the desktop app: the server, shown in the window.

What `task run` does after syncing the workbench's .venv and building the window's development
build (DevTools on F12, F5 and Ctrl+R reload). Starts the checkout's server (`asset-workbench
--port N --no-browser`, on a free port), waits for `/health`, then opens `Smidja Studio (dev).exe
--attach` on it. When the window quits, the server
is asked to stop (`POST /quit`) and killed if it has not within 10 s. Arguments go to the
server (a workspace folder, `--stage`). Standard library only.

    python scripts/run-window.py
    python scripts/run-window.py my-sprites --stage generate
"""

from __future__ import annotations

import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKBENCH = ROOT / "apps" / "asset-workbench"
WINDOW = ROOT / "apps" / "desktop-shell" / "Smidja Studio (dev).exe"
VENV_BIN = "Scripts" if sys.platform == "win32" else "bin"
SERVER = WORKBENCH / ".venv" / VENV_BIN / "asset-workbench"
START_LIMIT = 90.0
STOP_LIMIT = 10.0


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def answers(url: str) -> bool:
    try:
        with urllib.request.urlopen(url + "health", timeout=1) as answer:
            return answer.status == 200
    except OSError:
        return False


def wait_for(server: subprocess.Popen[bytes], url: str) -> bool:
    """Whether the server answered before it stopped or the limit passed."""
    deadline = time.monotonic() + START_LIMIT
    while time.monotonic() < deadline:
        if server.poll() is not None:
            return False
        if answers(url):
            return True
        time.sleep(0.25)
    return False


def stop(server: subprocess.Popen[bytes], url: str) -> None:
    if server.poll() is not None:
        return
    try:
        urllib.request.urlopen(urllib.request.Request(url + "quit", method="POST"), timeout=2)
    except OSError:
        pass
    try:
        server.wait(STOP_LIMIT)
    except subprocess.TimeoutExpired:
        server.kill()


def main(argv: list[str]) -> int:
    if not WINDOW.is_file():
        print(f"error: no window at {WINDOW}; run `task shell:build:dev`", file=sys.stderr)
        return 2
    port = free_port()
    url = f"http://127.0.0.1:{port}/"
    server = subprocess.Popen(
        [str(SERVER), *argv, "--port", str(port), "--no-browser"], cwd=WORKBENCH
    )
    try:
        if not wait_for(server, url):
            print(f"error: the server did not answer at {url}", file=sys.stderr)
            return 1
        print(f"serving {url} in the window; F12 DevTools, F5 reload; tray > Quit stops both")
        return subprocess.call([str(WINDOW), "--attach", url])
    except KeyboardInterrupt:
        return 130
    finally:
        stop(server, url)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
