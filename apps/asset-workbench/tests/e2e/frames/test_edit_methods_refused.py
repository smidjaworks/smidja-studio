"""Edit's background methods that cannot key the frame are greyed, the reason in their hover card
(TODO canvas 2026-11-24, 2A), as a warning: checker off a frame that is no painted checkerboard, a sampled colour off a frame already cut
(`GET /build/edit/methods/{i}`). A colour key brings the sampled ones back."""

from __future__ import annotations

from conftest import method_tile
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage, painted_art


def cut_art(n: int):
    return painted_art(n, background=(0, 0, 0, 0))


def test_checker_is_greyed_on_a_flat_background_and_says_why(workbench, page, tmp_path):
    import_set(workbench, tmp_path, painted_art, count=1)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    checker = method_tile(panel, "checker")
    expect(checker).to_be_disabled()
    assert checker.get_attribute("title") is None
    checker.hover()  # greyed, but still hovered and focused for its card
    card = page.get_by_role("tooltip")
    expect(card.locator(".help-pop-title")).to_have_text("checker")
    expect(card).to_contain_text("Checker is for a picture whose backdrop")
    expect(card.locator(".help-pop-note.warn")).to_have_text(
        "the border is not a checkerboard; use the pixel or smooth method instead"
    )
    checker.click(force=True)  # a press does nothing
    expect(checker).to_have_attribute("aria-pressed", "false")
    for name in ("smooth", "pixel", "outline", "halo"):
        expect(method_tile(panel, name)).to_be_enabled()


def test_a_frame_already_cut_greys_the_sampled_keys_until_a_colour_is_named(
    workbench, page, tmp_path
):
    import_set(workbench, tmp_path, cut_art, count=1)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    for name in ("smooth", "pixel", "halo", "checker"):
        expect(method_tile(panel, name)).to_be_disabled()
    method_tile(panel, "smooth").hover()
    expect(page.get_by_role("tooltip").locator(".help-pop-note.warn")).to_have_text(
        "the frame's edge is already see-through, so there is no background colour to sample; choose a colour key or the outline method",
    )
    page.mouse.move(0, 0)  # the pointer leaving closes it, uncovering the rows under it
    expect(page.get_by_role("tooltip")).to_have_count(0)
    expect(method_tile(panel, "outline")).to_be_enabled()

    panel.get_by_role("group", name="mode").get_by_role("button", name="colour key").click()
    for name in ("smooth", "pixel", "halo"):
        expect(method_tile(panel, name)).to_be_enabled()
    expect(method_tile(panel, "checker")).to_be_disabled()
