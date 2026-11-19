"""Settings › updates on the page (update check canvas 2026-10-28, A + B2 + C1): a toast once per
version, a dot on the gear until the section is looked at, skipping, and download and install."""

from __future__ import annotations

import pytest
from core.test_updates import Feed
from playwright.sync_api import expect

from asset_workbench.services import updates


@pytest.fixture
def feed(monkeypatch):
    found = Feed()
    monkeypatch.setenv(updates.FEED_ENV, f"{found.base}/latest")
    yield found
    found.server.shutdown()


def _open(page, workbench):
    """The page, without the pipeline chooser a project with none chosen opens on."""
    page.goto(workbench.base)
    chooser = page.get_by_role("dialog", name="choose a pipeline")
    expect(chooser).to_be_visible()
    page.keyboard.press("Escape")
    expect(chooser).to_have_count(0)


def test_a_newer_version_is_told_once_and_the_gear_keeps_a_dot_until_looked_at(
    page, workbench, feed
):
    feed.release("9.0.0")
    _open(page, workbench)
    toast = page.get_by_text("smidja studio 9.0.0 is out")
    expect(toast).to_be_visible()
    expect(page.locator(".bar-dot")).to_be_visible()

    page.get_by_role("button", name="see what's new…").click()
    dialog = page.locator(".dialog.settings.page")
    expect(dialog.get_by_role("heading", name="9.0.0 is out")).to_be_visible()
    expect(dialog.get_by_text("the sentence writer reads the board")).to_be_visible()
    dialog.locator(".dialog-footer .btn").click()
    expect(page.locator(".bar-dot")).to_have_count(0)

    # The page has the version's news, and has drawn what it makes of it: no toast again.
    with page.expect_response(lambda r: "/updates" in r.url and r.request.method == "GET"):
        _open(page, workbench)
    page.evaluate(
        "() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame("
        "() => setTimeout(done, 0))))"
    )
    expect(toast).to_have_count(0)
    expect(page.locator(".bar-dot")).to_have_count(0)


def test_skipping_a_version_quiets_it_and_it_can_be_shown_again(page, workbench, feed):
    feed.release("9.0.0")
    _open(page, workbench)
    page.get_by_role("button", name="see what's new…").click()
    dialog = page.locator(".dialog.settings.page")
    dialog.get_by_role("button", name="skip this version").click()
    expect(dialog.get_by_text("9.0.0 skipped; told again when a newer one is out")).to_be_visible()
    dialog.get_by_role("button", name="show it again").click()
    expect(dialog.get_by_role("heading", name="9.0.0 is out")).to_be_visible()


def test_an_installed_copy_downloads_the_setup_and_installs_it(page, workbench, feed, monkeypatch):
    stopped = []
    monkeypatch.setattr(updates, "install_kind", lambda: "setup")
    monkeypatch.setenv(updates.LAUNCHER_ENV, "1")
    monkeypatch.setattr(updates, "stop_server", lambda app: stopped.append(True))
    monkeypatch.setattr(updates, "other_copies", lambda folder: [])
    feed.release("9.0.0")
    _open(page, workbench)
    page.get_by_role("button", name="see what's new…").click()
    dialog = page.locator(".dialog.settings.page")
    expect(dialog.get_by_text("installed with the Windows setup")).to_be_visible()

    dialog.get_by_role("button", name="download 9.0.0").click()
    with page.expect_response("**/updates/install"):
        dialog.get_by_role("button", name="close and install").click()
    expect(dialog.get_by_text("installing 9.0.0…", exact=False)).to_be_visible()
    assert stopped == [True]
    assert (workbench.home / "updates" / "pending.txt").read_text(encoding="ascii") == (
        "SmidjaStudio-Setup-9.0.0.exe"
    )


def test_a_checkout_is_told_what_to_type(page, workbench, feed, monkeypatch):
    monkeypatch.setattr(updates, "install_kind", lambda: "source")
    feed.release("9.0.0")
    _open(page, workbench)
    page.get_by_role("button", name="see what's new…").click()
    dialog = page.locator(".dialog.settings.page")
    expect(dialog.locator(".upd-steps pre")).to_have_text(
        "git pull\ncd apps/asset-workbench\nuv sync"
    )
    expect(dialog.get_by_role("button", name="download 9.0.0")).to_have_count(0)


def test_the_check_setting_and_check_now_are_rows_the_search_finds(page, workbench):
    _open(page, workbench)
    page.get_by_role("button", name="settings", exact=True).click()
    dialog = page.locator(".dialog.settings.page")
    dialog.get_by_role("searchbox", name="search settings").fill("new version")
    expect(dialog.get_by_text("check for a new version", exact=True)).to_be_visible()
    dialog.get_by_role("searchbox", name="search settings").fill("")
    dialog.get_by_role("tab", name="updates").click()
    dialog.get_by_role("button", name="check now").click()
    expect(dialog.get_by_text("could not reach 127.0.0.1:9", exact=False)).to_be_visible()
