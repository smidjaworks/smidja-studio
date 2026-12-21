"""A dialog's task never ends silently (state/dialog_tasks.ts). Stopped from the jobs pill, or by
another game being opened, its request is given up: the server sees its page leave, interrupts
ComfyUI and keeps nothing, and a toast says what was stopped. A reload cuts a task off, and the
page loaded next says so. ComfyUI is the suite's fake, held mid-run."""

from __future__ import annotations

import json
import re
import threading

from conftest import capture_comfy, game_base, get_json, post_json, render
from playwright.sync_api import expect

from e2e.conftest import close_jobs, eventually, open_jobs, switch_game

# Named for the picture it splits (the first in the picker), as its job on the render line is.
WHAT = "split · "


def _held_split(workbench, page):
    """A split started in the page and held inside ComfyUI, its dialog closed: the fake's clients,
    and the event that lets the run go on."""
    from catalog.test_level_layers import LAYERED

    (workbench.home.parent / "workflows" / "qwen-layered.json").write_text(
        json.dumps(LAYERED), encoding="utf-8"
    )
    render(workbench, count=1)
    _, made = post_json(workbench.base, "/levels/new", {"name": "Moss Cave"})
    reached, release, passed = threading.Event(), threading.Event(), threading.Event()

    def hold(_queued):
        reached.set()
        release.wait(20)
        passed.set()

    clients = capture_comfy(workbench, on_wait=hold)
    page.goto(workbench.base + f"/#/levels?level={made['area_id']}")
    page.locator(".lv-list-foot").get_by_role("button", name="more for the layers").click()
    page.get_by_role("menuitem", name="split a picture into layers…").click()
    dialog = page.get_by_role("dialog", name="split a picture into layers")
    dialog.locator(".ptile-pick").first.click()
    dialog.get_by_role("button", name="use this picture").click()
    dialog.get_by_role("button", name="split", exact=True).click()
    expect(dialog).to_contain_text("close this and it goes on")
    eventually(reached.is_set)
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)
    return clients, release, passed


def _library(workbench) -> list[str]:
    return sorted(entry["id"] for entry in get_json(workbench.base, "/library.json")["entries"])


def _ended_keeping_nothing(workbench, page, held, before) -> None:
    """ComfyUI was interrupted once the page let go; let to end, the run kept no layer."""
    clients, release, passed = held
    eventually(lambda: any(client.interrupted for client in clients))
    release.set()
    eventually(passed.is_set)
    page.wait_for_timeout(300)  # what the run would have kept, it would have kept by now
    assert _library(workbench) == before


def test_the_pills_stop_gives_the_task_up_and_the_server_stops_with_it(workbench, page):
    held = _held_split(workbench, page)
    before = _library(workbench)

    pill = page.locator(".jobs-pill")
    expect(pill).to_have_text("jobs · 1 running")
    bar = open_jobs(page)
    expect(bar.locator(".jstrip")).to_contain_text(WHAT)
    bar.get_by_role("button", name="stop", exact=True).click()
    expect(page.locator(".toast", has_text=re.compile(f"{WHAT}.*: stopped"))).to_be_visible()
    expect(pill).to_have_text("jobs")
    expect(bar).to_contain_text("nothing is running")
    close_jobs(page)

    _ended_keeping_nothing(workbench, page, held, before)
    # Nothing came back to say: no "ready", and the menu opens a fresh dialog.
    expect(page.locator(".toast", has_text="ready")).to_have_count(0)


def test_another_game_opened_stops_a_running_task_and_says_so(workbench, page, tmp_path):
    meadow = tmp_path / "meadow"
    meadow.mkdir()
    _, entry = post_json(workbench.base, "/projects/add", {"path": str(meadow)})
    held = _held_split(workbench, page)
    before = _library(workbench)

    switch_game(page, "meadow")
    expect(
        page.locator(".toast", has_text=re.compile(f"{WHAT}.*: stopped, another game was opened"))
    ).to_be_visible()
    expect(page.locator(".jobs-pill")).to_have_text("jobs")

    # Nothing of the split lands anywhere: not in the game that asked, not in the one now open.
    _ended_keeping_nothing(workbench, page, held, before)
    opened = game_base(workbench, entry["id"])
    assert page.url.startswith(f"{opened}/")
    assert get_json(opened, "/library.json")["entries"] == []


def test_a_reload_cuts_a_task_off_and_the_next_page_says_so(workbench, page):
    _, quest = post_json(workbench.base, "/story/quests/save", {"name": "the miller's key"})
    page.route("**/story/steps/from-sentence", lambda route: None)
    page.goto(workbench.base + f"/#/story?quest={quest['id']}")
    page.locator(".story-card").get_by_role("button", name="steps from writing…").click()
    dialog = page.get_by_role("dialog", name="steps from writing")
    dialog.get_by_role("textbox", name="what happens in the quest").fill("She asks for the key.")
    dialog.get_by_role("button", name="write steps").click()
    expect(dialog).to_contain_text("writing…")

    page.reload()
    expect(
        page.locator(
            ".toast", has_text="steps from writing · the miller's key: cut off by a reload"
        )
    ).to_be_visible()
    expect(page.locator(".jobs-pill")).to_have_text("jobs")
    # Said once: the next load starts clean.
    page.reload()
    expect(page.locator(".story-card").first).to_be_visible()
    expect(page.locator(".toast", has_text="cut off by a reload")).to_have_count(0)
