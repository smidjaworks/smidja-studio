"""The prompts step follows the chosen pipeline: words for an image pipeline, pictures for a
video pipeline that starts from one, words written as clips for a video pipeline that does
not; and generate starts each clip from the picture its prompt was written from."""

from __future__ import annotations

import re

from playwright.sync_api import expect

from conftest import post_json
from test_pipeline_kind import _video_graph, _write


def _choose(workbench, tmp_path, name, start_frame=True):
    path = _write(tmp_path, name, _video_graph(start_frame=start_frame))
    post_json(workbench.base, "/generate/import", {"path": str(path), "scope": "project"})
    post_json(workbench.base, "/generate/pipeline", {"pipeline": f"project:{name}"}, method="PUT")


def _renders(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a fox girl", "count": 8})
    post_json(workbench.base, "/prompts/save", {})
    post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})


def test_an_image_pipeline_keeps_the_words_and_writes_for_qwen(workbench, page):
    post_json(workbench.base, "/generate/pipeline", {"pipeline": "global:flux.json"}, method="PUT")
    page.goto(f"{workbench.base}/?stage=prompts")

    expect(page.locator(".stage-head .kind-chip")).to_contain_text("image")
    expect(page.get_by_text("anchor prompt (or a rough idea)")).to_be_visible()
    expect(page.get_by_role("region", name="source pictures")).to_have_count(0)
    expect(page.get_by_role("combobox", name="target model")).to_have_text(re.compile("qwen"))
    assert page.problems == []


def test_a_picture_to_video_pipeline_starts_from_pictures_and_generate_starts_each_clip_from_its_own(workbench, page, tmp_path):
    _renders(workbench)
    _choose(workbench, tmp_path, "wan-i2v.json")
    page.goto(f"{workbench.base}/?stage=prompts")

    expect(page.locator(".stage-head .kind-chip")).to_contain_text("a clip from a picture")
    expect(page.get_by_role("combobox", name="target model")).to_have_text(re.compile("h3"))
    panel = page.get_by_role("region", name="source pictures")
    expect(panel).to_be_visible()
    # The words fold away under the pictures, and come back when asked for.
    expect(page.get_by_text("anchor prompt (or a rough idea)")).to_have_count(0)
    page.get_by_role("button", name="or start from words").click()
    expect(page.get_by_text("anchor prompt (or a rough idea)")).to_be_visible()
    page.get_by_role("button", name="back to pictures").click()

    panel.get_by_role("button", name="choose from renders").click()
    dialog = page.get_by_role("dialog", name="choose source pictures")
    tiles = dialog.locator(".sp-tile")
    tiles.nth(2).click()
    tiles.nth(0).click()
    expect(dialog.locator(".sp-n")).to_have_text(["2", "1"])
    dialog.get_by_role("button", name="use 2 pictures").click()
    expect(panel.locator(".clip-pic")).to_have_count(2)

    page.get_by_role("button", name="write 2 clip prompts").click()
    rows = page.locator(".prow")
    expect(rows).to_have_count(10)
    expect(rows.nth(8).locator(".row-source-tag")).to_have_text(re.compile(r"from V\d+'s picture"))
    expect(rows.nth(8).locator(".plabel")).to_have_text(re.compile(r"V\d+ · clip"))
    page.get_by_role("button", name="save prompts").click()

    page.goto(f"{workbench.base}/?stage=generate")
    expect(page.locator(".source-from")).to_have_text("filled from prompts · 2 of 10")
    expect(page.get_by_text("from prompt", exact=True)).to_have_count(2)
    assert page.problems == []


def test_image_prompts_on_a_video_pipeline_offer_to_become_clip_prompts_from_their_renders(workbench, page, tmp_path):
    _renders(workbench)
    _choose(workbench, tmp_path, "wan-i2v.json")
    page.goto(f"{workbench.base}/?stage=prompts")

    note = page.locator(".kind-note")
    expect(note).to_contain_text("were written for pictures")
    expect(note).to_contain_text("8 of their renders are here")
    note.get_by_role("button", name="turn them into clip prompts").click()
    dialog = page.get_by_role("dialog", name="choose source pictures")
    expect(dialog.locator(".sp-n")).to_have_count(8)
    dialog.get_by_role("button", name="cancel").click()

    page.get_by_role("button", name="keep them as they are").click()
    expect(note).to_have_count(0)
    assert page.problems == []


def test_a_video_pipeline_without_a_start_frame_takes_words_written_as_clips(workbench, page, tmp_path):
    _choose(workbench, tmp_path, "wan-t2v.json", start_frame=False)
    page.goto(f"{workbench.base}/?stage=prompts")

    expect(page.locator(".stage-head .kind-chip")).to_contain_text("a clip per prompt")
    expect(page.get_by_role("region", name="source pictures")).to_have_count(0)
    expect(page.get_by_text("anchor: the subject and what happens")).to_be_visible()
    expect(page.get_by_role("combobox", name="target model")).to_have_text(re.compile("h3"))
    page.locator("textarea").first.fill("a fox girl runs through snow")
    expect(page.get_by_role("button", name="generate", exact=True)).to_be_enabled()
    assert page.problems == []


def test_choosing_pictures_shows_the_prompt_each_was_made_from(workbench, page, tmp_path):
    _renders(workbench)
    _choose(workbench, tmp_path, "wan-i2v.json")
    page.goto(f"{workbench.base}/?stage=prompts")

    page.get_by_role("region", name="source pictures").get_by_role("button", name="choose from renders").click()
    dialog = page.get_by_role("dialog", name="choose source pictures")
    expect(dialog.locator(".sp-tile .pk-cap").first).to_have_text(re.compile(r"a sprite variation \d"))
    pane = dialog.get_by_role("complementary", name="the picture's prompt")
    expect(pane).to_contain_text("point at a picture")

    tile = dialog.locator(".sp-tile").nth(2)
    tile.hover()
    expect(pane.locator(".pick-detail-prompt")).to_have_text(tile.locator(".pk-cap").inner_text())
    expect(pane).to_contain_text("seed")
    assert page.problems == []


def test_an_edited_base_prompt_is_what_the_clip_is_written_from_and_the_row_shows_it(workbench, page, tmp_path):
    _renders(workbench)
    _choose(workbench, tmp_path, "wan-i2v.json")
    page.goto(f"{workbench.base}/?stage=prompts")
    panel = page.get_by_role("region", name="source pictures")
    panel.get_by_role("button", name="choose from renders").click()
    dialog = page.get_by_role("dialog", name="choose source pictures")
    dialog.locator(".sp-tile").first.click()
    dialog.get_by_role("button", name="use 1 picture").click()

    panel.get_by_role("button", name="base prompt").click()
    base = panel.get_by_label("base prompt for picture 1")
    expect(base).to_have_value(re.compile(r"a sprite variation \d"))
    base.fill("a fox girl in a red cloak, side view")
    expect(panel).to_contain_text("edited")
    page.get_by_role("button", name="write 1 clip prompt").click()

    row = page.locator(".prow").last
    row.get_by_role("button", name="base", exact=True).click()
    expect(row.get_by_label("written from")).to_have_text("a fox girl in a red cloak, side view")
    assert page.problems == []


def test_the_start_frame_picker_on_generate_shows_each_picture_s_prompt(workbench, page, tmp_path):
    _renders(workbench)
    _choose(workbench, tmp_path, "wan-i2v.json")
    page.goto(f"{workbench.base}/?stage=generate")

    page.get_by_role("button", name="choose from gallery").click()
    dialog = page.get_by_role("dialog", name=re.compile("^choose"))
    expect(dialog.locator(".pk-cap").first).to_have_text(re.compile(r"a sprite variation \d"))
    dialog.locator(".sp-tile").nth(1).hover()
    expect(dialog.get_by_role("complementary", name="the picture's prompt")).to_contain_text("a sprite variation")
    assert page.problems == []
