"""Make from a picture (make from canvas 2026-11-15): one list of what a picture can become, the
same entries in the same order on a tile's menu, the selection bar, the viewer and a board
picture's menu; an entry that cannot run stays, disabled, with the why. And a dialog that renders
does not hold the window: launched, it closes, and the jobs pill's strip opens it again, from any
place and after a reload. The fake ComfyUI answers every edit."""

from __future__ import annotations

import json
import re

from conftest import get_json, png, post_json, put_json, upload
from make.test_source_images import _img2img
from playwright.sync_api import expect

from e2e.conftest import close_jobs, eventually, open_jobs, open_stage, render_options, rendered
from e2e.gallery.test_add_to_catalog import _gallery
from e2e.gallery.test_rotate import open_change_view

# The make list as the assets say it, in the selection bar and on a tile's menu.
# Sides and moves are a character's (catalog/test_character_sides.py), not a picture's.
MAKE = ["edit", "colours"]


def test_a_tiles_menu_heads_the_list_and_the_selection_bar_says_why_an_entry_cannot_run(
    workbench, page
):
    _gallery(workbench, page)
    page.locator(".gallery-tile").nth(0).click(button="right")
    expect(page.locator(".dd-group")).to_have_text(["make from this picture"])
    for entry in MAKE:
        expect(page.get_by_role("menuitem", name=entry, exact=True)).to_be_enabled()
    page.keyboard.press("Escape")

    page.locator(".gallery-tile").nth(0).click()
    page.locator(".gallery-tile").nth(1).click(modifiers=["Control"])
    bar = page.get_by_role("group", name="selected images")
    # Two pictures: an edit takes them all, colours take one, and say so in their place.
    expect(bar.get_by_role("button", name="edit", exact=True)).to_be_enabled()
    for entry in MAKE[1:]:
        verb = bar.get_by_role("button", name=entry, exact=True)
        expect(verb).to_be_disabled()
        expect(verb).to_have_attribute("title", "takes one picture; choose one")


def test_the_page_has_the_list_as_its_views_its_bar_and_its_menu(workbench, page):
    _gallery(workbench, page)
    page.locator(".gallery-tile").first.get_by_role(
        "button", name="enlarge and show details"
    ).click()
    view = page.get_by_role("region", name="image details", exact=True)
    expect(
        view.get_by_role("group", name="the picture's views").get_by_role("button")
    ).to_have_text(["picture", "colours"])
    expect(view.get_by_role("textbox", name="what should change?")).to_be_visible()
    expect(view.get_by_role("button", name="again, new seed")).to_be_enabled()
    expect(view.get_by_role("region", name="change it · make from it")).to_have_count(0)
    view.locator(".pic-head").get_by_role("button", name="more actions").click()
    expect(page.get_by_role("menuitem", name="make moves…")).to_have_count(0)
    for entry in ("add to the catalog…", "open full file"):
        expect(page.get_by_role("menuitem", name=entry)).to_be_visible()


def test_a_runs_viewer_offers_the_list_and_an_entry_opens_over_the_place(workbench, page):
    rendered(workbench)
    open_stage(page, workbench, "generate")
    page.wait_for_load_state("networkidle")
    page.locator(".rbox.lbx-open").first.click()
    viewer = page.get_by_role("dialog", name="image details")
    block = viewer.get_by_role("region", name="change it · make from it")
    # The entry used last (edit, before any) and a caret with every entry, grouped.
    expect(block.locator(".split-btn > .btn")).to_have_text("edit…")
    block.get_by_role("button", name="every way to change it or make from it").click()
    expect(page.locator(".dd-group")).to_have_text(["change it", "make from it"])
    expect(page.get_by_role("menuitem")).to_have_text(
        ["edit…", "recolour…", "change view…", "make moves…"]
    )
    page.get_by_role("menuitem", name="change view…").click()

    expect(viewer).to_have_count(0)
    change = page.get_by_role("dialog", name="change view")
    expect(change).to_be_visible()
    change.get_by_role("button", name="close").first.click()
    expect(change).to_have_count(0)
    # The split button now repeats change view.
    page.locator(".rbox.lbx-open").first.click()
    expect(block.locator(".split-btn > .btn")).to_have_text("change view…")


def test_a_launch_frees_the_window_and_the_jobs_pill_opens_it_again_after_a_reload(
    workbench, page, tmp_path
):
    _img2img(workbench, tmp_path)
    dialog = open_change_view(page, workbench)
    dialog.get_by_role("group", name="directions").get_by_role(
        "button", name="right", exact=True
    ).click()
    options = render_options(dialog)
    options.get_by_role("group", name="seeds each").get_by_role("button", name="1").click()
    # Generate's knobs are a variant's, an edit's and change view's (variant canvas VA).
    expect(options.get_by_role("combobox", name="size")).to_have_count(1)
    dialog.get_by_role("button", name="render 1 direction").click()

    expect(dialog).to_have_count(0)
    toast = page.locator(".toast", has_text="rendering 1 view of")
    expect(toast).to_contain_text("Carry on; it is followed in the title bar.")
    expect(toast.get_by_role("button", name="pick the views…")).to_be_visible()

    # From another place, the pill's strip has the one button that opens the dialog again.
    page.goto(f"{workbench.base}/#/board")
    strip = open_jobs(page).locator(".jstrip")
    expect(strip).to_have_count(1)
    expect(strip).to_contain_text("change view ·")
    strip.get_by_role("button", name="pick the views…").click()
    views = dialog.get_by_role("region", name="right view").locator(".fedit-result img")
    expect(views).to_have_count(1, timeout=20000)
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)

    # The session is kept with the project: a reload brings the strip, and the dialog, back.
    eventually(lambda: "dialogs.index" in json.dumps(get_json(workbench.base, "/preferences.json")))
    page.reload()
    expect(page.locator(".jobs-pill")).to_have_text("jobs · 1 waits for you")
    open_jobs(page).locator(".jobs-group.you .jstrip").get_by_role(
        "button", name="pick the views…"
    ).click()
    expect(views).to_have_count(1, timeout=20000)
    page.keyboard.press("Escape")
    expect(page.locator(".jobs-bar")).to_have_count(0)

    # Dismissed, the strip is gone; the tile's entry still lands in the session.
    open_jobs(page).locator(".jstrip").get_by_role("button", name="dismiss").click()
    expect(page.locator(".jobs-pill")).to_have_text("jobs")
    expect(page.locator(".jobs-bar")).to_contain_text("nothing is running")
    close_jobs(page)


def test_a_board_picture_s_menu_opens_with_the_list_and_keeps_the_picture_first(workbench, page):
    _, fox = post_json(
        workbench.base, "/board/picture", {"upload": upload("fox.png", png(120, 90))}
    )
    item = {"id": "fox", "kind": "picture", "x": 40, "y": 40, "w": 160, "h": 120}
    put_json(
        workbench.base,
        "/board/board.json",
        {"items": [{**item, "source": fox["source"], "name": "Fox Girl"}], "edges": []},
    )
    page.set_viewport_size({"width": 1400, "height": 900})
    page.goto(workbench.base + "/#/board")

    page.locator('[data-id="fox"]').click(button="right")
    expect(page.locator(".dd-group")).to_have_text("make from this picture")
    expect(page.get_by_role("menuitem").nth(0)).to_have_text("edit…")
    # Sides and moves are a character's: a plain picture is made one first (add to the catalog…).
    expect(page.get_by_role("menuitem").nth(1)).to_have_text("recolour…")
    expect(page.get_by_role("menuitem", name="change view…")).to_have_count(0)
    expect(page.get_by_role("menuitem", name=re.compile("^add to the catalog"))).to_contain_text(
        "a character first, for its sides and moves"
    )
    page.get_by_role("menuitem", name="recolour…").click()

    expect(page.get_by_role("dialog", name="recolour a picture")).to_be_visible()
    # The board's own picture was kept in assets on the way, so the dialog has an entry to read.
    assert len(get_json(workbench.base, "/library.json")["entries"]) == 1


def test_a_board_picture_s_bar_has_make_and_each_entry_says_what_it_makes(workbench, page):
    _, fox = post_json(
        workbench.base, "/board/picture", {"upload": upload("fox.png", png(120, 90))}
    )
    item = {"id": "fox", "kind": "picture", "x": 40, "y": 40, "w": 160, "h": 120}
    put_json(
        workbench.base,
        "/board/board.json",
        {"items": [{**item, "source": fox["source"], "name": "Fox Girl"}], "edges": []},
    )
    page.set_viewport_size({"width": 1400, "height": 900})
    page.goto(workbench.base + "/#/board")

    page.locator('[data-id="fox"]').click()
    page.locator(".bd-bar").get_by_role("button", name="make", exact=True).click()
    expect(page.locator(".dd-group")).to_have_text("make from this picture")
    expect(page.locator(".bd-bar .dd-label")).to_have_text(["edit…", "recolour…"])
    expect(page.get_by_role("menuitem").nth(0)).to_contain_text(
        "an instruction, or its prompt rewritten"
    )
    expect(page.get_by_role("menuitem").nth(1)).to_contain_text("its colour groups, moved")
    page.get_by_role("menuitem", name="recolour…").click()

    expect(page.get_by_role("dialog", name="recolour a picture")).to_be_visible()
    assert len(get_json(workbench.base, "/library.json")["entries"]) == 1
