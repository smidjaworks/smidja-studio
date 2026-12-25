"""The Linux window's checks, in order: what only a real GTK window can show, as checks.ps1 does for
Windows. The window starts its own server, as an installed one does (/window/runtime/bin/python3).
Names are the English interface's. Run by run.sh, inside the container only."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

from screen import (
    HOME,
    PROGRAM,
    RESULTS,
    asked,
    bounds,
    failed,
    keys,
    page,
    press,
    step,
    type_path,
    wait_for,
    windows,
    xdo,
)

GAMES = Path("/tmp/games")
FOX, MOSS, OWL = GAMES / "fox-run", GAMES / "moss-cave", GAMES / "owl-den"
FOOTAGE = GAMES / "footage"
TITLE = "Smidja Studio"
PLACE = (300, 90, 1200, 800)

ENV = {
    **os.environ,
    "ASSET_WORKBENCH_HOME": str(HOME),
    "WEBKIT_INSPECTOR_HTTP_SERVER": "127.0.0.1:9333",
}


def game(folder: Path) -> None:
    folder.mkdir(parents=True)
    (folder / "project.godot").write_text(
        f'config_version=5\n[application]\nconfig/name="{folder.name}"\n'
    )


def start(*args: str) -> subprocess.Popen[bytes]:
    log = (RESULTS / "window.log").open("ab")
    return subprocess.Popen([PROGRAM, *args], env=ENV, stdout=log, stderr=log)


def servers() -> str:
    """The servers running, by their command line."""
    listed = subprocess.run(["pgrep", "-af", "asset_workbench"], capture_output=True, text=True)
    return listed.stdout.strip()


def base() -> str:
    return "/".join(page("^http").url.split("/")[:3])


def landed() -> bool:
    return bool(page("^http").run("document.body.innerText.includes('from footage')"))


def game_id(folder: Path) -> str:
    listed = asked(base(), "/projects.json")["entries"]
    ids = [one["id"] for one in listed if one["path"] == str(folder)]
    if not ids:
        raise LookupError(f"{folder} is not listed")
    return ids[0]


def post(message: str, url: str) -> None:
    """Say to the window what its page at `url` would."""
    page(url).run(f"void webkit.messageHandlers.external.postMessage({json.dumps(message)})")


def only_window() -> str:
    return wait_for(
        "one window", lambda: list(windows(TITLE)) if len(windows(TITLE)) == 1 else None
    )[0]


for each in (FOX, MOSS, OWL):
    game(each)
FOOTAGE.mkdir()
(FOOTAGE / "WALK.MP4").write_text("not a video")
(FOOTAGE / "notes.txt").write_text("not offered")
app = start()


@step("the window shows the landing page, under its own name")
def _() -> None:
    wait_for("landing page", landed, 60)
    only_window()


@step("a door opens the system's folder window, and a cancel changes nothing")
def _() -> None:
    press("from an idea", only_window())
    wait_for("the file window", lambda: windows("open a game"))
    keys("Escape")
    wait_for("it gone", lambda: not windows("open a game"))


@step("a Godot project picked is asked about its gitignore first")
def _() -> None:
    press("from footage", only_window())
    type_path("open a game", str(FOX))
    wait_for(
        "the question", lambda: page("^http").run("document.body.innerText.includes('open game')")
    )
    assert not (FOX / ".gitignore").exists(), "the .gitignore was written before the yes"


@step("and opens in this window")
def _() -> None:
    press("open game", only_window())
    wait_for("the .gitignore", (FOX / ".gitignore").exists)
    wait_for("its page", lambda: page(f"/games/{game_id(FOX)}/"))


@step("a video whose ending is in capitals can be picked")
def _() -> None:
    press("from a video", only_window())
    press("choose files", only_window())
    type_path("path", str(FOOTAGE / "WALK.MP4"))
    found = "[...document.querySelectorAll('input')].some((one) => one.value === %s)"
    wait_for("the path", lambda: page("^http").run(found % json.dumps(str(FOOTAGE / "WALK.MP4"))))


@step("another game opens in a window of its own, once, and closes alone")
def _() -> None:
    first = f"/games/{game_id(FOX)}/"
    moss = asked(base(), "/projects/add", {"path": str(MOSS)})["id"]
    post(f"game:open:{moss}", first)
    wait_for("its window", lambda: len(windows(TITLE)) == 2)
    wait_for("its page", lambda: page(f"/games/{moss}/"))
    post(f"game:open:{moss}", first)
    time.sleep(1)
    assert len(windows(TITLE)) == 2, f"the same game has a second window: {windows()}"
    wait_for(
        "its words",
        lambda: page(f"/games/{moss}/").run("document.body.innerText.includes('history')"),
    )
    post("window:close", f"/games/{moss}/")
    only_window()


@step("a second start opens a project in the window that runs")
def _() -> None:
    second = start("--open", str(OWL), "--find", "res://art/owl.tres")
    wait_for("its window", lambda: len(windows(TITLE)) == 2)
    wait_for("its Godot tab", lambda: page(rf"/games/{game_id(OWL)}/#/game\?tab=godot"))
    assert second.wait(10) == 0, "the second start did not end"
    post("window:close", f"/games/{game_id(OWL)}/")
    only_window()


@step("a file the page makes is saved in Downloads")
def _() -> None:
    page("^http").run(
        "import('/lib/download.js').then((made) => made.saveBlob(new Blob(['{}']), 'prompts.json'))"
    )
    wait_for("the file", (Path.home() / "Downloads" / "prompts.json").is_file)


@step("the caption drags the window")
def _() -> None:
    window = only_window()
    keys("Escape")  # the import dialog, whose backdrop covers the caption
    wait_for(
        "the dialog gone",
        lambda: not page("^http").run("!!document.querySelector('[role=dialog]')"),
    )
    left, top, _, _ = bounds(window)
    xdo("windowactivate", "--sync", window)
    xdo("mousemove", "--sync", left + 420, top + 20, "mousedown", 1)
    for moved in range(5, 85, 5):
        xdo("mousemove", "--sync", left + 420 + moved, top + 20 + moved)
        time.sleep(0.02)
    xdo("mouseup", 1)
    wait_for("the move", lambda: bounds(window)[0] >= left + 40 and bounds(window)[1] >= top + 40)


@step("ending it stops its server")
def _() -> None:
    window = only_window()
    xdo("windowsize", "--sync", window, *PLACE[2:])
    xdo("windowmove", "--sync", window, *PLACE[:2])
    wait_for("the place", lambda: bounds(window) == PLACE)
    app.terminate()
    assert app.wait(20) == 0, f"it ended with {app.returncode}"
    assert not servers(), f"left running: {servers()}"


@step("a game's window comes back where it was")
def _() -> None:
    global app
    app = start()
    wait_for("the landing page", landed)
    post(f"game:open:{game_id(FOX)}", "^http")
    wait_for("its window at its place", lambda: PLACE in map(bounds, windows(TITLE)))


@step("a window killed with a game open leaves no game named at the next start")
def _() -> None:
    global app
    named = HOME / "windows.json"
    fox = game_id(FOX)
    wait_for("the game named", lambda: json.loads(named.read_text())["games"] == [fox])
    app.kill()
    app.wait(20)
    wait_for("its server gone", lambda: not servers())
    app = start()
    wait_for("the landing page", landed, 60)
    wait_for("no game named", lambda: json.loads(named.read_text())["games"] == [])
    post(f"game:open:{fox}", "^http")
    wait_for("its page", lambda: page(f"/games/{fox}/"))


@step("closing the last window ends everything")
def _() -> None:
    wait_for(
        "its words", lambda: page("/games/").run("document.body.innerText.includes('history')")
    )
    post("window:close", "/games/")
    only_window()
    post("window:close", "^http")
    app.wait(20)
    assert not servers(), f"left running: {servers()}"


if app.poll() is None:
    app.kill()
print(f"{len(failed)} failed" if failed else "every step passed", flush=True)
sys.exit(1 if failed else 0)
