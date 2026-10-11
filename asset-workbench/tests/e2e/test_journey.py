"""One whole journey through the real page, in both themes.

Folder of images -> frame set -> pack -> a sheet in the library -> back to its
frame set. Each step is a click a person makes; nothing is seeded through the
API except the images on disk. The page tests in test_page_smoke.py (same folder) cover the
parts one at a time; this checks they hold together, and that the page reads
the same in the light and the dark theme (dark is the default; light is a saved choice).
"""

from __future__ import annotations

import re

import pytest
from PIL import Image
from playwright.sync_api import expect

from conftest import get_json


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_from_a_folder_of_images_to_a_packed_sheet_in_the_library(workbench, browser, tmp_path, theme):
    pics = tmp_path / "walk"
    pics.mkdir()
    for n, shade in enumerate((40, 120, 200)):
        Image.new("RGBA", (24, 24), (shade, 60, 90, 255)).save(pics / f"walk_{n}.png")

    context = browser.new_context(color_scheme=theme, viewport={"width": 1440, "height": 860})
    # The browser's scheme is ignored: dark unless light was chosen and remembered.
    context.add_init_script(f'localStorage.setItem("asset-workbench:theme", "{theme}")')
    page = context.new_page()
    problems: list[str] = []
    page.on("pageerror", lambda error: problems.append(str(error)))
    page.on("response", lambda r: r.status >= 400 and not r.url.endswith("/favicon.ico") and problems.append(f"{r.status} {r.url}"))
    try:
        page.goto(f"{workbench.base}/?stage=pick")
        assert page.evaluate("document.documentElement.dataset.theme") == theme

        # Start with nothing but a folder of images.
        page.get_by_role("button", name="from a folder of images").click()
        sheet = page.locator(".dialog.wide")
        sheet.get_by_label("path").fill(str(pics))
        sheet.get_by_label("path").press("Enter")
        expect(sheet.get_by_label("frame set name")).to_have_value("walk")
        sheet.get_by_role("button", name="import", exact=True).click()

        # Pick: all three frames are there; carry on to pack through the stepper.
        expect(page.locator(".setbar-select")).to_have_value("walk")
        expect(page.locator('.build-scope img[src*="/build/pick/thumb/"]')).to_have_count(3)
        page.locator(".step").filter(has=page.locator(".step-name", has_text=re.compile(r"^pack$"))).click()

        # Pack and save the sheet.
        expect(page.get_by_text("pack sheet").first).to_be_visible()
        save = page.get_by_role("button", name="save sheet")
        expect(save).to_be_enabled()
        save.click()
        # The activity bar is closed until asked for; the pack shows up in it.
        page.get_by_role("button", name=re.compile(r"^activity")).click()
        expect(page.locator(".rl-label", has_text="packed")).to_be_visible()

        # It is in the library as a sheet, and leads back to the frame set it came from.
        page.locator(".library-tab").click()
        page.locator(".lib-kinds .fchip", has_text="sheets").click()
        expect(page.locator(".gallery-grid .gallery-tile")).to_have_count(1)
        page.locator(".gallery-grid .gallery-tile .thumb").click()
        expect(page.locator(".lib-drawer")).to_contain_text("walk")
        page.locator(".lib-drawer-actions .btn.filled").click()
        expect(page.locator(".setbar-select")).to_have_value("walk")

        assert problems == []
    finally:
        context.close()

    entries = get_json(workbench.base, "/library.json")["entries"]
    assert [e["kind"] for e in entries] == ["sheet"]
    assert entries[0]["provenance"]["set"] == "walk"
