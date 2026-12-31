"""The prompts step follows the chosen pipeline: words for an image pipeline, pictures for a
video pipeline that starts from one, words written as clips for a video pipeline that does
not; and generate starts each clip from the picture its prompt was written from."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from playwright.sync_api import expect

from e2e.conftest import (
    choose_pipeline,
    eventually,
    hold_comfy,
    open_stage,
    pick_on_filmstrip,
    seed_prompts,
)
from e2e.make.test_pipeline_kind import _video_graph, _write


def _choose(workbench, tmp_path, name, start_frame=True):
    path = _write(tmp_path, name, _video_graph(start_frame=start_frame))
    post_json(workbench.base, "/generate/import", {"path": str(path), "scope": "project"})
    post_json(workbench.base, "/generate/pipeline", {"pipeline": f"project:{name}"}, method="PUT")


def _renders(workbench):
    seed_prompts(workbench, 8, "a fox girl")
    post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})


def test_an_image_pipeline_keeps_the_words_and_writes_for_qwen(workbench, page):
    choose_pipeline(workbench)
    open_stage(page, workbench, "prompts")

    expect(page.locator(".stage-head .kind-chip")).to_contain_text("image")
    expect(page.get_by_label("anchor prompt (or a rough idea)")).to_be_visible()
    expect(page.get_by_role("region", name="source pictures")).to_have_count(0)
    expect(page.get_by_role("combobox", name="target model")).to_have_text(re.compile("qwen", re.I))


def test_a_picture_to_video_pipeline_starts_from_pictures_and_generate_starts_each_clip_from_its_own(
    workbench, page, tmp_path
):
    _renders(workbench)
    _choose(workbench, tmp_path, "wan-i2v.json")
    open_stage(page, workbench, "prompts")

    expect(page.locator(".stage-head .kind-chip")).to_contain_text("a clip from a source image")
    expect(page.get_by_role("combobox", name="target model")).to_have_text(re.compile("h3", re.I))
    panel = page.get_by_role("region", name="source pictures")
    expect(panel).to_be_visible()
    # The words fold away under the pictures, and come back when asked for.
    expect(page.get_by_label("anchor prompt (or a rough idea)")).to_have_count(0)
    page.get_by_role("button", name="or start from words").click()
    expect(page.get_by_label("anchor prompt (or a rough idea)")).to_be_visible()
    page.get_by_role("button", name="back to pictures").click()

    panel.get_by_role("button", name="choose pictures").click()
    dialog = page.get_by_role("dialog", name="choose source pictures")
    tiles = dialog.locator(".ptile-pick")
    tiles.nth(2).click()
    tiles.nth(0).click()
    expect(dialog.locator(".ptile-n")).to_have_text(["2", "1"])
    dialog.get_by_role("button", name="use 2 pictures").click()
    expect(panel.locator(".clip-pic")).to_have_count(2)

    page.get_by_role("button", name="write 2 clip prompts").click()
    rows = page.locator(".prow")
    expect(rows).to_have_count(10)
    expect(rows.nth(8).locator(".row-source-tag")).to_have_text(re.compile(r"from V\d+'s picture"))
    expect(rows.nth(8).locator(".plabel")).to_have_text(re.compile(r"V\d+ · clip"))
    # Saved as edited: wait for the list to reach the server.
    eventually(lambda: len(get_json(workbench.base, "/prompts.json")["prompts"]) == 10)

    open_stage(page, workbench, "generate")
    expect(page.locator(".source-from")).to_have_text("filled from prompts · 2 of 10")
    expect(page.get_by_text("from prompt", exact=True)).to_have_count(2)


def test_image_prompts_on_a_video_pipeline_offer_to_become_clip_prompts_from_their_renders(
    workbench, page, tmp_path
):
    _renders(workbench)
    _choose(workbench, tmp_path, "wan-i2v.json")
    open_stage(page, workbench, "prompts")

    note = page.locator(".kind-note")
    expect(note).to_contain_text("were written for pictures")
    expect(note).to_contain_text("8 renders are here to start from.")
    note.get_by_role("button", name="turn them into clip prompts").click()
    dialog = page.get_by_role("dialog", name="choose source pictures")
    expect(dialog.locator(".ptile-n")).to_have_count(8)
    dialog.get_by_role("button", name="cancel").click()

    page.get_by_role("button", name="keep them as they are").click()
    expect(note).to_have_count(0)


def test_a_video_pipeline_without_a_start_frame_takes_words_written_as_clips(
    workbench, page, tmp_path
):
    _choose(workbench, tmp_path, "wan-t2v.json", start_frame=False)
    open_stage(page, workbench, "prompts")

    expect(page.locator(".stage-head .kind-chip")).to_contain_text("a clip per prompt")
    expect(page.get_by_role("region", name="source pictures")).to_have_count(0)
    expect(
        page.get_by_label("the subject and what happens (no picture to start from)")
    ).to_be_visible()
    expect(page.get_by_role("combobox", name="target model")).to_have_text(re.compile("h3", re.I))
    page.locator("textarea").first.fill("a fox girl runs through snow")
    expect(page.get_by_role("button", name=re.compile(r"^write \d+$"))).to_be_enabled()


def test_choosing_pictures_shows_the_prompt_each_was_made_from(workbench, page, tmp_path):
    _renders(workbench)
    _choose(workbench, tmp_path, "wan-i2v.json")
    open_stage(page, workbench, "prompts")

    page.get_by_role("region", name="source pictures").get_by_role(
        "button", name="choose pictures"
    ).click()
    dialog = page.get_by_role("dialog", name="choose source pictures")
    expect(dialog.locator(".ptile-pick").first).to_have_attribute(
        "title", re.compile(r"a sprite variation \d")
    )
    pane = dialog.get_by_role("complementary", name="the picture's prompt")
    # A wide dialog opens with a picture under the pointer the button was pressed with.
    page.mouse.move(2, 2)
    expect(pane).to_contain_text("point at a picture")

    tile = dialog.locator(".ptile-pick").nth(2)
    tile.hover()
    expect(pane.locator(".pick-detail-prompt")).to_have_text(re.compile(r"a sprite variation \d"))
    expect(pane).to_contain_text("seed")


def test_an_edited_base_prompt_is_what_the_clip_is_written_from_and_the_row_shows_it(
    workbench, page, tmp_path
):
    _renders(workbench)
    _choose(workbench, tmp_path, "wan-i2v.json")
    open_stage(page, workbench, "prompts")
    panel = page.get_by_role("region", name="source pictures")
    panel.get_by_role("button", name="choose pictures").click()
    dialog = page.get_by_role("dialog", name="choose source pictures")
    dialog.locator(".ptile-pick").first.click()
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


def test_the_start_frame_picker_on_generate_shows_each_picture_s_prompt(workbench, page, tmp_path):
    _renders(workbench)
    _choose(workbench, tmp_path, "wan-i2v.json")
    open_stage(page, workbench, "generate")

    page.get_by_role("button", name="choose from assets").click()
    dialog = page.get_by_role("dialog", name=re.compile("^choose"))
    expect(dialog.locator(".ptile-pick").first).to_have_attribute(
        "title", re.compile(r"a sprite variation \d")
    )
    dialog.locator(".ptile-pick").nth(1).hover()
    expect(dialog.get_by_role("complementary", name="the picture's prompt")).to_contain_text(
        "a sprite variation"
    )


def test_generate_shows_the_prompt_each_clip_was_written_from_while_choosing_and_rendering(
    workbench, page, tmp_path
):
    _renders(workbench)
    _choose(workbench, tmp_path, "wan-i2v.json")
    open_stage(page, workbench, "prompts")
    panel = page.get_by_role("region", name="source pictures")
    panel.get_by_role("button", name="choose pictures").click()
    dialog = page.get_by_role("dialog", name="choose source pictures")
    dialog.locator(".ptile-pick").first.click()
    dialog.get_by_role("button", name="use 1 picture").click()
    panel.get_by_role("button", name="base prompt").click()
    panel.get_by_label("base prompt for picture 1").fill("a fox girl in a red cloak, side view")
    page.get_by_role("button", name="write 1 clip prompt").click()
    expect(page.locator(".prow")).to_have_count(9)
    # Saved as edited: wait for the list to reach the server.
    eventually(lambda: len(get_json(workbench.base, "/prompts.json")["prompts"]) == 9)

    open_stage(page, workbench, "generate")
    clip = page.get_by_role("list", name="prompts").get_by_role("button").last
    clip.click()
    detail = page.get_by_role("region", name="the selected prompt's picture")
    expect(detail.get_by_label("written from")).to_have_text("a fox girl in a red cloak, side view")
    expect(detail).to_contain_text("edited on the prompts step")

    # A picture put on the row by hand is not what the clip was written from.
    pick_on_filmstrip(page, 3)
    clip.click()
    expect(detail.get_by_label("picture's prompt")).to_have_text(
        re.compile(r"a sprite variation \d")
    )
    expect(detail.get_by_label("written from")).to_have_count(0)

    page.get_by_role("radio", name="same for every prompt").click()
    page.get_by_role("button", name="choose from assets").click()
    page.get_by_role("dialog", name=re.compile("^choose")).locator(".ptile-pick").first.click()
    expect(page.locator(".source-field").get_by_label("picture's prompt")).to_have_text(
        re.compile(r"a sprite variation \d")
    )

    reached, release = hold_comfy(workbench, at=1)
    page.get_by_role("region", name="render").get_by_role("button").last.click()
    assert reached.wait(10)
    expect(page.locator(".rprompt").last.get_by_label("written from")).to_have_text(
        "a fox girl in a red cloak, side view"
    )
    release.set()
    expect(page.get_by_text("this run")).to_be_visible(timeout=15000)
    expect(page.locator(".rprompt").last.get_by_label("written from")).to_have_text(
        "a fox girl in a red cloak, side view"
    )
