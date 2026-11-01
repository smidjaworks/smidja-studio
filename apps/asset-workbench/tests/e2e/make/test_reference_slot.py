"""A pipeline that edits a picture and can read another beside it (Qwen-Image 2.1 edit): the
picture to edit is asked for, the reference waits behind "+ add a reference picture", and a render
without it leaves it out (canvas 2026-10-31, 4B)."""

from __future__ import annotations

import re

from conftest import capture_comfy, post_json
from make.test_source_images import _edit_pipeline
from playwright.sync_api import expect

from e2e.conftest import eventually, open_stage
from e2e.make.test_prompts_follow_pipeline import _renders


def _choose_edit(workbench, tmp_path):
    ref = _edit_pipeline(workbench, tmp_path)
    post_json(workbench.base, "/generate/pipeline", {"pipeline": ref}, method="PUT")


def _pick(page, field):
    field.get_by_role("button", name="choose from assets").click()
    dialog = page.get_by_role("dialog", name=re.compile("^choose"))
    dialog.locator(".ptile-pick").first.click()
    expect(dialog).to_have_count(0)


def test_the_reference_is_added_and_taken_out_and_only_the_picture_to_edit_is_needed(
    workbench, page, tmp_path
):
    _renders(workbench)
    _choose_edit(workbench, tmp_path)
    open_stage(page, workbench, "generate")

    fields = page.locator(".source-field")
    expect(fields).to_have_count(1)
    expect(fields.first.locator(".source-label")).to_have_text("picture to edit · needed to render")
    hint = page.locator(".sources .hint").filter(has_text="this pipeline takes 1 more")
    expect(hint).to_contain_text("without it the render uses only the picture to edit")

    page.get_by_role("button", name="+ add a reference picture").click()
    expect(fields).to_have_count(2)
    reference = fields.nth(1)
    # Added but empty, it is in the way too, until a picture is chosen or it is taken out.
    expect(reference.locator(".source-label")).to_have_text(
        "reference · image 2 in the prompt · needed to render"
    )
    expect(page.get_by_role("button", name="+ add a reference picture")).to_have_count(0)
    # A reference shown but empty is asked for like any other picture, until it is taken out.
    _pick(page, fields.first)
    bar = page.get_by_role("main").get_by_role("button", name=re.compile(r"^render \d+ images?$"))
    expect(bar).to_be_disabled()

    _pick(page, reference)
    reference.get_by_role("button", name="take out").click()
    expect(fields).to_have_count(1)
    # Added again, it starts empty: taking out forgot what was chosen.
    page.get_by_role("button", name="+ add a reference picture").click()
    expect(fields.nth(1).locator(".source-thumb.has")).to_have_count(0)
    fields.nth(1).get_by_role("button", name="take out").click()
    expect(bar).to_be_enabled()


def test_a_render_without_the_reference_leaves_its_node_out(workbench, page, tmp_path):
    _renders(workbench)
    _choose_edit(workbench, tmp_path)
    clients = capture_comfy(workbench)
    open_stage(page, workbench, "generate")

    _pick(page, page.locator(".source-field").first)
    page.get_by_role("main").get_by_role("button", name=re.compile(r"^render \d+ images?$")).click()

    eventually(lambda: bool(clients) and len(clients[-1].graphs) == 8, seconds=20)
    assert all("21" not in g and "20" in g for g in clients[-1].graphs)
    assert all("images.image_2" not in g["22"]["inputs"] for g in clients[-1].graphs)
