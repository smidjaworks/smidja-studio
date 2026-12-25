"""The loading animation's sheet (branding/smidja-studio/anvil_sheet.py): the page's picture and the
desktop splash's own copy are what the script draws, their rules agree, and it ends on the logo."""

from __future__ import annotations

import base64
import importlib.util
import re
from pathlib import Path

import pytest
from PIL import Image

pytestmark = pytest.mark.page

APP = Path(__file__).resolve().parents[2]
STATIC = APP / "src/asset_workbench/ui/static"
SPLASH = APP.parent / "desktop-shell/splash.html"
SCRIPT = APP / "branding/smidja-studio/anvil_sheet.py"

spec = importlib.util.spec_from_file_location("anvil_sheet", SCRIPT)
assert spec and spec.loader
anvil_sheet = importlib.util.module_from_spec(spec)
spec.loader.exec_module(anvil_sheet)


def _keyframes(text: str) -> str:
    found = re.search(r"@keyframes anvil-strike \{(?:[^{}]*\{[^}]*\})*\s*\}", text)
    assert found
    return " ".join(found.group().split())


def test_the_sheet_is_what_the_script_draws():
    with Image.open(STATIC / "anvil.png") as shipped:
        assert shipped.convert("RGBA").tobytes() == anvil_sheet.sheet().tobytes()


def test_the_splash_carries_the_same_sheet_and_the_same_rules():
    splash = SPLASH.read_text(encoding="utf-8")
    uri = anvil_sheet.DATA_URI.search(splash)
    assert uri
    assert base64.b64decode(uri.group().split(",")[1]) == (STATIC / "anvil.png").read_bytes()
    assert _keyframes(splash) == _keyframes((STATIC / "style.css").read_text(encoding="utf-8"))


def test_the_last_frame_is_the_logo():
    logo = (STATIC / "logo.svg").read_text(encoding="utf-8")
    drawn = {
        (int(x) // 4, int(y) // 4): colour
        for x, y, colour in re.findall(r'<rect x="(\d+)" y="(\d+)" .*? fill="(#\w+)"', logo)
    }
    still = anvil_sheet.frames()[-1]
    assert {at: anvil_sheet.COLOURS[colour] for at, colour in still.items()} == drawn
