"""Compose's layers strip (canvas 5B): one list with the base a row in it. A layer dragged across
the base goes behind it, a name typed over a row is kept beside the id, a locked layer is not
moved on the preview, and a row's menu brings it to the front."""

from __future__ import annotations

import re

from conftest import get_json
from playwright.sync_api import expect

from e2e.conftest import open_stage, page_until
from e2e.frames.test_animate_seam import dot_set, dot_sheet
from e2e.frames.test_compose_sheet import store


def names(page, *wanted):
    """The strip's rows read `wanted`, top first."""
    expect(page.locator(".compose-layers .layer-name")).to_have_text(list(wanted))


def row(page, name):
    return page.locator(
        ".compose-layers .layer-row", has=page.locator(".layer-name", has_text=name)
    )


def layers(workbench):
    return get_json(workbench.base, "/build/compose/state.json")["document"]["layers"]


def settled(page, workbench, check):
    """Wait until the server's document passes `check` (the page sends it a moment later)."""
    page_until(page, lambda: check(layers(workbench)), 4)


def add(page, name):
    page.get_by_role("button", name="+ layer", exact=True).click()
    page.get_by_role("tab", name="frame sets").click()
    page.locator(".cs-tile").filter(has_text=name).click()
    page.locator(".cs-foot").get_by_role("button", name="add layer").click()
    expect(row(page, name)).to_have_count(1)


def test_the_base_is_a_row_layers_cross_it_are_named_locked_and_moved_by_the_menu(
    workbench, page, tmp_path
):
    dot_set(workbench, tmp_path, [48, 48], "glow")
    dot_set(workbench, tmp_path, [30, 60], "spark")
    dot_sheet(workbench, tmp_path, [30, 40, 50], "hero")
    store(workbench, "walk", fps=8)
    open_stage(page, workbench, "compose")

    add(page, "glow")
    add(page, "spark")
    names(page, "spark", "glow", "base")
    expect(row(page, "base")).to_contain_text("hero › walk · 3 frames")

    # Dragged below the base, spark stands behind it.
    row(page, "spark").drag_to(row(page, "base"))
    names(page, "glow", "base", "spark")
    settled(
        page,
        workbench,
        lambda ls: [(l["id"], l["order"]) for l in ls] == [("spark", "behind"), ("glow", "front")],
    )

    # A double-click types over the name; the id stays the key.
    row(page, "glow").locator(".layer-pick").dblclick()
    page.get_by_role("textbox", name="layer name").fill("Halo")
    page.keyboard.press("Enter")
    names(page, "Halo", "base", "spark")
    expect(page.locator(".compose-inspector .ci-head")).to_contain_text("Halo")
    settled(
        page, workbench, lambda ls: any(l["id"] == "glow" and l.get("name") == "Halo" for l in ls)
    )

    # Locked, a drag on the preview and the arrows leave it where it is.
    row(page, "Halo").get_by_role("button", name="lock Halo").click()
    expect(row(page, "Halo")).to_have_class(re.compile(r"^layer-row on locked( reorder-item)? *$"))
    settled(page, workbench, lambda ls: any(l["id"] == "glow" and l["lock"] for l in ls))
    expect(page.locator(".compose-hint")).to_contain_text("Halo is locked")
    box = page.locator(".cp-box").bounding_box()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] / 2 + 30, box["y"] + box["height"] / 2 + 10, steps=4)
    page.mouse.up()
    page.keyboard.press("ArrowRight")
    # The unlock goes to the server after them, in the same document: once it is there, a move
    # the drag or the arrow had made would be there too.
    row(page, "Halo").get_by_role("button", name="lock Halo", exact=True).click()
    settled(page, workbench, lambda ls: any(l["id"] == "glow" and not l["lock"] for l in ls))
    assert next(l for l in layers(workbench) if l["id"] == "glow")["frames"] == {}

    # The menu brings spark back over everything, and sends it behind the base again.
    row(page, "spark").click(button="right")
    menu = page.get_by_role("menu", name="spark menu")
    expect(menu.get_by_role("menuitem", name="send behind the base")).to_have_attribute(
        "aria-disabled", "true"
    )
    menu.get_by_role("menuitem", name="bring to the front").click()
    names(page, "spark", "Halo", "base")
    settled(
        page,
        workbench,
        lambda ls: [(l["id"], l["order"]) for l in ls] == [("glow", "front"), ("spark", "front")],
    )
    page.keyboard.press("Control+z")
    names(page, "Halo", "base", "spark")

    # alt+click an eye: that row alone in the preview, saved nowhere.
    row(page, "base").get_by_role("button", name="hide base").click(modifiers=["Alt"])
    expect(page.locator(".compose-solo")).to_have_text("showing only base")
    expect(page.locator(".cp-layer")).to_have_count(0)
    expect(page.locator(".cp-base")).to_have_count(1)
    page.get_by_role("button", name="show all", exact=True).click()
    expect(page.locator(".cp-layer")).to_have_count(2)
    # The base's eye hides it in the preview only.
    row(page, "base").get_by_role("button", name="hide base").click()
    expect(page.locator(".cp-base")).to_have_count(0)
