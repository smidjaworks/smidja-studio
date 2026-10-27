"""The palette of the generate step: off until switched on, then its colours go after every prompt."""

from __future__ import annotations

import re

from conftest import get_json
from playwright.sync_api import expect

from e2e.conftest import choose_pipeline, eventually, open_stage, seed_prompts


def test_the_palette_is_off_until_switched_on_and_then_its_colours_go_after_every_prompt(
    workbench, page
):
    choose_pipeline(workbench)
    seed_prompts(workbench, 2)
    open_stage(page, workbench, "generate")

    button = page.get_by_role("button", name=re.compile(r"^palette\s+off"))
    expect(button).to_be_visible()
    button.click()
    panel = page.get_by_role("dialog", name="palette")
    # while off, the panel holds only its switch: no colours, no choices to confuse
    expect(panel.get_by_text("off: renders ignore it completely")).to_be_visible()
    expect(panel.get_by_role("button", name="add a colour")).to_have_count(0)
    expect(panel.get_by_text("snap the results to the palette")).to_have_count(0)

    # an off palette changes nothing about a render
    before = len(get_json(workbench.base, "/generate/images.json")["images"])
    page.keyboard.press("Escape")
    page.get_by_role("main").get_by_role("button", name=re.compile(r"^render \d+ images$")).click()
    eventually(lambda: len(get_json(workbench.base, "/generate/images.json")["images"]) > before)
    plain = get_json(workbench.base, "/generate/images.json")["images"][before:]
    assert plain and not any("palette" in i["prompt"] for i in plain)

    page.get_by_role("button", name=re.compile(r"^palette\s+off")).click()
    panel.get_by_text("use a palette").click()
    panel.get_by_role("button", name="add a colour").click()
    expect(panel.get_by_text("1 colour", exact=True)).to_be_visible()
    # the colours are the project's: they are still there after a reload
    page.reload()
    open_stage(page, workbench, "generate")
    expect(page.get_by_role("button", name="palette").first).to_contain_text("palette")
    expect(page.get_by_role("button", name=re.compile(r"^palette\s+off"))).to_have_count(0)

    before = len(get_json(workbench.base, "/generate/images.json")["images"])
    page.get_by_role("main").get_by_role("button", name=re.compile(r"^render \d+ images$")).click()
    eventually(lambda: len(get_json(workbench.base, "/generate/images.json")["images"]) > before)
    made = get_json(workbench.base, "/generate/images.json")["images"][before:]
    assert made and all(i["prompt"].endswith("colour palette: grey (#808080)") for i in made), [
        i["prompt"] for i in made
    ]
