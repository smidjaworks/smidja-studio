"""The real page, in a real browser: sprite-workbench's pages mounted in the shell.

Everything else here checks the server over HTTP. This loads the page in a
headless Chrome (or Edge, or Chromium) and reads back what it rendered, which is
the only way to know the import map, the scoped stylesheet and the mounted pages
work together. Skipped when no such browser is installed.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from conftest import post_json

CANDIDATES = (
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
)


def find_browser() -> str | None:
    if os.environ.get("CHROME"):
        return os.environ["CHROME"]
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome", "msedge"):
        if shutil.which(name):
            return shutil.which(name)
    return next((path for path in CANDIDATES if Path(path).is_file()), None)


BROWSER = find_browser()
pytestmark = pytest.mark.skipif(BROWSER is None, reason="no Chrome, Edge or Chromium to drive")


def render_page(workbench, tmp_path, stage: str) -> tuple[str, list[str]]:
    done = subprocess.run(
        [
            BROWSER, "--headless=new", "--disable-gpu", "--no-sandbox",
            f"--user-data-dir={tmp_path / 'profile'}", "--enable-logging=stderr", "--v=0",
            "--virtual-time-budget=9000", "--dump-dom", f"{workbench.base}/?stage={stage}",
        ],
        capture_output=True, text=True, timeout=120,
    )
    console = [line for line in done.stderr.splitlines() if "CONSOLE" in line]
    return done.stdout, console


@pytest.fixture()
def built(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/prompts/save", {})
    _, rendered = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    ids = [image["id"] for image in rendered["images"][:3]]
    status, _ = post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"})
    assert status == 200
    return workbench


def test_the_pick_page_mounts_in_the_shell_with_its_frames(built, tmp_path):
    dom, console = render_page(built, tmp_path, "pick")

    assert console == []
    assert 'class="project build-scope"' in dom
    assert "pick candidates" in dom
    assert len(re.findall(r'<img[^>]+/build/pick/thumb/', dom)) == 3
    # The shell around it: both halves of the chain, the seam, the set bar and the pinned library tab.
    for needle in ("step-group make", "step-group build", "step-seam", "setbar-select", "library-tab"):
        assert needle in dom, needle


@pytest.mark.parametrize("stage, title", [("pack", "pack sheet"), ("animate", "build animation")])
def test_the_other_build_pages_mount_too(built, tmp_path, stage, title):
    dom, console = render_page(built, tmp_path, stage)

    assert console == []
    assert title in dom


def test_the_edit_page_mounts_with_its_filmstrip(built, tmp_path):
    dom, console = render_page(built, tmp_path, "edit")

    assert console == []
    assert "filmstrip" in dom
    assert len(re.findall(r'<img[^>]+/build/edit/source/', dom)) >= 3


def test_with_no_frame_set_the_build_steps_are_locked_and_say_why(workbench, tmp_path):
    dom, console = render_page(workbench, tmp_path, "pipeline")

    assert console == []
    assert "build a frame set from your renders first" in dom
