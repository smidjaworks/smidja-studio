"""Crop on edit (frame sets TODO canvas, C2): *crop…* from a filmstrip tile's menu finds the box
round the character on frames whose background is still there, and crops the three frames to it as
the set's next version; the size tab opens the same dialog."""

from __future__ import annotations

import re
from pathlib import Path

from conftest import open_section
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage, painted_art

# painted_art's figure: art pixels 5-18 across and 4-19 down, 8 page pixels each, softened by a
# blur, on white; the box found holds it with a little room round it.
FIGURE = (40, 32, 152, 160)
SHOWN = re.compile(r"^(\d+)×(\d+) at (\d+), (\d+)$")


def test_crop_finds_the_character_and_crops_three_frames_as_the_next_version(
    workbench, page, tmp_path
):
    import_set(workbench, tmp_path, painted_art)
    open_stage(page, workbench, "edit")
    dialog = _open_crop_from_the_frame_menu(page)
    box = _the_found_box(dialog)
    _crop_every_frame_to_it(page, dialog, box)


def _open_crop_from_the_frame_menu(page):
    page.locator(".film-tile").first.click(button="right")
    menu = page.get_by_role("menu", name="frame 1 menu")
    with page.expect_response("**/build/edit/crop/find") as found:
        menu.get_by_role("menuitem", name=re.compile(r"^crop…")).click()
    assert found.value.status == 200
    dialog = page.get_by_role("dialog", name="crop")
    expect(dialog.locator(".field-cap").first).to_have_text(
        "frame 1 of 3 · the box every frame takes"
    )
    return dialog


def _the_found_box(dialog) -> tuple[int, int, int, int]:
    """The character found, the box round it on the frame with its size on the chip."""
    field = dialog.get_by_label("box in pixels")
    expect(field).to_have_value(SHOWN)
    match = SHOWN.match(field.input_value())
    assert match
    w, h, x, y = (int(n) for n in match.groups())
    left, top, right, bottom = FIGURE
    assert x <= left and y <= top and x + w >= right and y + h >= bottom
    assert x + w <= 192 and y + h <= 192 and w < 192 and h < 192
    expect(dialog.locator(".crop-veil.held .crop-box")).to_be_visible()
    expect(dialog.locator(".crop-handle")).to_have_count(8)
    expect(dialog.locator(".crop-chip")).to_have_text(f"{w}×{h}")
    # Every frame: the box the set takes, and the frames shown on the strip with it.
    expect(dialog.locator(".fedit-frames .crop-mark")).to_have_count(3)
    return x, y, w, h


def _crop_every_frame_to_it(page, dialog, box):
    """The set takes the box size: three frames at it, the set's v2, v1 kept."""
    x, y, w, h = box
    dialog.get_by_role("button", name="box size", exact=True).click()
    expect(dialog.get_by_text("3 frames · a new version, v1 stays as it is")).to_be_visible()
    with page.expect_response("**/build/frames/derive") as made:
        dialog.get_by_role("button", name="crop 3 frames · save v2").click()
    body = made.value.json()
    assert made.value.status == 200, body
    assert body["name"] == "deer" and body["version"]["n"] == 2
    sizes = set()
    for path in Path(body["path"]).glob("*.png"):
        with Image.open(path) as frame:
            sizes.add(frame.size)
    assert sizes == {(w, h)}
    expect(page.get_by_role("dialog", name="crop")).to_have_count(0)
    expect(page.locator(".toast", has_text="saved v2 of deer")).to_be_visible()
    # Cut from where the box stood, not from the frame's corner.
    assert (x, y) != (0, 0)


def test_the_size_tab_opens_crop(workbench, page, tmp_path):
    import_set(workbench, tmp_path, painted_art)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    open_section(panel, "size")
    with page.expect_response("**/build/edit/crop/find"):
        panel.get_by_role("button", name="crop…").click()
    dialog = page.get_by_role("dialog", name="crop")
    # Nothing checked: every frame, scaled back to the set's size unless asked otherwise.
    expect(dialog.get_by_role("button", name="every frame (3)")).to_have_attribute(
        "aria-pressed", "true"
    )
    expect(dialog.get_by_role("button", name="scale back", exact=True)).to_have_attribute(
        "aria-pressed", "true"
    )
    # The chosen one is said in full under the three short words.
    expect(dialog.get_by_text(re.compile(r"^the crop is scaled back to 192×192"))).to_be_visible()
    dialog.get_by_role("button", name="this frame").click()
    keep = dialog.get_by_role("button", name="box size", exact=True)
    expect(keep).to_be_disabled()
    expect(dialog.get_by_text("1 frame · a new version, v1 stays as it is")).to_be_visible()
