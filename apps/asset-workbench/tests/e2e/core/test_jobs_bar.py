"""The jobs bar (TODO canvas 2026-11-15, 4B): the title bar's pill reads *jobs* with what runs and
what waits for you, and opens a rail that lists it all in groups: running, here on this page,
waiting on the line, waits for you. It shares the window's right edge with history: each opens
as a drawer, and only one of the two is pinned beside the page.

A dialog's renders opened again from the bar are in gallery/test_make_from.py, its tasks in the
`*_task.py` files, and a job of the place on screen in core/test_page_smoke.py."""

from __future__ import annotations

import json
import re

from conftest import get_json
from playwright.sync_api import expect

from e2e.conftest import (
    choose_pipeline,
    eventually,
    hold_comfy,
    open_activity,
    open_assets,
    open_jobs,
    open_stage,
    rendered,
)
from e2e.core.test_command_palette import palette
from e2e.core.test_features import turn
from e2e.make.test_recipes_held import _open as _open_game
from e2e.make.test_recipes_held import _run

RENDER = re.compile(r"^render \d+ images?$")


def _line(workbench) -> dict:
    return get_json(workbench.base, "/renders")


def test_the_pill_reads_jobs_and_the_bar_says_nothing_is_running(workbench, page):
    open_stage(page, workbench, "prompts")
    pill = page.locator(".jobs-pill")
    expect(pill).to_have_text("jobs")
    expect(pill).to_have_attribute("aria-pressed", "false")

    bar = open_jobs(page)
    expect(pill).to_have_attribute("aria-pressed", "true")
    expect(bar).to_contain_text("nothing is running")
    expect(bar).to_contain_text("What has ended is in history.")
    expect(bar.locator(".jstrip")).to_have_count(0)

    # Its way to what has ended: history takes the edge, and jobs gives it up.
    bar.get_by_role("button", name="open history →").click()
    expect(page.get_by_role("dialog", name="recent history")).to_be_visible()
    expect(page.locator(".jobs-bar")).to_have_count(0)
    page.keyboard.press("Escape")
    expect(page.locator(".rail-drawer")).to_have_count(0)


def test_the_bar_lists_a_running_render_and_a_waiting_one_with_stop_and_take_off(workbench, page):
    rendered(workbench)
    choose_pipeline(workbench)
    reached, release = hold_comfy(workbench)
    open_stage(page, workbench, "generate")
    page.get_by_role("main").get_by_role("button", name=RENDER).click()
    assert reached.wait(10)
    page.get_by_role("button", name="queue ").click()
    expect(page.locator(".wrow")).to_have_count(1)

    # From another place: the render going is running, the one behind it waits on the line.
    open_assets(page, workbench)
    expect(page.locator(".jobs-pill")).to_have_text("jobs · 1 running")
    bar = open_jobs(page)
    running = bar.locator(".jobs-group.running .jstrip")
    waiting = bar.locator(".jobs-group.waiting .jstrip")
    expect(running).to_have_count(1)
    expect(running).to_contain_text("render line")
    expect(running.get_by_role("progressbar")).to_have_count(1)
    expect(waiting).to_have_count(1)
    expect(waiting).to_contain_text("render line · number 1 in line")

    waiting.get_by_role("button", name="take it off").click()
    expect(bar.locator(".jobs-group.waiting")).to_have_count(0)
    eventually(lambda: not any(e["state"] == "waiting" for e in _line(workbench)["entries"]))

    running.get_by_role("button", name="stop rendering now").click()
    eventually(lambda: (_line(workbench)["progress"] or {}).get("aborted"))
    release.set()
    expect(bar.locator(".jobs-group.running")).to_have_count(0, timeout=15000)
    eventually(lambda: not any(e["state"] == "running" for e in _line(workbench)["entries"]))


def test_a_recipe_run_is_a_row_that_opens_the_run_and_a_parked_one_waits_for_you(workbench, page):
    turn(workbench, recipes=True)
    done = {"answers": {"s1": {"text": "the board"}}, "done": ["s1"], "loops": {}}
    going = _run("rr-going", "a fox", "running", {**done, "parked_at": None})
    parked = {
        **_run("rr-parked", "a deer", "parked", {**done, "parked_at": "s2"}),
        "parked": {"at": "s2", "why": "look at it", "code": "recipe.wait.look", "step": "s2"},
    }
    line = json.dumps({"entries": [going, parked], "paused": False, "reason": None})
    page.route(
        re.compile(r"/recipe-runs(\?.*)?$"),
        lambda route: (
            route.fulfill(status=200, content_type="application/json", body=line)
            if route.request.method == "GET"
            else route.continue_()
        ),
    )

    open_assets(page, workbench)
    expect(page.locator(".jobs-pill")).to_have_text("jobs · 1 running · 1 waits for you")
    bar = open_jobs(page)
    run = bar.locator(".jobs-group.running .jstrip")
    expect(run).to_contain_text("recipe · a fox")
    expect(run).to_contain_text("recipes line · step 2 / 2: read the board")
    expect(run.get_by_role("button", name="stop", exact=True)).to_be_visible()
    asks = bar.locator(".jobs-group.you .jstrip")
    expect(asks).to_contain_text("recipe · a deer")
    expect(asks).to_contain_text("look at what it made, then go on")
    expect(asks.get_by_role("button", name="answer…")).to_be_visible()

    # Open the run: the bar gives way, and the recipes place opens on that run's tab.
    run.get_by_role("button", name="open the run →").click()
    expect(page.locator(".jobs-bar")).to_have_count(0)
    expect(page.locator(".place-recipes")).to_have_attribute("aria-current", "page")
    expect(page.locator(".rc-tabs .run-tab.on")).to_contain_text("a fox")

    # Asked again while the place is open, the other run's tab comes up.
    open_jobs(page).get_by_role("button", name="answer…").click()
    expect(page.locator(".rc-tabs .run-tab.on")).to_contain_text("a deer")


def test_pinning_one_rail_unpins_the_other_and_the_other_opens_over_the_page(workbench, page):
    open_stage(page, workbench, "prompts")
    docked = page.locator(".rail.docked")

    open_jobs(page).get_by_role("button", name="pin jobs beside the page").click()
    expect(docked).to_have_count(1)
    expect(docked).to_have_class(re.compile(r"\bjobs-bar\b"))
    expect(page.locator(".drawer-scrim")).to_have_count(0)

    # With jobs pinned, history opens as a drawer over the page; pinned, it takes the edge.
    open_activity(page)
    drawer = page.get_by_role("dialog", name="recent history")
    expect(drawer).to_be_visible()
    expect(docked).to_have_class(re.compile(r"\bjobs-bar\b"))
    drawer.get_by_role("button", name="pin history beside the page").click()
    expect(docked).to_have_count(1)
    expect(docked).not_to_have_class(re.compile(r"\bjobs-bar\b"))
    expect(docked).to_have_attribute("aria-label", "recent history")

    def pins() -> tuple:
        kept = get_json(workbench.base, "/preferences.json")["global"]
        return kept.get("activity.pinned"), kept.get("jobs.pinned")

    eventually(lambda: pins() == (True, False))

    # And back: the jobs drawer over pinned history, then pinned in its place; kept over a reload.
    open_jobs(page).get_by_role("button", name="pin jobs beside the page").click()
    expect(docked).to_have_class(re.compile(r"\bjobs-bar\b"))
    eventually(lambda: pins() == (False, True))
    page.reload()
    expect(docked).to_have_class(re.compile(r"\bjobs-bar\b"))
    expect(page.locator(".jobs-pill")).to_have_attribute("aria-pressed", "true")

    # The pill un-docks it, as the history button does its rail.
    page.locator(".jobs-pill").click()
    expect(docked).to_have_count(0)


def test_the_palette_shows_and_closes_the_jobs_bar(workbench, page):
    open_assets(page, workbench)
    expect(page.locator(".place-assets.on")).to_be_visible()
    page.keyboard.press("Control+k")
    expect(palette(page)).to_be_visible()
    palette(page).get_by_label("search everything").fill("show jobs")
    page.keyboard.press("Enter")
    expect(page.locator(".jobs-bar")).to_be_visible()

    page.keyboard.press("Control+k")
    expect(palette(page)).to_be_visible()
    palette(page).get_by_label("search everything").fill("close jobs")
    page.keyboard.press("Enter")
    expect(page.locator(".jobs-bar")).to_have_count(0)


def test_a_run_is_listed_with_stop_while_the_recipes_place_is_off(bare_workbench, page):
    parked = {**_run("rr-park", "a fox", "parked", {"answers": {}, "done": [], "loops": {}})}
    parked["parked"] = {"at": "s1", "why": "look", "code": "recipe.wait.look"}
    owned = _run("rr-owned", "a loop", "parked", {"answers": {}, "done": [], "loops": {}})
    owned["body"]["owner"] = "refine"
    folder = bare_workbench.project / ".asset-workbench"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "recipe_runs.json").write_text(json.dumps([parked, owned]), encoding="utf-8")
    _open_game(bare_workbench)

    page.goto(bare_workbench.base + "/")
    rows = open_jobs(page).locator(".jstrip")

    # The run is there with no place to open it in; the refine loop's own run is the loop's.
    expect(rows).to_have_count(1)
    expect(rows).to_contain_text("recipe · a fox")
    expect(rows.get_by_role("button", name="answer…")).to_have_count(0)
    rows.get_by_role("button", name="stop").click()

    expect(rows).to_have_count(0)
    states = {e["id"]: e["state"] for e in get_json(bare_workbench.base, "/recipe-runs")["entries"]}
    assert states == {"rr-park": "stopped", "rr-owned": "parked"}
