"""Settings › about on the page (desktop look canvas 2026-12-04, A2): what a bug report needs, row
by row; *copy details* puts them on the clipboard as text, the folders open through the server,
and *model licences…* goes to settings › models."""

from __future__ import annotations

import platform
from pathlib import Path

from conftest import get_json
from playwright.sync_api import expect

from asset_workbench.services import about

# The clipboard as a test can read it: what the page wrote, kept on the window.
CLIPBOARD = """Object.defineProperty(navigator, "clipboard", { configurable: true,
  value: { writeText: (text) => { window.copied = text; return Promise.resolve(); } } });"""


def _about(page, workbench):
    page.add_init_script(CLIPBOARD)
    page.goto(f"{workbench.base}/#/settings/about")
    dialog = page.locator(".dialog.settings.page")
    expect(dialog.get_by_role("tab", name="about the app")).to_have_attribute(
        "aria-selected", "true"
    )
    return dialog


def _row(dialog, name):
    return dialog.locator(".set-row").filter(
        has=dialog.page.locator(".set-row-name", has_text=name)
    )


def test_about_says_the_version_folders_and_connections_and_copies_them(workbench, page):
    dialog = _about(page, workbench)
    facts = get_json(workbench.base, "/about")

    expect(dialog.get_by_text("nothing here is sent anywhere")).to_be_visible()
    expect(_row(dialog, "version")).to_contain_text(facts["version"])
    expect(_row(dialog, "Python")).to_contain_text(platform.python_version())
    expect(_row(dialog, "window")).to_contain_text("a browser · Chrome")
    expect(_row(dialog, "data folder")).to_contain_text(facts["home"])
    expect(_row(dialog, "ComfyUI")).to_contain_text("http://fake:8188")
    expect(_row(dialog, "LLM")).to_contain_text("stub-model")
    expect(_row(dialog, "logs")).to_contain_text(facts["logs"]["path"])

    dialog.get_by_role("button", name="copy details").click()
    expect(page.get_by_text("copied the details")).to_be_visible()
    copied = page.evaluate("window.copied")
    assert f"version: {facts['version']}" in copied
    assert f"data folder: {facts['home']}" in copied
    assert "LLM: " in copied and "stub-model" in copied


def test_the_folders_open_through_the_server_and_licences_lead_to_models(
    workbench, page, monkeypatch
):
    shown = []
    monkeypatch.setattr(about, "open_folder", shown.append)
    dialog = _about(page, workbench)
    home = get_json(workbench.base, "/about")["home"]

    with page.expect_response(lambda r: r.url.endswith("/about/open")):
        dialog.get_by_role("button", name="open the log folder").click()
    with page.expect_response(lambda r: r.url.endswith("/about/open")):
        dialog.get_by_role("button", name="open the data folder").click()
    assert shown == [about.logs_folder(Path(home)), Path(home)]

    dialog.get_by_role("button", name="model licences…").click()
    expect(dialog.get_by_role("tab", name="models")).to_have_attribute("aria-selected", "true")
