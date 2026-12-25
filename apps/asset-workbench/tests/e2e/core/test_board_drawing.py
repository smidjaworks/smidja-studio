"""Drawing on the board (board drawing canvas 2026-10-29, B + D + S): the dock's *draw* turns it
into the pen's bar, strokes drawn in one go land in one drawing, and a drawing is a thing that is
selected, widened, drawn into and erased, kept in board.json by its vector's ref."""

from __future__ import annotations

import os
from pathlib import Path

from conftest import get_json, until
from playwright.sync_api import expect

SHOTS = os.environ.get("BOARD_SHOTS")


def _shot(page, name):
    if SHOTS:
        page.screenshot(path=str(Path(SHOTS) / f"{name}.png"))


def _board(base):
    """The active board, each drawing's strokes loaded from its vector (board.json holds none)."""
    board = get_json(base, "/board/board.json")
    for item in _ink(board):
        assert "strokes" not in item, item
        item["strokes"] = get_json(base, f"/vectors/{item['vector']}")["strokes"]
    return board


def _saved(base, check):
    """The active board, strokes loaded, once it passes ``check``: the page sends it a moment
    after a change."""
    return until(lambda: check(board := _board(base)) and board, 6.0)


def _ink(board):
    return [it for it in board["items"] if it["kind"] == "ink"]


def _stroke(page, at, points):
    """A stroke through `points` (screen offsets from the stage's top left)."""
    x0, y0 = at
    page.mouse.move(x0 + points[0][0], y0 + points[0][1])
    page.mouse.down()
    for x, y in points[1:]:
        page.mouse.move(x0 + x, y0 + y, steps=4)
    page.mouse.up()


def test_strokes_drawn_together_are_one_drawing_kept_on_the_board(workbench, page):
    page.goto(workbench.base + "/#/board")
    dock = page.get_by_role("toolbar", name="add to the board")
    dock.get_by_role("button", name="draw", exact=True).click()
    bar = page.get_by_role("toolbar", name="the pen")
    expect(bar).to_be_visible()
    expect(dock).to_have_count(0)
    expect(page.locator(".key-hints")).to_contain_text("a straight line")
    box = page.locator(".bd-stage").bounding_box()
    at = (box["x"], box["y"])

    _stroke(page, at, [(200, 200), (240, 230), (300, 210), (340, 260)])
    _stroke(page, at, [(220, 290), (330, 300)])
    page.keyboard.press("h")
    expect(bar.get_by_role("button", name="highlighter (H)")).to_have_attribute(
        "aria-pressed", "true"
    )
    _stroke(page, at, [(200, 250), (330, 250)])
    # Far from the first, a stroke starts another drawing.
    page.keyboard.press("p")
    _stroke(page, at, [(800, 420), (860, 470)])
    board = _saved(workbench.base, lambda b: len(_ink(b)) == 2)
    first, second = _ink(board)
    assert [s["pen"] for s in first["strokes"]] == ["pen", "pen", "highlighter"]
    assert len(second["strokes"]) == 1
    assert first["x"] < 200 and first["w"] > 120
    _shot(page, "drawing")

    page.keyboard.press("Escape")
    expect(bar).to_have_count(0)
    expect(page.get_by_role("toolbar", name="add to the board")).to_be_visible()
    # The drawing last drawn into is left selected, with its bar.
    expect(page.locator(".bd-bar")).to_contain_text("drawing · 1 stroke")

    page.reload()
    expect(page.locator(".bd-ink")).to_have_count(2)
    page.mouse.click(at[0] + 270, at[1] + 230)
    selection_bar = page.locator(".bd-bar")
    expect(selection_bar).to_contain_text("drawing · 3 strokes")
    # Moved, a drawing is saved by its ref: its strokes are not sent again.
    stored = []
    page.on(
        "request",
        lambda r: stored.append(r) if r.method == "POST" and "/vectors" in r.url else None,
    )
    x = first["x"]
    page.mouse.move(at[0] + 270, at[1] + 230)
    page.mouse.down()
    page.mouse.move(at[0] + 330, at[1] + 230, steps=4)
    page.mouse.up()
    _saved(workbench.base, lambda b: _ink(b)[0]["x"] > x + 30)
    assert stored == []
    selection_bar.get_by_role("button", name="thick").click()
    board = _saved(workbench.base, lambda b: _ink(b)[0]["strokes"][0]["size"] == 8)
    assert [s["size"] for s in _ink(board)[0]["strokes"]] == [8, 8, 32]
    _shot(page, "drawing-selected")


def test_a_drawing_is_drawn_into_and_erased_one_stroke_at_a_time(workbench, page):
    page.goto(workbench.base + "/#/board")
    page.get_by_role("toolbar", name="add to the board").get_by_role(
        "button", name="draw", exact=True
    ).click()
    box = page.locator(".bd-stage").bounding_box()
    at = (box["x"], box["y"])
    _stroke(page, at, [(200, 200), (320, 200)])
    _stroke(page, at, [(200, 260), (320, 260)])
    page.keyboard.press("Escape")
    _saved(workbench.base, lambda b: len(_ink(b)) == 1 and len(_ink(b)[0]["strokes"]) == 2)

    # Enter on the drawing picks the pen up to draw into it, however far the stroke lands.
    page.keyboard.press("Enter")
    expect(page.get_by_role("toolbar", name="the pen")).to_be_visible()
    _stroke(page, at, [(700, 500), (760, 520)])
    board = _saved(workbench.base, lambda b: len(_ink(b)[0]["strokes"]) == 3)
    assert len(_ink(board)) == 1

    # The eraser takes a stroke off whole; undo brings it back; the last stroke takes the drawing.
    page.keyboard.press("e")
    _stroke(page, at, [(260, 185), (260, 215)])
    _saved(workbench.base, lambda b: len(_ink(b)[0]["strokes"]) == 2)
    page.keyboard.press("Control+z")
    _saved(workbench.base, lambda b: len(_ink(b)[0]["strokes"]) == 3)
    _stroke(page, at, [(260, 180), (260, 280)])
    _stroke(page, at, [(730, 490), (730, 530)])
    _saved(workbench.base, lambda b: _ink(b) == [])


def test_alt_erases_only_what_is_in_reach_of_a_straight_line(workbench, page):
    page.goto(workbench.base + "/#/board")
    answer = page.evaluate(
        """async () => {
          const { erase } = await import('/panels/board/ink_model.js');
          const stroke = { pen: 'pen', colour: '#fff', size: 2, points: [0, 50, 200, 50], pressure: [0, 1] };
          const items = [{ id: 'i', kind: 'ink', x: 0, y: 0, w: 200, h: 100, vw: 200, vh: 100, strokes: [stroke] }];
          const at = (x, y) => erase(items, { x, y }, 8, true);
          const lines = (left) => left.flatMap((item) => item.strokes.map((s) => s.points));
          const middle = at(100, 50);
          return {
            middle: lines(middle), pressure: middle[0].strokes.map((s) => s.pressure), end: lines(at(198, 50)),
            isUntouched: at(100, 80) === items,
          };
        }"""
    )
    # The eraser's 8 and half the stroke's 2 reach 9 to each side.
    assert answer["middle"] == [[0, 50, 91, 50], [109, 50, 200, 50]]
    assert [len(pressure) for pressure in answer["pressure"]] == [2, 2]
    assert answer["end"] == [[0, 50, 189, 50]]
    # Nothing in reach is no change, so no step to undo.
    assert answer["isUntouched"]
