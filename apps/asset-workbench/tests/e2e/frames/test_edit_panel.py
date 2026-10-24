"""Edit's properties panel: sections that fold to what they are set to, one open at a time."""

from __future__ import annotations

from PIL import Image
from playwright.sync_api import expect

from conftest import SIZE, choose, chosen, open_section
from e2e.conftest import import_set, open_stage


def sprite_set(workbench, tmp_path, count=2):
    """A sprite on white, the way a generator paints one: enough for every section to fill."""

    def sprite(n):
        image = Image.new("RGBA", (96, 96), (255, 255, 255, 255))
        for y in range(20, 80):
            for x in range(28, 68):
                image.putpixel((x, y), (40 + n * 20, 90, 160, 255))
        return image

    import_set(workbench, tmp_path, sprite, count=count, name="imp", prefix="idle")


def fits(panel) -> bool:
    return panel.evaluate("el => el.scrollHeight <= el.clientHeight + 1")


def test_the_panel_fits_without_scrolling_and_a_folded_section_says_what_it_is_set_to(workbench, page, tmp_path):
    sprite_set(workbench, tmp_path)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    expect(chosen(panel, "method")).to_have_attribute("data-value", "smooth")
    heads = panel.locator(".fold-head")
    expect(heads).to_have_count(6)
    expect(heads.nth(0)).to_have_attribute("aria-expanded", "true")
    expect(heads.nth(1).locator(".fold-sum")).to_have_text("none · band 1px")
    expect(heads.nth(2).locator(".fold-sum")).to_have_text("source size")
    # anchors: nothing placed yet. (The character's height is on the size strip, not in the panel.)
    expect(heads.nth(3).locator(".fold-title")).to_have_text("anchors")
    expect(heads.nth(3).locator(".fold-sum")).to_have_text("none yet")
    expect(heads.nth(4).locator(".fold-sum")).to_have_text("0/2 cleaned")
    assert fits(panel)

    # Opening size folds background, and the head left behind names the method.
    open_section(panel, "size")
    expect(panel.get_by_label("method")).to_have_count(0)
    expect(heads.nth(0).locator(".fold-sum")).to_have_text("smooth · auto")
    with page.expect_response("**/build/edit/resize"):
        panel.locator(".size-section .pills button", has_text="64").click()
    expect(heads.nth(2).locator(".fold-sum")).to_have_text("64×64 · pad · centre")
    expect(panel.get_by_label("resample")).to_be_visible()
    assert fits(panel)

    # A click on the open head folds it: every section is one line.
    open_section(panel, "size")
    expect(panel.locator(".panel-body")).to_have_count(0)


def test_the_seldom_touched_knobs_wait_behind_more_and_the_saved_size_chip_opens_size(workbench, page, tmp_path):
    sprite_set(workbench, tmp_path, count=1)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    more = panel.get_by_role("button", name="more · sample depth, despill, everywhere")
    expect(panel.get_by_text("despill faded edges")).to_have_count(0)
    more.click()
    expect(panel.get_by_text("despill faded edges")).to_be_visible()
    expect(panel.get_by_text("sample depth")).to_be_visible()
    # outline reads none of them, so it has no "more" to open.
    choose(panel, "method", "outline")
    expect(panel.locator(".fold-more")).to_have_count(0)
    choose(panel, "method", "smooth")
    panel.get_by_role("button", name="less").click()
    expect(panel.get_by_text("despill faded edges")).to_have_count(0)

    open_section(panel, "size")
    with page.expect_response("**/build/edit/resize"):
        panel.locator(".size-section .pills button", has_text="32").click()
    open_section(panel, "background")
    expect(panel.get_by_label(SIZE)).to_have_count(0)
    page.locator(".hud-chip.saved-size").click()
    expect(chosen(panel, SIZE)).to_have_attribute("data-value", "32")
    expect(panel.get_by_label("method")).to_have_count(0)
    # The chip sits on the canvas; clicking it must not have painted a stroke.
    open_section(panel, "history")
    expect(panel.locator(".history-item")).to_have_count(1)


def test_the_filmstrip_checks_every_frame_whatever_section_is_open_and_ctrl_a_does_the_same(workbench, page, tmp_path):
    sprite_set(workbench, tmp_path, count=3)
    open_stage(page, workbench, "edit")
    strip = page.locator(".filmstrip")
    count = strip.locator(".film-count")
    expect(count).to_have_text("0/3 checked")
    expect(strip.get_by_role("button", name="clear")).to_be_disabled()

    # Background is the open section, and the strip's own select all still reaches every frame.
    expect(page.locator(".edit-panel").get_by_label("method")).to_be_visible()
    strip.get_by_role("button", name="select all").click()
    expect(count).to_have_text("3/3 checked")
    expect(strip.locator(".tile-check.on")).to_have_count(3)
    expect(page.locator(".hud-chip.batch")).to_have_text("batch · 3 frames")
    expect(strip.get_by_role("button", name="select all")).to_be_disabled()

    strip.get_by_role("button", name="clear").click()
    expect(count).to_have_text("0/3 checked")
    page.keyboard.press("Control+a")
    expect(count).to_have_text("3/3 checked")
