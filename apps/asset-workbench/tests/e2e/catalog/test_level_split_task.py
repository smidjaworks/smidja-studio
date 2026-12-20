"""Splitting a picture into layers does not hold the window (gaps canvas 2026-11-15, row 7): the
dialog is closed while the split renders, the jobs pill holds one strip for it, a toast says when
the layers are ready, and the dialog opened again from another place shows them to be placed.
The split's answer is the test's own; nothing reaches ComfyUI."""

from __future__ import annotations

import base64
import json
import re

from conftest import post_json, render
from playwright.sync_api import expect

from e2e.conftest import close_jobs, open_jobs

LAYERS = {
    "layers": [
        {"entry_id": "made-up-1", "w": 64, "h": 32, "cover": 0.9},
        {"entry_id": "made-up-2", "w": 64, "h": 32, "cover": 0.4},
    ]
}

# The made-up layers have no picture in the library: their thumbnails are the test's too.
PIXEL = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)


def test_a_split_goes_on_while_its_dialog_is_closed_and_the_pill_opens_it_again(workbench, page):
    from catalog.test_level_layers import LAYERED

    (workbench.home.parent / "workflows" / "qwen-layered.json").write_text(
        json.dumps(LAYERED), encoding="utf-8"
    )
    render(workbench, count=1)
    _, made = post_json(workbench.base, "/levels/new", {"name": "Moss Cave"})
    held = []
    page.route("**/levels/split", lambda route: held.append(route))
    page.route(
        "**/library/thumb/made-up-*",
        lambda route: route.fulfill(status=200, content_type="image/png", body=PIXEL),
    )
    page.goto(workbench.base + f"/#/levels?level={made['area_id']}")

    page.locator(".lv-list-foot").get_by_role("button", name="more for the layers").click()
    page.get_by_role("menuitem", name="split a picture into layers…").click()
    dialog = page.get_by_role("dialog", name="split a picture into layers")
    dialog.locator(".ptile-pick").first.click()
    dialog.get_by_role("button", name="use this picture").click()
    dialog.get_by_role("button", name="split", exact=True).click()
    expect(dialog).to_contain_text("close this and it goes on")

    # Closed while it splits: the window is free, and the pill holds one strip for it.
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)
    # The same page, another place: the game's address kept, so nothing reloads.
    page.goto(page.url.split("#")[0] + "#/assets")
    pill = page.locator(".jobs-pill")
    expect(pill).to_have_text("jobs · 1 running")
    bar = open_jobs(page)
    expect(bar.locator(".jstrip")).to_have_count(1)
    # Named for the picture it splits, as its job on the render line is.
    expect(bar.locator(".jstrip.at-running")).to_contain_text("split · ")
    close_jobs(page)

    # The layers come back: a toast says so, and the pill opens the dialog on them, in assets.
    held[0].fulfill(status=200, content_type="application/json", body=json.dumps(LAYERS))
    expect(page.locator(".toast", has_text=re.compile(r"split · .*: ready"))).to_be_visible()
    expect(pill).to_have_text("jobs · 1 waits for you")
    open_jobs(page).get_by_role("button", name="place the layers…").click()
    expect(dialog.get_by_role("list", name="split layers").locator("li")).to_have_count(2)
    expect(dialog.get_by_role("button", name="place 2 layers")).to_be_enabled()
    expect(page.locator(".jobs-pill")).to_have_text("jobs")

    # Closed on its results it is over: the menu opens a fresh one.
    dialog.get_by_role("button", name="close", exact=True).last.click()
    expect(dialog).to_have_count(0)
