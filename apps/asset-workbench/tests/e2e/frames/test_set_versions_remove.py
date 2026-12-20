"""Removing a set's versions (sets and characters canvas 2026-11-23, D1 and D2): the version
select's sizes and × in the set bar, "remove older versions…" with the ones that stay locked, and
the disk place's prune keeping each set's newest few."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage


def picked(workbench, tmp_path, times: int) -> None:
    """deer, four frames, then ``times`` picks: v1 its own frames, v2 .. v<times + 1> the picks,
    the newest the current."""

    def plain(n):
        return Image.new("RGBA", (16, 12), (60 * n, 40, 0, 255))

    import_set(workbench, tmp_path, plain, count=4, name="deer", prefix="f")
    for at in range(times):
        assert post_json(workbench.base, "/build/pick/save", {"indices": [at % 4]})[0] == 200


def numbers(workbench) -> list[int]:
    return [v["n"] for v in get_json(workbench.base, "/build/versions.json")["versions"]]


def test_a_version_rows_size_and_x_remove_it_after_asking(workbench, page, tmp_path):
    picked(workbench, tmp_path, 3)  # v1 .. v4
    open_stage(page, workbench, "edit")
    version = page.locator(".setbar").get_by_role("combobox", name="version")
    expect(version).to_contain_text("v4")

    version.click()
    listbox = page.get_by_role("listbox")
    v3 = listbox.get_by_role("option", name=re.compile("^v3"))
    expect(v3.locator(".dd-desc")).to_have_text(re.compile(r"\d+(\.\d+)? (B|KB|MB)"))
    # The current and the set's own frames stay: no ×.
    # The × is the pointer's (hidden from assistive technology inside an option); the keys remove
    # the lit row with shift+Delete.
    expect(listbox.locator('.dd-remove[title="remove v4"]')).to_have_count(0)
    expect(listbox.locator('.dd-remove[title="remove v1"]')).to_have_count(0)
    listbox.locator('.dd-remove[title="remove v3"]').click()

    dialog = page.get_by_role("alertdialog", name="remove v3 of deer?")
    expect(dialog.get_by_role("checkbox", name="v3")).to_be_checked()
    expect(dialog.get_by_role("checkbox", name="v2")).not_to_be_checked()
    dialog.get_by_role("button", name="remove 1 version").click()

    expect(dialog).to_have_count(0)
    assert numbers(workbench) == [4, 2, 1]
    # The current stays what it was.
    expect(version).to_contain_text("v4")


def test_remove_older_versions_ticks_what_can_go_and_locks_the_rest_with_why(
    workbench, page, tmp_path
):
    picked(workbench, tmp_path, 3)  # v1 .. v4
    open_stage(page, workbench, "edit")
    page.locator(".setbar").get_by_role("button", name="this set").click()
    page.get_by_role("menuitem", name=re.compile("^remove older versions")).click()

    expect(page.get_by_role("alertdialog", name="remove 2 older versions of deer?")).to_be_visible()
    dialog = page.get_by_role("alertdialog")  # its name follows what is ticked
    expect(dialog.get_by_role("checkbox", name="v3")).to_be_checked()
    expect(dialog.get_by_role("checkbox", name="v2")).to_be_checked()
    # The ones that stay are locked rows in their place, newest first, each saying why.
    expect(dialog.get_by_role("checkbox", name="v4")).to_have_count(0)
    expect(dialog.get_by_role("checkbox", name="v1")).to_have_count(0)
    expect(dialog.locator(".version-row").first).to_contain_text("v4")
    # The board's words beside the lock (edit's versions tab keeps its own "kept: …").
    expect(dialog.locator(".version-row.kept", has_text="v4")).to_contain_text("the current")
    expect(dialog.locator(".version-row.kept", has_text="v4")).not_to_contain_text("kept:")
    expect(dialog.locator(".version-row.kept", has_text="v1")).to_contain_text(
        "the set's own frames"
    )
    # The "?" beside "versions" opens the guide's help line on removing versions.
    dialog.get_by_role("button", name="about versions").click()
    expect(page.get_by_role("dialog", name="versions")).to_contain_text(
        "a locked one stays, with the reason"
    )
    page.keyboard.press("Escape")
    # "keep newest" opens at 1; raised, it leaves the newest that can go unticked.
    keep = dialog.get_by_label("keep newest")
    expect(keep).to_have_value("1")
    keep.fill("2")
    expect(dialog.get_by_role("checkbox", name="v3")).not_to_be_checked()
    expect(dialog.get_by_role("checkbox", name="v2")).to_be_checked()
    expect(dialog.locator(".dialog-footer")).to_contain_text("cannot be undone")
    keep.fill("1")
    expect(dialog.get_by_role("checkbox", name="v3")).to_be_checked()

    dialog.get_by_role("checkbox", name="v3").uncheck()
    expect(page.get_by_role("alertdialog", name="remove 1 older version of deer?")).to_be_visible()
    dialog.get_by_role("button", name="remove 1 version").click()

    expect(dialog).to_have_count(0)
    assert numbers(workbench) == [4, 3, 1]


def test_the_disk_prune_keeps_each_sets_newest_few_as_the_knob_says(workbench, page, tmp_path):
    picked(workbench, tmp_path, 4)  # v1 .. v5, v5 the current
    page.goto(f"{workbench.base}/#/game")
    page.get_by_role("button", name="prune…").click()
    dialog = page.get_by_role("alertdialog", name=re.compile("^prune .*\\?$"))
    rule = dialog.locator(".prune-rule", has_text="older versions of every set")
    keep = rule.get_by_label("keep newest")
    expect(keep).to_have_value("2")
    expect(rule.locator(".prune-sets")).to_contain_text("1 of 5")

    keep.fill("0")
    expect(rule.locator(".prune-sets")).to_contain_text("v4 v3 v2")
    expect(rule.locator(".prune-sets")).to_contain_text("3 of 5")
    # Only this rule: the others the sheet ticked are let be.
    for other in dialog.locator(".prune-rule").all():
        box = other.get_by_role("checkbox").first
        if "older versions" not in other.inner_text() and box.is_checked():
            box.uncheck()
    dialog.get_by_role("button", name=re.compile("^prune ")).click()

    expect(dialog).to_have_count(0)
    assert numbers(workbench) == [5, 1]
