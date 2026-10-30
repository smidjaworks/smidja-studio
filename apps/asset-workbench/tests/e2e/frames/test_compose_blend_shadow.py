"""Layer blend and shadow (canvas C5): a layer laid on by add or multiply at an opacity keyed by
frame, and a shadow drawn under the base's feet that needs no picture; both go to the layers file."""

from __future__ import annotations

import re

from conftest import get_json
from playwright.sync_api import expect

from e2e.conftest import open_stage
from e2e.frames.test_animate_seam import dot_set, dot_sheet
from e2e.frames.test_compose_sheet import store


def test_a_glow_adds_its_light_and_a_shadow_stands_under_the_feet(workbench, page, tmp_path):
    dot_set(workbench, tmp_path, [48, 48], "glow")
    dot_sheet(workbench, tmp_path, [30, 40, 50], "hero")
    store(workbench, "walk", fps=8)
    open_stage(page, workbench, "compose")

    page.get_by_role("button", name="+ add layer").click()
    page.get_by_role("tab", name="frame sets").click()
    page.locator(".cs-tile").filter(has_text="glow").click()
    page.locator(".cs-foot").get_by_role("button", name="add layer").click()
    inspector = page.locator(".compose-inspector")
    inspector.get_by_role("group", name="blend").get_by_role("button", name="add").click()
    expect(inspector).to_contain_text("its light is added to what is under it")
    inspector.get_by_role("group", name="apply to").get_by_role("button", name="all frames").click()
    inspector.get_by_label("opacity %").fill("60")
    glow = page.locator(".cp-layer").first
    expect(glow).to_have_attribute("style", re.compile(r"mix-blend-mode: plus-lighter"))
    expect(glow).to_have_attribute("style", re.compile(r"opacity: 0\.6"))
    expect(page.locator(".cl-item").filter(has_text="glow")).to_contain_text("· add")

    page.get_by_role("button", name="+ a shadow under the base").click()
    expect(page.get_by_role("button", name="+ a shadow under the base")).to_be_disabled()
    expect(inspector).to_contain_text("under the base's pivot")
    inspector.get_by_label("size %").fill("120")
    expect(page.locator(".cp-shadow")).to_have_count(1)

    def layers():
        return get_json(workbench.base, "/build/compose/state.json")["document"]["layers"]

    expect(page.locator(".cl-item").filter(has_text="a shadow under the base")).to_have_count(1)
    page.wait_for_function(
        "() => document.querySelectorAll('.cl-item').length === 3"
    )
    shadow = next(layer for layer in layers() if layer["set"] == "shadow:")
    glow_layer = next(layer for layer in layers() if layer["set"] == "glow")
    assert shadow["order"] == "behind" and shadow["shrink"] is True
    assert glow_layer["blend"] == "add"
    assert {key.get("opacity") for key in glow_layer["frames"].values()} == {60}
