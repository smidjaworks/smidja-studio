"""Vector drawings kept as files of their own: strokes of a pen inside a box, by their content.

A vector is ``{format, version, vw, vh, strokes}``: ``vw`` × ``vh`` the box its points are in (an
SVG viewBox), each stroke ``{pen, colour, size, points: [x, y, …], pressure?}``. It is kept in
``<folder>/<ref>.json``, its ref the first 16 hex of the sha256 of its canonical JSON, so the same
drawing is one file however often it is stored, and a file never changes: a changed drawing is a
new file. Whoever holds a ref (a board's drawing, an undo step on the page, a copy on another
board) can always load it, until the disk place prunes what nothing names.

Nothing here knows what holds a vector; the board's drawings (``ink``) are the first to.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Sequence
from pathlib import Path

from sprite_workbench.web.errors import Invalid, Missing
from workbench_core.jsonstore import write_atomic

from .board_shapes import Stroke

FORMAT = "smidja vector"
VERSION = 1
REF = re.compile(r"^[0-9a-f]{16}$")
PENS = ("pen", "marker", "highlighter")
HEX = re.compile(r"^#[0-9a-f]{6}$")
MAX_STROKES = 500
MAX_STROKE_NUMBERS = 4000
# A vector's points and pressures together; past it, it is refused (the page stops before).
MAX_VECTOR_NUMBERS = 400_000
MAX_BOX = 20000


def number(value: object, default: float = 0.0, lo: float = -1e7, hi: float = 1e7) -> float:
    """``value`` as a number between ``lo`` and ``hi``, to two places; ``default`` when it is none."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    return round(min(hi, max(lo, float(value))), 2)


def clean_stroke(raw: object) -> Stroke | None:
    """One stroke as kept: its pen, colour, size and points (x, y pairs, to a tenth)."""
    if not isinstance(raw, dict) or raw.get("pen") not in PENS:
        return None
    colour = str(raw.get("colour", "")).lower()
    points = raw.get("points")
    if not HEX.match(colour) or not isinstance(points, list):
        return None
    if not 2 <= len(points) <= MAX_STROKE_NUMBERS or len(points) % 2:
        return None
    if not all(isinstance(n, int | float) and not isinstance(n, bool) for n in points):
        return None
    stroke: Stroke = {
        "pen": raw["pen"],
        "colour": colour,
        "size": number(raw.get("size"), 3, 1, 64),
        "points": [round(number(n, 0, -1e5, 1e5), 1) for n in points],
    }
    # Pressure is kept only when there is one for each point (a pen tablet's; a mouse has none).
    pressure = raw.get("pressure")
    if isinstance(pressure, list) and len(pressure) == len(points) // 2:
        stroke["pressure"] = [round(number(p, 0.5, 0, 1), 2) for p in pressure]
    return stroke


def clean_strokes(raw: object) -> list[Stroke]:
    """The strokes that can be kept, at most :data:`MAX_STROKES`."""
    return [s for s in map(clean_stroke, (raw if isinstance(raw, list) else [])[:MAX_STROKES]) if s]


def numbers_in(strokes: Sequence[Stroke]) -> int:
    return sum(len(s["points"]) for s in strokes)


def clean(raw) -> dict | None:
    """A vector as it is kept, or None when it has no stroke or is past its numbers."""
    raw = raw if isinstance(raw, dict) else {}
    strokes = clean_strokes(raw.get("strokes"))
    if not strokes or numbers_in(strokes) > MAX_VECTOR_NUMBERS:
        return None
    return {
        "format": FORMAT,
        "version": VERSION,
        "vw": number(raw.get("vw"), 100, 1, MAX_BOX),
        "vh": number(raw.get("vh"), 100, 1, MAX_BOX),
        "strokes": strokes,
    }


def _text(doc: dict) -> str:
    return json.dumps(doc, sort_keys=True, separators=(",", ":"))


class Vectors:
    """The vector files in ``folder``, each named by its ref."""

    def __init__(self, folder: str | Path) -> None:
        self.folder = Path(folder)

    def put(self, raw) -> str:
        """Keep a vector; its ref. The same vector answers the same ref and is written once."""
        doc = clean(raw)
        if doc is None:
            raise Invalid(
                "vector.invalid",
                "a drawing needs a stroke and at most {max} numbers",
                max=MAX_VECTOR_NUMBERS,
            )
        text = _text(doc)
        ref = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
        path = self.folder / f"{ref}.json"
        if not path.is_file():
            write_atomic(path, text)
        return ref

    def has(self, ref) -> bool:
        return isinstance(ref, str) and bool(REF.match(ref)) and self.path(ref).is_file()

    def path(self, ref: str) -> Path:
        return self.folder / f"{ref}.json"

    def get(self, ref: str) -> dict:
        """A vector by its ref. Missing when there is none or it cannot be read."""
        if not self.has(ref):
            raise Missing("vector.missing", "no drawing {ref}", ref=str(ref)[:32])
        try:
            doc = clean(json.loads(self.path(ref).read_text(encoding="utf-8")))
        except (OSError, ValueError):
            doc = None
        if doc is None:
            raise Missing("vector.missing", "no drawing {ref}", ref=ref)
        return doc

    def unused(self, named: set[str]) -> list[Path]:
        """Vector files no ref in ``named`` points at, the disk place's to prune."""
        if not self.folder.is_dir():
            return []
        return sorted(
            p
            for p in self.folder.glob("*.json")
            if p.is_file() and REF.match(p.stem) and p.stem not in named
        )
