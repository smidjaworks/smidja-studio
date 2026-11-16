"""How a render's end, and a render a restart cut off, are told on the page: a dialog's renders
that were stopped or fell short are not "ready"; one cut off is held, with the line's resume and a
way off the line that works after a reload; renders the line no longer lists are said and their
session let go; and a clip or a track is counted as one."""

from __future__ import annotations

import json

from conftest import get_json, post_json
from playwright.sync_api import expect

from e2e.conftest import eventually, open_jobs, open_stage
from e2e.make.test_recipes_held import _open

WHAT = "edit with a pipeline · 1 picture"


def _render(render_id: str, state: str, **more) -> dict:
    return {
        "id": render_id,
        "kind": "items",
        "body": {"workflow": "flux.json", "items": []},
        "tab": "1",
        "label": "editing 1 picture",
        "state": state,
        "asked_at": "2026-11-15T10:00:00+00:00",
        "started_at": "2026-11-15T10:00:01+00:00",
        "ended_at": None,
        "plan": None,
        "items": [],
        "result": None,
        "error": None,
        "resumed": False,
        **more,
    }


def _cut_off(render_id: str) -> dict:
    """A render the server stopped under: its first image made, its second still to make."""
    item = {"prompt_index": 0, "image_index": 0, "seed": 7, "prompt": "a deer"}
    return _render(
        render_id,
        "running",
        plan={"workflow": "flux.json", "size": "64x64"},
        items=[
            {**item, "status": "done", "image_id": "made-before"},
            {**item, "image_index": 1, "seed": 8, "status": "queued", "image_id": None},
        ],
    )


def _left(project, *entries: dict) -> None:
    folder = project / ".asset-workbench"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "render_queue.json").write_text(json.dumps(list(entries)), encoding="utf-8")


def _session(workbench, key: str, render_id: str, total: int = 2) -> None:
    """A launched edit session as a page before a reload kept it, following ``render_id``."""
    run = {"id": render_id, "total": total, "items": [], "made": None, "failed": None}
    session = {
        "id": f"edit:{key}",
        "kind": "edit",
        "key": key,
        "slot": key,
        "props": {"pictures": [{"key": key, "render": "x", "label": "fox"}]},
        "state": {"asked": {"instruction": "snow", "total": total}},
        "runs": {f"edit:{key}:run": run},
        "launched": True,
        "told": False,
        "dismissed": False,
    }
    kept = get_json(workbench.base, "/preferences.json")["project"].get("dialogs.index") or []
    values = {"dialogs.index": [*kept, key], f"dialogs.{key}": session}
    assert post_json(workbench.base, "/preferences", {"values": values})[0] == 200


def _kept(workbench) -> list[str]:
    return get_json(workbench.base, "/preferences.json")["project"].get("dialogs.index") or []


def _line(workbench) -> dict[str, str]:
    return {e["id"]: e["state"] for e in get_json(workbench.base, "/renders")["entries"]}


def test_renders_that_were_stopped_or_fell_short_are_not_told_as_ready(bare_workbench, page):
    stopped = {"run_image_ids": ["a"], "stopped": True}
    _left(
        bare_workbench.project,
        _render("rq-stopped", "stopped", result=stopped),
        _render("rq-short", "done", result={"run_image_ids": ["b"], "failed": 1}),
        _render("rq-whole", "done", result={"run_image_ids": ["c", "d"]}),
    )
    _open(bare_workbench)
    for key in ("stopped", "short", "whole"):
        _session(bare_workbench, key, f"rq-{key}")

    page.goto(f"{bare_workbench.base}/")

    toasts = page.locator(".toast")
    expect(toasts.filter(has_text=f"{WHAT}: stopped; 1 of 2 were made")).to_be_visible()
    expect(toasts.filter(has_text=f"{WHAT}: only 1 of 2 were made")).to_be_visible()
    expect(toasts.filter(has_text=f"{WHAT}: the renders are ready")).to_be_visible()
    rows = open_jobs(page).locator(".jobs-group.you .jstrip")
    expect(rows).to_have_count(3)
    expect(rows.filter(has_text="stopped · 1 of 2 made")).to_have_count(1)
    expect(rows.filter(has_text="only 1 of 2 made")).to_have_count(1)
    expect(rows.filter(has_text="ready")).to_have_count(1)


def test_a_dialogs_render_cut_off_by_a_restart_is_held_and_can_be_taken_off(bare_workbench, page):
    _left(bare_workbench.project, _cut_off("rq-cut"))
    _open(bare_workbench)
    _session(bare_workbench, "cut", "rq-cut")

    page.goto(f"{bare_workbench.base}/")
    row = open_jobs(page).locator(".jstrip", has_text=WHAT)
    expect(row).to_contain_text("render line · 0 / 2 · cut off by a restart")
    expect(row).not_to_contain_text("waiting")
    expect(row.get_by_role("button", name="resume rendering")).to_be_visible()

    # Its way off the line works after the reload: the render ends with what it had made, and
    # the session, left with nothing to follow, is no longer kept with the game.
    row.get_by_role("button", name="take it off").click()
    eventually(lambda: "rq-cut" not in _line(bare_workbench))
    expect(row).to_have_count(0)
    eventually(lambda: _kept(bare_workbench) == [])


def test_a_render_cut_off_by_a_restart_is_listed_and_its_row_resumes_the_line(bare_workbench, page):
    _left(bare_workbench.project, _cut_off("rq-cut"))
    _open(bare_workbench)

    open_stage(page, bare_workbench, "generate")
    # On its own step it is in the waiting list, said to be cut off.
    expect(page.locator(".wrow")).to_contain_text("cut off by a restart")
    expect(page.locator(".run-line")).to_contain_text("1 cut off by a restart")
    row = open_jobs(page).locator(".jobs-group.waiting .jstrip")
    expect(row).to_contain_text("render line · cut off by a restart")

    row.get_by_role("button", name="resume rendering").click()
    eventually(lambda: _line(bare_workbench).get("rq-cut") == "done", seconds=20)
    # Only the image it had left was made, and its answer still names the one made before.
    made = get_json(bare_workbench.base, "/renders/rq-cut")["render"]["result"]["run_image_ids"]
    assert made[0] == "made-before" and len(made) == 2


def test_renders_the_line_no_longer_lists_are_said_and_their_session_let_go(bare_workbench, page):
    _open(bare_workbench)
    _session(bare_workbench, "gone", "rq-trimmed")

    page.goto(f"{bare_workbench.base}/")

    said = f"{WHAT}: 1 render ended while this page was away and is no longer in the line"
    expect(page.locator(".toast", has_text=said)).to_contain_text("what it made is in assets")
    eventually(lambda: _kept(bare_workbench) == [])
    expect(page.locator(".jobs-pill")).to_have_text("jobs")


COUNTED = """async (media) => {
  const { stripDetail } = await import('/state/progress_model.js');
  const item = (status) => ({ index: 0, prompt_index: 0, image_index: 0, status, media });
  const job = { running: true, done: 1, total: 3, elapsed_ms: 0, items: [item('done'), item('running'), item('queued')] };
  return stripDetail(job, 0).detail;
}"""


def test_a_clip_and_a_track_are_counted_as_what_they_are(bare_workbench, page):
    page.goto(f"{bare_workbench.base}/")

    assert page.evaluate(COUNTED, "video") == "clip 2 / 3"
    assert page.evaluate(COUNTED, "audio") == "track 2 / 3"
    assert page.evaluate(COUNTED, "image") == "image 2 / 3"


KEEPABLE = """async (letters) => {
  const { isKeepable } = await import('/state/dialog_sessions.js');
  return isKeepable({ id: 'moves:k', kind: 'moves', key: 'k', slot: 'k', props: {}, state: { text: 'x'.repeat(letters) },
    runs: {}, launched: true, told: false, dismissed: false });
}"""


def test_a_session_too_long_for_the_games_preferences_is_known_before_it_is_launched(
    bare_workbench, page
):
    """What the launch toast asks before it adds "leave this page open until it is done"."""
    page.goto(f"{bare_workbench.base}/")

    assert page.evaluate(KEEPABLE, 30_000) is True  # kept in parts
    assert page.evaluate(KEEPABLE, 60_000) is False
