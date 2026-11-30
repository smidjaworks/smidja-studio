"""The viewer's before / after (canvas Fn4GGNfo, S1): a still made from another picture (here an
edit of a render) shows "show: this · before / after · side by side" on its stage. Before / after
draws the picture it was made from under it, cut at a split with its grip; side by side shows the
two; c turns before / after on and off, and the choice holds for the next picture shown. A render
made from nothing but its prompt has no switch, and c does nothing there."""

from __future__ import annotations

import re

from conftest import render
from make.test_frame_edit import _edit
from make.test_source_images import _img2img
from playwright.sync_api import expect

from e2e.conftest import open_assets


def _an_edit(workbench, tmp_path):
    """A render and an edit of it: (the render's id, the edit's id)."""
    first = render(workbench, count=2)[0]["id"]
    done = _edit(
        workbench,
        workflow=_img2img(workbench, tmp_path),
        images=[first],
        instruction="seen from behind",
        seeds=1,
    )
    assert done["state"] == "done", done
    return first, done["result"]["run_image_ids"][0]


def _viewer_on(page, workbench, item):
    open_assets(page, workbench, f"state=all&sort=oldest&item={item}")
    return page.get_by_role("dialog", name="image details")


def test_an_edit_is_shown_against_the_picture_it_was_made_from(workbench, page, tmp_path):
    first, edit = _an_edit(workbench, tmp_path)
    viewer = _viewer_on(page, workbench, edit)
    show = viewer.get_by_role("group", name="show")
    expect(show).to_be_visible()
    expect(show.get_by_role("button", name="this")).to_have_attribute("aria-pressed", "true")
    expect(viewer.locator(".lbx-hint")).to_contain_text("c compares with what it was made from")

    show.get_by_role("button", name="before / after").click()
    pair = viewer.get_by_role("group", name="before and after")
    expect(pair.locator("img.before-after-img")).to_have_count(2)
    expect(pair.get_by_role("img", name="before")).to_have_attribute("src", re.compile(first))
    expect(pair.get_by_role("img", name="after")).to_have_attribute("src", re.compile(edit))
    expect(pair.locator(".before-after-chip")).to_have_text(["before", "after"])
    grip = pair.get_by_role("slider", name="move the split between before and after")
    expect(grip).to_have_attribute("aria-valuenow", "50")
    grip.focus()
    page.keyboard.press("End")
    expect(grip).to_have_attribute("aria-valuenow", "100")

    # c turns it off, and on again (the grip in focus leaves it to the viewer).
    page.keyboard.press("c")
    expect(pair).to_have_count(0)
    expect(show.get_by_role("button", name="this")).to_have_attribute("aria-pressed", "true")
    page.keyboard.press("c")
    expect(pair.locator("img.before-after-img")).to_have_count(2)

    show.get_by_role("button", name="side by side").click()
    expect(pair.locator(".before-after-cell")).to_have_count(2)
    expect(pair.locator(".before-after-cell .before-after-chip")).to_have_text(["before", "after"])

    # The choice is remembered: the viewer opened again shows the two side by side.
    page.keyboard.press("Escape")
    expect(viewer).to_have_count(0)
    viewer = _viewer_on(page, workbench, edit)
    pair = viewer.get_by_role("group", name="before and after")
    expect(pair.locator(".before-after-cell")).to_have_count(2)


def test_a_render_made_from_its_prompt_alone_has_no_switch(workbench, page, tmp_path):
    first, _edit_id = _an_edit(workbench, tmp_path)
    viewer = _viewer_on(page, workbench, first)
    expect(viewer.locator(".lbx-stage img.lbx-img")).to_be_visible()
    expect(viewer.get_by_role("group", name="show")).to_have_count(0)
    expect(viewer.locator(".lbx-hint")).not_to_contain_text("c compares")
    page.keyboard.press("c")
    expect(viewer.locator(".before-after")).to_have_count(0)
