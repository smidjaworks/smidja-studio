"""The character bar of the generate step: pick a catalog character, and its description goes
in front of every prompt of the next render."""

from __future__ import annotations

import re

from conftest import get_json, post_json, render, seed_prompts
from playwright.sync_api import expect

from e2e.conftest import choose_pipeline, eventually, open_stage


def make_character(workbench, description="a red fox girl, green scarf"):
    ids = [image["id"] for image in render(workbench, save=False)[:2]]
    status, answer = post_json(
        workbench.base,
        "/catalog/characters/from-images",
        {"name": "Mira", "render_ids": ids, "description": description},
    )
    assert status == 200, answer


def test_the_bar_is_absent_with_no_character_and_puts_the_description_before_every_prompt(
    workbench, page
):
    choose_pipeline(workbench)
    seed_prompts(workbench, 2)
    open_stage(page, workbench, "generate")
    expect(page.get_by_role("region", name="generate with a character")).to_have_count(0)

    make_character(workbench)
    open_stage(page, workbench, "generate")
    bar = page.get_by_role("region", name="generate with a character")
    expect(bar).to_be_visible()

    page.get_by_role("combobox", name="character", exact=True).click()
    page.get_by_role("option", name="Mira").click()
    expect(bar.get_by_role("button", name="add description")).to_have_attribute(
        "aria-pressed", "true"
    )
    expect(bar.get_by_role("button", name="reference 1")).to_have_attribute("aria-pressed", "true")
    # an image pipeline starts from no picture: the bar says only the description is used
    expect(bar).to_contain_text("only the description is used")

    before = len(get_json(workbench.base, "/generate/images.json")["images"])
    page.get_by_role("main").get_by_role("button", name=re.compile(r"^render \d+ images$")).click()
    eventually(lambda: len(get_json(workbench.base, "/generate/images.json")["images"]) > before)
    made = get_json(workbench.base, "/generate/images.json")["images"][before:]
    assert made
    assert all(i["prompt"].startswith("a red fox girl, green scarf, ") for i in made), [
        i["prompt"] for i in made
    ]
