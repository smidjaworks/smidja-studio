"""The render line on the page: renders wait their turn on the server and survive a reload,
the running one can be paused, resumed and stopped (now, or after its image), one prompt
can be held or stopped, and a restart leaves the line paused with what was in it offered back."""

from __future__ import annotations

import json
import re

from conftest import FakeComfyClient, get_json, post_json
from playwright.sync_api import expect

from e2e.conftest import (
    choose_pipeline,
    eventually,
    hold_comfy,
    open_assets,
    open_jobs,
    open_stage,
    rendered,
    seed_prompts,
)

RENDER = re.compile(r"^render \d+ images?$")


def _images(workbench) -> int:
    return len(get_json(workbench.base, "/generate/images.json")["images"])


def _line(workbench) -> dict:
    return get_json(workbench.base, "/renders")


# ---- the line --------------------------------------------------------------------


def test_a_render_that_has_to_wait_is_kept_in_the_servers_line_until_it_starts(workbench, page):
    rendered(workbench)
    choose_pipeline(workbench)
    reached, release = hold_comfy(workbench)

    open_stage(page, workbench, "generate")
    page.get_by_role("main").get_by_role("button", name=RENDER).click()
    assert reached.wait(10)
    # The first render has the line; this one waits behind it, on the server.
    page.get_by_role("button", name="queue ").click()
    waiting = page.locator(".waiting-list")
    expect(waiting.locator(".wrow")).to_have_count(1)
    expect(waiting).to_contain_text("Render every prompt × 1")
    eventually(
        lambda: [e["state"] for e in _line(workbench)["entries"]][-2:] == ["running", "waiting"]
    )

    release.set()
    eventually(lambda: all(e["state"] == "done" for e in _line(workbench)["entries"]), seconds=20)
    expect(page.locator(".waiting-list")).to_have_count(0)


def test_a_waiting_render_can_be_taken_off_the_line(workbench, page):
    rendered(workbench)
    choose_pipeline(workbench)
    reached, release = hold_comfy(workbench)
    open_stage(page, workbench, "generate")
    page.get_by_role("main").get_by_role("button", name=RENDER).click()
    assert reached.wait(10)
    page.get_by_role("button", name="queue ").click()
    expect(page.locator(".wrow")).to_have_count(1)

    page.get_by_role("button", name="take render 1 off the line").click()

    expect(page.locator(".waiting-list")).to_have_count(0)
    eventually(lambda: not any(e["state"] == "waiting" for e in _line(workbench)["entries"]))
    release.set()


def test_a_render_keeps_going_through_a_reload_and_the_page_finds_it_again(workbench, page):
    rendered(workbench)
    choose_pipeline(workbench)
    reached, release = hold_comfy(workbench)
    open_stage(page, workbench, "generate")
    page.get_by_role("main").get_by_role("button", name=RENDER).click()
    assert reached.wait(10)

    page.reload()
    open_stage(page, workbench, "generate")
    expect(page.locator(".job-title")).to_contain_text("Rendering 8 images")

    release.set()
    expect(page.locator(".job-title")).to_contain_text(
        "Rendered 8 images from 8 prompts", timeout=15000
    )


# ---- pause and resume -----------------------------------------------------------


def test_pause_holds_the_render_after_its_image_and_resume_finishes_it(workbench, page):
    seed_prompts(workbench)
    choose_pipeline(workbench)
    reached, release = hold_comfy(workbench, at=2)
    open_stage(page, workbench, "generate")
    page.get_by_role("main").get_by_role("button", name=RENDER).click()
    assert reached.wait(10)

    page.locator(".job").get_by_role("button", name="pause").click()
    expect(page.locator(".job-title")).to_contain_text("Pausing after this image")
    release.set()
    expect(page.locator(".job-title")).to_contain_text("Paused: 2 of 8 rendered")
    expect(page.locator(".job .rchip.hold")).to_have_text("paused")
    page.wait_for_timeout(600)
    assert _images(workbench) == 2  # nothing more was rendered while paused

    page.locator(".job").get_by_role("button", name="resume").click()
    expect(page.locator(".job-title")).to_contain_text(
        "Rendered 8 images from 8 prompts", timeout=15000
    )


def test_the_title_bar_pill_on_another_stage_shows_a_paused_render_and_resumes_it(workbench, page):
    seed_prompts(workbench)
    choose_pipeline(workbench)
    reached, release = hold_comfy(workbench, at=2)
    open_stage(page, workbench, "generate")
    page.get_by_role("main").get_by_role("button", name=RENDER).click()
    assert reached.wait(10)
    page.locator(".job").get_by_role("button", name="pause").click()
    release.set()
    expect(page.locator(".job-title")).to_contain_text("Paused")

    open_assets(page, workbench)
    # A paused render is held: the pill is amber, and its strip in the bar says so and resumes it.
    expect(page.locator(".jobs-pill")).to_have_text("jobs · 1 running")
    expect(page.locator(".jobs-pill")).to_have_class(re.compile(r"\bheld\b"))
    strip = open_jobs(page).locator(".jobs-group.running .jstrip")
    expect(strip).to_contain_text("paused")
    strip.get_by_role("button", name="resume rendering").click()

    eventually(lambda: _images(workbench) == 8, seconds=20)


# ---- stopping ------------------------------------------------------------------------


def test_stop_interrupts_the_image_comfyui_is_on_and_offers_the_rest_again(workbench, page):
    seed_prompts(workbench)
    choose_pipeline(workbench)
    clients = []
    reached, release = hold_comfy(workbench, at=2)
    make = workbench.fakes.comfy

    def keep():
        clients.append(make())
        return clients[-1]

    workbench.fakes.comfy = keep
    open_stage(page, workbench, "generate")
    page.get_by_role("main").get_by_role("button", name=RENDER).click()
    assert reached.wait(10)

    page.locator(".job").get_by_role("button", name=re.compile("^stop")).first.click()
    # The click only sends the stop; ComfyUI is let go once the server has it.
    eventually(lambda: (_line(workbench)["progress"] or {}).get("aborted"))
    release.set()

    result = page.locator(".job").first
    expect(result.locator(".job-title")).to_contain_text("Stopped: 1 of 8 rendered", timeout=15000)
    expect(result.locator(".legend")).to_contain_text("1 interrupted")
    expect(result.locator(".legend")).to_contain_text("6 not started")
    expect(page.locator(".rbox.aborted")).to_have_count(1)
    # Health checks build clients too; only the one that was told to interrupt counts.
    assert [p for c in clients for p in c.interrupted] == ["job-2"]

    page.get_by_role("button", name="render the other 7").click()
    expect(page.locator(".job-title")).to_contain_text("Rendered 8 images", timeout=15000)
    assert _images(workbench) == 8


def test_stop_after_this_image_from_the_menu_lets_it_finish(workbench, page):
    seed_prompts(workbench)
    choose_pipeline(workbench)
    reached, release = hold_comfy(workbench, at=2)
    open_stage(page, workbench, "generate")
    page.get_by_role("main").get_by_role("button", name=RENDER).click()
    assert reached.wait(10)

    page.get_by_role("button", name="more ways to stop").click()
    page.get_by_role("menuitem", name=re.compile("Stop after this image")).click()
    expect(page.locator(".job-title")).to_contain_text("Stopping after this image")
    release.set()

    expect(page.locator(".job-title")).to_contain_text("Stopped: 2 of 8 rendered", timeout=15000)
    expect(page.locator(".rbox.aborted")).to_have_count(0)


# ---- one prompt ------------------------------------------------------------------------


def test_a_prompt_can_be_paused_while_the_others_go_on_and_then_resumed(workbench, page):
    seed_prompts(workbench)
    choose_pipeline(workbench)
    reached, release = hold_comfy(workbench, at=1)
    open_stage(page, workbench, "generate")
    page.get_by_role("main").get_by_role("button", name=RENDER).click()
    assert reached.wait(10)

    page.get_by_role("button", name="pause prompt 2").click()
    eventually(lambda: 1 in ((_line(workbench)["progress"] or {}).get("held") or []))
    row = page.locator(".rprompt").nth(1)
    expect(row.locator(".rchip")).to_have_text("held")
    expect(row.locator(".rbox.held")).to_have_count(1)
    release.set()
    # Everything else renders; prompt 2 waits.
    eventually(lambda: _images(workbench) == 7, seconds=20)
    page.wait_for_timeout(500)
    assert _images(workbench) == 7

    page.get_by_role("button", name="resume prompt 2").click()
    expect(page.locator(".job-title")).to_contain_text(
        "Rendered 8 images from 8 prompts", timeout=15000
    )


def test_a_stopped_prompt_renders_nothing_more_and_the_rest_go_on(workbench, page):
    seed_prompts(workbench)
    choose_pipeline(workbench)
    reached, release = hold_comfy(workbench, at=1)
    open_stage(page, workbench, "generate")
    page.get_by_role("main").get_by_role("button", name=RENDER).click()
    assert reached.wait(10)

    page.get_by_role("button", name="stop prompt 3").click()
    eventually(lambda: 2 in ((_line(workbench)["progress"] or {}).get("stopped_prompts") or []))
    release.set()

    expect(page.locator(".job-title")).to_contain_text("Rendered 7", timeout=15000)
    assert _images(workbench) == 7


# ---- after a restart ------------------------------------------------------------------


def _left_by_a_restart(project, workflow="flux.json"):
    """What a server stopped mid-render leaves in the line: the render it was on, with one of its
    two images made, and one more waiting behind it."""
    cut_off = {
        "id": "rq-cut",
        "kind": "queue",
        "body": {"workflow": workflow},
        "label": "rendering",
        "state": "running",
        "asked_at": None,
        "started_at": "2026-10-19T10:00:00+00:00",
        "ended_at": None,
        "result": None,
        "error": None,
        "resumed": False,
        "plan": {
            "workflow": workflow,
            "size": None,
            "node_map": None,
            "overrides": None,
            "sources": None,
        },
        "items": [
            {
                "prompt_index": 0,
                "image_index": 0,
                "seed": 1,
                "prompt": "a deer",
                "status": "done",
                "image_id": "x",
            },
            {
                "prompt_index": 1,
                "image_index": 0,
                "seed": 2,
                "prompt": "a hare",
                "status": "running",
                "image_id": None,
            },
        ],
    }
    waiting = {
        **cut_off,
        "id": "rq-next",
        "state": "waiting",
        "started_at": None,
        "plan": None,
        "items": [],
    }
    folder = project / ".asset-workbench"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "render_queue.json").write_text(json.dumps([cut_off, waiting]), encoding="utf-8")


def _open(bare_workbench):
    entry = post_json(bare_workbench.base, "/projects/add", {"path": str(bare_workbench.project)})[
        1
    ]
    post_json(bare_workbench.base, "/projects/open", {"id": entry["id"]})
    seed_prompts(bare_workbench)
    choose_pipeline(bare_workbench)


def test_a_restart_leaves_the_line_paused_and_resume_finishes_what_was_left(bare_workbench, page):
    _left_by_a_restart(bare_workbench.project)
    _open(bare_workbench)

    page.goto(f"{bare_workbench.base}/")
    note = page.locator(".service-notice.held")
    expect(note).to_contain_text("Rendering is paused")
    expect(note).to_contain_text("1 of its 2 images are still to make")
    expect(note).to_contain_text("1 render is waiting")
    assert _images(bare_workbench) == 0  # nothing started by itself

    note.get_by_role("button", name="resume").click()

    expect(note).to_have_count(0)
    # The one image the cut-off render had left, then the eight of the render behind it.
    eventually(lambda: _images(bare_workbench) == 9, seconds=30)


def test_clearing_what_a_restart_left_renders_nothing(bare_workbench, page):
    _left_by_a_restart(bare_workbench.project)
    _open(bare_workbench)

    page.goto(f"{bare_workbench.base}/")
    page.locator(".service-notice.held").get_by_role("button", name="clear the line").click()

    expect(page.locator(".service-notice.held")).to_have_count(0)
    eventually(lambda: all(e["state"] == "stopped" for e in _line(bare_workbench)["entries"]))
    page.wait_for_timeout(500)
    assert _images(bare_workbench) == 0


def test_comfyui_stopping_answering_pauses_the_line_and_says_why(workbench, page):
    from comfy_batch import Unreachable

    rendered(workbench)
    choose_pipeline(workbench)
    died = []

    def die_once(n):
        if n == 2 and not died:
            died.append(n)
            raise Unreachable("ComfyUI at http://fake:8188 stopped answering")

    workbench.fakes.comfy = lambda: FakeComfyClient(on_wait=die_once)
    open_stage(page, workbench, "generate")
    body = {"workflow": "flux.json", "images_per_prompt": 1}
    # Both in line before the first runs, so one is waiting when ComfyUI goes.
    post_json(workbench.base, "/renders/pause", {})
    for _ in range(2):
        post_json(workbench.base, "/renders", {"kind": "queue", "body": body})
    post_json(workbench.base, "/renders/resume", {})

    note = page.locator(".service-notice.held")
    expect(note).to_contain_text(
        "ComfyUI was not reachable in the middle of a render", timeout=15000
    )
    expect(note).to_contain_text("and 1 render is waiting")
    before = _images(workbench)

    note.get_by_role("button", name="resume").click()

    expect(note).to_have_count(0)
    # The held render makes the 7 images it had left, then the one behind it its 8.
    eventually(lambda: _images(workbench) == before + 15, seconds=30)
