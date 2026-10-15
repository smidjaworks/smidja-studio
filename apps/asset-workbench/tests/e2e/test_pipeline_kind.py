"""What kind of thing a pipeline makes, on every screen that shows one: the dialog's cards
and side panel, the import banner, the pipeline step, the stepper, generate, and the
describe pipeline lists."""

from __future__ import annotations

import json
import re
from pathlib import Path

from playwright.sync_api import expect

from conftest import WORKFLOW, get_json, post_json
from test_page_smoke import open_refine


def _video_graph(start_frame: bool = True) -> dict:
    graph = json.loads(json.dumps(WORKFLOW))
    del graph["9"]
    graph["12"] = {"class_type": "VHS_VideoCombine", "inputs": {"images": ["8", 0], "frame_rate": 16}}
    if start_frame:
        graph["10"] = {"class_type": "LoadImage", "inputs": {"image": "start.png"}, "_meta": {"title": "start frame"}}
    return graph


def _write(tmp_path, name, graph) -> Path:
    path = tmp_path / name
    path.write_text(json.dumps(graph), encoding="utf-8")
    return path


def test_a_card_wears_its_kind_and_the_side_panel_says_why_and_takes_a_correction(workbench, page, tmp_path):
    path = _write(tmp_path, "wan-i2v.json", _video_graph())
    post_json(workbench.base, "/generate/import", {"path": str(path), "scope": "project"})
    page.goto(f"{workbench.base}/?stage=pipeline")
    dialog = page.locator(".dialog[aria-label='choose a pipeline']")

    card = dialog.get_by_role("button", name=re.compile("wan-i2v.json"))
    expect(card.locator(".kind-tag.k-video")).to_have_text("video")
    expect(card).to_contain_text("a clip from a source image")
    expect(dialog.get_by_role("button", name=re.compile("flux.json")).locator(".kind-tag")).to_have_text("image")
    expect(dialog.get_by_role("button", name=re.compile("describe-qwen3vl.json")).locator(".kind-tag")).to_have_text("text")

    card.click()
    facts = dialog.locator(".facts")
    expect(facts).to_contain_text("a clip per prompt")
    expect(facts).to_contain_text("video, because it saves with VHS_VideoCombine")

    # The guess is wrong for this file: say it is an image pipeline.
    fix = dialog.get_by_role("combobox", name="treat it as")
    expect(fix).to_have_text("video (the guess)")
    fix.click()
    page.get_by_role("option", name="image", exact=True).click()
    expect(card.locator(".kind-tag")).to_have_text("image")
    expect(facts).to_contain_text("image, because it was set by hand; the graph looks like video")
    expect(page.locator(".snackbar")).to_contain_text("wan-i2v.json is treated as image now")
    by_ref = {w["ref"]: w for w in get_json(workbench.base, "/generate/workflows")["workflows"]}
    assert by_ref["project:wan-i2v.json"]["type"] == "image"

    fix.click()
    page.get_by_role("option", name="video (the guess)").click()
    expect(card.locator(".kind-tag")).to_have_text("video")

    # A starter is the app's own file: it is added first, not corrected in place.
    dialog.get_by_role("button", name=re.compile("sdxl-txt2img.json")).click()
    expect(dialog.get_by_role("combobox", name="treat it as")).to_have_count(0)
    expect(dialog.get_by_role("button", name="add to this project")).to_be_visible()
    assert page.problems == []


def test_importing_a_workflow_says_what_kind_it_is_and_why(workbench, page, tmp_path):
    folder = tmp_path / "downloads"
    folder.mkdir()
    _write(folder, "wan-i2v.json", _video_graph())
    page.goto(f"{workbench.base}/?stage=pipeline")
    dialog = page.locator(".dialog[aria-label='choose a pipeline']")

    dialog.get_by_role("button", name=re.compile("import workflow")).click()
    # The first listing (the default folder) lands before the typed one, not over it.
    expect(dialog.locator(".browse-list li").first).to_be_visible()
    path = dialog.get_by_label("path")
    path.fill(str(folder))
    path.press("Enter")
    dialog.locator(".browse-list").get_by_role("button", name=re.compile("wan-i2v.json")).click()

    expect(page.locator(".snackbar")).to_contain_text(
        "imported wan-i2v.json into this project: a video pipeline, since it saves with VHS_VideoCombine")
    assert page.problems == []


def test_a_chosen_video_pipeline_says_its_clips_come_back_and_build_extracts_a_clip_s_frames_and_the_stepper_shows_its_kind(workbench, page, tmp_path):
    path = _write(tmp_path, "wan.json", _video_graph(start_frame=False))
    post_json(workbench.base, "/generate/import", {"path": str(path), "scope": "project"})
    post_json(workbench.base, "/generate/pipeline", {"pipeline": "project:wan.json"}, method="PUT")
    page.goto(f"{workbench.base}/?stage=pipeline")

    expect(page.locator(".preset.on.static .kind-tag")).to_have_text("video")
    outcome = page.get_by_role("region", name="what happens to what it makes")
    expect(outcome.locator(".outcome-step.ok")).to_have_count(4)
    expect(outcome.locator(".outcome-step.ok").nth(2)).to_contain_text("plays in the viewer")
    expect(outcome.locator(".outcome-step.ok").nth(3)).to_contain_text("build sprites on a clip extracts its frames")

    note = page.locator(".step").filter(has=page.locator(".step-name", has_text=re.compile("^pipeline$"))).locator(".step-note")
    expect(note).to_have_text("wan")
    expect(note.locator(".k-icon.k-video")).to_have_count(1)
    assert page.problems == []


def test_an_image_pipeline_says_everything_it_makes_comes_back(workbench, page):
    post_json(workbench.base, "/generate/pipeline", {"pipeline": "global:flux.json"}, method="PUT")
    page.goto(f"{workbench.base}/?stage=pipeline")

    outcome = page.get_by_role("region", name="what happens to what it makes")
    expect(outcome.locator(".outcome-step.ok")).to_have_count(4)
    expect(outcome.locator(".outcome-step.warn")).to_have_count(0)
    assert page.problems == []


def test_generate_wears_the_kind_and_its_source_image_hint_reads_as_words(workbench, page, tmp_path):
    path = _write(tmp_path, "wan-i2v.json", _video_graph())
    post_json(workbench.base, "/generate/import", {"path": str(path), "scope": "project"})
    post_json(workbench.base, "/generate/pipeline", {"pipeline": "project:wan-i2v.json"}, method="PUT")
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 3})
    post_json(workbench.base, "/prompts/save", {})
    page.goto(f"{workbench.base}/?stage=generate")

    expect(page.locator(".preset.on.static .kind-tag")).to_have_text("video")
    expect(page.get_by_text("this workflow starts from a picture; choose one from the gallery to render")).to_be_visible()
    # Counted in the pipeline's own word.
    expect(page.get_by_label("clips per prompt")).to_be_visible()
    expect(page.get_by_role("region", name="render", exact=True)).to_contain_text("8 prompts × 1 clip = 8 renders")
    expect(page.get_by_role("button", name="render 8 clips")).to_be_visible()
    assert page.problems == []


def test_a_describe_pipeline_option_says_what_it_does_and_where_it_is_kept(workbench, page, tmp_path):
    starter = Path(__file__).parents[2] / "src/asset_workbench/starters/describe-qwen3vl.json"
    copy = _write(tmp_path, "describe-copy.json", json.loads(starter.read_text(encoding="utf-8")))
    post_json(workbench.base, "/generate/import", {"path": str(copy), "scope": "project"})
    panel = open_refine(workbench, page)

    panel.get_by_role("combobox", name="describe pipeline").click()
    expect(page.get_by_role("option", name=re.compile("describe-copy.json"))).to_contain_text(
        "text · reads a picture, answers in words · this project")
    expect(page.get_by_role("option", name=re.compile("describe-qwen3vl.json"))).to_contain_text("bundled starter")
    assert page.problems == []


def test_the_pipeline_step_says_what_one_render_is_read_from_the_graph(workbench, page, tmp_path):
    path = _write(tmp_path, "wan-i2v.json", _video_graph())
    post_json(workbench.base, "/generate/import", {"path": str(path), "scope": "project"})
    post_json(workbench.base, "/generate/pipeline", {"pipeline": "project:wan-i2v.json"}, method="PUT")
    page.goto(f"{workbench.base}/?stage=pipeline")

    shape = page.get_by_role("region", name="what one render is")
    expect(shape.locator(".shape-title")).to_have_text("a video pipeline: a clip from a source image")
    takes = shape.locator(".shape-fact").filter(has_text="takes")
    expect(takes).to_contain_text("a prompt + 1 picture")
    expect(takes).to_contain_text("start frame")
    size = shape.locator(".shape-fact").filter(has_text="size")
    expect(size).to_contain_text("512×512")
    expect(size).to_contain_text("EmptyLatentImage")
    expect(shape.locator(".shape-fact").filter(has_text="length")).to_contain_text("16 fps")
    assert page.problems == []


def test_the_dialog_shows_one_kind_at_a_time_and_dims_text_pipelines_among_all(workbench, page, tmp_path):
    path = _write(tmp_path, "wan-i2v.json", _video_graph())
    post_json(workbench.base, "/generate/import", {"path": str(path), "scope": "project"})
    page.goto(f"{workbench.base}/?stage=pipeline")
    dialog = page.locator(".dialog[aria-label='choose a pipeline']")
    show = dialog.get_by_role("group", name="show")

    expect(show.get_by_role("button")).to_have_text([re.compile(r"all \d+"), "image 2", "video 1", "text 1"])
    expect(dialog.get_by_role("button", name=re.compile("describe-qwen3vl.json"))).to_have_class(re.compile(r"\bdim\b"))

    show.get_by_role("button", name="video 1").click()
    expect(dialog.locator(".pcard")).to_have_count(1)
    expect(dialog.locator(".pcard")).to_contain_text("wan-i2v.json")
    expect(dialog.get_by_role("region", name="global")).to_have_count(0)

    show.get_by_role("button", name=re.compile(r"^all")).click()
    expect(dialog.locator(".pcard")).to_have_count(4)
    assert page.problems == []
