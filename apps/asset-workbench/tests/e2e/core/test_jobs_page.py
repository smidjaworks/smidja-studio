"""The jobs page (long-work canvas, J2): every job one table the full width of the window, at
#/jobs, a place the rail does not list. The title bar's pill reads *jobs* with what runs and what
waits for you and opens it, as do Shift+J, the palette's *jobs* and a working toast's *jobs →*
(core/test_long_work.py); while it shows the pill is lit, and *← <place>*, Escape, Shift+J again
and the pill go back where it was opened from. A reload keeps it. Its rows come in groups (running,
here, waiting on the line, waits for you, ended) and, with more than one kind, chips sort them.

A dialog's renders opened again from the page are in gallery/test_make_from.py, its tasks in the
`*_task.py` files, and a job of the place on screen in core/test_page_smoke.py."""

from __future__ import annotations

import json
import re

from conftest import get_json, post_json
from playwright.sync_api import expect

from e2e.conftest import (
    choose_pipeline,
    eventually,
    hold_comfy,
    job_button,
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


def _jobs_page(page):
    jobs = page.locator(".jobs-page")
    expect(jobs).to_be_visible()
    expect(page).to_have_url(re.compile(r"#/jobs$"))
    expect(jobs.locator(".stage-title")).to_have_text("jobs")
    return jobs


def _recipe_runs(page, *runs) -> None:
    line = json.dumps({"entries": list(runs), "paused": False, "reason": None})
    page.route(
        re.compile(r"/recipe-runs(\?.*)?$"),
        lambda route: (
            route.fulfill(status=200, content_type="application/json", body=line)
            if route.request.method == "GET"
            else route.continue_()
        ),
    )


def _going_and_parked() -> tuple[dict, dict]:
    done = {"answers": {"s1": {"text": "the board"}}, "done": ["s1"], "loops": {}}
    going = _run("rr-going", "a fox", "running", {**done, "parked_at": None})
    parked = {
        **_run("rr-parked", "a deer", "parked", {**done, "parked_at": "s2"}),
        "parked": {"at": "s2", "why": "look at it", "code": "recipe.wait.look", "step": "s2"},
    }
    return going, parked


def test_the_pill_opens_the_page_and_it_says_nothing_is_running(workbench, page):
    open_stage(page, workbench, "prompts")
    pill = page.locator(".jobs-pill")
    expect(pill).to_have_text("jobs")
    expect(pill).to_have_attribute("aria-pressed", "false")

    jobs = open_jobs(page)
    expect(pill).to_have_attribute("aria-pressed", "true")
    expect(jobs).to_contain_text("nothing is running")
    expect(jobs).to_contain_text("what has ended is in history")
    expect(jobs.locator(".jstrip")).to_have_count(0)
    expect(page.locator(".jobs-bar, .rail-drawer")).to_have_count(0)

    pill.click()
    expect(page.locator(".jobs-page")).to_have_count(0)
    expect(pill).to_have_attribute("aria-pressed", "false")


def test_the_table_lists_a_running_render_and_a_waiting_one_and_escape_goes_back(workbench, page):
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
    expect(page.locator(".place-assets.on")).to_be_visible()
    expect(page.locator(".jobs-pill")).to_have_text("jobs · 1 running")
    jobs = open_jobs(page)
    expect(page.locator(".places .place.on")).to_have_count(0)
    expect(jobs.locator(".page-head")).to_contain_text("1 running · 1 waiting")
    states = jobs.get_by_role("group", name="show the jobs that are")
    expect(states.get_by_role("button")).to_have_text(
        ["1running", "1waiting", "0needs you", "0failed today", "1done today"]
    )
    expect(jobs.locator(".jobs-group")).to_have_count(1)  # one line: the render line
    expect(jobs.locator(".jobs-group.render .jobs-line-head")).to_contain_text("render line · 2")
    running = jobs.locator(".jstrip.at-running")
    waiting = jobs.locator(".jstrip.at-waiting")
    expect(running).to_have_count(1)
    expect(running).to_contain_text("render line")
    expect(running.get_by_role("progressbar")).to_have_count(1)
    expect(job_button(running, "open in generate →")).to_be_visible()
    expect(waiting).to_contain_text("render line · number 1 in line")
    # With no picture yet its square stays a square, and leaves the title its room.
    expect(waiting.locator(".jobs-thumb.thumb-none")).to_have_css("width", "28px")
    expect(jobs.locator(".jobs-group.render").get_by_role("button", name="pause")).to_be_visible()

    job_button(waiting, "take it off").click()
    expect(jobs.locator(".jstrip.at-waiting")).to_have_count(0)
    eventually(lambda: not any(e["state"] == "waiting" for e in _line(workbench)["entries"]))

    # Escape goes back where it was opened from.
    expect(jobs.get_by_role("button", name="← assets")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator(".jobs-page")).to_have_count(0)
    expect(page).to_have_url(re.compile(r"#/assets\?"))
    expect(page.locator(".place-assets.on")).to_be_visible()

    jobs = open_jobs(page)
    job_button(jobs.locator(".jstrip.at-running"), "stop now").click()
    eventually(lambda: (_line(workbench)["progress"] or {}).get("aborted"))
    release.set()
    expect(jobs.locator(".jstrip.at-running")).to_have_count(0, timeout=15000)


def test_a_recipe_run_is_a_row_that_opens_the_run_and_a_parked_one_waits_for_you(workbench, page):
    turn(workbench, recipes=True)
    _recipe_runs(page, *_going_and_parked())

    open_assets(page, workbench)
    expect(page.locator(".jobs-pill")).to_have_text("jobs · 1 running · 1 waits for you")
    jobs = open_jobs(page)
    run = jobs.locator(".jstrip.at-running")
    expect(run).to_contain_text("recipe · a fox")
    expect(run).to_contain_text("recipes line · step 2 / 2: read the board")
    expect(job_button(run, "stop", exact=True)).to_be_visible()
    asks = jobs.locator(".jstrip.at-you")
    expect(asks).to_contain_text("recipe · a deer")
    expect(asks).to_contain_text("look at what it made, then go on")
    expect(job_button(asks, "answer…")).to_be_visible()

    # Open the run: the recipes place opens on that run's tab.
    job_button(run, "open the run →").click()
    expect(page.locator(".jobs-page")).to_have_count(0)
    expect(page.locator(".place-recipes")).to_have_attribute("aria-current", "page")
    expect(page.locator(".rc-tabs .run-tab.on")).to_contain_text("a fox")

    # Asked again, the other run's tab comes up.
    job_button(open_jobs(page).locator(".jstrip.at-you"), "answer…").click()
    expect(page.locator(".rc-tabs .run-tab.on")).to_contain_text("a deer")


def test_the_rows_are_grouped_by_line_and_the_state_tiles_filter_them(workbench, page):
    rendered(workbench)
    turn(workbench, recipes=True)
    _recipe_runs(page, *_going_and_parked())
    held = []
    page.route("**/assets/state", lambda route: held.append(route))
    open_assets(page, workbench)
    tiles = page.locator(".gallery-tile")
    expect(tiles).to_have_count(8)
    tiles.first.locator(".thumb img").click()
    tiles.last.locator(".thumb img").click(modifiers=["Shift"])
    page.get_by_role("group", name="selected images").get_by_role(
        "button", name="keep", exact=True
    ).click()
    expect(page.locator(".toast.working")).to_contain_text("keeping")

    jobs = open_jobs(page)
    lines = jobs.locator(".jobs-group .jobs-line-head .field-cap")
    expect(lines).to_have_text(["recipes line · 2", "other work · 1"])
    states = jobs.get_by_role("group", name="show the jobs that are")
    states.get_by_role("button", name="running").click()
    expect(jobs.locator(".jstrip")).to_have_count(2)  # the run going and the keep
    states.get_by_role("button", name="needs you").click()
    expect(jobs.locator(".jstrip")).to_have_count(1)
    expect(jobs.locator(".jstrip")).to_contain_text("recipe · a deer")
    # The picked tile again lets the filter go.
    states.get_by_role("button", name="needs you").click()
    expect(jobs.locator(".jstrip")).to_have_count(3)
    # The pane shows the first row until another is picked.
    jobs.locator(".jstrip", has_text="keeping").click()
    expect(jobs.locator(".jobs-pane .dpane-title")).to_contain_text("keeping")

    held[0].continue_()
    page.unroute("**/assets/state")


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
    stop = job_button(rows, "stop", exact=True)
    expect(page.get_by_role("menuitem", name="answer…")).to_have_count(0)
    stop.click()

    expect(rows).to_have_count(0)
    states = {e["id"]: e["state"] for e in get_json(bare_workbench.base, "/recipe-runs")["entries"]}
    assert states == {"rr-park": "stopped", "rr-owned": "parked"}


def test_shift_j_opens_the_jobs_page_and_closes_it_and_a_reload_keeps_it(workbench, page):
    open_assets(page, workbench)
    expect(page.locator(".place-assets.on")).to_be_visible()
    page.keyboard.press("Shift+J")
    jobs = _jobs_page(page)
    expect(jobs).to_contain_text("nothing is running")
    expect(page.locator(".jobs-pill")).to_have_attribute("aria-pressed", "true")
    page.keyboard.press("Shift+J")
    expect(page.locator(".jobs-page")).to_have_count(0)
    expect(page.locator(".place-assets.on")).to_be_visible()

    page.keyboard.press("Shift+J")
    _jobs_page(page)
    page.reload()
    jobs = _jobs_page(page)
    # Reloaded, it came from nowhere it can step back to: the way back is the game's steps.
    expect(jobs.get_by_role("button", name="← back")).to_be_visible()
    page.locator(".jobs-pill").click()
    expect(page.locator(".jobs-page")).to_have_count(0)
    expect(page.locator(".jobs-pill")).to_have_attribute("aria-pressed", "false")


def test_the_palette_opens_the_jobs_page_and_the_back_button_returns(workbench, page):
    open_assets(page, workbench)
    expect(page.locator(".place-assets.on")).to_be_visible()
    page.keyboard.press("Control+k")
    box = palette(page)
    expect(box).to_be_visible()
    box.get_by_label("search everything").fill(">jobs")
    row = box.locator(".cmdk-row").filter(
        has=page.locator(".cmdk-label", has_text=re.compile(r"^jobs$"))
    )
    expect(row).to_contain_text("every job, full width")
    row.click()
    jobs = _jobs_page(page)
    jobs.get_by_role("button", name="← assets").click()
    expect(page.locator(".jobs-page")).to_have_count(0)
    expect(page.locator(".place-assets.on")).to_be_visible()


def test_a_render_asked_again_says_what_it_renders_and_leads_to_its_picture(workbench, page):
    # TODO canvas 2026-12-19, 4: filed beside its asset, not under the tab open; its row says its
    # pipeline and words, and leads back to its picture in assets, not to generate.
    first = rendered(workbench)[0]
    choose_pipeline(workbench)
    assert post_json(workbench.base, "/assets/state", {"ids": [first], "state": "kept"})[0] == 200
    entry = get_json(workbench.base, "/library.json")["entries"][0]
    reached, release = hold_comfy(workbench, at=None)
    status, answer = post_json(
        workbench.base,
        "/generate/again",
        {"library": entry["id"], "seed": 11, "prompt": "a red deer"},
    )
    assert status == 200, answer
    assert reached.wait(10)

    open_stage(page, workbench, "prompts")
    jobs = open_jobs(page)
    running = jobs.locator(".jstrip.at-running")
    expect(running).to_have_count(1)
    expect(running.locator(".jobs-again")).to_contain_text("a red deer")
    expect(job_button(running, "open in generate →")).to_have_count(0)
    job_button(running, "its picture in assets →").click()
    expect(page).to_have_url(re.compile(r"#/assets\?.*item="))
    release.set()
    eventually(lambda: not any(e["state"] == "running" for e in _line(workbench)["entries"]))
