"""What kind of thing a pipeline makes, on every screen that shows one: the dialog's kind
groups, the import banner, the pipeline step, the stepper, generate, and the
describe pipeline lists."""

from __future__ import annotations

import json
import re
from pathlib import Path

from conftest import SRC, WORKFLOW, get_json, post_json, seed_prompts
from playwright.sync_api import expect

from e2e.conftest import choose_pipeline, open_refine, open_stage


def _video_graph(start_frame: bool = True) -> dict:
    graph = json.loads(json.dumps(WORKFLOW))
    del graph["9"]
    graph["12"] = {
        "class_type": "VHS_VideoCombine",
        "inputs": {"images": ["8", 0], "frame_rate": 16},
    }
    if start_frame:
        graph["10"] = {
            "class_type": "LoadImage",
            "inputs": {"image": "start.png"},
            "_meta": {"title": "start frame"},
        }
    return graph


def _write(tmp_path, name, graph) -> Path:
    path = tmp_path / name
    path.write_text(json.dumps(graph), encoding="utf-8")
    return path


def test_a_row_sits_under_its_kind_and_says_what_it_needs(workbench, page, tmp_path):
    path = _write(tmp_path, "wan-i2v.json", _video_graph())
    post_json(workbench.base, "/generate/import", {"path": str(path), "scope": "project"})
    open_stage(page, workbench, "pipeline")
    dialog = page.locator(".dialog[aria-label='choose a pipeline']")

    video = dialog.get_by_role("region", name="video")
    row = video.get_by_role("button", name=re.compile("wan-i2v.json"))
    expect(row).to_contain_text("needs 1 source image")
    expect(row.locator(".where")).to_have_text("this game")
    expect(
        dialog.get_by_role("region", name="image").get_by_role(
            "button", name=re.compile("flux.json")
        )
    ).to_be_visible()
    # A text pipeline describes pictures; it is chosen in the describe dialogs, not here.
    expect(dialog.get_by_role("button", name=re.compile("describe-qwen3vl.json"))).to_have_count(0)

    # Choosing only: the corrections are the game place's.
    expect(dialog.get_by_role("combobox", name=re.compile("treat"))).to_have_count(0)
    dialog.get_by_role("button", name="manage pipelines…").click()
    expect(page.locator(".place-game")).to_have_attribute("aria-current", "page")
    expect(page.get_by_role("tab", name="pipelines")).to_have_attribute("aria-selected", "true")


def _reads_the_pipelines(response) -> bool:
    return response.request.method == "GET" and response.url.endswith("/generate/workflows")


def _pipelines_tab(page, workbench):
    page.goto(workbench.base + "/#/game?tab=pipelines")
    table = page.get_by_role("table", name="pipelines")
    expect(table).to_be_visible()
    return table


def test_the_pipelines_tab_says_whose_each_is_and_takes_a_kind_by_hand(workbench, page, tmp_path):
    path = _write(tmp_path, "wan-i2v.json", _video_graph())
    post_json(workbench.base, "/generate/import", {"path": str(path), "scope": "project"})
    table = _pipelines_tab(page, workbench)

    row = table.get_by_role("row", name=re.compile("wan-i2v.json"))
    expect(row.locator(".whose")).to_have_text("this game")
    expect(table.get_by_role("row", name=re.compile("flux.json")).locator(".whose")).to_have_text(
        "everywhere"
    )
    starter = table.get_by_role("row", name=re.compile("image_qwen_image_2_1_edit.json"))
    expect(starter.locator(".whose")).to_have_text("starter")
    # A starter is the app's own file: it is added first, not corrected in place.
    expect(starter.get_by_role("combobox")).to_have_count(0)
    expect(starter.get_by_role("button", name="add to this game")).to_be_visible()
    expect(page.get_by_role("link", name="ComfyUI workflow templates")).to_be_visible()

    # The guess is wrong for this file: say it is an image pipeline.
    fix = row.get_by_role("combobox", name="treat wan-i2v.json as")
    expect(fix).to_have_text("video (the guess)")
    fix.click()
    page.get_by_role("option", name="image", exact=True).click()
    expect(row.locator(".kind-tag")).to_have_text("image")
    expect(page.locator(".toast", has_text="wan-i2v.json is treated as image now")).to_be_visible()
    by_ref = {w["ref"]: w for w in get_json(workbench.base, "/generate/workflows")["workflows"]}
    assert by_ref["project:wan-i2v.json"]["type"] == "image"

    # Copied everywhere, it is a row of its own there; removing this game's copy asks first. Both
    # have generate and the assets read the list again: theirs would keep the old one.
    with page.expect_response(_reads_the_pipelines):
        row.get_by_role("button", name="copy everywhere").click()
    expect(table.get_by_role("row", name=re.compile("wan-i2v.json"))).to_have_count(2)
    mine = table.get_by_role("row", name=re.compile("wan-i2v.json")).filter(
        has=page.locator(".whose-project")
    )
    mine.get_by_role("button", name="remove…").click()
    ask = page.get_by_role("alertdialog", name="remove wan-i2v.json?")
    expect(ask).to_contain_text("cannot be undone")
    with page.expect_response(_reads_the_pipelines):
        page.keyboard.press("Enter")
    expect(ask).to_have_count(0)
    expect(table.get_by_role("row", name=re.compile("wan-i2v.json"))).to_have_count(1)
    refs = {w["ref"] for w in get_json(workbench.base, "/generate/workflows")["workflows"]}
    assert "global:wan-i2v.json" in refs and "project:wan-i2v.json" not in refs


def test_importing_a_workflow_says_what_kind_it_is_and_why(workbench, page, tmp_path):
    folder = tmp_path / "downloads"
    folder.mkdir()
    _write(folder, "wan-i2v.json", _video_graph())
    _pipelines_tab(page, workbench)

    page.get_by_role("button", name=re.compile("import workflow")).click()
    browse = page.locator(".pipes-import")
    # In a browser the workflow's path is typed, then imported.
    browse.get_by_label("path").fill(str(folder / "wan-i2v.json"))
    browse.get_by_role("button", name="import", exact=True).click()

    expect(page.locator(".toast").last).to_contain_text(
        "imported wan-i2v.json into this game: a video pipeline, since it saves with VHS_VideoCombine"
    )
    # The fake ComfyUI knows KSampler alone, so the import warns what it lacks, and keeps the file.
    expect(page.locator(".toast").last).to_contain_text("; this ComfyUI lacks")
    expect(page.locator(".toast").last).to_contain_text("VHS_VideoCombine")
    row = page.get_by_role("table", name="pipelines").get_by_role(
        "row", name=re.compile("wan-i2v.json")
    )
    expect(row.locator(".badge.warn")).to_contain_text("missing")


def test_a_chosen_video_pipeline_says_its_clips_come_back_and_build_extracts_a_clip_s_frames_and_the_stepper_shows_its_kind(
    workbench, page, tmp_path
):
    path = _write(tmp_path, "wan.json", _video_graph(start_frame=False))
    post_json(workbench.base, "/generate/import", {"path": str(path), "scope": "project"})
    post_json(workbench.base, "/generate/pipeline", {"pipeline": "project:wan.json"}, method="PUT")
    open_stage(page, workbench, "pipeline")

    expect(page.locator(".preset.on.static .kind-tag")).to_have_text("video")
    outcome = page.get_by_role("region", name="what happens to what it makes")
    expect(outcome.locator(".outcome-step.ok")).to_have_count(4)
    expect(outcome.locator(".outcome-step.ok").nth(2)).to_contain_text("plays in the viewer")
    expect(outcome.locator(".outcome-step.ok").nth(3)).to_contain_text(
        "build sprites on a clip extracts its frames"
    )

    note = (
        page.locator(".step")
        .filter(has=page.locator(".step-name", has_text=re.compile("^pipeline$")))
        .locator(".step-note")
    )
    expect(note).to_have_text("wan")
    expect(note.locator(".k-icon.k-video")).to_have_count(1)


def test_an_image_pipeline_says_everything_it_makes_comes_back(workbench, page):
    choose_pipeline(workbench)
    open_stage(page, workbench, "pipeline")

    outcome = page.get_by_role("region", name="what happens to what it makes")
    expect(outcome.locator(".outcome-step.ok")).to_have_count(4)


def test_generate_wears_the_kind_and_its_source_image_hint_reads_as_words(
    workbench, page, tmp_path
):
    path = _write(tmp_path, "wan-i2v.json", _video_graph())
    post_json(workbench.base, "/generate/import", {"path": str(path), "scope": "project"})
    post_json(
        workbench.base, "/generate/pipeline", {"pipeline": "project:wan-i2v.json"}, method="PUT"
    )
    seed_prompts(workbench, 3)
    open_stage(page, workbench, "generate")

    expect(page.locator(".render-pipe .kind-tag")).to_have_text("video")
    expect(
        page.get_by_text(
            "this workflow starts from a picture; choose one: from the assets, or drop or paste a picture"
        )
    ).to_be_visible()
    # Counted in the pipeline's own word.
    expect(page.get_by_label("clips per prompt")).to_be_visible()
    expect(page.get_by_role("region", name="render", exact=True)).to_contain_text(
        "8 prompts × 1 clip = 8 renders"
    )
    expect(page.get_by_role("button", name="render 8 clips")).to_be_visible()


def test_a_describe_pipeline_option_says_what_it_does_and_where_it_is_kept(
    workbench, page, tmp_path
):
    starter = SRC / "starters/describe-qwen3vl.json"
    copy = _write(tmp_path, "describe-copy.json", json.loads(starter.read_text(encoding="utf-8")))
    post_json(workbench.base, "/generate/import", {"path": str(copy), "scope": "project"})
    panel = open_refine(workbench, page)

    panel.get_by_role("combobox", name="describe pipeline").click()
    expect(page.get_by_role("option", name=re.compile("describe-copy.json"))).to_contain_text(
        "text · reads a picture, answers in words · this game"
    )
    expect(page.get_by_role("option", name=re.compile("describe-qwen3vl.json"))).to_contain_text(
        "bundled starter"
    )


def test_the_pipeline_step_says_what_one_render_is_read_from_the_graph(workbench, page, tmp_path):
    path = _write(tmp_path, "wan-i2v.json", _video_graph())
    post_json(workbench.base, "/generate/import", {"path": str(path), "scope": "project"})
    post_json(
        workbench.base, "/generate/pipeline", {"pipeline": "project:wan-i2v.json"}, method="PUT"
    )
    open_stage(page, workbench, "pipeline")

    shape = page.get_by_role("region", name="what one render is")
    expect(shape.locator(".shape-title")).to_have_text(
        "a video pipeline: a clip from a source image"
    )
    takes = shape.locator(".shape-fact").filter(has_text="takes")
    expect(takes).to_contain_text("a prompt + 1 picture")
    expect(takes).to_contain_text("start frame")
    size = shape.locator(".shape-fact").filter(has_text="size")
    expect(size).to_contain_text("512×512")
    expect(size).to_contain_text("EmptyLatentImage")
    expect(shape.locator(".shape-fact").filter(has_text="length")).to_contain_text("16 fps")


def test_the_filter_narrows_the_rows_by_name_model_or_kind(workbench, page, tmp_path):
    path = _write(tmp_path, "wan-i2v.json", _video_graph())
    post_json(workbench.base, "/generate/import", {"path": str(path), "scope": "project"})
    open_stage(page, workbench, "pipeline")
    dialog = page.locator(".dialog[aria-label='choose a pipeline']")
    rows = dialog.locator(".prow-pick")
    # wan, flux and the five starters (image, video, three audio); describe is a text one.
    expect(rows).to_have_count(7)

    find = dialog.get_by_role("searchbox", name="filter pipelines")
    find.fill("video")
    expect(rows).to_have_count(2)
    expect(rows.filter(has_text="wan-i2v.json")).to_have_count(1)
    expect(rows.filter(has_text="video_minimax_h3_image_to_video.json")).to_have_count(1)
    expect(dialog.get_by_role("region", name="image")).to_have_count(0)

    find.fill("starter")
    expect(rows).to_have_count(5)
    expect(rows.filter(has_text="image_qwen_image_2_1_edit.json")).to_have_count(1)

    find.fill("nothing like it")
    expect(rows).to_have_count(0)
    expect(dialog).to_contain_text("no pipeline matches the filter")
    find.fill("")
    expect(rows).to_have_count(7)
