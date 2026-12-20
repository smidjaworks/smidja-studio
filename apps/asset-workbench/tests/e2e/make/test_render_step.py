"""The render step in one column (canvas D3 A2): the essentials always on screen, the rest folded
to a line each (palette, sweep, optional parameters), and the render bar's blocker pointing at
the slot in the way."""

from __future__ import annotations

import re

from conftest import post_json, seed_prompts
from playwright.sync_api import expect

from e2e.conftest import choose_pipeline, open_stage


def test_seed_strategy_and_scope_are_on_screen_without_opening_anything(workbench, page):
    choose_pipeline(workbench)
    seed_prompts(workbench, 2)
    open_stage(page, workbench, "generate")

    setup = page.get_by_role("region", name="what and how to render")
    expect(setup.get_by_role("combobox", name="seed strategy")).to_be_visible()
    expect(setup.get_by_role("combobox", name="seed scope")).to_be_visible()
    expect(setup.get_by_label("images per prompt")).to_be_visible()
    expect(setup.get_by_role("button", name="random seed")).to_be_visible()
    # each control is as wide as its column, its value readable (a stray `.dd-box` rule once
    # shrank every dropdown and number field in the app to 14px)
    for name in ("seed strategy", "seed scope"):
        box = setup.get_by_role("combobox", name=name).bounding_box()
        assert box and box["width"] > 100, (name, box)
    expect(setup.get_by_role("combobox", name="seed strategy")).to_contain_text("increment")
    # everything else starts folded, each saying on one line what it is set to
    expect(page.locator(".render-folds .fold.open")).to_have_count(0)
    expect(page.get_by_role("button", name=re.compile(r"^palette\s+off"))).to_be_visible()
    expect(page.get_by_role("button", name=re.compile(r"^sweep\s+off"))).to_be_visible()
    expect(
        page.get_by_role("button", name=re.compile(r"^optional parameters\s+the workflow's saved"))
    ).to_be_visible()
    # the pipeline is named, with the way back to its step
    setup.get_by_role("button", name="change in pipeline").click()
    expect(page).to_have_url(re.compile(r"/pipeline"))


def test_the_palette_fold_says_what_it_holds_and_its_pin_outlives_a_reload(workbench, page):
    choose_pipeline(workbench)
    seed_prompts(workbench, 2)
    open_stage(page, workbench, "generate")

    fold = page.get_by_role("region", name="palette")
    fold.get_by_role("button", name=re.compile(r"^palette\s+off")).click()
    fold.get_by_text("use a palette").click()
    fold.get_by_role("button", name="add a colour").click()
    summary = fold.locator(".fold-sum")
    expect(summary).to_have_text("1 colour · in the prompt")
    expect(summary).to_have_class(re.compile(r"\bchanged\b"))

    fold.get_by_role("button", name="pin palette open").click()
    expect(fold.get_by_role("button", name="pin palette open")).to_have_attribute(
        "aria-pressed", "true"
    )
    # pinned, the head does not fold it
    fold.locator(".fold-head").click()
    expect(fold.get_by_role("group", name="palette")).to_be_visible()

    page.reload()
    open_stage(page, workbench, "generate")
    fold = page.get_by_role("region", name="palette")
    expect(fold.get_by_role("group", name="palette")).to_be_visible()
    expect(fold.get_by_role("button", name="pin palette open")).to_have_attribute(
        "aria-pressed", "true"
    )
    expect(fold.locator(".fold-sum")).to_have_class(re.compile(r"\bchanged\b"))

    # unpinned (the same button, one label, its pressed state saying it holds), it folds again, and stays folded across a reload
    fold.get_by_role("button", name="pin palette open").click()
    fold.locator(".fold-head").click()
    expect(fold.get_by_role("group", name="palette")).to_have_count(0)
    page.reload()
    open_stage(page, workbench, "generate")
    expect(page.get_by_role("group", name="palette")).to_have_count(0)
    expect(page.get_by_role("button", name="pin palette open")).to_be_visible()


def test_the_blocker_pill_takes_the_focus_to_the_slot_in_the_way(workbench, page, tmp_path):
    from make.test_source_images import _first_image, _img2img

    ref = _img2img(workbench, tmp_path)
    _first_image(workbench)
    post_json(workbench.base, "/generate/pipeline", {"pipeline": ref}, method="PUT")
    open_stage(page, workbench, "generate")

    slot = page.locator(".source-field").filter(has_text="the character")
    expect(slot).to_have_class(re.compile(r"\bwarn\b"))
    expect(slot).to_contain_text("the character · needed to render")

    bar = page.get_by_role("region", name="render", exact=True)
    pill = bar.get_by_role("button", name=re.compile("choose a source image"))
    pill.click()
    focused = page.locator(":focus")
    expect(focused).to_have_text(re.compile("choose from assets"))
    assert page.evaluate("() => !!document.activeElement.closest('.source-field.warn')")

    # one per prompt: the pill goes to the first prompt still without a picture
    page.get_by_role("radio", name="one per prompt").click()
    pill = bar.get_by_role("button", name=re.compile("still need"))
    pill.click()
    expect(page.locator(":focus")).to_have_attribute("aria-label", re.compile(r"^prompt 1:"))
