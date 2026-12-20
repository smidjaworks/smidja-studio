"""Renaming a frame set from the set bar's "this set" menu: the dialog says what moves with it,
and the open set follows the new name."""

from __future__ import annotations

import re

from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage


def test_rename_lists_what_moves_and_the_open_set_follows(workbench, page, tmp_path):
    def plain(n):
        return Image.new("RGBA", (16, 12), (10 * n, 0, 0, 255))

    root = import_set(workbench, tmp_path, plain, count=3, name="deer", prefix="f")
    open_stage(page, workbench, "pick")
    expect(page.get_by_role("combobox", name="frame set")).to_have_attribute("data-value", "deer")

    page.get_by_role("button", name="this set").click()
    page.get_by_role("menuitem", name=re.compile("^rename set")).click()
    dialog = page.get_by_role("dialog", name="rename deer · 3 frames")
    expect(dialog).to_contain_text("moves with it")
    expect(dialog.get_by_role("listitem").first).to_have_text("the frames and frameset.json")
    expect(dialog).to_contain_text("where its frames came from (history)")
    field = dialog.get_by_label("new name")
    expect(field).to_have_value("deer")
    # The name it has is no rename: nothing to send until it changes.
    expect(dialog.get_by_role("button", name="rename")).to_be_disabled()
    field.fill("doe")
    dialog.get_by_role("button", name="rename").click()

    expect(dialog).to_have_count(0)
    expect(page.get_by_role("combobox", name="frame set")).to_have_attribute("data-value", "doe")
    assert (root / "doe").is_dir() and not (root / "deer").exists()
