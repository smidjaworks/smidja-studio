"""The design system's documents keep up with the stylesheets (docs/design/README.md, Where the truth lives).
tokens.json is regenerated when a token moves, colour.md names every token, and typography.md lists
every font size, so a new one is argued for there before it lands."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import sprite_workbench
from asset_workbench.web.routes.static import STATIC

REPO = Path(__file__).resolve().parents[4]
DESIGN = REPO / "docs" / "design"
SPRITE_CSS = Path(sprite_workbench.__file__).parent / "ui" / "static" / "style.css"
SHEETS = {"app": STATIC / "style.css", "sprite": SPRITE_CSS}


def _css(name: str) -> str:
    return SHEETS[name].read_text(encoding="utf-8")


def test_tokens_json_is_up_to_date():
    done = subprocess.run(
        [sys.executable, "-I", str(REPO / "scripts" / "design-tokens.py"), "--check"],
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stderr


def test_colour_names_every_token():
    named = set(
        re.findall(
            r"`(--[\w-]+)`", (DESIGN / "foundations" / "colour.md").read_text(encoding="utf-8")
        )
    )
    defined = set()
    for name in SHEETS:
        for block in re.findall(r":root[^{]*\{([^}]*)\}", _css(name)):
            defined |= set(re.findall(r"(--[\w-]+)\s*:", block))
    # --id-0 … --id-5 are named as a run.
    missing = sorted(t for t in defined - named if not re.fullmatch(r"--id-\d", t))
    assert missing == []


def test_the_reference_page_draws_every_colour():
    tokens = json.loads((DESIGN / "tokens.json").read_text(encoding="utf-8"))["shared"]["dusk"]
    colours = {name for name, value in tokens.items() if value.startswith(("#", "rgb"))}
    page = (
        (DESIGN / "reference.html")
        .read_text(encoding="utf-8")
        .split("const TOKENS = [", 1)[1]
        .split("];", 1)[0]
    )
    assert sorted(colours - set(re.findall(r'"(--[\w-]+)"', page))) == []


def test_typography_lists_every_font_size():
    listed = set(
        re.findall(
            r"^\| (\d+(?:\.\d+)?px)\s",
            (DESIGN / "foundations" / "typography.md").read_text(encoding="utf-8"),
            re.M,
        )
    )
    used = {
        size
        for name in SHEETS
        for size in re.findall(r"font-size:\s*(\d+(?:\.\d+)?px)", _css(name))
    }
    used |= {
        size
        for name in SHEETS
        for size in re.findall(r"\bfont:\s*(?:\d+\s+)?(\d+(?:\.\d+)?px)", _css(name))
    }
    assert sorted(used - listed, key=lambda s: float(s[:-2])) == []


# The odd spacings drift.md counts (Spacing): a 1px hairline, the 2px grid and 18 are the scale.
ODD_SPACING = {"3", "5", "7", "9", "11", "13", "15", "17", "19", "21", "22", "23", "25", "26", "27"}


def _odd_spacings(css: str) -> dict[str, int]:
    body = re.sub(r":root[^{]*\{[^}]*\}", "", css)
    found: dict[str, int] = {}
    for value in re.findall(
        r"\b(?:gap|row-gap|column-gap|padding[\w-]*|margin[\w-]*)\s*:\s*([^;}]+)", body
    ):
        for n in re.findall(r"(?<![\d.])(\d+)px", value):
            if n in ODD_SPACING:
                found[n] = found.get(n, 0) + 1
    return found


def test_odd_spacings_do_not_grow():
    """drift.md's spacing table is a ceiling: a count may fall (lower it there), never rise."""
    drift = (DESIGN / "drift.md").read_text(encoding="utf-8").split("## Spacing", 1)[1]
    drift = drift.split("\n## ", 1)[0]
    counted = {
        (sheet, size): int(n)
        for size, cell in re.findall(r"^\| (\d+)px\s*\| ([^|]+)\|", drift, re.M)
        for sheet, n in re.findall(r"(aw|sw) (\d+)", cell)
    }
    grown = []
    for name, sheet in (("app", "aw"), ("sprite", "sw")):
        for size, n in sorted(_odd_spacings(_css(name)).items(), key=lambda kv: int(kv[0])):
            if n > counted.get((sheet, size), 0):
                grown.append(
                    f"{sheet} {size}px: {n}, drift.md says {counted.get((sheet, size), 0)}"
                )
    assert grown == []
