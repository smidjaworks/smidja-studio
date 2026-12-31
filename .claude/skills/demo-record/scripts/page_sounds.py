"""What a filmed page plays, for record_demo.py: which file, from when, for how long.

The film is silent: a headless browser's sound goes nowhere, and Playwright records the picture
only. So the page tells when each of its audio and video elements starts and stops being heard,
the file it plays is saved while the app still runs, and the manifest says where in the finished
video it belongs. Whoever cuts the video lays the files in there (docs/guide/media.py).

What plays in an element of the page with its sound on is seen; an element that was never put
into the page is not, nor what Web Audio makes, and a file played faster is taken as it is.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import urllib.error
import urllib.request
from pathlib import Path, PurePosixPath
from typing import TypedDict
from urllib.parse import urlsplit

BINDING = "__demoSound"

# Media events do not bubble, but the document sees them on their way down. An element taken out of
# the page stops without the document hearing of it, so the end is listened for on the element.
SOUNDS_JS = r"""
(() => {
  const ENDS = ["pause", "ended", "seeking", "emptied"];
  let count = 0;
  document.addEventListener("playing", ({ target }) => {
    if (target.muted || target.volume === 0) return;
    const id = `${performance.timeOrigin}:${++count}`;
    const tell = (what) => window.__demoSound({ id, what, at: Date.now() / 1000, offset: target.currentTime, address: target.currentSrc });
    const end = () => {
      ENDS.forEach((name) => target.removeEventListener(name, end));
      tell("end");
    };
    ENDS.forEach((name) => target.addEventListener(name, end));
    tell("start");
  }, true);
})();
"""

Segment = tuple[float, float, float]


class Sound(TypedDict):
    """One stretch of a file heard in the finished video: where in the video it starts (`at`),
    where in the file (`offset`) and how long it is heard, all in seconds."""

    file: str
    address: str
    at: float
    offset: float
    seconds: float


class PageSounds:
    """The sounds of one recording: `watch` a page's context, `place` them once it is filmed."""

    def __init__(self, out: Path) -> None:
        self.folder = out / "sounds"
        shutil.rmtree(self.folder, ignore_errors=True)
        self.problems: list[str] = []
        self._files: dict[str, str] = {}
        self._heard: dict[str, dict] = {}
        self._mark: float | None = None

    def watch(self, context) -> None:
        """Before its pages load: from then on what they play is noted."""
        context.expose_binding(BINDING, lambda _source, said: self._note(said))
        context.add_init_script(SOUNDS_JS)

    def mark(self, page) -> None:
        """Turn the empty page from black to white at a moment known by the clock: the film starts
        about 0.6 s after the page does, never quite the same, and `place` finds how much by it."""
        page.evaluate("document.documentElement.style.background = 'black'")
        page.wait_for_timeout(1200)
        self._mark = page.evaluate(
            "() => { document.documentElement.style.background = 'white'; return Date.now() / 1000; }"
        )
        page.wait_for_timeout(300)

    def _note(self, said: dict) -> None:
        heard = self._heard.get(said["id"])
        if said["what"] == "end":
            if heard:
                heard["until"] = said["at"]
            return
        file = self._saved(said["address"])
        if file:
            self._heard[said["id"]] = {**said, "file": file, "until": None}

    def _saved(self, address: str) -> str | None:
        """The file behind an address, kept now: the app may have dropped it by the end."""
        if address in self._files:
            return self._files[address]
        name = f"{len(self._files) + 1:02d}{PurePosixPath(urlsplit(address).path).suffix}"
        try:
            with urllib.request.urlopen(address, timeout=10) as answer:
                data = answer.read()
        except (urllib.error.URLError, OSError, ValueError) as error:
            self.problems.append(f"a sound that could not be kept: {address} ({error})")
            return None
        self.folder.mkdir(parents=True, exist_ok=True)
        (self.folder / name).write_bytes(data)
        self._files[address] = f"sounds/{name}"
        return self._files[address]

    def place(self, film: Path, segments: list[Segment], t0: float) -> list[Sound]:
        """Where each sound stands in the video cut from `film` by `segments`, whose times count
        from `t0` (a time of day). One that starts in a speeded scene is left out, and said."""
        if not self._heard:
            return []
        zero = t0 + self._lag(film, t0)
        sounds: list[Sound] = []
        for heard in self._heard.values():
            until = heard["until"] - zero if heard["until"] else segments[-1][1]
            placed = in_video(heard["at"] - zero, until, segments)
            address = urlsplit(heard["address"]).path
            if placed is None:
                self.problems.append(
                    f"a sound in a speeded scene or outside the video, left out: {address}"
                )
                continue
            sounds.append(
                {
                    "file": heard["file"],
                    "address": address,
                    "at": round(placed[0], 3),
                    "offset": round(heard["offset"], 3),
                    "seconds": round(placed[1], 3),
                }
            )
        return sounds

    def _lag(self, film: Path, t0: float) -> float:
        """How long after `t0` the film's first frame is, by the mark in it."""
        if self._mark is None:
            return 0.0
        ran = subprocess.run(
            [
                *("ffmpeg", "-hide_banner", "-t", "10", "-i", str(film)),
                *("-vf", "blackdetect=d=0.2:pix_th=0.05", "-an", "-f", "null", "-"),
            ],
            capture_output=True,
            text=True,
        )
        found = re.search(r"black_end:([\d.]+)", ran.stderr)
        if not found:
            self.problems.append(
                "the film's mark was not found: its sounds may be half a second off"
            )
            return 0.0
        return self._mark - float(found[1]) - t0


def in_video(start: float, until: float, segments: list[Segment]) -> tuple[float, float] | None:
    """A stretch of the recording as (second, seconds) of the video cut by `segments` (start, end,
    speed); it ends where a speeded scene begins. None when it starts in one, or outside them all.

    >>> cuts = [(1.0, 5.0, 1.0), (5.0, 25.0, 10.0), (25.0, 30.0, 1.0)]
    >>> in_video(2.0, 4.0, cuts), in_video(4.0, 8.0, cuts), in_video(26.0, 27.0, cuts)
    ((1.0, 2.0), (3.0, 1.0), (7.0, 1.0))
    >>> in_video(6.0, 7.0, cuts), in_video(0.5, 2.0, cuts)
    (None, None)
    """
    clock = 0.0
    at = None
    for first, last, speed in segments:
        if at is None and first <= start < last:
            at = clock + start - first
        if at is not None:
            if speed != 1:
                return (at, first - start) if start < first else None
            if until <= last:
                return at, until - start
        clock += (last - first) / speed
    return None if at is None else (at, segments[-1][1] - start)
