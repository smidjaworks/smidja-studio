"""The start frame of a picture-to-video pipeline from disk or the library, not only the gallery:
the picker's from-disk tab, a file dropped on the row, and several files dropped on the filmstrip."""

from __future__ import annotations

import base64
import io
import re

from PIL import Image
from playwright.sync_api import expect

from conftest import get_json
from e2e.conftest import open_stage
from e2e.make.test_prompts_follow_pipeline import _choose, _renders


def _png(shade: int) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (32, 32), (shade, 90, 160)).save(out, "PNG")
    return out.getvalue()


def _drop(page, target, names):
    """Drop picture files named `names` on `target`, as a drag from the file manager does."""
    files = [{"name": name, "data": base64.b64encode(_png(40 + 50 * i)).decode()} for i, name in enumerate(names)]
    transfer = page.evaluate_handle("""(files) => {
        const dt = new DataTransfer();
        for (const f of files) {
            const bytes = Uint8Array.from(atob(f.data), (c) => c.charCodeAt(0));
            dt.items.add(new File([bytes], f.name, { type: "image/png" }));
        }
        return dt;
    }""", files)
    target.dispatch_event("dragover", {"dataTransfer": transfer})
    target.dispatch_event("drop", {"dataTransfer": transfer})


def test_a_file_from_disk_is_the_start_frame_and_can_be_added_to_the_gallery(workbench, page, tmp_path):
    _renders(workbench)
    _choose(workbench, tmp_path, "wan-i2v.json")
    picture = tmp_path / "fox-run.png"
    picture.write_bytes(_png(200))
    open_stage(page, workbench, "generate")

    page.get_by_role("button", name="choose from gallery").click()
    dialog = page.get_by_role("dialog", name=re.compile("^choose"))
    dialog.get_by_role("button", name="from disk").click()
    dialog.get_by_label("choose an image file").set_input_files(str(picture))

    expect(dialog).to_have_count(0)
    field = page.locator(".source-field")
    expect(field.get_by_label("where the picture is from")).to_have_text("from disk · fox-run.png")
    expect(page.get_by_text("choose a source image")).to_have_count(0)

    held = len(get_json(workbench.base, "/generate/images.json")["images"])
    field.get_by_role("button", name="add to gallery").click()
    expect(page.get_by_text("fox-run.png is in the gallery now")).to_be_visible()
    expect(field.get_by_label("where the picture is from")).to_have_count(0)
    assert len(get_json(workbench.base, "/generate/images.json")["images"]) == held + 1


def test_a_file_dropped_on_the_row_is_the_start_frame(workbench, page, tmp_path):
    _renders(workbench)
    _choose(workbench, tmp_path, "wan-i2v.json")
    open_stage(page, workbench, "generate")

    _drop(page, page.get_by_label("start frame: drop or paste a picture here"), ["dropped.png"])

    expect(page.locator(".source-field").get_by_label("where the picture is from")).to_have_text("from disk · dropped.png")


def test_several_files_dropped_on_a_row_fill_it_and_the_empty_rows_after_it_with_undo(workbench, page, tmp_path):
    _renders(workbench)
    _choose(workbench, tmp_path, "wan-i2v.json")
    open_stage(page, workbench, "generate")
    page.get_by_role("radio", name="one per prompt").click()
    rows = page.get_by_role("list", name="prompts").locator("li")
    expect(rows).to_have_count(8)

    _drop(page, rows.nth(5), ["a.png", "b.png", "c.png", "d.png"])

    states = page.get_by_role("list", name="prompts").locator(".source-state")
    expect(states.nth(5)).to_have_text("from disk")
    expect(states.nth(6)).to_have_text("from disk")
    expect(states.nth(7)).to_have_text("from disk")
    expect(states.nth(4)).not_to_have_text("from disk")
    note = page.get_by_role("status").filter(has_text="from disk put on")
    expect(note).to_contain_text("3 pictures from disk put on prompts 06, 07, 08 · 1 more than the empty rows, not used")

    note.get_by_role("button", name="undo").click()
    expect(states.filter(has_text="from disk")).to_have_count(0)
