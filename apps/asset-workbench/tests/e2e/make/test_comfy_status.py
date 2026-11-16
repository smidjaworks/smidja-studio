"""ComfyUI's state on the page: the title bar's mark turns red and the generate step warns while it
does not answer, a render asked for then is refused with the reason and nothing is put in line,
and "check again" clears the warning once ComfyUI is back."""

from __future__ import annotations

import re

import pytest
from conftest import FakeComfyClient, get_json
from playwright.sync_api import expect

from e2e.conftest import choose_pipeline, open_stage, rendered

RENDER = re.compile(r"^render \d+ images?$")


class Down(FakeComfyClient):
    down = True


def test_the_title_bar_says_comfyui_is_running(workbench, page):
    open_stage(page, workbench, "generate")

    expect(page.get_by_role("button", name="ComfyUI: running")).to_be_visible()
    expect(page.locator(".comfy-offline")).to_have_count(0)


def test_the_comfyui_mark_opens_a_menu_to_check_again_or_change_the_host(workbench, page):
    open_stage(page, workbench, "generate")

    page.get_by_role("button", name="ComfyUI: running").click()
    menu = page.get_by_role("menu")
    expect(menu).to_contain_text("running at")
    menu.get_by_role("menuitem", name=re.compile("^change host")).click()
    settings = page.locator(".dialog.settings.large")
    expect(settings.get_by_role("tab", name="ComfyUI")).to_have_attribute("aria-selected", "true")


@pytest.mark.allow_problems  # the refused render is a 502 the browser logs
def test_while_comfyui_is_down_the_page_warns_and_a_render_is_refused_at_once(workbench, page):
    rendered(workbench)
    choose_pipeline(workbench)
    workbench.fakes.comfy = Down
    get_json(workbench.base, "/comfy/health?force=true")  # past the answer the renders above left
    before = len(get_json(workbench.base, "/renders")["entries"])

    open_stage(page, workbench, "generate")
    mark = page.get_by_role("button", name="ComfyUI: not reachable")
    expect(mark).to_contain_text("offline")
    expect(page.locator(".title-bar")).not_to_contain_text(
        "change host"
    )  # in the menu, not the bar
    warning = page.locator(".render-bar .comfy-offline")
    expect(warning).to_contain_text("ComfyUI is not reachable at")

    page.get_by_role("main").get_by_role("button", name=RENDER).click()
    expect(page.locator(".toast", has_text="could not reach ComfyUI")).to_be_visible()
    assert len(get_json(workbench.base, "/renders")["entries"]) == before  # nothing was put in line

    workbench.fakes.comfy = FakeComfyClient
    warning.get_by_role("button", name="check again").click()
    expect(page.get_by_role("button", name="ComfyUI: running")).to_be_visible()
    expect(page.locator(".comfy-offline")).to_have_count(0)
