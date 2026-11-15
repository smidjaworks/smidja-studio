"""Picks saved again leave the cutouts behind them: edit and the sheet step say so, and cut out again."""

from __future__ import annotations

from pathlib import Path

from conftest import get_json, post_json
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage, step

OVERWRITE = {"X-Overwrite": "1"}


def sized(n: int) -> Image.Image:
    return Image.new("RGBA", (40 + 20 * n, 40), (200, 80 + 60 * n, 40, 255))


def stages(workbench) -> dict:
    return get_json(workbench.base, "/build/state.json")["stages"]


def cut_out_then_pick_again(workbench, tmp_path) -> None:
    import_set(workbench, tmp_path, sized)
    assert post_json(workbench.base, "/build/pick/save", {"indices": [0, 1]})[0] == 200
    assert post_json(workbench.base, "/build/edit/save", {"frames": {}})[0] == 200
    assert stages(workbench)["edit"]["cutouts"] == "current"
    picked_again = post_json(
        workbench.base, "/build/pick/save", {"indices": [1, 2]}, headers=OVERWRITE
    )
    assert picked_again[0] == 200


def test_the_sheet_step_says_the_cutouts_are_behind_and_cuts_out_again(workbench, page, tmp_path):
    cut_out_then_pick_again(workbench, tmp_path)
    before = stages(workbench)
    assert before["edit"]["cutouts"] == "behind"
    # The sheet packs the picks as they are, not the cutouts of the picks before.
    assert before["pack"]["input"] == before["edit"]["input"]
    assert Path(before["pack"]["input"]).parent.name == "picked"

    open_stage(page, workbench, "pack")
    note = page.locator(".cutouts-note")
    expect(note).to_contain_text("the cutouts were made from earlier picks")
    note.get_by_role("button", name="cut out again").click()

    expect(note).to_have_count(0)
    expect(page.locator(".toast", has_text="2 frames cut out again")).to_be_visible()
    after = stages(workbench)
    assert after["edit"]["cutouts"] == "current"
    assert Path(after["pack"]["input"]).parent.name == "cutouts"
    cutouts = sorted(path.stem for path in Path(after["pack"]["input"]).glob("*.png"))
    assert cutouts == sorted(path.stem for path in Path(after["edit"]["input"]).glob("*.png"))


def test_edit_says_it_too_and_its_own_save_clears_it(workbench, page, tmp_path):
    cut_out_then_pick_again(workbench, tmp_path)
    open_stage(page, workbench, "edit")
    note = page.locator(".cutouts-note")
    expect(note).to_be_visible()
    # The cutouts are behind, so the button saves them rather than moving on.
    page.get_by_text("replace without asking").click()
    page.get_by_role("button", name="save & continue to sheet").click()

    expect(note).to_have_count(0)
    assert stages(workbench)["edit"]["cutouts"] == "current"
    # Pick shows no note: it is said where the cutouts are made and where they are packed.
    step(page, "pick").click()
    expect(page.locator(".cutouts-note")).to_have_count(0)
