"""Help for a setting and the guide in the app (canvas 2026-11-16, TA + TC): a "?" after a setting
opens a popover saying what it does, Escape closes it; its "read more in the guide →" opens the
guide drawer at the setting's section; the palette opens the guide too."""

from __future__ import annotations

import re

from playwright.sync_api import expect

from e2e.conftest import choose_pipeline, open_stage, seed_prompts


def open_palette_fold(page, workbench):
    """Generate's render step with the palette fold open and the palette on."""
    choose_pipeline(workbench)
    seed_prompts(workbench, 1)
    open_stage(page, workbench, "generate")
    page.get_by_role("button", name=re.compile(r"^palette\s+off")).click()
    panel = page.get_by_role("group", name="palette")
    panel.get_by_text("use a palette").click()
    return panel


def test_a_question_mark_says_what_a_setting_does_and_escape_closes_it(workbench, page):
    panel = open_palette_fold(page, workbench)
    ask = panel.get_by_role("button", name="about send it as a picture")
    expect(ask).to_have_attribute("aria-expanded", "false")
    ask.click()

    tip = page.get_by_role("dialog", name="send it as a picture")
    expect(tip).to_be_visible()
    expect(ask).to_have_attribute("aria-expanded", "true")
    expect(tip.locator(".help-pop-text")).to_contain_text("Sends a strip of the colours")
    # The test pipeline has no picture titled "palette": the popover says what to do instead.
    expect(tip.locator(".help-pop-note")).to_have_text(
        "This pipeline has none: choose another, or write it into the prompt."
    )
    expect(tip.get_by_role("button", name="read more in the guide →")).to_be_visible()

    page.keyboard.press("Escape")
    expect(tip).to_have_count(0)
    expect(ask).to_be_focused()
    # Escape took only the popover: the fold is still open.
    expect(panel.get_by_text("use a palette")).to_be_visible()


def test_a_press_elsewhere_closes_the_popover(workbench, page):
    panel = open_palette_fold(page, workbench)
    panel.get_by_role("button", name="about write it into the prompt").click()
    expect(page.get_by_role("dialog", name="write it into the prompt")).to_be_visible()
    # Pressing the "?" never ticks the box it explains.
    expect(panel.get_by_role("checkbox", name="write it into the prompt")).to_be_checked()
    page.get_by_role("main").click(position={"x": 4, "y": 4})
    expect(page.get_by_role("dialog", name="write it into the prompt")).to_have_count(0)


def test_read_more_opens_the_guide_drawer_at_the_setting(workbench, page):
    panel = open_palette_fold(page, workbench)
    panel.get_by_role("button", name="about snap the results to the palette").click()
    page.get_by_role("dialog", name="snap the results to the palette").get_by_role(
        "button", name="read more in the guide →"
    ).click()

    drawer = page.get_by_role("dialog", name="the guide")
    expect(drawer).to_be_visible()
    frame = drawer.locator("iframe.guide-frame")
    expect(frame).to_have_attribute(
        "src", "/guide/docs/app-generate.html#snap-the-results-to-the-palette"
    )
    inside = page.frame_locator("iframe.guide-frame")
    expect(
        inside.get_by_role("heading", name="Snap the results to the palette")
    ).to_be_in_viewport()
    # Dressed as part of the app: the site's own bar is hidden.
    expect(inside.locator("html.in-app")).to_have_count(1)
    expect(inside.locator("header.bar")).to_be_hidden()
    expect(drawer.locator(".drawer-title .hint")).to_have_text("Generate")
    expect(drawer.get_by_role("link", name="open in a window")).to_have_attribute(
        "href", "/guide/docs/app-generate.html#snap-the-results-to-the-palette"
    )

    drawer.get_by_role("button", name="close the guide").click()
    expect(drawer).to_have_count(0)


def test_the_palette_opens_the_guide(workbench, page):
    page.goto(workbench.base + "/#/board")
    expect(page.locator(".place-board.on")).to_be_visible()
    page.keyboard.press("Control+k")
    box = page.get_by_role("dialog", name="search everything")
    box.get_by_label("search everything").fill("guide")
    box.locator(".cmdk-row").filter(
        has=page.locator(".cmdk-label", has_text="open the guide")
    ).click()

    drawer = page.get_by_role("dialog", name="the guide")
    expect(drawer).to_be_visible()
    expect(drawer.locator("iframe.guide-frame")).to_have_attribute("src", "/guide/docs/index.html")
    expect(
        page.frame_locator("iframe.guide-frame").get_by_role("heading", name="Docs")
    ).to_be_visible()
    page.keyboard.press("Escape")
    expect(drawer).to_have_count(0)
