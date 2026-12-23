"""What the Linux window's checks are made of: a step, a wait, the windows on the display, the
mouse and the keyboard (xdotool), and the page's controls by their words."""

from __future__ import annotations

import json
import os
import re
import subprocess
import time
import traceback
import urllib.request
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import TypeVar

import inspector

RESULTS = Path(os.environ.get("RESULTS", "/results"))
HOME = Path("/tmp/home")
PROGRAM = "/window/smidja-studio"

T = TypeVar("T")

failed: list[str] = []
_count = 0


def step(name: str) -> Callable[[Callable[[], None]], None]:
    """Run what it decorates now, with a picture after it. A failure is kept and the next step runs."""

    def run(body: Callable[[], None]) -> None:
        global _count
        _count += 1
        picture = f"{_count:02}-{re.sub('[^A-Za-z0-9]+', '-', name)}"
        started = time.monotonic()
        try:
            body()
            print(f"ok    {name} ({time.monotonic() - started:.1f} s)", flush=True)
        except Exception as error:  # noqa: BLE001 -- whatever it is, the step failed and is said
            failed.append(name)
            picture += "-failed"
            print(f"FAIL  {name}: {error}", flush=True)
            traceback.print_exc(file=(RESULTS / f"{picture}.txt").open("w"))
        subprocess.run(["import", "-window", "root", str(RESULTS / f"{picture}.png")], check=False)

    return run


def wait_for(what: str, test: Callable[[], T], seconds: float = 30) -> T:
    until = time.monotonic() + seconds
    why = ""
    while time.monotonic() < until:
        try:
            if found := test():
                return found
        except (OSError, RuntimeError, LookupError) as error:
            why = f" ({error})"
        time.sleep(0.1)
    raise TimeoutError(f"no {what} after {seconds:g} s{why}")


def xdo(*words: str | int) -> str:
    done = subprocess.run(["xdotool", *map(str, words)], capture_output=True, text=True)
    return done.stdout.strip()


def windows(title: str = "") -> dict[str, str]:
    """The windows shown, id to title, whose title holds `title`. A tooltip or a helper has none."""
    ids = xdo("search", "--onlyvisible", "--name", ".").split()
    named = {one: xdo("getwindowname", one) for one in ids}
    return {one: name for one, name in named.items() if title in name and name != "Openbox"}


def bounds(window: str) -> tuple[int, int, int, int]:
    said = dict(re.findall(r"^(\w+)=(-?\d+)$", xdo("getwindowgeometry", "--shell", window), re.M))
    return int(said["X"]), int(said["Y"]), int(said["WIDTH"]), int(said["HEIGHT"])


def keys(*pressed: str) -> None:
    xdo("key", "--clearmodifiers", *pressed)


def page(url: str = "") -> inspector.Page:
    """The page whose address matches `url`: the one it is at now, which the list may not say yet."""
    at = {str(one.run("location.href")): one for one in inspector.pages()}
    found = [replace(one, url=now) for now, one in at.items() if re.search(url, now)]
    if not found:
        raise LookupError(f"no page at {url!r}: {list(at)}")
    return found[0]


# The middle of the first control whose words begin with what is asked for, in the page.
MIDDLE = """(() => {
  const words = %s.toLowerCase();
  const said = (one) => (one.innerText || one.getAttribute("aria-label") || one.title || "").trim().toLowerCase();
  const all = [...document.querySelectorAll("button, a[href], [role=menuitem], [role=tab]")];
  const one = all.find((each) => said(each).startsWith(words) && each.getClientRects().length && !each.disabled);
  if (!one) return null;
  one.scrollIntoView({ block: "nearest" });
  const box = one.getBoundingClientRect();
  return [box.x + box.width / 2, box.y + box.height / 2];
})()"""


def press(words: str, window: str, url: str = "") -> None:
    """Click the page's control that begins with `words`, with the mouse."""
    x, y = wait_for(f"control {words!r}", lambda: page(url).run(MIDDLE % json.dumps(words)))
    left, top, _, _ = bounds(window)
    xdo("windowactivate", "--sync", window)
    xdo("mousemove", "--sync", round(left + x), round(top + y), "click", 1)


def type_path(title: str, path: str) -> None:
    """Name `path` in GTK's file window of that title, which takes it as typed, and pick it."""
    xdo("windowactivate", "--sync", next(iter(wait_for("the file window", lambda: windows(title)))))
    time.sleep(0.5)
    keys("ctrl+l")
    time.sleep(0.4)
    keys("ctrl+a")
    xdo("type", "--delay", 5, path)
    time.sleep(0.6)
    keys("Delete")  # what it completed the path with, still selected
    keys("Return")


def asked(base: str, path: str, body: dict | None = None) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(f"{base}{path}", data, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=10) as answer:
        return json.load(answer)
