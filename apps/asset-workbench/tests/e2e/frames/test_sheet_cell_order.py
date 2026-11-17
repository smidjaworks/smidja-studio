"""The sheet canvas's F2a: the frame pictures put in another order by dragging a cell of the sheet
preview before another (or alt+arrow on a focused cell). The files keep their names; a save moves
every saved animation with its pictures; *back to file order* undoes it."""

from __future__ import annotations

import json
from pathlib import Path

from conftest import get_json, post_json
from playwright.sync_api import expect

from e2e.conftest import open_stage
from e2e.frames.test_animate_seam import dot_sheet


def files_of(layout_or_atlas) -> list[str]:
    return [f["file"] for f in layout_or_atlas["frames"]]


def test_a_cell_dragged_before_another_moves_the_frame_and_the_animations_follow(
    workbench, page, tmp_path
):
    dot_sheet(workbench, tmp_path, [14 + 9 * i for i in range(4)], "slide")
    status, _ = post_json(
        workbench.base, "/build/animate/save", {"name": "walk", "knobs": {"frames": [2, 3]}}
    )
    assert status == 200
    open_stage(page, workbench, "pack")
    cells = page.locator(".pack-grid.movable .pack-cell:not(.empty)")
    expect(cells).to_have_count(4)
    before = [cells.nth(i).get_attribute("aria-label").split(", ")[1] for i in range(4)]

    # The first frame dragged onto the fourth lands before it: third on the sheet.
    with page.expect_response("**/build/pack/layout") as laid:
        cells.nth(0).drag_to(cells.nth(3))
    assert files_of(laid.value.json()) == [before[1], before[2], before[0], before[3]]
    expect(page.locator(".pack-order")).to_contain_text("back to file order")

    # alt+← on the (new) last frame puts it a place earlier.
    cells.nth(3).focus()
    with page.expect_response("**/build/pack/layout") as laid:
        page.keyboard.press("Alt+ArrowLeft")
    order = [before[1], before[2], before[3], before[0]]
    assert files_of(laid.value.json()) == order

    page.get_by_text("replace without asking").click()
    with page.expect_response("**/build/pack/save") as saved:
        page.get_by_role("button", name="save sheet").click()
    assert saved.value.status == 200, saved.value.text()
    atlas = json.loads(Path(saved.value.json()["atlas"]).read_text(encoding="utf-8"))
    assert files_of(atlas) == order
    walk = next(a for a in atlas["animations"] if a["name"] == "walk")
    # walk played the third and fourth files; it still does, wherever they sit now.
    assert [atlas["frames"][i]["file"] for i in walk["frames"]] == [before[2], before[3]]
    state = get_json(workbench.base, "/build/animate/state.json")
    assert next(a for a in state["animations"] if a["name"] == "walk")["knobs"]["frames"] == [
        order.index(before[2]),
        order.index(before[3]),
    ]
    # source.dir is a path from the atlas's own folder (sprite-packer, since 2026-11-12).
    source_dir = Path(saved.value.json()["atlas"]).parent / atlas["source"]["dir"]
    assert sorted(p.name for p in source_dir.glob("*.png")) == sorted(before)

    # Opened again, the order comes back; back to file order undoes it.
    page.reload()
    expect(page.locator(".pack-order")).to_contain_text("back to file order")
    with page.expect_response("**/build/pack/layout") as laid:
        page.get_by_role("button", name="back to file order").click()
    assert files_of(laid.value.json()) == before
    expect(page.get_by_role("button", name="back to file order")).to_have_count(0)


def test_a_frame_taken_off_the_sheet_stays_in_its_set_and_comes_back(workbench, page, tmp_path):
    dot_sheet(workbench, tmp_path, [14 + 9 * i for i in range(4)], "slide")
    open_stage(page, workbench, "pack")
    cells = page.locator(".pack-grid.movable .pack-cell:not(.empty)")
    expect(cells).to_have_count(4)
    before = [cells.nth(i).get_attribute("aria-label").split(", ")[1] for i in range(4)]

    # The × on the second frame's cell takes it off; delete on a focused cell does too.
    cells.nth(1).hover()
    with page.expect_response("**/build/pack/layout") as laid:
        page.get_by_role("button", name="take frame 2 off the sheet").click()
    assert files_of(laid.value.json()) == [before[0], before[2], before[3]]
    expect(cells).to_have_count(3)
    cells.nth(0).focus()
    with page.expect_response("**/build/pack/layout") as laid:
        page.keyboard.press("Delete")
    assert files_of(laid.value.json()) == [before[2], before[3]]

    page.get_by_text("replace without asking").click()
    with page.expect_response("**/build/pack/save") as saved:
        page.get_by_role("button", name="save sheet").click()
    assert saved.value.status == 200, saved.value.text()
    atlas = json.loads(Path(saved.value.json()["atlas"]).read_text(encoding="utf-8"))
    assert files_of(atlas) == [before[2], before[3]]
    source_dir = Path(saved.value.json()["atlas"]).parent / atlas["source"]["dir"]
    assert sorted(p.name for p in source_dir.glob("*.png")) == sorted(before)

    # Opened again, the sheet still leaves them out; bring them back puts them on.
    page.reload()
    expect(cells).to_have_count(2)
    with page.expect_response("**/build/pack/layout") as laid:
        page.get_by_role("button", name="bring back 2 frames").click()
    assert files_of(laid.value.json()) == before
