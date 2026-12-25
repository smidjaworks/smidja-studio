"""The longest side an edit sends its picture at (feature canvas 2026-11-30, R2): a render option
beside the seeds whose rows say what each side gives the picture, 1024 px to start with for a
Qwen-Image pipeline; the folded options say *sent at 1024 px*, the picture going in says what it
shrinks to, and the fake ComfyUI is sent the smaller copy."""

from __future__ import annotations

import json
import re

from conftest import capture_comfy, choose, chosen, get_json, post_json
from make.test_source_images import edit_with_reference
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import eventually, render_options, rendered
from e2e.gallery.test_variant import _edit


def _qwen_pipeline(workbench, tmp_path) -> str:
    """An edit pipeline whose loader names a Qwen-Image model, as the Qwen edit starter's does."""
    graph = edit_with_reference()
    graph["4"]["inputs"]["ckpt_name"] = "qwen_image_2.1_int8_convrot.safetensors"
    path = tmp_path / "qwen-image-edit.json"
    path.write_text(json.dumps(graph), encoding="utf-8")
    _, data = post_json(workbench.base, "/generate/import", {"path": str(path), "scope": "project"})
    return data["imported"]["ref"]


def _big_renders(workbench) -> None:
    rendered(workbench)
    for image in get_json(workbench.base, "/generate/images.json")["images"]:
        Image.new("RGB", (1792, 2304), (200, 10, 10)).save(image["file"])


def test_the_longest_side_sent_shows_starts_at_1024_for_qwen_and_sends_the_smaller_copy(
    workbench, page, tmp_path
):
    _big_renders(workbench)
    _qwen_pipeline(workbench, tmp_path)
    clients = capture_comfy(workbench)
    page.set_viewport_size({"width": 1400, "height": 900})
    page.goto(f"{workbench.base}/?stage=generate")
    _edit(page)

    dialog = page.get_by_role("dialog", name="edit 1 render with a pipeline")
    head = dialog.get_by_role("button", name=re.compile("^render options"))
    expect(head).to_contain_text("sent at 1024 px")
    chip = dialog.locator(".fedit-pic .bd.kind")
    expect(chip).to_have_text("1792×2304 → sent at 796×1024")

    options = render_options(dialog)
    expect(chosen(options, "longest side sent")).to_have_attribute("data-value", "1024")
    expect(options.get_by_role("combobox", name="size back")).to_have_attribute(
        "placeholder", "as sent"
    )
    options.get_by_role("combobox", name="longest side sent").click()
    expect(page.locator(".dd-list")).to_contain_text("597×768")
    options.get_by_role("combobox", name="longest side sent").click()
    choose(options, "longest side sent", "as it is")
    expect(head).not_to_contain_text("sent at")
    expect(head).to_contain_text("as the source")
    expect(chip).to_have_count(0)
    choose(options, "longest side sent", "1024 px")
    expect(head).to_contain_text("sent at 1024 px")

    dialog.get_by_label("instruction").fill("seen from behind")
    options.get_by_role("group", name="seeds").get_by_role("button", name="1").click()
    dialog.get_by_role("button", name="render 1 edit").click()

    eventually(lambda: bool(clients) and bool(clients[-1].graphs), seconds=20)
    name, _ = clients[-1].uploads[0]
    assert name.endswith("-1024.png")
    graph = clients[-1].graphs[-1]
    assert (graph["5"]["inputs"]["width"], graph["5"]["inputs"]["height"]) == (796, 1024)


def test_the_side_chosen_for_a_pipeline_is_there_after_a_reload(workbench, page, tmp_path):
    _big_renders(workbench)
    ref = _qwen_pipeline(workbench, tmp_path)
    page.goto(f"{workbench.base}/?stage=generate")
    _edit(page)
    dialog = page.get_by_role("dialog", name="edit 1 render with a pipeline")
    options = render_options(dialog)
    choose(options, "longest side sent", "768 px")

    def kept() -> object:
        return get_json(workbench.base, "/preferences.json")["project"].get("send_side")

    eventually(lambda: kept() == {ref: 768})
    page.goto("about:blank")
    page.goto(f"{workbench.base}/?stage=generate")
    _edit(page)
    options = render_options(dialog)
    expect(chosen(options, "longest side sent")).to_have_attribute("data-value", "768")
