"""Which saved ComfyUI work goes to, on the page (canvas 2026-12-26, version A): a pipeline is told
where it runs on the pipeline step and in the game's table, a tab's renders can be sent elsewhere
beside the render button, and the jobs page and the status panel say where things run. With one
ComfyUI saved none of it is drawn."""

from __future__ import annotations

import re

import pytest
from conftest import FakeComfyClient, get_json, post_json, put_json
from playwright.sync_api import expect

from asset_workbench import saved_connections as saved
from e2e.conftest import choose_pipeline, open_jobs, open_stage, page_until, rendered

LOCAL = "http://fake:8188"
CLOUD = "https://cloud.comfy.org"
FLUX = "global:flux.json"
RENDER = re.compile(r"^render \d+ images?$")
SWITCH = "the ComfyUI it renders on"


@pytest.fixture
def cloud(workbench):
    """A game rendered once on *this PC*, with a second ComfyUI saved: *cloud*, not in use."""
    rendered(workbench)
    choose_pipeline(workbench)
    put_json(workbench.base, f"/settings/comfy-hosts/{saved.FIRST_HOST}", {"name": "this PC"})
    _, added = post_json(workbench.base, "/settings/comfy-hosts", {"name": "cloud", "url": CLOUD})
    workbench.fakes.comfy_made.clear()
    return next(h["id"] for h in added["comfy_hosts"] if h["name"] == "cloud")


def _runs_on(workbench, host):
    put_json(workbench.base, "/generate/workflows/host", {"ref": FLUX, "host": host})


def _cloud_down(workbench, cloud):
    """The cloud stops answering; this PC goes on."""
    made = workbench.fakes.comfy_made

    class CloudDown(FakeComfyClient):
        def system_stats(self, timeout=None):
            self.down = next(h for h, client in reversed(made) if client is self) == CLOUD
            return super().system_stats(timeout)

    workbench.fakes.comfy = CloudDown
    get_json(workbench.base, f"/comfy/health?force=true&host={cloud}")


def _rendered_on(workbench):
    return {host for host, client in workbench.fakes.comfy_made if getattr(client, "queued", 0)}


def _pick(page, label, option):
    page.get_by_role("combobox", name=label).click()
    page.get_by_role("option", name=re.compile(option)).click()


def test_with_one_comfyui_saved_nothing_is_said_of_where_it_runs(workbench, page):
    rendered(workbench)
    choose_pipeline(workbench)
    open_stage(page, workbench, "generate")
    bar = page.locator(".render-bar")
    expect(bar.get_by_role("button", name=RENDER)).to_be_enabled()
    expect(bar.get_by_role("combobox")).to_have_count(0)

    page.goto(workbench.base + "/#/game?tab=pipelines")
    expect(page.get_by_role("columnheader", name="ComfyUI has it")).to_be_visible()
    expect(page.get_by_role("columnheader", name="runs on")).to_have_count(0)


def test_a_pipeline_is_told_where_it_runs_and_its_renders_go_there(workbench, page, cloud):
    open_stage(page, workbench, "pipeline")
    choice = page.get_by_role("combobox", name="flux.json runs on")
    expect(choice).to_have_text("in use · this PC")

    _pick(page, "flux.json runs on", "^cloud")
    expect(choice).to_have_text("cloud")
    expect(page.get_by_text("flux.json runs on cloud now")).to_be_visible()
    expect(page.locator(".outcome-step").first).to_contain_text("ComfyUI renders it on cloud")

    open_stage(page, workbench, "generate")
    expect(page.get_by_role("combobox", name=SWITCH)).to_have_text("cloud")
    page.locator(".render-bar").get_by_role("button", name=RENDER).click()
    page_until(page, lambda: _rendered_on(workbench) == {CLOUD})
    # This PC stays the one in use.
    assert get_json(workbench.base, "/settings.json")["comfy_host"] == LOCAL


def test_a_tab_sends_its_renders_elsewhere_and_keeps_that_until_it_is_put_back(
    workbench, page, cloud
):
    _runs_on(workbench, cloud)
    open_stage(page, workbench, "generate")
    switch = page.get_by_role("combobox", name=SWITCH)
    switch.click()
    options = page.get_by_role("option")
    expect(options.nth(0)).to_contain_text("where this pipeline runs")
    expect(options.nth(1)).to_contain_text("the one in use")
    options.nth(1).click()
    expect(switch).to_have_text("this PC")

    page.locator(".render-bar").get_by_role("button", name=RENDER).click()
    page_until(page, lambda: _rendered_on(workbench) == {LOCAL})
    entries = get_json(workbench.base, "/renders")["entries"]
    assert [e["host"] for e in entries if "host" in e] == [saved.FIRST_HOST]

    page_until(page, lambda: _kept(workbench) == {"pipeline": FLUX, "host": saved.FIRST_HOST})
    page.reload()
    expect(switch).to_have_text("this PC")
    # Its pipeline's own host is no choice of the tab's: it follows the pipeline again.
    _pick(page, SWITCH, "^cloud")
    expect(switch).to_have_text("cloud")
    page_until(page, lambda: _kept(workbench) is None)


@pytest.mark.parametrize("picked", ["cloud", "this PC"])
def test_a_choice_made_before_the_pipelines_own_host_is_known_is_let_go_only_if_it_is_that_one(
    workbench, page, cloud, picked
):
    """The hosts and the pipelines answer a moment late: until then the one in use stands for home,
    and picking that one is a choice too, or its renders would go to the cloud, which is paid for."""
    _runs_on(workbench, cloud)
    held, is_late = [], [True]
    late = re.compile(r"/comfy/hosts|/generate/workflows")
    page.route(late, lambda route: held.append(route) if is_late[0] else route.continue_())
    open_stage(page, workbench, "generate")
    switch = page.get_by_role("combobox", name=SWITCH)
    expect(switch).to_have_text("this PC")
    _pick(page, SWITCH, f"^{picked}")
    host = cloud if picked == "cloud" else saved.FIRST_HOST
    page_until(page, lambda: _kept(workbench) == {"pipeline": FLUX, "host": host})

    is_late[0] = False
    for route in held:
        route.continue_()
    switch.click()
    expect(page.get_by_role("option").nth(0)).to_contain_text("where this pipeline runs")
    page_until(
        page,
        lambda: (
            _kept(workbench) == (None if picked == "cloud" else {"pipeline": FLUX, "host": host})
        ),
    )
    expect(switch).to_have_text(picked)


def _kept(workbench):
    return get_json(workbench.base, "/preferences.json")["project"].get("generate.host")


def test_a_host_that_does_not_answer_is_named_and_the_other_is_one_press_away(
    workbench, page, cloud
):
    _runs_on(workbench, cloud)
    _cloud_down(workbench, cloud)
    open_stage(page, workbench, "generate")

    bar = page.locator(".render-bar")
    notice = bar.locator(".service-notice")
    expect(notice).to_contain_text(f"cloud is not reachable at {CLOUD}, so rendering waits")
    expect(bar.get_by_role("button", name=RENDER)).to_be_disabled()
    expect(bar.locator(".dd-box .dd-dot")).to_have_class(re.compile(r"\bdanger\b"))

    notice.get_by_role("button", name="render on this PC").click()
    expect(notice).to_have_count(0)
    expect(page.get_by_role("combobox", name=SWITCH)).to_have_text("this PC")
    bar.get_by_role("button", name=RENDER).click()
    page_until(page, lambda: _rendered_on(workbench) == {LOCAL})


def test_the_games_pipelines_say_where_each_runs(workbench, page, cloud):
    page.goto(workbench.base + "/#/game?tab=pipelines")
    row = page.get_by_role("row", name=re.compile(r"flux\.json"))
    expect(page.get_by_role("columnheader", name="runs on")).to_be_visible()
    expect(page.get_by_role("columnheader", name="it has the nodes")).to_be_visible()
    # Its cells stand on one line, however tall the row is; measured in one look, since what is
    # over the table can still arrive and move it between two.
    foots = row.locator("th, td").evaluate_all(
        "cells => [...new Set(cells.map(cell => Math.round(cell.getBoundingClientRect().bottom)))]"
    )
    assert len(foots) == 1, foots

    _pick(page, "flux.json runs on", "^cloud")
    expect(row.get_by_role("combobox", name="flux.json runs on")).to_have_text("cloud")
    page_until(
        page,
        lambda: get_json(workbench.base, "/settings.json")["pipeline_hosts"] == {FLUX: cloud},
    )

    # What runs on a host that cannot be asked is not checked; the rest still is.
    _cloud_down(workbench, cloud)
    page.reload()
    expect(row).to_contain_text("not checked")
    _pick(page, "flux.json runs on", "^in use")
    expect(row).not_to_contain_text("not checked")


def test_the_jobs_and_the_status_say_which_comfyui(workbench, page, cloud):
    _runs_on(workbench, cloud)
    status, asked = post_json(
        workbench.base,
        "/renders",
        {"kind": "queue", "body": {"workflow": "flux.json", "images_per_prompt": 1}},
    )
    assert status == 200, asked
    page_until(page, lambda: _rendered_on(workbench) == {CLOUD})

    open_stage(page, workbench, "generate")
    jobs = open_jobs(page)
    jobs.get_by_role("group", name="show", exact=True).get_by_role("button", name="all").click()
    expect(jobs.get_by_role("columnheader", name="runs on")).to_be_visible()
    row = jobs.locator(".jstrip").filter(has_text="cloud").first
    row.locator(".jstrip-title").click()
    expect(jobs.locator(".jobs-pane")).to_contain_text(f"cloud · {CLOUD}")

    page.locator(".status-bar").get_by_role("button", name=re.compile("^ComfyUI")).click()
    panel = page.get_by_role("dialog", name="status")
    expect(panel.get_by_role("group", name="ComfyUI · this PC")).to_contain_text(
        "in use · running at"
    )
    other = panel.get_by_role("group", name="ComfyUI · cloud")
    expect(other).to_contain_text(f"1 pipeline runs here · {CLOUD}")
