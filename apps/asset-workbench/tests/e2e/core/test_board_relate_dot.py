"""The board's relate dot and minimap, drawn by the parts the catalog's relations map shares
(shared/plane_parts.tsx, shared/minimap.tsx; TODO canvas 2026-11-20, R1 + R2): the dot of the one
thing selected dragged onto another relates them; the minimap shows the board and moves the view."""

from __future__ import annotations

from conftest import put_json
from playwright.sync_api import expect

from e2e.conftest import board_until


def _note(id_, x, y, text):
    return {"id": id_, "kind": "note", "x": x, "y": y, "w": 180, "h": 90, "text": text}


def test_the_relate_dot_relates_two_things_and_the_minimap_moves_the_view(workbench, page):
    put_json(
        workbench.base,
        "/board/board.json",
        {
            "items": [_note("a", 40, 40, "the fox"), _note("b", 420, 220, "the lantern")],
            "edges": [],
        },
    )
    page.goto(workbench.base + "/#/board")
    expect(page.locator(".bd-note")).to_have_count(2)

    page.locator('[data-id="a"]').click()
    dot = page.locator(".bd-relate")
    expect(dot).to_have_count(1)
    start = dot.bounding_box()
    end = page.locator('[data-id="b"]').bounding_box()
    page.mouse.move(start["x"] + start["width"] / 2, start["y"] + start["height"] / 2)
    page.mouse.down()
    page.mouse.move(end["x"] + end["width"] / 2, end["y"] + end["height"] / 2, steps=8)
    expect(page.locator(".bd-ghost")).to_have_count(1)
    page.mouse.up()
    expect(page.locator(".bd-ghost")).to_have_count(0)
    board = board_until(workbench.base, lambda b: len(b["edges"]) == 1)
    assert (board["edges"][0]["from"], board["edges"][0]["to"]) == ("a", "b")

    minimap = page.locator(".bd-minimap")
    expect(minimap).to_be_visible()
    expect(minimap.locator(".bd-mini-note")).to_have_count(2)
    world = page.locator(".bd-world")
    before = world.get_attribute("style")
    box = minimap.bounding_box()
    page.mouse.click(box["x"] + box["width"] - 8, box["y"] + box["height"] - 8)
    expect(world).not_to_have_attribute("style", before)
