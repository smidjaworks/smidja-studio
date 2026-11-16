"""Describe takes its turn on the render line (TODO canvas 2026-11-16, QA): asked while a render
waits, the dialog says its place, the jobs bar lists it waiting on the line with *take it off*,
and once its turn has come and gone, closed, it waits for you with the button that opens it."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from playwright.sync_api import expect

from e2e.conftest import eventually, open_jobs, open_stage, rendered


def _render_waiting(workbench) -> None:
    """A render waiting its turn on a held line."""
    post_json(workbench.base, "/renders/pause", {})
    status, data = post_json(
        workbench.base,
        "/renders",
        {"kind": "queue", "body": {"workflow": "flux.json"}, "id": "rq-waiting"},
    )
    assert status == 200, data


def _ask_describe(page, workbench):
    open_stage(page, workbench, "prompts")
    page.get_by_role("button", name="from an image").click()
    dialog = page.get_by_role("dialog", name="describe an image")
    dialog.locator(".ptile-pick").first.click()
    dialog.get_by_role("button", name="use this picture").click()
    dialog.get_by_role("button", name="describe", exact=True).click()
    return dialog


def _describes(workbench) -> list[dict]:
    entries = get_json(workbench.base, "/renders")["entries"]
    return [e for e in entries if e["kind"] == "describe"]


def test_a_describe_behind_a_render_says_its_place_and_is_taken_off_from_the_bar(workbench, page):
    rendered(workbench)
    _render_waiting(workbench)

    dialog = _ask_describe(page, workbench)
    expect(dialog).to_contain_text("number 2 in line")
    dialog.get_by_role("button", name="close", exact=True).last.click()

    bar = open_jobs(page)
    row = bar.locator(".jobs-group.waiting .jstrip", has_text="describe · ")
    expect(row).to_contain_text("render line · number 2 in line")
    row.get_by_role("button", name="take it off").click()

    expect(row).to_have_count(0)
    eventually(lambda: [e["state"] for e in _describes(workbench)] == ["stopped"])
    assert get_json(workbench.base, "/renders/rq-waiting")["render"]["state"] == "waiting"


def test_a_describe_runs_after_the_render_and_then_waits_for_you(workbench, page):
    rendered(workbench)
    _render_waiting(workbench)

    dialog = _ask_describe(page, workbench)
    expect(dialog).to_contain_text("number 2 in line")
    dialog.get_by_role("button", name="close", exact=True).last.click()
    eventually(lambda: [e["state"] for e in _describes(workbench)] == ["waiting"])

    post_json(workbench.base, "/renders/resume", {})

    expect(page.locator(".toast", has_text=re.compile(r"describe · .*: ready"))).to_be_visible(
        timeout=15000
    )
    described = _describes(workbench)[0]
    rendered_first = get_json(workbench.base, "/renders/rq-waiting")["render"]
    # Stamped to the second: the render began no later, and had ended when the describe ran.
    assert rendered_first["started_at"] <= described["started_at"]
    assert rendered_first["ended_at"] <= described["started_at"]
    assert described["result"]["items"]
    bar = open_jobs(page)
    waits = bar.locator(".jobs-group.you .jstrip", has_text="describe · ")
    expect(waits).to_contain_text("ready")
    waits.get_by_role("button", name="see what it saw…").click()
    expect(dialog.locator(".dsc-row")).to_have_count(3)
