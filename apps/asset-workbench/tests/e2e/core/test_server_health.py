"""The workbench's own server not answering: after a run of missed asks the page says so in a
toast that stays, and takes it away once the server answers again. The page's clock is run
forward, and the server's not answering is the page's /health asks failing."""

from __future__ import annotations

from urllib.parse import urlparse

from playwright.sync_api import expect

from conftest import get_json
from e2e.conftest import open_stage

DOWN = "The workbench server is not answering"


def _own_health(url: str) -> bool:
    """The server's own /health, not ComfyUI's /comfy/health."""
    return urlparse(url).path == "/health"


def _wait(page, seconds: float) -> None:
    """Run the page's timers forward in steps, letting each ask's answer land in between."""
    for _ in range(int(seconds)):
        page.clock.run_for(1000)
        page.wait_for_timeout(20)


def test_the_server_answers_its_health_without_a_project(workbench):
    assert get_json(workbench.base, "/health") == {"ok": True}


def test_a_server_that_stops_answering_is_named_in_a_toast_until_it_answers_again(workbench, page):
    page.clock.install()
    open_stage(page, workbench, "prompts")
    _wait(page, 6)
    expect(page.locator(".toast", has_text=DOWN)).to_have_count(0)

    page.route(_own_health, lambda route: route.abort())
    _wait(page, 12)
    toast = page.locator(".toast.error", has_text=DOWN)
    expect(toast).to_be_visible()

    # Asking again while it is still down puts the toast back.
    toast.get_by_role("button", name="check again").click()
    _wait(page, 1)
    expect(toast).to_be_visible()

    page.unroute(_own_health)
    _wait(page, 6)
    expect(page.locator(".toast", has_text=DOWN)).to_have_count(0)
    expect(page.locator(".toast.done", has_text="answers again")).to_be_visible()
