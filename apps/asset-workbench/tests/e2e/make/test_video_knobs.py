"""Generate's how card for a video pipeline shows the clip's own knobs, from where the
pipeline's graph holds them (here ComfyUI's MiniMax H3 template), and a render sends them."""

from __future__ import annotations

import re
import shutil

from conftest import SAMPLES, MediaComfyClient, post_json
from playwright.sync_api import expect

from e2e.conftest import choose_pipeline, eventually, open_stage, seed_prompts

H3 = SAMPLES / "workflows" / "video_minimax_h3_image_to_video.json"


def _h3(workbench, tmp_path):
    seed_prompts(workbench, 2, "a fox girl")
    _, made = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    copy = tmp_path / "MiniMax_H3.json"
    shutil.copyfile(H3, copy)
    post_json(workbench.base, "/generate/import", {"path": str(copy), "scope": "project"})
    post_json(
        workbench.base, "/generate/pipeline", {"pipeline": "project:MiniMax_H3.json"}, method="PUT"
    )
    return made["images"][0]["id"]


def test_the_h3_card_shows_size_by_aspect_duration_in_frames_steps_and_a_fixed_frame_rate(
    workbench, page, tmp_path
):
    _h3(workbench, tmp_path)
    open_stage(page, workbench, "generate")

    knobs = page.get_by_role("group", name="the clip")
    expect(knobs.get_by_role("combobox", name="aspect ratio")).to_have_text(re.compile("1:1"))
    expect(knobs).to_contain_text("≈ 704 × 704")
    expect(knobs).to_contain_text("→ 107 frames ≈ 4.46 s")
    expect(knobs).to_contain_text("24 fps · fixed")
    expect(page.get_by_text("set by the aspect ratio and megapixels above")).to_be_visible()

    knobs.get_by_label("duration").fill("10")
    expect(knobs).to_contain_text("→ 243 frames ≈ 10.13 s")
    expect(page.get_by_role("region", name="render", exact=True)).to_contain_text("≈ 10.1 s each")

    # Steps are in the card, so the optional parameters do not show them again.
    page.get_by_role("button", name=re.compile(r"^optional parameters")).click()
    expect(page.get_by_label("scheduler", exact=True)).to_be_visible()
    expect(page.get_by_label("steps", exact=True)).to_have_count(1)


def test_a_render_sends_the_clip_s_knobs_to_their_nodes(workbench, page, tmp_path):
    _h3(workbench, tmp_path)
    clients = []

    def make():
        clients.append(MediaComfyClient())
        return clients[-1]

    workbench.fakes.comfy = make
    open_stage(page, workbench, "generate")
    knobs = page.get_by_role("group", name="the clip")
    knobs.get_by_label("duration").fill("6")
    knobs.get_by_label("megapixels").fill("0.75")
    knobs.get_by_label("steps").fill("25")
    page.get_by_role("button", name="choose from assets").click()
    page.get_by_role("dialog", name=re.compile("^choose")).locator(".ptile-pick").first.click()

    page.get_by_role("main").get_by_role("button", name=re.compile(r"^render \d+ clips?$")).click()

    # The button is enabled again before the click's render has reached ComfyUI as often as
    # after; what to wait for is the graph ComfyUI was sent.
    eventually(lambda: any(c.graphs for c in clients), seconds=15)
    graph = next(c.graphs[0] for c in clients if c.graphs)
    assert graph["105:111"]["inputs"]["value"] == 6
    assert graph["115"]["inputs"]["megapixels"] == 0.75
    assert graph["105:9"]["inputs"]["steps"] == 25


def test_a_picture_pipeline_s_card_has_no_clip_knobs(workbench, page):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a fox girl", "count": 2})
    choose_pipeline(workbench)
    open_stage(page, workbench, "generate")

    expect(page.get_by_label("size (optional, WxH)")).to_be_visible()
    expect(page.get_by_role("group", name="the clip")).to_have_count(0)
