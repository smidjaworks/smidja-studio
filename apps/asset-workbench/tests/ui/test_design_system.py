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
