"""A recipe run that ended without finishing: the step it failed or was stopped at says so, the
steps after it are still to come, and its head runs the plan again as a new run. And a run whose
step finds ComfyUI not answering has not ended: it is held until the line is resumed."""

from __future__ import annotations

import json

from conftest import FakeComfyClient, get_json, post_json, put_note, wait_run
from playwright.sync_api import expect

from e2e.core.test_features import turn
from e2e.make.test_recipes_held import _open, _run

FIRST_DONE = {
    "answers": {"s1": {"text": "the board"}},
    "done": ["s1"],
    "loops": {},
    "parked_at": None,
}


def _ended(project, state: str, error: str | None) -> None:
    """A recipes line with one run that ended at its second step."""
    run = {
        **_run("rr-ended", "a fox", state, FIRST_DONE),
        "ended_at": "2026-11-15T10:00:09+00:00",
        "error": error,
    }
    folder = project / ".asset-workbench"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "recipe_runs.json").write_text(json.dumps([run]), encoding="utf-8")


def _open_the_run(workbench, page) -> None:
    _open(workbench)
    turn(workbench, recipes=True)
    page.goto(workbench.base + "/#/recipes")
    page.locator(".rc-runs .list-row", has_text="a fox").get_by_role("button", name="open").click()


def test_a_failed_run_says_failed_at_the_step_it_failed_at(bare_workbench, page):
    _ended(bare_workbench.project, "failed", "the board could not be read")

    _open_the_run(bare_workbench, page)

    notes = page.locator(".stepper .step-note")
    expect(page.locator(".stepper .step.done")).to_have_count(1)
    expect(notes.nth(1)).to_have_text("failed")
    # The tab opens on the step that failed, and the head says why.
    expect(page.locator(".stepper .step.on .step-note")).to_have_text("failed")
    expect(page.locator(".page-head")).to_contain_text("failed: the board could not be read")


def test_a_stopped_run_says_stopped_at_the_step_it_was_stopped_at(bare_workbench, page):
    _ended(bare_workbench.project, "stopped", None)

    _open_the_run(bare_workbench, page)

    expect(page.locator(".stepper .step-note").nth(1)).to_have_text("stopped")


def test_a_failed_run_is_run_again_as_a_new_run_of_its_plan(bare_workbench, page):
    _ended(bare_workbench.project, "failed", "the board could not be read")
    _open_the_run(bare_workbench, page)

    page.locator(".page-head").get_by_role("button", name="run again").click()

    # The new run has the old one's name and plan, and its tab is the one shown.
    expect(page.locator(".rc-tabs .run-tab.on")).to_contain_text("done", timeout=30000)
    runs = get_json(bare_workbench.base, "/recipe-runs")["entries"]
    assert [run["state"] for run in runs] == ["failed", "done"]
    assert runs[1]["label"] == "a fox" and runs[1]["body"]["steps"] == runs[0]["body"]["steps"]
    expect(page.locator(".stepper .step.done")).to_have_count(2)
    expect(page.locator(".page-head").get_by_role("button", name="run again")).to_have_count(0)


def test_a_run_comfyui_did_not_answer_is_held_and_the_note_resumes_it(workbench, page, monkeypatch):
    put_note(workbench.base, "a shy fox girl with a lantern", in_group="Ember")
    turn(workbench, recipes=True)
    monkeypatch.setattr(FakeComfyClient, "down", True)
    _, started = post_json(workbench.base, "/recipes/asset-from-board/run", {"on": {"group": "g1"}})
    run_id = started["run"]["id"]
    assert wait_run(workbench.base, run_id, "interrupted", "failed")["state"] == "interrupted"

    page.goto(workbench.base + "/#/recipes")
    note = page.locator(".service-notice.recipe-line")
    expect(note).to_contain_text("ComfyUI was not reachable for the run Ember · asset from a board")
    expect(note).to_contain_text("Start ComfyUI again, then resume.")
    # The run is on its way, cut off at the render, and its head says why.
    expect(page.locator(".stepper .step.on .step-note")).to_have_text("cut off")
    expect(page.locator(".page-head")).to_contain_text("could not reach ComfyUI")

    monkeypatch.setattr(FakeComfyClient, "down", False)
    note.get_by_role("button", name="resume").click()

    expect(note).to_have_count(0)
    assert wait_run(workbench.base, run_id, "parked", "failed")["state"] == "parked"
