"""Whole journeys through the real page.

The build half: folder of images -> frame set -> pack -> a sheet in the library -> back to
its frame set, in the default theme (plum dusk; light and dark mode are saved choices).

The make half: nothing open -> a new project from an idea -> a pipeline -> prompts the
writer wrote -> renders -> kept ones in the gallery -> a frame set on pick.

Each step is a click a person makes; nothing is seeded through the API except files on
disk. The page tests in test_page_smoke.py (same folder) cover the parts one at a time;
these check they hold together. Both are in the smoke set (test_smoke.py says what that is).
"""

from __future__ import annotations

import re

import pytest
from conftest import get_json, problems_beyond_no_project
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import eventually, open_stage, step


@pytest.mark.smoke
def test_from_a_folder_of_images_to_a_packed_sheet_in_the_library(workbench, browser, tmp_path):
    pics = tmp_path / "walk"
    pics.mkdir()
    for n, shade in enumerate((40, 120, 200)):
        Image.new("RGBA", (24, 24), (shade, 60, 90, 255)).save(pics / f"walk_{n}.png")

    # The browser asks for light and the page stays on plum dusk until light is chosen; the switch is test_shell's.
    context = browser.new_context(color_scheme="light", viewport={"width": 1440, "height": 860})
    page = context.new_page()
    problems: list[str] = []
    page.on("pageerror", lambda error: problems.append(str(error)))
    page.on(
        "response",
        lambda r: (
            r.status >= 400
            and not r.url.endswith("/favicon.ico")
            and problems.append(f"{r.status} {r.url}")
        ),
    )
    try:
        open_stage(page, workbench, "pick")
        assert page.evaluate("document.documentElement.dataset.theme") == "dusk"

        # Start with nothing but a folder of images.
        page.get_by_role("button", name="from a folder of images").click()
        sheet = page.locator(".dialog.medium")
        sheet.get_by_label("path").fill(str(pics))
        sheet.get_by_label("path").press("Enter")
        expect(sheet.get_by_label("frame set name")).to_have_value("walk")
        sheet.get_by_role("button", name="import", exact=True).click()

        # Pick: all three frames are there; carry on to the sheet through the stepper.
        expect(page.get_by_role("combobox", name="frame set")).to_have_attribute(
            "data-value", "walk"
        )
        expect(page.locator('.build-scope .grid img[src*="/build/pick/thumb/"]')).to_have_count(3)
        page.locator(".step").filter(
            has=page.locator(".step-name", has_text=re.compile(r"^sheet$"))
        ).click()

        # Pack and save the sheet.
        expect(page.get_by_text("atlas settings").first).to_be_visible()
        save = page.get_by_role("button", name="save sheet")
        expect(save).to_be_enabled()
        save.click()
        # The activity bar is closed until asked for; the pack shows up in it.
        page.get_by_role("button", name=re.compile(r"^activity")).click()
        expect(page.locator(".rl-label", has_text="packed")).to_be_visible()
        # Open, the bar dims the page behind it; close it before moving on.
        page.keyboard.press("Escape")
        expect(page.locator(".rail")).to_have_count(0)

        # It is kept as a sheet, and leads back to the frame set it came from.
        page.locator(".place-assets").click()
        page.get_by_role("radiogroup", name="kind").get_by_role(
            "radio", name=re.compile("^sheets")
        ).click()
        expect(page.locator(".gallery-tile")).to_have_count(1)
        page.locator(".gallery-tile").get_by_role("button", name="enlarge and show details").click()
        viewer = page.get_by_role("dialog", name="image details")
        viewer.get_by_role("tab", name="history").click()
        history = viewer.get_by_role("region", name="history")
        expect(history).to_contain_text("walk")
        history.locator(".hist-card-main").first.click()
        expect(page.get_by_role("combobox", name="frame set")).to_have_attribute(
            "data-value", "walk"
        )

        assert problems == []
    finally:
        context.close()

    assert [s["name"] for s in get_json(workbench.base, "/build/frames/sets")["sets"]] == ["walk"]
    entries = get_json(workbench.base, "/library.json")["entries"]
    assert [e["kind"] for e in entries] == ["sheet"]
    assert entries[0]["provenance"]["set"] == "walk"


@pytest.mark.smoke
@pytest.mark.allow_problems
def test_from_an_idea_to_kept_renders_and_a_frame_set_on_pick(bare_workbench, page):
    wb = bare_workbench
    page.goto(f"{wb.base}/")

    # Nothing is open: the landing page offers the two ways in.
    expect(page.get_by_role("heading", name="make something worth animating")).to_be_visible()
    page.get_by_role("button", name=re.compile("from an idea")).click()

    # A folder becomes the project.
    path = page.get_by_title("type or paste a path, then press Enter")
    # Typed at once, before the first listing (drives or home) may have arrived: it must not win.
    path.fill(str(wb.project))
    path.press("Enter")
    dialog = page.locator(".dialog[aria-label='open a project']")
    expect(dialog.locator(".open-path")).to_have_text(str(wb.project))
    dialog.get_by_role("button", name="open project").click()

    # A game started by idea begins on its board. An empty board has no hand-off (it carries the
    # board's things on, and there are none): the rail goes on to generate.
    expect(page.get_by_role("heading", name="board")).to_be_visible()
    expect(page.locator(".bd-handoff")).to_have_count(0)
    page.locator(".place-generate").click()

    # Generate starts on the pipeline, with the chooser already open.
    expect(page.locator(".step.on .step-name")).to_have_text("pipeline")
    dialog = page.locator(".dialog[aria-label='choose a pipeline']")
    dialog.get_by_role("button", name=re.compile("flux.json")).click()
    dialog.get_by_role("button", name="use this pipeline").click()
    expect(step(page, "render")).to_be_disabled()
    page.get_by_role("button", name=re.compile("continue to prompts")).click()

    # The writer turns the anchor into a batch, which is saved.
    expect(page.locator(".step.on .step-name")).to_have_text("prompts")
    page.get_by_label("anchor prompt (or a rough idea)").fill("a 2D pixel art deer, side view")
    page.get_by_role("button", name=re.compile(r"^write \d+$")).click()
    expect(page.locator(".prow")).to_have_count(8)
    expect(page.locator(".ptext").first).to_have_text("a sprite variation 1")
    # Saved as edited: wait for the list to reach the server.
    eventually(lambda: len(get_json(wb.base, "/prompts.json")["prompts"]) == 8)
    expect(step(page, "render")).to_be_enabled()
    step(page, "render").click()

    # Every prompt renders once.
    page.get_by_role("main").get_by_role("button", name=re.compile(r"^render \d+ images?$")).click()
    expect(page.locator(".job-title")).to_contain_text("Rendered 8 images from 8 prompts")
    expect(page.locator(".rbox img")).to_have_count(8)
    page.locator(".step-handoff").click()  # review 8 in assets

    # Choose three, then build a frame set from them.
    tiles = page.locator(".gallery-grid .gallery-tile")
    expect(tiles).to_have_count(8)
    for index in range(3):
        tiles.nth(index).locator(".thumb img").click()
    page.locator(".bulk-build").click()
    sheet = page.locator(".dialog.medium")
    expect(sheet).to_contain_text("build sprites from 3 images")
    expect(sheet.locator(".handoff-free")).to_have_text("free")
    sheet.get_by_label("frame set name").fill("deer-run")
    sheet.locator(".dialog-footer .btn.filled").click()

    expect(page.locator(".step.on .step-name")).to_have_text("pick")
    expect(page.get_by_role("combobox", name="frame set")).to_have_attribute(
        "data-value", "deer-run"
    )
    expect(page.locator('.build-scope .grid img[src*="/build/pick/thumb/"]')).to_have_count(3)
    assert problems_beyond_no_project(page) == []
    assert [s["name"] for s in get_json(wb.base, "/build/frames/sets")["sets"]] == ["deer-run"]

    # The project is on the list, and the saved prompts are under .asset-workbench and the renders in its folder.
    assert [e["path"] for e in get_json(wb.base, "/projects.json")["entries"]] == [str(wb.project)]
    assert (wb.project / ".asset-workbench" / "prompts.json").is_file()
    assert len(get_json(wb.base, "/generate/images.json")["images"]) == 8
