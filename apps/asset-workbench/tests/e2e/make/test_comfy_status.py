"""ComfyUI's state on the page: the status bar's ComfyUI item says it (a dot and the host, or *not
answering*) and the status panel it opens says why while it does not answer, the generate step warns (one ServiceNotice), its render bar says "ComfyUI
offline" with the button off, and "check again" clears the warning once ComfyUI is back."""

from __future__ import annotations

import re

from conftest import FakeComfyClient, get_json
from playwright.sync_api import expect

from e2e.conftest import choose_pipeline, open_stage, rendered

RENDER = re.compile(r"^render \d+ images?$")


class Down(FakeComfyClient):
    down = True


def _status(page):
    """The status bar's ComfyUI item."""
    return page.locator(".status-bar").get_by_role("button", name=re.compile("^ComfyUI"))


def _comfy_row(page):
    _status(page).click()
    return page.get_by_role("dialog", name="status").get_by_role("group", name="ComfyUI")


def test_the_status_panel_says_comfyui_is_running(workbench, page):
    open_stage(page, workbench, "generate")

    expect(_status(page)).to_have_class(re.compile(r"\bok\b"))
    expect(_comfy_row(page)).to_contain_text("running at")
    expect(page.locator(".service-notice.comfy")).to_have_count(0)


def test_the_comfyui_row_changes_the_host_in_settings(workbench, page):
    open_stage(page, workbench, "generate")

    _comfy_row(page).get_by_role("button", name="change host…").click()
    expect(page.get_by_role("dialog", name="status")).to_have_count(0)
    settings = page.locator(".dialog.settings.page")
    expect(settings.get_by_role("tab", name="ComfyUI")).to_have_attribute("aria-selected", "true")


def test_while_comfyui_is_down_the_page_warns_and_the_render_button_is_off(workbench, page):
    rendered(workbench)
    choose_pipeline(workbench)
    workbench.fakes.comfy = Down
    get_json(workbench.base, "/comfy/health?force=true")  # past the answer the renders above left

    open_stage(page, workbench, "generate")
    expect(_status(page)).to_have_accessible_name("ComfyUI · not answering")
    expect(page.locator(".title-bar")).not_to_contain_text("ComfyUI")  # at the foot, not the top
    row = _comfy_row(page)
    expect(row).to_contain_text("no answer: ")
    expect(row.locator(".status-dot")).to_be_visible()
    page.keyboard.press("Escape")
    warning = page.locator(".render-bar .service-notice")
    expect(warning).to_contain_text("ComfyUI is not reachable at")
    expect(warning).to_have_attribute("role", "alert")
    expect(warning.get_by_role("button", name="ComfyUI settings…")).to_be_visible()

    # the notice is the one thing in the bar that says so: no state pill (never "ready"), and the
    # button waits until ComfyUI answers
    bar = page.locator(".render-bar")
    expect(bar.locator(".render-state")).to_have_count(0)
    expect(bar.get_by_role("button", name=RENDER)).to_be_disabled()

    workbench.fakes.comfy = FakeComfyClient
    warning.get_by_role("button", name="check again").click()
    expect(_status(page)).to_have_class(re.compile(r"\bok\b"))
    expect(page.locator(".service-notice.comfy")).to_have_count(0)
    expect(bar.locator(".render-state")).to_contain_text("ready")
    expect(bar.get_by_role("button", name=RENDER)).to_be_enabled()
