"""Replacing a frame set from the import sheet: *replace it* under *if the name is taken* says what
goes with the old frames (versions, cutouts, hand work), and the import replaces without asking again."""

from __future__ import annotations

import base64
import io
import re

from conftest import get_json, post_json
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage


def sized(n: int) -> Image.Image:
    return Image.new("RGBA", (40 + 20 * n, 40), (200, 80 + 60 * n, 40, 255))


def whole_mask(size: tuple[int, int]) -> str:
    held = io.BytesIO()
    Image.new("RGBA", size, (255, 255, 255, 255)).save(held, "PNG")
    return "data:image/png;base64," + base64.b64encode(held.getvalue()).decode()


def ask_to_replace(page, source) -> None:
    """The import sheet on `source`, named deer, set to replace it, and *import* pressed."""
    page.get_by_role("button", name="+ import…").click()
    page.get_by_role("menuitem", name="from a folder of images").click()
    sheet = page.get_by_role("dialog", name="import frames")
    path = sheet.get_by_label("path")
    path.fill(str(source))
    path.press("Enter")
    expect(sheet.locator(".handoff-side .path")).to_have_text(str(source))
    sheet.get_by_label("frame set name").fill("deer")
    sheet.get_by_role("radio", name="replace it").click()
    sheet.get_by_role("button", name="import", exact=True).click()


def test_replacing_a_set_with_work_on_it_says_what_goes_under_the_choice(workbench, page, tmp_path):
    # The chips are the answer (dialog consistency canvas 2026-11-18, 3A): what a replace drops
    # is said under them before the yes, and nothing is asked a second time.
    import_set(workbench, tmp_path, sized)
    assert post_json(workbench.base, "/build/pick/save", {"indices": [0, 1]})[0] == 200
    kept = post_json(
        workbench.base, "/build/edit/work", {"frames": {"0": {"mask": whole_mask((40, 40))}}}
    )
    assert kept[0] == 200, kept
    assert post_json(workbench.base, "/build/edit/save", {"frames": {}})[0] == 200
    out = workbench.project / "out"
    hand_work = out / "cutouts" / "deer" / ".edit"
    assert hand_work.is_dir()
    assert get_json(workbench.base, "/build/frames/footprint?name=deer")["hand_work"] == 1

    open_stage(page, workbench, "pick")
    ask_to_replace(page, tmp_path / "deer-source")
    expect(page.get_by_role("alertdialog")).to_have_count(0)
    expect(page.get_by_role("dialog", name="import frames")).to_have_count(0)
    assert not (out / "versions" / "deer").exists() and not (out / "cutouts" / "deer").exists()


def test_choosing_replace_on_a_taken_name_counts_what_goes(workbench, page, tmp_path):
    import_set(workbench, tmp_path, sized)
    assert post_json(workbench.base, "/build/pick/save", {"indices": [0, 1]})[0] == 200
    open_stage(page, workbench, "pick")
    page.get_by_role("button", name="+ import…").click()
    page.get_by_role("menuitem", name="from a folder of images").click()
    sheet = page.get_by_role("dialog", name="import frames")
    sheet.get_by_label("frame set name").fill("deer")
    taken = sheet.get_by_role("radiogroup", name="if the name is taken")
    expect(taken.get_by_role("radio")).to_have_text(["add to it", "replace it", "new name"])
    expect(sheet.locator(".if-taken-goes")).to_have_count(0)
    taken.get_by_role("radio", name="replace it").click()
    expect(sheet.locator(".if-taken-goes")).to_have_text(
        re.compile(r"^Replacing deer drops what was made of its frames: \d+ versions?\.$")
    )
    sheet.get_by_label("frame set name").fill("deer-2")
    expect(sheet.locator(".if-taken-goes")).to_have_count(0)


def test_replacing_a_set_nothing_was_made_of_asks_nothing(workbench, page, tmp_path):
    import_set(workbench, tmp_path, sized)
    open_stage(page, workbench, "pick")

    ask_to_replace(page, tmp_path / "deer-source")

    expect(page.get_by_role("dialog", name="import frames")).to_have_count(0)
    expect(page.get_by_role("alertdialog")).to_have_count(0)
