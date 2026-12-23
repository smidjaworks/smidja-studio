"""Check the desktop window's Linux build in Docker, on a display of its own: GTK, WebKitGTK, the
system's file window, a second game, the kept place, quitting. Nothing reaches this desktop.

    python scripts/window-check-linux.py            # every step in apps/desktop-shell/livecheck/linux

The image (docker/window/Dockerfile) is the test runner's with what builds and shows the window, some
5 GB, built once; the working tree is streamed in and the window built there, the first time in some
minutes, then from Go's cache. A picture per step, why one failed and the window's log land in
apps/desktop-shell/build/livecheck/linux-<time>. It waits its turn with the test runs
(docker_tests.py): one at a time on this machine.

Exits 0 when every step passed, 1 when one failed, 2 when it could not run. Standard library only.
What it cannot show: Wayland, a tray, a real GPU, a desktop's own portal windows.
"""

from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
import time

import docker_tests

ROOT = docker_tests.ROOT
APP = "apps/asset-workbench"
SHELL = "apps/desktop-shell"
DOCKERFILE = ROOT / "docker" / "window" / "Dockerfile"

# The window as an install lays it out: the program, and its Python under runtime/ (here the
# container's own environment). It starts and ends its server itself.
SCRIPT = f"""
set -e
tar -xf - -C /repo
# This script gone, everything here ends with it (as docker_tests.in_docker).
exec 3<&0
{{ (cat <&3 >/dev/null; kill -9 -1) & }}
exec 3<&-
(cd /repo/{APP} && uv sync -q --no-dev && uv run -q --no-sync asset-workbench-page) &
page=$!
mkdir -p /window/runtime/bin
printf '#!/bin/sh\\nexec "$UV_PROJECT_ENVIRONMENT/bin/python" "$@"\\n' > /window/runtime/bin/python3
chmod +x /window/runtime/bin/python3
(cd /repo/{SHELL} && go build -buildvcs=false -trimpath -o /window/smidja-studio .)
wait $page
exec sh /repo/{SHELL}/livecheck/linux/run.sh </dev/null
"""


def image() -> str:
    """The window's image, built on the test runner's when this Dockerfile has none on it yet."""
    tests = docker_tests.docker_image()
    recipe = DOCKERFILE.read_bytes().replace(b"\r\n", b"\n") + tests.encode()
    # Under the test runner's name, so a test run and a check wait for each other.
    tag = f"{docker_tests.IMAGE}:window-{hashlib.sha256(recipe).hexdigest()[:12]}"
    if subprocess.run(["docker", "image", "inspect", tag], capture_output=True).returncode == 0:
        return tag
    print(f"[docker] building {tag} (once per change of docker/window/Dockerfile)", flush=True)
    build = ["docker", "build", "-q", "-t", tag, "--build-arg", f"TESTS={tests}", "-"]
    with DOCKERFILE.open("rb") as recipe_file:
        if subprocess.run(build, stdin=recipe_file).returncode != 0:
            raise SystemExit(2)
    return tag


def run() -> int:
    if not docker_tests.docker_ready():
        print("window-check-linux: no Docker engine answers", file=sys.stderr)
        return 2
    results = ROOT / SHELL / "build" / "livecheck" / time.strftime("linux-%Y%m%d-%H%M%S")
    tag = image()
    results.mkdir(parents=True)
    command = [
        "docker", "run", "--rm", "-i", "--init", "--ipc=host", "--name", docker_tests.CONTAINER,
        "--cpus", docker_tests.cpus(),
        *(arg for volume in docker_tests.VOLUMES for arg in ("-v", volume)),
        "-v", f"{results}:/results",
        "-e", "UV_PROJECT_ENVIRONMENT=/venvs/window",
        tag, "sh", "-c", SCRIPT,
    ]  # fmt: skip
    code = docker_tests.run_boxed(command, docker_tests.tree_tar())
    print(f"window-check-linux: {results}", flush=True)
    return code


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.parse_args()
    return run()


if __name__ == "__main__":
    sys.exit(main())
