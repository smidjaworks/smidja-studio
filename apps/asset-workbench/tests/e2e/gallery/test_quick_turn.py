"""The quick turn on the viewer's picture (TODO canvas 2026-11-16 (2), VB): a turn shows in place
at once, undo takes it back, and "save as a new asset" keeps a new picture beside the old one;
"replace this one…" asks first and keeps the old picture, dropped."""

from __future__ import annotations

import base64
import io

from conftest import get_json, post_json
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import eventually, open_assets


def _imported(workbench, page):
    out = io.BytesIO()
    Image.new("RGBA", (40, 20), (200, 40, 44, 255)).save(out, "PNG")
    upload = {"name": "fox.png", "data": base64.b64encode(out.getvalue()).decode()}
    status, answer = post_json(workbench.base, "/assets/import", {"files": [upload]})
    assert status == 200, answer
    page.set_viewport_size({"width": 1400, "height": 900})
    open_assets(page, workbench)
    expect(page.locator(".gallery-tile")).to_have_count(1)
    page.locator(".gallery-tile").first.get_by_role(
        "button", name="enlarge and show details"
    ).click()
    return page.get_by_role("region", name="image details", exact=True)


def _shown_size(viewer) -> list[int]:
    return viewer.locator("img.lbx-img").evaluate("img => [img.naturalWidth, img.naturalHeight]")


def _library(workbench) -> list[dict]:
    """Every asset, dropped ones too."""
    return get_json(workbench.base, "/assets.json?rows=full&q=state%3Aall&limit=500")["entries"]


def test_a_turn_shows_in_place_undo_takes_it_back_and_it_is_kept_as_a_new_asset(workbench, page):
    viewer = _imported(workbench, page)
    strip = viewer.locator(".turn-strip")

    strip.get_by_role("button", name="turn right").click()

    expect(strip).to_contain_text("turned right")
    eventually(lambda: _shown_size(viewer) == [20, 40])
    strip.get_by_role("button", name="undo").click()
    expect(strip.get_by_role("button", name="save as a new asset")).to_have_count(0)

    strip.get_by_role("button", name="flip upside down").click()
    strip.get_by_role("button", name="turn left").click()
    expect(strip).to_contain_text("flipped upside down · turned left")
    strip.get_by_role("button", name="save as a new asset").click()

    expect(page.get_by_text("kept as a new asset")).to_be_visible()
    eventually(lambda: len(_library(workbench)) == 2)
    new = next(e for e in _library(workbench) if e["label"] == "fox · edited")
    assert (new["width"], new["height"]) == (20, 40)


def test_a_replace_asks_first_and_the_old_picture_waits_in_dropped(workbench, page):
    viewer = _imported(workbench, page)
    strip = viewer.locator(".turn-strip")
    (fox,) = _library(workbench)

    strip.get_by_role("button", name="turn left").click()
    strip.get_by_role("button", name="replace this one…").click()
    ask = page.get_by_role("alertdialog", name="replace fox?")
    expect(ask).to_contain_text("fox · before")
    ask.get_by_role("button", name="replace", exact=True).click()

    expect(page.get_by_text("replaced; the picture it showed waits in dropped")).to_be_visible()
    eventually(lambda: len(_library(workbench)) == 2)
    now = next(e for e in _library(workbench) if e["id"] == fox["id"])
    assert (now["width"], now["height"]) == (20, 40) and now["edited"]
    eventually(lambda: _shown_size(viewer) == [20, 40])
