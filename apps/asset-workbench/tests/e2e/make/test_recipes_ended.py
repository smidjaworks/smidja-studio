"""A recipe run that ended without finishing: the step it failed or was stopped at says so, and
the steps after it are still to come."""

from __future__ import annotations

import json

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
