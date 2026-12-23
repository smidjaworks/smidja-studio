"""Which renders have a busy background: a border that is not one flat colour.

A render meant for a sprite is asked for "on a plain background", and edit keys
that background away by sampling the border. When scenery runs off the edge or
the backdrop shades, the key leaves fringes and islands behind, so the gallery
marks those renders before they are built into a set. The measure is
background-remover's own (`border_flatness`), taken on a small copy and kept per
file and modification time, so a render is looked at once.
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import TypedDict

from PIL import Image

from background_remover import border_flatness
from background_remover.color import BUSY_SHARE

from ...backdrops import hex_of, is_key_colour
from .made_with import backdrop_of
from .palette_use import to_rgb


class Border(TypedDict):
    """What a picture's border says: the share off its main colour, that colour, and the verdict."""

    off: float
    colour: str | None
    busy: bool


# The copy the border is read from: plenty to tell a flat border from a busy one.
WORK_SIDE = 256

# How far (per channel, summed) a border on a colour made to be keyed may shade and still be flat:
# edit offers a wide key for those, which clears what the model shades towards the edges.
KEY_TOLERANCE = 96


# How far a border may be from the colour asked, a channel at most, and still be that colour: a
# model paints "magenta" near #ff00ff, seldom on it.
MISSED = 96


def missed(found: Border, backdrop: str | None) -> bool:
    """Whether a flat border is another colour than the background asked for."""
    asked = hex_of(backdrop)
    if asked is None or found["busy"] or not found["colour"]:
        return False
    pairs = zip(to_rgb(asked), to_rgb(found["colour"]), strict=True)
    return max(abs(a - b) for a, b in pairs) > MISSED


def check_file(path: str | Path) -> Border:
    """One picture's border: the share off its main colour, the colour, and the verdict."""
    with Image.open(path) as opened:
        opened.draft("RGB", (WORK_SIDE, WORK_SIDE))
        image = opened.convert("RGBA")
    image.thumbnail((WORK_SIDE, WORK_SIDE))
    share, colour = border_flatness(image)
    if colour and is_key_colour(colour):
        share, _ = border_flatness(image, tolerance=KEY_TOLERANCE)
    off = round(1 - share, 3)
    return {
        "off": off,
        "colour": "#{:02x}{:02x}{:02x}".format(*colour) if colour else None,
        "busy": off > BUSY_SHARE,
    }


class BackgroundCheck:
    """`check_file` over many renders, each measured once per version of its file."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._seen: dict[tuple[str, int], Border] = {}

    def check(self, images: list[dict]) -> dict[str, dict]:
        """Each picture's result by render id; clips, tracks and missing files are left out."""
        out = {}
        for image in images:
            if (image.get("media") or "image") != "image":
                continue
            path = Path(image["file"])
            try:
                key = (str(path), path.stat().st_mtime_ns)
            except OSError:
                continue
            with self._lock:
                found = self._seen.get(key)
            if found is None:
                try:
                    found = check_file(path)
                except OSError:
                    continue
                with self._lock:
                    self._seen[key] = found
            out[image["id"]] = {**found, "missed": missed(found, backdrop_of(image))}
        return out
