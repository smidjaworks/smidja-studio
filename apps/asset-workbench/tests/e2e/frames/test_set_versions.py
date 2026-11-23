"""A frame set's version is chosen by one control (dialog consistency canvas 2026-11-18, 2B): a
`SelectBox` whose options carry the version's first frame, in edit's set bar, the assets band and
the viewer alike."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage


def picked_twice(workbench, tmp_path):
    """deer, three frames, then a pick of two: v1 its own frames, v2 the pick."""

    def plain(n):
        return Image.new("RGBA", (16, 12), (60 * n, 40, 0, 255))

    import_set(workbench, tmp_path, plain, count=3, name="deer", prefix="f")
    assert post_json(workbench.base, "/build/pick/save", {"indices": [0, 1]})[0] == 200


def test_the_set_bar_names_the_version_beside_the_set_and_switches_to_an_older_one(
    workbench, page, tmp_path
):
    picked_twice(workbench, tmp_path)
    open_stage(page, workbench, "edit")
    bar = page.locator(".setbar")
    expect(bar.get_by_role("combobox", name="frame set")).to_contain_text("deer · 2 frames")
    version = bar.get_by_role("combobox", name="version")
    expect(version).to_contain_text("v2")
    expect(version.locator(".dd-thumb img")).to_have_attribute("src", re.compile(r"version=2"))

    version.click()
    options = page.get_by_role("listbox").get_by_role("option")
    expect(options).to_have_count(2)
    expect(options.nth(0)).to_contain_text("the current")
    expect(options.nth(1).locator(".dd-thumb img")).to_have_attribute(
        "src", re.compile(r"version=1")
    )
    options.nth(1).click()

    # Choosing a version switches to it: no version is made.
    expect(version).to_contain_text("v1")
    expect(bar.get_by_role("combobox", name="frame set")).to_contain_text("deer · 3 frames")
    held = get_json(workbench.base, "/build/versions.json")
    assert held["current"] == 1 and [v["n"] for v in held["versions"]] == [2, 1]

    version.click()
    page.get_by_role("listbox").get_by_role("option", name=re.compile("^v2")).click()
    expect(version).to_contain_text("v2")
    expect(bar.get_by_role("combobox", name="frame set")).to_contain_text("deer · 2 frames")
    held = get_json(workbench.base, "/build/versions.json")
    assert held["current"] == 2 and [v["n"] for v in held["versions"]] == [2, 1]


def test_a_look_still_on_its_way_goes_before_the_version_switches(workbench, page, tmp_path):
    """Edit's size survey is asked a moment after the page opens. A version chosen while it was
    still on its way once reached the server first, and the survey was refused (409) as a look at
    frames the set no longer had: the switch now waits for it (lib/looks.ts)."""
    picked_twice(workbench, tmp_path)
    held = []
    page.route("**/build/edit/size", lambda route: held.append(route))
    switches = []
    page.on("request", lambda request: request.url.endswith("/current") and switches.append(1))
    with page.expect_request("**/build/edit/size"):
        open_stage(page, workbench, "edit")
    bar = page.locator(".setbar")
    version = bar.get_by_role("combobox", name="version")
    version.click()
    page.get_by_role("listbox").get_by_role("option", name=re.compile("^v1")).click()

    # Long enough for a switch that does not wait to be on the wire.
    page.wait_for_timeout(500)
    assert switches == []
    for route in held:
        route.continue_()
    page.unroute("**/build/edit/size")
    expect(version).to_contain_text("v1")
    expect(bar.get_by_role("combobox", name="frame set")).to_contain_text("deer · 3 frames")


def test_a_change_no_state_read_follows_does_not_hold_looks_for_good(workbench, page, tmp_path):
    """Looks wait after a change until the build state is read again. Where nothing reads it,
    lib/looks.ts reads it itself a moment later, and the look goes rather than wait for good."""
    picked_twice(workbench, tmp_path)
    open_stage(page, workbench, "edit")
    expect(page.locator(".setbar").get_by_role("combobox", name="version")).to_contain_text("v2")
    with page.expect_request("**/build/state.json"):
        answer = page.evaluate(
            """async () => {
                const looks = await import("/lib/looks.js");
                await looks.changing(async () => "changed");
                const held = new Promise((done) => setTimeout(() => done("held"), 3 * looks.READ_AFTER_CHANGE_MS));
                return Promise.race([looks.look(null, async () => "sent"), held]);
            }"""
        )
    assert answer == "sent"


def test_the_band_and_the_viewer_choose_a_version_with_the_same_select(workbench, page, tmp_path):
    picked_twice(workbench, tmp_path)
    page.goto(f"{workbench.base}/#/assets?state=all&kind=frameset")
    page.locator(".gallery-tile").first.click()
    page.keyboard.press("Enter")
    band = page.locator(".fs-band")
    version = band.get_by_role("combobox", name="version")
    expect(version).to_contain_text("v2")
    expect(band.get_by_role("button", name="make v1 the current")).to_have_count(0)

    version.click()
    page.get_by_role("listbox").get_by_role("option", name=re.compile("^v1")).click()
    expect(version).to_contain_text("v1")
    expect(band.locator(".fs-band-img")).to_have_attribute("src", re.compile(r"version=1"))
    expect(band.get_by_role("button", name="make v1 the current")).to_be_visible()

    band.get_by_role("button", name="full viewer").click()
    viewer = page.get_by_role("dialog", name="deer: frames")
    expect(viewer.get_by_role("combobox", name="version")).to_contain_text("v2")
    expect(viewer.locator(".hist-card", has_text="v1")).to_have_count(0)
