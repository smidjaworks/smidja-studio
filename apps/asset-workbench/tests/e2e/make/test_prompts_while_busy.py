"""The prompts step while something is going: the list stays on screen while the writer adds to
it, a write in one tab holds nothing in another, and one row's render leaves the other rows'
buttons free (the line queues them)."""

from __future__ import annotations

import re
import threading

from conftest import StreamingCompleter, post_json, put_json
from playwright.sync_api import expect

from e2e.conftest import hold_comfy, open_stage, rendered, seed_prompts


def _hold_the_writer(workbench):
    """The writer stops after its first piece until released. Returns (reached, release)."""
    reached, release = threading.Event(), threading.Event()

    def hold(n):
        if n == 0:
            reached.set()
            release.wait(20)

    workbench.fakes.llm = lambda: StreamingCompleter(on_chunk=hold)
    return reached, release


def _add(page):
    page.get_by_label("anchor prompt (or a rough idea)").fill("a deer")
    page.get_by_role("button", name=re.compile(r"add \d+ prompts")).click()


def test_the_prompts_stay_on_screen_while_more_are_written(workbench, page):
    seed_prompts(workbench)
    open_stage(page, workbench, "prompts")
    expect(page.locator(".plist:not(.jlist) .prow")).to_have_count(8)
    reached, release = _hold_the_writer(workbench)

    _add(page)
    assert reached.wait(10)
    expect(page.locator(".job-title")).to_have_text("Writing prompts")
    expect(page.locator(".plist:not(.jlist) .prow")).to_have_count(8)
    expect(page.locator(".plist:not(.jlist) .ptext").first).to_have_text("a sprite variation 1")

    release.set()
    expect(page.locator(".job-title")).to_have_count(0)
    expect(page.locator(".plist .prow")).to_have_count(16)


def test_a_write_in_one_tab_holds_nothing_in_another(workbench, page):
    seed_prompts(workbench)
    post_json(
        workbench.base,
        "/generate/tabs",
        {
            "start": "blank",
            "pipeline": "global:flux.json",
            "prompts": [{"prompt": "a fox"}, {"prompt": "a hare"}],
        },
    )
    put_json(workbench.base, "/generate/tabs/active", {"id": "1"})
    open_stage(page, workbench, "prompts")
    expect(page.locator(".plist .prow")).to_have_count(8)
    reached, release = _hold_the_writer(workbench)

    _add(page)
    assert reached.wait(10)
    page.locator(".run-tab").nth(1).locator(".rt-open").click()

    # The other tab's list is its own, not hidden behind the first tab's write, and free to change.
    expect(page.locator(".plist .ptext")).to_have_text(["a fox", "a hare"])
    expect(page.locator(".job-title")).to_have_count(0)
    expect(page.locator(".prow").first.get_by_title("rewrite this prompt")).to_be_enabled()
    release.set()


def test_one_rows_render_leaves_the_other_rows_free_to_render(workbench, page):
    rendered(workbench)
    open_stage(page, workbench, "prompts")
    rows = page.locator(".plist .prow")
    expect(rows).to_have_count(8)
    reached, release = hold_comfy(workbench, at=None)

    rows.nth(0).locator(".row-render button").click()
    assert reached.wait(10)
    expect(rows.nth(0).locator(".row-render button")).to_be_disabled()
    expect(rows.nth(1).locator(".row-render button")).to_be_enabled()
    rows.nth(1).locator(".row-render button").click()
    expect(rows.nth(1).locator(".row-render button")).to_be_disabled()

    release.set()
    expect(rows.nth(0).locator(".row-render button")).to_be_enabled(timeout=15000)
    expect(rows.nth(1).locator(".row-render button")).to_be_enabled(timeout=15000)
