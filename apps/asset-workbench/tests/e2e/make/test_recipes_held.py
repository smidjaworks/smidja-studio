"""The recipes line after a restart: it opens paused with what was on it, the note over the
steps and over the recipes place says so and offers resume and clear, and a run the restart cut
off is still a run on its way: it has a tab, its done steps are done, and it can be stopped or
resumed."""

from __future__ import annotations

import json

from conftest import get_json, open_game, post_json, seed_prompts, wait_run
from playwright.sync_api import expect

from e2e.conftest import choose_pipeline, eventually
from e2e.core.test_features import turn

READ = {"step": "read_board", "args": {}}


def _run(run_id: str, name: str, state: str, plan: dict | None = None) -> dict:
    steps = [{"id": "s1", **READ}, {"id": "s2", **READ}]
    return {
        "id": run_id,
        "kind": "recipe",
        "body": {"name": name, "recipe": None, "steps": steps},
        "tab": "1",
        "label": name,
        "state": state,
        "asked_at": "2026-11-15T10:00:00+00:00",
        "started_at": "2026-11-15T10:00:01+00:00" if plan else None,
        "ended_at": None,
        "plan": plan,
        "items": [],
        "result": None,
        "error": None,
        "resumed": False,
    }


def _left_by_a_restart(project) -> None:
    """A recipes line as a stopped server leaves it: one run mid-way (its first step answered),
    one waiting behind it."""
    done = {"answers": {"s1": {"text": "the board"}}, "done": ["s1"], "loops": {}}
    cut_off = _run("rr-cut", "a fox", "running", {**done, "parked_at": None})
    folder = project / ".asset-workbench"
    folder.mkdir(parents=True, exist_ok=True)
    line = [cut_off, _run("rr-next", "a deer", "waiting")]
    (folder / "recipe_runs.json").write_text(json.dumps(line), encoding="utf-8")


def _open(bare_workbench) -> None:
    entry = post_json(bare_workbench.base, "/projects/add", {"path": str(bare_workbench.project)})[
        1
    ]
    open_game(bare_workbench, entry["id"])
    # A game with prompts and a pipeline opens on its steps, with no dialog over them.
    seed_prompts(bare_workbench)
    choose_pipeline(bare_workbench)


def _line(workbench) -> dict:
    return get_json(workbench.base, "/recipe-runs")


def _states(workbench) -> dict[str, str]:
    return {entry["id"]: entry["state"] for entry in _line(workbench)["entries"]}


def test_a_restart_holds_the_recipes_line_and_the_note_resumes_it(bare_workbench, page):
    _left_by_a_restart(bare_workbench.project)
    _open(bare_workbench)

    page.goto(f"{bare_workbench.base}/")
    note = page.locator(".service-notice.recipe-line")
    expect(note).to_contain_text("Recipes are paused")
    expect(note).to_contain_text("restarted in the middle of the run a fox")
    expect(note).to_contain_text("1 run is waiting")
    assert _states(bare_workbench) == {"rr-cut": "interrupted", "rr-next": "waiting"}

    note.get_by_role("button", name="resume").click()

    expect(note).to_have_count(0)
    assert wait_run(bare_workbench.base, "rr-cut", "done", "failed")["state"] == "done"
    assert wait_run(bare_workbench.base, "rr-next", "done", "failed")["state"] == "done"


def test_clearing_a_held_recipes_line_stops_its_runs_and_frees_it(bare_workbench, page):
    _left_by_a_restart(bare_workbench.project)
    _open(bare_workbench)

    page.goto(f"{bare_workbench.base}/")
    page.locator(".service-notice.recipe-line").get_by_role("button", name="clear the line").click()

    expect(page.locator(".service-notice.recipe-line")).to_have_count(0)
    eventually(lambda: set(_states(bare_workbench).values()) == {"stopped"})
    # Nothing is held any more: a run asked now takes its turn.
    assert not _line(bare_workbench)["paused"]
    steps = [{"id": "s1", **READ}]
    _, started = post_json(bare_workbench.base, "/recipe-runs", {"name": "after", "steps": steps})
    assert wait_run(bare_workbench.base, started["run"]["id"], "done", "failed")["state"] == "done"


def test_a_cut_off_run_is_still_going_and_can_be_stopped_or_resumed(bare_workbench, page):
    _left_by_a_restart(bare_workbench.project)
    _open(bare_workbench)
    turn(bare_workbench, recipes=True)

    page.goto(bare_workbench.base + "/#/recipes")
    expect(page.locator(".service-notice.recipe-line")).to_contain_text("Recipes are paused")
    page.locator(".rc-tabs .run-tab", has_text="all runs").get_by_role("button").first.click()
    runs = page.locator(".rc-runs")
    expect(runs.locator(".card-label")).to_have_text(["going"])
    cut_off = runs.locator(".list-row", has_text="a fox")
    expect(cut_off).to_contain_text("step 2 of 2, read the board")
    expect(cut_off.locator(".rc-run-state")).to_have_text("cut off")
    # Both have a tab: the one cut off is a run on its way, not one that ended.
    expect(page.locator(".rc-tabs .run-tab", has_text="a fox")).to_contain_text("cut off")

    # A run that waits its turn has a ring that turns; one with a step done stands at how far it is.
    turning = "el => getComputedStyle(el).animationName"
    waiting = runs.locator(".list-row", has_text="a deer")
    assert waiting.locator(".icon-ring").evaluate(turning) == "jspin"
    assert cut_off.locator(".icon-ring").evaluate(turning) == "none"

    # The run waiting behind it is taken off the line.
    runs.locator(".list-row", has_text="a deer").get_by_role("button", name="stop the run").click()
    eventually(lambda: _states(bare_workbench)["rr-next"] == "stopped")
    assert _line(bare_workbench)["paused"]  # the cut-off run is still held

    cut_off.get_by_role("button", name="open").click()
    expect(page.locator(".stepper .step.done")).to_have_count(1)
    expect(page.locator(".stepper .step-note").nth(1)).to_have_text("cut off")
    expect(page.locator(".page-head").get_by_role("button", name="stop the run")).to_be_visible()

    page.locator(".page-head").get_by_role("button", name="resume").click()

    expect(page.locator(".rc-tabs .run-tab.on")).to_contain_text("done", timeout=30000)
    expect(page.locator(".stepper .step.done")).to_have_count(2)
    expect(page.locator(".service-notice.recipe-line")).to_have_count(0)
