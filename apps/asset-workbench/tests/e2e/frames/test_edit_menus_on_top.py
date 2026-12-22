"""Edit's menus over everything (TODO 2026-12-22, 4: "menu in editor resize/crop is behind the
right bar"): the size tab's save caret, the crop dialog's and the frame's transform submenu each
open with every row on top, what a click at a row's middle lands on."""

from __future__ import annotations

import re

from conftest import SIZE, choose, open_section
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage, painted_art

# For each row of the menu open: what sits at its middle, when it is not the row's own menu.
COVERED = """menu => [...menu.querySelectorAll('[role^=menuitem]')].map(row => {
  const box = row.getBoundingClientRect();
  const x = box.left + box.width / 2, y = box.top + box.height / 2;
  const hit = document.elementFromPoint(x, y);
  if (hit && menu.contains(hit)) return null;
  const what = hit ? hit.tagName.toLowerCase() + '.' + [...hit.classList].join('.') : 'nothing';
  return `${row.textContent.trim()} at ${Math.round(x)},${Math.round(y)} under ${what}`;
}).filter(Boolean)"""


def covered_rows(menu) -> list[str]:
    expect(menu).to_be_visible()
    return menu.evaluate(COVERED)


def open_size_tab(page, workbench, tmp_path):
    import_set(workbench, tmp_path, painted_art)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    open_section(panel, "size")
    size = panel.locator(".size-section")
    with page.expect_response("**/build/edit/resize"):
        size.locator(".pills button", has_text="side").click()
    with page.expect_response("**/build/edit/resize"):
        choose(size, SIZE, "32")
    return size


def test_the_size_tabs_save_caret_opens_over_the_panel(workbench, page, tmp_path):
    page.set_viewport_size({"width": 1280, "height": 720})
    size = open_size_tab(page, workbench, tmp_path)
    take = size.get_by_role("button", name=re.compile(r"^resize · save v2"))
    take.locator("xpath=..").get_by_role("button", name="more save choices").click()
    menu = page.get_by_role("menu", name="more save choices")
    assert covered_rows(menu) == []


def test_the_crop_dialogs_save_caret_opens_over_the_dialog(workbench, page, tmp_path):
    page.set_viewport_size({"width": 1280, "height": 720})
    import_set(workbench, tmp_path, painted_art)
    open_stage(page, workbench, "edit")
    page.locator(".film-tile").first.click(button="right")
    with page.expect_response("**/build/edit/crop/find"):
        page.get_by_role("menu", name="frame 1 menu").get_by_role(
            "menuitem", name=re.compile(r"^crop…")
        ).click()
    dialog = page.get_by_role("dialog", name="crop")
    expect(dialog.get_by_label("box in pixels")).to_have_value(re.compile(r"^\d+×\d+"))
    dialog.get_by_role("button", name="more save choices").click()
    menu = page.get_by_role("menu", name="more save choices")
    assert covered_rows(menu) == []


def test_the_frames_transform_submenu_opens_over_the_panel(workbench, page, tmp_path):
    page.set_viewport_size({"width": 1280, "height": 720})
    import_set(workbench, tmp_path, painted_art)
    open_stage(page, workbench, "edit")
    canvas = page.locator(".edit-viewport canvas.pixels")
    expect(canvas).to_be_visible()
    box = canvas.bounding_box()
    assert box
    # Pressed near the frame's right edge, so the submenu opens toward the panel.
    page.mouse.click(box["x"] + box["width"] - 4, box["y"] + box["height"] / 2, button="right")
    frame_menu = page.get_by_role("menu", name="frame menu")
    frame_menu.get_by_role("menuitem", name=re.compile(r"^transform")).hover()
    sub = page.get_by_role("menu", name=re.compile(r"^transform"))
    assert covered_rows(sub) == []
