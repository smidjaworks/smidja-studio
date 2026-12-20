"""A picker in a dialog scrolls in one place, its grid: the dialog's body stays put (pickers.md)."""

from __future__ import annotations

import re

import pytest
from conftest import post_json
from make.test_source_images import _first_image, _img2img
from playwright.sync_api import expect

from e2e.conftest import open_stage

SCROLLS = "(el) => ({ scroll: el.scrollHeight, client: el.clientHeight })"


@pytest.mark.parametrize("height", [860, 520])
def test_the_load_image_picker_scrolls_its_grid_not_its_body(workbench, page, tmp_path, height):
    ref = _img2img(workbench, tmp_path)
    _first_image(workbench)
    _first_image(workbench)  # more renders than the grid shows at once
    post_json(workbench.base, "/generate/pipeline", {"pipeline": ref}, method="PUT")
    page.set_viewport_size({"width": 1440, "height": height})

    open_stage(page, workbench, "generate")
    page.get_by_role("button", name="choose from assets").click()
    dialog = page.locator(".dialog.picker")
    expect(dialog).to_have_class(re.compile(r"\btool\b"))  # D18: a tool's two panes
    expect(dialog.locator(".pkr-grid .ptile-pick").first).to_be_visible()
    # Large tiles, so the grid is taller than its box even in a tall window.
    dialog.get_by_role("group", name="tile size").get_by_role("button", name="L").click()

    body = dialog.locator(".dialog-body").evaluate(SCROLLS)
    grid = dialog.locator(".pkr-scroll").evaluate(SCROLLS)
    assert body["scroll"] <= body["client"], body
    assert grid["scroll"] > grid["client"], grid
    # The dialog keeps its height while the grid is browsed.
    before = dialog.bounding_box()
    dialog.locator(".pkr-scroll").evaluate("(el) => { el.scrollTop = el.scrollHeight; }")
    dialog.locator(".ptile-pick").last.hover()
    assert dialog.bounding_box() == before
