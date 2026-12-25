"""The start frame of a picture-to-video pipeline from disk or the library, not only the gallery:
the picker's from-disk tab, a file dropped on the row, and several files dropped on the filmstrip."""

from __future__ import annotations

import re

from conftest import get_json, png, post_json, upload
from playwright.sync_api import expect

from e2e.conftest import eventually, open_stage, page_until
from e2e.make.test_prompts_follow_pipeline import _choose, _renders


def _png(shade: int) -> bytes:
    return png(32, 32, (shade, 90, 160))


def _drop(page, target, names):
    """Drop picture files named `names` on `target`, as a drag from the file manager does."""
    files = [upload(name, _png(40 + 50 * i)) for i, name in enumerate(names)]
    transfer = page.evaluate_handle(
        """(files) => {
        const dt = new DataTransfer();
        for (const f of files) {
            const bytes = Uint8Array.from(atob(f.data), (c) => c.charCodeAt(0));
            dt.items.add(new File([bytes], f.name, { type: "image/png" }));
        }
        return dt;
    }""",
        files,
    )
    target.dispatch_event("dragover", {"dataTransfer": transfer})
    target.dispatch_event("drop", {"dataTransfer": transfer})


def test_a_file_from_disk_is_the_start_frame_and_can_be_added_to_the_gallery(
    workbench, page, tmp_path
):
    _renders(workbench)
    _choose(workbench, tmp_path, "wan-i2v.json")
    picture = tmp_path / "fox-run.png"
    picture.write_bytes(_png(200))
    open_stage(page, workbench, "generate")

    page.get_by_role("button", name="choose from assets").click()
    dialog = page.get_by_role("dialog", name=re.compile("^choose"))
    dialog.get_by_label("choose an image file").set_input_files(str(picture))

    expect(dialog).to_have_count(0)
    field = page.locator(".source-field")
    expect(field.get_by_label("where the picture is from")).to_have_text("from disk · fox-run.png")
    expect(page.get_by_text("choose a source image")).to_have_count(0)

    held = len(get_json(workbench.base, "/generate/images.json")["images"])
    field.get_by_role("button", name="add to assets").click()
    expect(page.get_by_text("fox-run.png is in assets now")).to_be_visible()
    expect(field.get_by_label("where the picture is from")).to_have_count(0)
    assert len(get_json(workbench.base, "/generate/images.json")["images"]) == held + 1


def test_a_file_dropped_on_the_row_is_the_start_frame(workbench, page, tmp_path):
    _renders(workbench)
    _choose(workbench, tmp_path, "wan-i2v.json")
    open_stage(page, workbench, "generate")

    _drop(page, page.get_by_label("start frame: drop or paste a picture here"), ["dropped.png"])

    expect(page.locator(".source-field").get_by_label("where the picture is from")).to_have_text(
        "from disk · dropped.png"
    )


def test_several_files_dropped_on_a_row_fill_it_and_the_empty_rows_after_it_with_undo(
    workbench, page, tmp_path
):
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
    expect(note).to_contain_text(
        "3 pictures from disk put on prompts 06, 07, 08 · 1 more than the empty rows, not used"
    )

    note.get_by_role("button", name="undo").click()
    expect(states.filter(has_text="from disk")).to_have_count(0)


def test_files_from_disk_on_the_prompts_step_become_clip_prompts_that_generate_starts_from(
    workbench, page, tmp_path
):
    _renders(workbench)
    _choose(workbench, tmp_path, "wan-i2v.json")
    files = []
    for i, name in enumerate(["fox-a.png", "fox-b.png"]):
        (tmp_path / name).write_bytes(_png(60 + 80 * i))
        files.append(str(tmp_path / name))
    open_stage(page, workbench, "prompts")
    panel = page.get_by_role("region", name="source pictures")

    panel.get_by_role("button", name="choose pictures").click()
    dialog = page.get_by_role("dialog", name="choose source pictures")
    dialog.get_by_label("choose image files").set_input_files(files)
    expect(dialog.locator(".dialog-outcome")).to_have_text("2 pictures chosen · 2 from disk")
    dialog.get_by_role("button", name="use 2 pictures").click()

    expect(panel.locator(".clip-cap")).to_have_text(
        ["from disk · fox-a.png", "from disk · fox-b.png"]
    )
    for n in (1, 2):
        panel.get_by_role("button", name="base prompt").nth(n - 1).click()
        panel.get_by_label(f"base prompt for picture {n}").fill(f"a fox girl, pose {n}")
    page.get_by_role("button", name="write 2 clip prompts").click()
    rows = page.locator(".prow")
    expect(rows.locator(".row-source-tag")).to_have_text(["from fox-a.png", "from fox-b.png"])
    n = rows.count()
    # Saved as edited: wait for the list to reach the server.
    eventually(lambda: len(get_json(workbench.base, "/prompts.json")["prompts"]) == n)

    open_stage(page, workbench, "generate")
    expect(page.locator(".source-from")).to_have_text(re.compile(r"filled from prompts · 2 of \d+"))
    expect(page.get_by_text("from prompt", exact=True)).to_have_count(2)
    thumbs = page.get_by_role("list", name="prompts").locator("img[src*='/prompts/reference/']")
    expect(thumbs).to_have_count(2)


def test_a_file_dropped_on_the_source_pictures_panel_is_added(workbench, page, tmp_path):
    _renders(workbench)
    _choose(workbench, tmp_path, "wan-i2v.json")
    open_stage(page, workbench, "prompts")
    panel = page.get_by_role("region", name="source pictures")

    _drop(page, panel, ["dropped.png"])

    expect(panel.locator(".clip-cap")).to_have_text(["from disk · dropped.png"])


def test_the_source_pictures_heading_reads_across_the_panel(workbench, page, tmp_path):
    # The clip player once shared its playhead's class with this heading: a 2 px orange line.
    _renders(workbench)
    _choose(workbench, tmp_path, "wan-i2v.json")
    open_stage(page, workbench, "prompts")
    head = page.get_by_role("region", name="source pictures").locator(".clip-head")
    expect(head).to_be_visible()
    assert head.evaluate("e => getComputedStyle(e).position") == "static"
    assert head.bounding_box()["width"] > 400


def test_the_filmstrip_opens_the_picker_dialog_for_the_selected_prompt(workbench, page, tmp_path):
    _renders(workbench)
    _choose(workbench, tmp_path, "wan-i2v.json")
    picture = tmp_path / "row.png"
    picture.write_bytes(_png(120))
    open_stage(page, workbench, "generate")
    page.get_by_role("radio", name="one per prompt").click()
    page.get_by_role("list", name="prompts").get_by_role("button").nth(2).click()

    page.get_by_role("button", name="choose prompt 03's picture…").click()
    dialog = page.get_by_role("dialog", name="choose start frame for prompt 3")
    dialog.get_by_label("choose an image file").set_input_files(str(picture))

    expect(dialog).to_have_count(0)
    expect(page.get_by_role("list", name="prompts").locator(".source-state").nth(2)).to_have_text(
        "from disk"
    )


def test_the_picker_keeps_one_size_on_every_tab(workbench, page, tmp_path):
    _renders(workbench)
    _choose(workbench, tmp_path, "wan-i2v.json")
    open_stage(page, workbench, "generate")

    page.get_by_role("button", name="choose from assets").click()
    dialog = page.get_by_role("dialog", name=re.compile("^choose"))
    sizes = []
    for tab in dialog.get_by_role("tab").all():
        tab.click()
        expect(tab).to_have_attribute("aria-selected", "true")
        box = dialog.bounding_box()
        sizes.append((round(box["width"]), round(box["height"])))
    assert len(sizes) >= 2 and len(set(sizes)) == 1, sizes  # renders, assets; from disk is a button


def test_a_file_still_being_kept_leaves_the_picture_dropped_on_another_row_meanwhile(
    workbench, page, tmp_path
):
    _renders(workbench)
    _choose(workbench, tmp_path, "wan-i2v.json")
    open_stage(page, workbench, "generate")
    page.get_by_role("radio", name="one per prompt").click()
    rows = page.get_by_role("list", name="prompts").locator("li")
    expect(rows).to_have_count(8)
    states = page.get_by_role("list", name="prompts").locator(".source-state")
    held = []

    def hold_the_first(route):
        held.append(route) if not held else route.continue_()

    page.route("**/generate/sources/keep", hold_the_first)
    _drop(page, rows.nth(1), ["slow.png"])
    page_until(page, lambda: held)
    _drop(page, rows.nth(4), ["quick.png"])
    expect(states.nth(4)).to_have_text("from disk")

    held[0].continue_()

    expect(states.nth(1)).to_have_text("from disk")
    expect(states.nth(4)).to_have_text("from disk")


def test_a_library_picture_chosen_before_is_chosen_when_the_sources_picker_opens_again(
    workbench, page, tmp_path
):
    _renders(workbench)
    image = get_json(workbench.base, "/generate/images.json")["images"][0]
    post_json(workbench.base, "/library/keep", {"render_ids": [image["id"]]})
    _choose(workbench, tmp_path, "wan-i2v.json")
    open_stage(page, workbench, "prompts")
    panel = page.get_by_role("region", name="source pictures")
    panel.get_by_role("button", name="choose pictures").click()
    dialog = page.get_by_role("dialog", name="choose source pictures")
    dialog.get_by_role("tab", name="assets").click()
    tile = dialog.locator(".ptile-pick").first
    tile.click()
    expect(tile).to_have_attribute("aria-pressed", "true")
    dialog.get_by_role("button", name="use 1 picture").click()
    expect(panel.locator(".clip-cap")).to_have_count(1)

    panel.get_by_role("button", name="change pictures").click()
    dialog.get_by_role("tab", name="assets").click()

    expect(dialog.locator(".dialog-outcome")).to_have_text("1 picture chosen")
    expect(tile).to_have_attribute("aria-pressed", "true")
    tile.click()
    expect(dialog.locator(".dialog-outcome")).to_have_text("0 pictures chosen")
