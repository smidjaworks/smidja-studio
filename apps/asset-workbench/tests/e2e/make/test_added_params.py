"""Any value of a workflow on the render step, added by name and kept for its pipeline, and which
of its inputs takes the prompt, chosen on the pipeline step (canvas 2026-12-27, C and Q)."""

from __future__ import annotations

import re
import shutil

import pytest
from conftest import SAMPLES, TrackComfyClient, capture_comfy, post_json, seed_prompts
from playwright.sync_api import expect

from e2e.conftest import eventually, open_stage

ACE = SAMPLES / "workflows" / "audio_ace_step_1_5_text_to_song.json"


@pytest.fixture
def song(workbench, tmp_path):
    seed_prompts(workbench, 1, "a boss theme")
    copy = tmp_path / "song.json"
    shutil.copyfile(ACE, copy)
    post_json(workbench.base, "/generate/import", {"path": str(copy), "scope": "project"})
    post_json(workbench.base, "/generate/pipeline", {"pipeline": "project:song.json"}, method="PUT")
    return workbench


def _params(page):
    fold = page.get_by_role("region", name="optional parameters")
    head = fold.locator(".fold-head")
    expect(head).to_be_visible()
    if head.get_attribute("aria-expanded") != "true":  # an open fold stays open over a reload
        head.click()
    return fold


def test_a_parameter_is_added_by_name_sent_kept_and_put_away(song, page):
    clients = capture_comfy(song, TrackComfyClient)
    open_stage(page, song, "generate")
    fold = _params(page)
    expect(fold.get_by_label("steps", exact=True)).to_be_visible()
    expect(fold.get_by_label("bpm", exact=True)).to_have_count(0)

    fold.get_by_role("combobox", name="add a parameter").click()
    page.get_by_label("search add a parameter").fill("bpm")
    page.get_by_role("option", name=re.compile("^bpm")).click()
    fold.get_by_label("bpm", exact=True).fill("90")
    expect(fold.locator(".fold-sum")).to_have_text("1 changed")
    expect(fold.get_by_role("button", name="bpm back to the saved 190")).to_be_visible()

    page.get_by_role("main").get_by_role("button", name=re.compile(r"^render \d+ tracks?$")).click()
    eventually(lambda: any(c.graphs for c in clients), seconds=15)
    graph = next(c.graphs[0] for c in clients if c.graphs)
    assert graph["94"]["inputs"]["bpm"] == 90

    page.wait_for_timeout(600)  # the choice is sent a moment after it is made
    page.reload()
    fold = _params(page)
    expect(fold.get_by_label("bpm", exact=True)).to_be_visible()
    fold.get_by_role("button", name="put bpm away").click()
    expect(fold.get_by_label("bpm", exact=True)).to_have_count(0)
    expect(fold.locator(".fold-sum")).to_have_text("the workflow's saved values")


def test_a_length_the_song_has_exactly_is_no_cap(song, page):
    open_stage(page, song, "generate")
    knobs = page.get_by_role("group", name="the track")
    expect(knobs.get_by_label("seconds", exact=True)).to_have_value("120")
    expect(knobs.get_by_role("button", name="fit the lyrics")).to_have_count(0)
    expect(knobs).to_contain_text("the song is exactly this long")


def test_the_pipeline_step_says_which_input_takes_the_prompt_and_takes_another(song, page):
    open_stage(page, song, "generate")
    page.get_by_role("button", name="change in pipeline").click()
    prompt = page.get_by_role("combobox", name="the prompt goes to")
    expect(prompt).to_contain_text("tags")
    expect(page.get_by_role("combobox", name="the lyrics go to")).to_contain_text("lyrics")

    prompt.click()
    page.get_by_role("option", name=re.compile("^language")).click()
    expect(prompt).to_contain_text("language")
    expect(page.get_by_text("chosen by hand, for every render of this pipeline")).to_be_visible()
    prompt.click()
    page.get_by_role("option", name="find it by itself").click()
    expect(prompt).to_contain_text("tags")
