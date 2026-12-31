"""The loading animation's sheet (branding/smidja-studio/anvil_sheet.py): the page's picture and the
desktop splash's own copy are what the script draws, their rules agree, all of it stands on
one line, and it ends on the logo."""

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


def test_hammer_gem_and_anvil_stand_on_one_line():
    line = anvil_sheet.MIDDLE
    for index, pixels in enumerate(anvil_sheet.frames()):
        for part in ({"edge"}, {"body"}, {"foot"}, {"gem", "gem-light"}):
            columns = [x for (x, _), colour in pixels.items() if colour in part]
            assert (min(columns) + max(columns) + 1) / 2 == line, (index, part)
        steel = [x + 0.5 for (x, _), colour in pixels.items() if colour.startswith("steel")]
        if steel:
            assert abs(sum(steel) / len(steel) - line) < 0.25, index


def test_the_last_frame_is_the_logo_with_its_right_side_as_far_out_as_its_left():
    logo = (STATIC / "logo.svg").read_text(encoding="utf-8")
    drawn = {
        (int(x) // 4, int(y) // 4): colour
        for x, y, colour in re.findall(r'<rect x="(\d+)" y="(\d+)" .*? fill="(#\w+)"', logo)
    }
    spark = anvil_sheet.COLOURS["spark"]
    evened = {
        (x + 1 if colour == spark and x > anvil_sheet.MIDDLE else x, y): colour
        for (x, y), colour in drawn.items()
    }
    evened[14, 6] = anvil_sheet.COLOURS["edge"]
    still = anvil_sheet.frames()[-1]
    assert {at: anvil_sheet.COLOURS[colour] for at, colour in still.items()} == evened
