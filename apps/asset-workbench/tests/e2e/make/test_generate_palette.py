"""The palette of the generate step: off until switched on, then its colours go after every prompt."""

from __future__ import annotations

import re

from conftest import get_json, post_json, seed_prompts
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import choose_pipeline, eventually, open_stage


def test_the_palette_is_off_until_switched_on_and_then_its_colours_go_after_every_prompt(
    workbench, page
):
    choose_pipeline(workbench)
    seed_prompts(workbench, 2)
    open_stage(page, workbench, "generate")

    head = page.get_by_role("button", name=re.compile(r"^palette\s+off"))
    expect(head).to_be_visible()
    head.click()
    panel = page.get_by_role("group", name="palette")
    # while off, the fold holds only its switch: no colours, no choices to confuse
    expect(panel.get_by_text("off: renders ignore it completely")).to_be_visible()
    expect(panel.get_by_role("button", name="add a colour")).to_have_count(0)
    expect(panel.get_by_text("snap the results to the palette")).to_have_count(0)

    # an off palette changes nothing about a render
    before = len(get_json(workbench.base, "/generate/images.json")["images"])
    page.get_by_role("main").get_by_role("button", name=re.compile(r"^render \d+ images$")).click()
    eventually(lambda: len(get_json(workbench.base, "/generate/images.json")["images"]) > before)
    plain = get_json(workbench.base, "/generate/images.json")["images"][before:]
    assert plain and not any("palette" in i["prompt"] for i in plain)

    panel.get_by_text("use a palette").click()
    panel.get_by_role("button", name="add a colour").click()
    expect(panel.get_by_text("1 colour", exact=True)).to_be_visible()
    # the colours are the project's: they are still there after a reload
    page.reload()
    open_stage(page, workbench, "generate")
    expect(page.get_by_role("button", name=re.compile(r"^palette\s+1 colour"))).to_be_visible()
    expect(page.get_by_role("button", name=re.compile(r"^palette\s+off"))).to_have_count(0)

    before = len(get_json(workbench.base, "/generate/images.json")["images"])
    page.get_by_role("main").get_by_role("button", name=re.compile(r"^render \d+ images$")).click()
    eventually(lambda: len(get_json(workbench.base, "/generate/images.json")["images"]) > before)
    made = get_json(workbench.base, "/generate/images.json")["images"][before:]
    assert made and all(i["prompt"].endswith("colour palette: grey (#808080)") for i in made), [
        i["prompt"] for i in made
    ]


def test_from_an_image_keeps_the_accents_unless_told_to_fold_them(workbench, page):
    choose_pipeline(workbench)
    seed_prompts(workbench, 2)
    _, made = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    picture = Image.new("RGBA", (100, 4))
    for at, colour in enumerate([(232, 196, 170), (190, 40, 30), (40, 30, 50), (30, 120, 230)]):
        picture.paste((*colour, 255), (at * 25, 0, at * 25 + 25, 4))
    for image in made["images"]:
        picture.save(image["file"])
    open_stage(page, workbench, "generate")
    page.get_by_role("button", name=re.compile(r"^palette\s+off")).click()
    panel = page.get_by_role("group", name="palette")
    panel.get_by_text("use a palette").click()

    accents = panel.get_by_role("group", name="small bright colours")
    expect(accents.get_by_role("button", name="keep accents")).to_have_attribute(
        "aria-pressed", "true"
    )
    accents.get_by_role("button", name="fold them").click()

    panel.get_by_role("button", name="from an image").click()
    with page.expect_request("**/generate/palette/extract") as asked:
        page.get_by_role("dialog").locator("img").first.click()
    assert asked.value.post_data_json["accents"] == "fold"
    expect(panel.get_by_text("4 colours", exact=True)).to_be_visible()

    # the choice is the palette's: still there after a reload
    page.reload()
    open_stage(page, workbench, "generate")
    head = page.get_by_role("button", name=re.compile(r"^palette\s+4 colours"))
    # the fold remembers it was open; open it only if it is not
    expect(head).to_be_visible()
    if head.get_attribute("aria-expanded") != "true":
        head.click()
    expect(
        page.get_by_role("group", name="small bright colours").get_by_role(
            "button", name="fold them"
        )
    ).to_have_attribute("aria-pressed", "true")
