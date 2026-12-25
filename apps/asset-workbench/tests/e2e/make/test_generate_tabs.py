"""The generate place's tabs on the page (canvas 2026-10-24, A + D + F + G): a strip of run
setups over the stepper, prompts copied from one tab to another, the gallery narrowed to a
tab (its tiles badged by pipeline), and another tab's render named on the render step."""

from __future__ import annotations

import json
import re

from conftest import get_json, post_json, put_json
from playwright.sync_api import expect

from e2e.conftest import (
    choose_pipeline,
    eventually,
    hold_comfy,
    open_assets,
    open_stage,
    rendered,
    step,
)


def _second_tab(workbench, *prompts: str) -> None:
    """A second tab on flux with these prompts; the first stays the active one."""
    post_json(
        workbench.base,
        "/generate/tabs",
        {
            "start": "blank",
            "pipeline": "global:flux.json",
            "prompts": [{"prompt": p} for p in prompts],
        },
    )
    put_json(workbench.base, "/generate/tabs/active", {"id": "1"})


def _tab(page, n: int):
    return page.locator(".run-tab").nth(n)


def test_a_blank_tab_opens_on_the_pipeline_step_and_the_first_keeps_its_prompts(workbench, page):
    rendered(workbench)
    choose_pipeline(workbench)
    open_stage(page, workbench, "generate")
    expect(page.locator(".run-tab")).to_have_count(1)

    page.get_by_role("button", name="new tab").click()
    page.get_by_role("menuitem", name=re.compile("^blank")).click()

    expect(page.locator(".run-tab")).to_have_count(2)
    expect(_tab(page, 1)).to_have_class(re.compile(r"\bon\b"))
    expect(_tab(page, 1)).to_contain_text("tab 2")
    expect(_tab(page, 1)).to_contain_text("no pipeline yet")
    expect(step(page, "pipeline")).to_have_attribute("aria-current", "step")
    expect(step(page, "prompts").locator(".step-note")).to_have_text("none yet")
    # With no pipeline, the pipeline step asks for one at once.
    dialog = page.get_by_role("dialog")
    expect(dialog).to_be_visible()
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)

    _tab(page, 0).locator(".rt-open").click()
    expect(step(page, "prompts").locator(".step-note")).to_have_text("8 prompts")
    assert get_json(workbench.base, "/generate/tabs")["active"] == "1"


def test_prompts_are_copied_to_another_tab_after_its_own(workbench, page):
    rendered(workbench)
    choose_pipeline(workbench)
    _second_tab(workbench, "a hare")
    open_stage(page, workbench, "prompts")

    # Copy to tab sits in the selection bar: select every row first.
    page.get_by_role("checkbox", name="select every prompt shown").check()
    page.get_by_role("button", name="copy to tab").click()
    page.get_by_role("menuitem").filter(has_text="tab 2").first.click()

    expect(page.locator(".toast", has_text="copied 8 prompts")).to_be_visible()
    counts = {t["id"]: t["prompts"] for t in get_json(workbench.base, "/generate/tabs")["tabs"]}
    assert counts == {"1": 8, "2": 9}


def test_a_tab_is_renamed_and_a_new_tab_may_take_a_pipeline_in_use(workbench, page):
    rendered(workbench)
    choose_pipeline(workbench)
    _second_tab(workbench, "a hare")
    open_stage(page, workbench, "generate")
    expect(_tab(page, 1)).to_contain_text("tab 2")

    _tab(page, 1).locator(".rt-open").dblclick()
    dialog = page.get_by_role("dialog")
    dialog.get_by_label("tab name").fill("hare run")
    dialog.get_by_role("button", name="rename").click()

    expect(dialog).to_have_count(0)
    expect(_tab(page, 1).locator(".rt-name")).to_have_text("hare run")
    page.get_by_role("button", name="new tab").click()
    page.get_by_role("menuitem", name=re.compile("^x · text to image")).click()
    expect(page.locator(".run-tab")).to_have_count(3)
    pipelines = [t["pipeline"] for t in get_json(workbench.base, "/generate/tabs")["tabs"]]
    assert pipelines == ["global:flux.json"] * 3


def test_the_assets_narrow_to_one_tabs_renders(workbench, page):
    rendered(workbench)
    choose_pipeline(workbench)
    post_json(
        workbench.base,
        "/generate/tabs",
        {"start": "blank", "pipeline": "global:flux.json", "prompts": [{"prompt": "a hare"}]},
    )
    post_json(workbench.base, "/generate/queue", {"workflow": "global:flux.json"})
    open_assets(page, workbench)
    tiles = page.locator(".gallery-tile")
    expect(tiles).to_have_count(9)
    # Two tabs but one pipeline: no tile is badged.
    expect(page.locator(".pipeline-badge")).to_have_count(0)

    page.get_by_role("button", name=re.compile("^filters")).click()
    panel = page.get_by_role("dialog", name="filters")
    panel.locator(".assets-filter", has=page.locator(".cap", has_text="generate tab")).get_by_role(
        "button", name=re.compile(r"2\s*1$")
    ).click()

    expect(tiles).to_have_count(1)
    expect(tiles.first).to_contain_text("seed")


def test_each_tile_wears_the_pipeline_that_made_it_when_there_are_two(workbench, page, tmp_path):
    rendered(workbench)
    other = json.loads((tmp_path / "workflows" / "flux.json").read_text(encoding="utf-8"))
    other["4"]["inputs"]["ckpt_name"] = "sdxl.safetensors"
    (tmp_path / "workflows" / "sdxl.json").write_text(json.dumps(other), encoding="utf-8")
    post_json(workbench.base, "/generate/queue", {"workflow": "sdxl.json"})
    open_assets(page, workbench)

    badges = page.locator(".pipeline-badge")
    expect(badges).to_have_count(16)
    expect(badges.filter(has_text=re.compile(r"^x · text to image$"))).to_have_count(8)
    expect(badges.filter(has_text=re.compile(r"^sdxl · text to image$"))).to_have_count(8)
    expect(page.locator(".gallery-tile").first).not_to_contain_text("tab 1")


def test_another_tabs_render_is_named_on_the_render_step(workbench, page):
    rendered(workbench)
    choose_pipeline(workbench)
    post_json(
        workbench.base,
        "/generate/tabs",
        {
            "start": "blank",
            "pipeline": "global:flux.json",
            "prompts": [{"prompt": "a hare"}, {"prompt": "a fox"}],
        },
    )
    reached, release = hold_comfy(workbench, at=1)
    post_json(
        workbench.base, "/renders", {"kind": "queue", "body": {"workflow": "global:flux.json"}}
    )
    assert reached.wait(10)
    put_json(workbench.base, "/generate/tabs/active", {"id": "1"})

    open_stage(page, workbench, "generate")

    also = page.locator(".also-line")
    expect(also).to_contain_text("also in the line")
    expect(_tab(page, 1).locator(".rt-ring")).to_have_count(1)
    also.locator(".also-entry").click()
    expect(_tab(page, 1)).to_have_class(re.compile(r"\bon\b"))
    release.set()
    eventually(
        lambda: all(
            e["state"] != "running" for e in get_json(workbench.base, "/renders")["entries"]
        ),
        seconds=20,
    )


def test_a_right_click_closes_the_others_and_all_leaves_a_blank_tab(workbench, page):
    rendered(workbench)
    choose_pipeline(workbench)
    for prompt in ("a hare", "an owl"):
        _second_tab(workbench, prompt)
    open_stage(page, workbench, "prompts")
    expect(page.locator(".run-tab")).to_have_count(3)

    _tab(page, 1).click(button="right")
    menu = page.get_by_role("menu", name="the tab tab 2")
    # The place's own row stays above the ways to close.
    expect(menu.get_by_role("menuitem").first).to_have_text("rename…")
    menu.get_by_role("menuitem", name="close the others").click()
    expect(page.locator(".run-tab .rt-name")).to_have_text(["tab 2"])
    expect(_tab(page, 0)).to_have_class(re.compile(r"\bon\b"))

    _second_tab(workbench, "a fox")
    page.reload()
    expect(page.locator(".run-tab")).to_have_count(2)
    _tab(page, 0).click(button="right")
    page.get_by_role("menuitem", name="close all").click()
    expect(page.locator(".run-tab")).to_have_count(1)
    expect(_tab(page, 0)).to_contain_text("no pipeline yet")


def test_an_edit_made_just_before_switching_tabs_stays_in_its_own_tab(workbench, page):
    rendered(workbench)
    choose_pipeline(workbench)
    _second_tab(workbench, "a hare")
    open_stage(page, workbench, "prompts")
    expect(page.locator(".run-tab")).to_have_count(2)

    page.locator(".prow").first.locator(".ptext").click()
    editor = page.get_by_role("group", name="edit prompt 1")
    editor.get_by_label("the prompt's text").fill("a red deer")
    # At once: the list is saved a rest after the last change, which has not passed yet.
    _tab(page, 1).locator(".rt-open").click()
    expect(page.locator(".prow .ptext")).to_have_text(["a hare"])

    def first_of(tab: str) -> str:
        return get_json(workbench.base, f"/prompts.json?tab={tab}")["prompts"][0]["prompt"]

    eventually(lambda: first_of("1") == "a red deer")
    assert first_of("2") == "a hare"


def test_every_closed_tab_that_is_kept_can_be_reopened_from_the_menu(workbench, page):
    rendered(workbench)
    choose_pipeline(workbench)
    made = []
    for _ in range(6):
        _, tabs = post_json(workbench.base, "/generate/tabs", {})
        made.append(tabs["active"])
    for tab in made:
        post_json(workbench.base, f"/generate/tabs/{tab}", {}, method="DELETE")
    open_stage(page, workbench, "generate")

    page.get_by_role("button", name="new tab").click()

    expect(page.get_by_role("menuitem", name=re.compile("^reopen "))).to_have_count(6)
