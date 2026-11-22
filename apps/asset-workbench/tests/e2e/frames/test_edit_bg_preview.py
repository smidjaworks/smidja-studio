"""Edit's background preview (canvas RpGRbqPZ, B1): with preview on, the canvas shows the frame as
the method and knobs now set would cut it, what goes tinted red over the squares, before and
after either side of a split that drags and moves with the arrow keys; shift+P turns it on and off."""

from __future__ import annotations

import re

from conftest import method_tile
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage, painted_art

# The tint's look, read in the page: the danger accent at 40%, masked by what the key takes.
TINT = """el => {
  const probe = document.createElement("span");
  probe.style.background = "var(--accent-danger)";
  el.parentElement.appendChild(probe);
  const danger = getComputedStyle(probe).backgroundColor;
  probe.remove();
  const style = getComputedStyle(el);
  return { danger: style.backgroundColor === danger, opacity: style.opacity,
    mask: style.maskImage || style.webkitMaskImage };
}"""


def test_preview_shows_the_frame_keyed_by_the_knobs_tinted_where_it_goes_with_a_split(
    workbench, page, tmp_path
):
    import_set(workbench, tmp_path, painted_art, count=2)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    panel.get_by_role("group", name="method").wait_for()
    frame = page.locator(".edit-viewport .frame-wrap")
    frame.locator("canvas.pixels").wait_for()
    expect(frame.locator(".bg-preview")).to_have_count(0)

    with page.expect_request(re.compile(r"/build/edit/frame/0\?.*method=smooth")):
        page.keyboard.press("Shift+P")
    preview = frame.locator(".bg-preview")
    expect(panel.get_by_role("button", name="preview the removal")).to_have_attribute(
        "aria-pressed", "true"
    )
    keyed = preview.locator("img.bg-preview-keyed")
    expect(keyed).to_have_attribute("src", re.compile(r"^blob:"))
    tint = preview.locator(".bg-preview-tint")
    expect(tint).to_have_count(1)
    look = tint.evaluate(TINT)
    assert look["danger"] and look["opacity"] == "0.4" and "blob:" in look["mask"]
    expect(preview.locator(".bg-preview-label.before")).to_have_text("before")
    expect(preview.locator(".bg-preview-label.after")).to_contain_text("smooth")

    # A knob moved is previewed again, live: another method keys the same frame its way.
    first = keyed.get_attribute("src")
    with page.expect_request(re.compile(r"/build/edit/frame/0\?.*method=pixel")):
        method_tile(panel, "pixel").click()
    expect(keyed).not_to_have_attribute("src", first)
    expect(preview.locator(".bg-preview-label.after")).to_contain_text("pixel")

    # The split starts at the middle, moves with the arrows and follows a drag.
    grip = preview.get_by_role("slider", name="move the split between before and after")
    after = preview.locator(".bg-preview-after")
    expect(grip).to_have_attribute("aria-valuenow", "50")
    expect(after).to_have_attribute("style", re.compile(r"inset\(0(px)? 0(px)? 0(px)? 50%\)"))
    grip.focus()
    page.keyboard.press("ArrowRight")
    expect(grip).to_have_attribute("aria-valuenow", "52")
    box = frame.bounding_box()
    grab = grip.bounding_box()
    page.mouse.move(grab["x"] + grab["width"] / 2, grab["y"] + grab["height"] / 2)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] * 0.25, grab["y"] + grab["height"] / 2, steps=5)
    page.mouse.up()
    expect(grip).to_have_attribute("aria-valuenow", "25")
    expect(after).to_have_attribute("style", re.compile(r"inset\(0(px)? 0(px)? 0(px)? 25%\)"))
    # The drag moved the split, not the frame: nothing was painted.
    expect(page.get_by_title("undo (ctrl+z)")).to_be_disabled()

    page.keyboard.press("Shift+P")
    expect(frame.locator(".bg-preview")).to_have_count(0)
    expect(panel.get_by_role("button", name="preview the removal")).to_have_attribute(
        "aria-pressed", "false"
    )
