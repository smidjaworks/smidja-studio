"""The sheet canvas's M3: one picture on the sheet. *+ add › a picture…* (the shared picker) and a
picture file dropped on the sets list make the same row: its thumbnail, "a picture", one frame,
and an animation named after the file once the sheet is saved."""

from __future__ import annotations

import base64
import json
from pathlib import Path

from conftest import png
from playwright.sync_api import expect

from e2e.conftest import open_stage
from e2e.frames.test_animate_seam import dot_sheet


def drop_file(page, target, name: str, data: bytes) -> None:
    """A file dragged in from the desktop and dropped on `target`."""
    handle = page.evaluate_handle(
        """([name, b64]) => {
            const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
            const transfer = new DataTransfer();
            transfer.items.add(new File([bytes], name, { type: "image/png" }));
            return transfer;
        }""",
        [name, base64.b64encode(data).decode()],
    )
    target.dispatch_event("dragenter", {"dataTransfer": handle})
    target.dispatch_event("dragover", {"dataTransfer": handle})
    target.dispatch_event("drop", {"dataTransfer": handle})


def test_a_picture_joins_the_sheet_from_the_menu_or_a_drop(workbench, page, tmp_path):
    dot_sheet(workbench, tmp_path, [14 + 9 * i for i in range(4)], "slide")
    open_stage(page, workbench, "pack")
    rows = page.locator(".pack-sets .pack-set")
    expect(rows).to_have_count(1)

    # The menu: frame sets, then a picture, which opens the shared picker (D18: two panes, the
    # bar two lines, "from disk…" a button that opens the system's window); a file from disk.
    page.get_by_role("button", name="+ add").click()
    page.get_by_role("menuitem", name="a picture…").click()
    dialog = page.get_by_role("dialog", name="a picture on the sheet")
    expect(dialog.locator(".dialog-header")).to_contain_text("add a picture to the sheet")
    expect(dialog.get_by_role("tab")).to_have_count(2)  # renders, assets; disk is no tab
    expect(dialog.locator(".two-pane-side .pick-detail.empty")).to_be_visible()
    expect(dialog.get_by_role("button", name="add the picture")).to_be_disabled()
    expect(dialog.get_by_role("button", name="from disk…")).to_be_visible()
    file = tmp_path / "fireball.png"
    file.write_bytes(png(40, 30, (240, 120, 30, 255), "RGBA"))
    with page.expect_response("**/build/pack/pictures/fireball.png"):
        dialog.get_by_label("choose an image file").set_input_files(str(file))
    expect(dialog).to_have_count(0)
    expect(rows).to_have_count(2)
    expect(rows.nth(1)).to_contain_text("fireball.png")
    expect(rows.nth(1)).to_contain_text("a picture")
    expect(rows.nth(1).locator(".pack-set-count")).to_have_text("1")
    expect(rows.nth(1).get_by_label("animation fireball brings")).to_have_attribute(
        "placeholder", "fireball"
    )

    # A drop on the list makes the same row.
    with page.expect_response("**/build/pack/pictures/spark.png"):
        drop_file(
            page,
            page.locator(".pack-sets-drop"),
            "spark.png",
            png(40, 30, (40, 120, 240, 255), "RGBA"),
        )
    expect(rows).to_have_count(3)
    expect(rows.nth(2)).to_contain_text("spark.png")
    expect(page.get_by_text("saving adds")).to_contain_text("fireball, spark")

    page.get_by_text("replace without asking").click()
    with page.expect_response("**/build/pack/save") as saved:
        page.get_by_role("button", name="save sheet").click()
    assert saved.value.status == 200, saved.value.text()
    atlas = json.loads(Path(saved.value.json()["atlas"]).read_text(encoding="utf-8"))
    assert [s.get("picture") for s in atlas["sets"]] == [None, "fireball", "spark"]
    played = {a["name"]: a["frames"] for a in atlas["animations"]}
    assert played["fireball"] == [4] and played["spark"] == [5]

    # Opened again, the sheet brings its pictures back as rows.
    page.reload()
    expect(rows).to_have_count(3)
    expect(rows.nth(1)).to_contain_text("fireball.png")


def test_a_file_dropped_on_the_picker_s_pictures_is_added_from_disk(workbench, page, tmp_path):
    """D18, Q18: the disk tab went; a drop on the left pane takes the file as a paste does."""
    dot_sheet(workbench, tmp_path, [14 + 9 * i for i in range(4)], "slide")
    open_stage(page, workbench, "pack")
    rows = page.locator(".pack-sets .pack-set")
    expect(rows).to_have_count(1)
    page.get_by_role("button", name="+ add").click()
    page.get_by_role("menuitem", name="a picture…").click()
    dialog = page.get_by_role("dialog", name="a picture on the sheet")

    with page.expect_response("**/build/pack/pictures/ember.png"):
        drop_file(
            page,
            dialog.locator(".two-pane-main .pkr"),
            "ember.png",
            png(40, 30, (200, 60, 20, 255), "RGBA"),
        )
    expect(dialog).to_have_count(0)
    expect(rows).to_have_count(2)
    expect(rows.nth(1)).to_contain_text("ember.png")
