"""The board kept by the server (docs/spec/sync.md; board sync canvas 2026-11-04, 1B + 2B + 3A +
4A): the page sends changes, hears changes made elsewhere, and keeps what it could not send."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from conftest import get_json, post_json, put_json
from playwright.sync_api import expect

FIXTURES = (
    Path(__file__).resolve().parents[5]
    / "libs"
    / "workbench-sync"
    / "tests"
    / "fixtures"
    / "ops.json"
)


def _note(item_id, text, x=0, y=0):
    return {"id": item_id, "kind": "note", "x": x, "y": y, "w": 220, "h": 120, "text": text}


def _change(base, ops, client="script", seq=1, board="1"):
    status, done = post_json(
        base,
        f"/board/boards/{board}.json",
        {"v": 1, "client": client, "seq": seq, "ops": ops},
        method="PATCH",
    )
    assert status == 200, done
    return done


def _board(base, board="1"):
    return get_json(base, f"/board/boards/{board}.json")


def _eventually(base, check, board="1"):
    import time

    for _ in range(60):
        doc = _board(base, board)
        if check(doc):
            return doc
        time.sleep(0.15)
    raise AssertionError(_board(base, board))


def _open(page, base):
    page.goto(base + "/#/board")
    expect(page.locator(".bd-note").first).to_be_visible()
    expect(page.locator(".bd-saved")).to_have_text("saved")


def _note_called(page, title):
    return page.locator(".bd-note", has=page.locator("h3", has_text=title))


def test_the_page_rules_answer_the_servers_cases(workbench, page):
    fixtures = json.loads(FIXTURES.read_text(encoding="utf-8"))
    page.goto(workbench.base + "/#/board")
    answers = page.evaluate(
        """async (fixtures) => {
          const ops = await import('/lib/sync/ops.js');
          const shape = { collections: fixtures.collections };
          const cases = fixtures.cases.map((c) => {
            const done = ops.applyOps(c.before, c.ops, shape);
            return { name: c.name, ok: ops.same(done.doc, c.after) && done.ignored.length === c.ignored };
          });
          const diffs = fixtures.diffs.map((c) => ({
            name: c.name,
            ok: ops.same(ops.applyOps(c.before, ops.diffOps(c.before, c.after, shape), shape).doc, c.after),
          }));
          return [...cases, ...diffs];
        }""",
        fixtures,
    )
    assert [a["name"] for a in answers if not a["ok"]] == []
    assert len(answers) == len(fixtures["cases"]) + len(fixtures["diffs"])


def test_a_change_made_elsewhere_lands_ringed_with_a_toast_and_undo_takes_it_off(workbench, page):
    put_json(
        workbench.base,
        "/board/board.json",
        {"items": [_note("a", "# Fox Girl"), _note("b", "# Lantern", x=300)]},
    )
    _open(page, workbench.base)
    _change(
        workbench.base,
        [{"op": "put", "coll": "items", "id": "c", "entity": _note("c", "# Rivals", y=200)}],
    )
    rivals = _note_called(page, "Rivals")
    expect(rivals).to_be_visible()
    expect(rivals).to_have_class(re.compile(r"\bchanged\b"))
    toast = page.locator(".toast.info", has_text="1 thing changed elsewhere")
    expect(toast).to_be_visible()
    toast.get_by_role("button", name="undo").click()
    expect(rivals).to_have_count(0)
    _eventually(workbench.base, lambda b: [it["id"] for it in b["items"]] == ["a", "b"])


def test_a_burst_of_changes_is_one_toast_and_one_undo(workbench, page):
    put_json(workbench.base, "/board/board.json", {"items": [_note("a", "# Fox Girl")]})
    _open(page, workbench.base)
    for n in range(4):
        _change(
            workbench.base,
            [
                {
                    "op": "put",
                    "coll": "items",
                    "id": f"n{n}",
                    "entity": _note(f"n{n}", f"# idea {n}", y=150 * (n + 1)),
                }
            ],
            seq=n + 1,
        )
        expect(_note_called(page, f"idea {n}")).to_be_visible()
    expect(page.locator(".toast.info")).to_have_count(1)
    expect(page.locator(".toast.info")).to_contain_text("4 things changed elsewhere")
    page.locator(".bd-stage").click(position={"x": 5, "y": 5})
    page.keyboard.press("Control+z")
    expect(page.locator(".bd-note")).to_have_count(1)
    _eventually(workbench.base, lambda b: [it["id"] for it in b["items"]] == ["a"])


def test_two_windows_changing_one_note_keep_both_changes(workbench, page):
    put_json(
        workbench.base,
        "/board/board.json",
        {"items": [_note("a", "# Fox Girl"), _note("b", "# Lantern", x=300)]},
    )
    other = page.context.new_page()
    _open(page, workbench.base)
    _open(other, workbench.base)
    # This window moves the note (a drag), the other renames its text through the server's route.
    note = _note_called(page, "Fox Girl")
    box = note.bounding_box()
    page.mouse.move(box["x"] + 20, box["y"] + 60)
    page.mouse.down()
    page.mouse.move(box["x"] + 120, box["y"] + 160, steps=6)
    page.mouse.up()
    # A drag is saved as it goes; what counts is where it ended, once the head says it is kept.
    page.wait_for_timeout(1200)
    expect(page.locator(".bd-saved")).to_have_text("saved")
    moved = _board(workbench.base)
    assert moved["items"][0]["x"] != 0
    other_note = _note_called(other, "Fox Girl")
    other_note.dblclick()
    text = other.get_by_label("the note, in markdown")
    text.fill("# Vixen")
    text.press("Escape")
    kept = _eventually(workbench.base, lambda b: b["items"][0]["text"] == "# Vixen")
    assert kept["items"][0]["x"] == moved["items"][0]["x"]
    expect(_note_called(page, "Vixen")).to_be_visible()
    other.close()


@pytest.mark.allow_problems
def test_offline_the_change_is_kept_retried_and_sent_once(workbench, page):
    put_json(workbench.base, "/board/board.json", {"items": [_note("a", "# Fox Girl")]})
    _open(page, workbench.base)
    refused = {"n": 0}

    def drop(route):
        if route.request.method == "PATCH" and refused["n"] < 3:
            refused["n"] += 1
            route.abort()
        else:
            route.continue_()

    page.route(re.compile(r".*/board/boards/1\.json$"), drop)
    rev = _board(workbench.base)["rev"]
    page.keyboard.press("n")
    expect(page.locator(".bd-saved")).to_have_text("offline · kept, retrying")
    expect(page.locator(".bd-saved")).to_have_class(re.compile(r"\boffline\b"))
    expect(page.locator(".bd-saved")).to_have_text("saved", timeout=15000)
    board = _board(workbench.base)
    assert len(board["items"]) == 2
    assert board["rev"] == rev + 1


@pytest.mark.allow_problems
def test_a_change_not_sent_is_put_back_after_a_reload(workbench, page):
    put_json(workbench.base, "/board/board.json", {"items": [_note("a", "# Fox Girl")]})
    _open(page, workbench.base)
    page.route(
        re.compile(r".*/board/boards/1\.json$"),
        lambda route: route.abort() if route.request.method == "PATCH" else route.continue_(),
    )
    page.keyboard.press("n")
    expect(page.locator(".bd-saved")).to_have_text("offline · kept, retrying")
    page.unroute(re.compile(r".*/board/boards/1\.json$"))
    page.reload()
    expect(page.locator(".bd-note")).to_have_count(2)
    _eventually(workbench.base, lambda b: len(b["items"]) == 2)


def test_the_board_shown_removed_in_another_window_gives_way_with_a_toast(workbench, page):
    put_json(workbench.base, "/board/board.json", {"items": [_note("a", "# Fox Girl")]})
    post_json(workbench.base, "/board/boards", {"name": "the world"})
    put_json(workbench.base, "/board/boards/2.json", {"items": [_note("w", "# The World")]})
    _open(page, workbench.base)
    expect(_note_called(page, "The World")).to_be_visible()
    post_json(workbench.base, "/board/boards/2", {}, method="DELETE")
    toast = page.locator(
        ".toast.warn", has_text="the world was removed in another window; showing ideas"
    )
    expect(toast).to_be_visible()
    expect(_note_called(page, "Fox Girl")).to_be_visible()
    toast.get_by_role("button", name="bring it back").click()
    expect(_note_called(page, "The World")).to_be_visible()


def test_a_tab_added_in_another_window_shows_here_and_the_board_shown_stays(workbench, page):
    put_json(workbench.base, "/board/board.json", {"items": [_note("a", "# Fox Girl")]})
    _open(page, workbench.base)
    post_json(workbench.base, "/board/boards", {"name": "the world"})
    expect(page.locator(".rt-open", has_text="the world")).to_be_visible()
    expect(_note_called(page, "Fox Girl")).to_be_visible()
