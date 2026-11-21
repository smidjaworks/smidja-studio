"""A hosted ComfyUI's key on the page: stored under the host in settings › ComfyUI as the LLM's
key is, and a host that will not take it said as that, in settings and in the title bar's status
panel, not as ComfyUI being offline. ComfyUI here is the suite's fake: nothing asks the real
cloud. Comfy Cloud is experimental and off until turned on (settings › features): off, the row is
not there."""

from __future__ import annotations

import re

from conftest import FakeComfyClient, features_on, get_json
from playwright.sync_api import expect

from comfy_batch import Refused
from e2e.conftest import open_stage
from e2e.core.test_shell import open_settings

KEY = "the-stand-in-s-key"
CLOUD = "https://cloud.comfy.org"


class RefusedKey(FakeComfyClient):
    def system_stats(self, timeout=None):
        raise Refused("Comfy Cloud refused the API key", keyed=True)


def test_a_key_is_stored_for_the_host_typed_and_a_refused_one_is_said(workbench, page):
    features_on(workbench.base, "comfy-cloud")
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page, "ComfyUI")

    dialog.get_by_label("ComfyUI host").fill(CLOUD)
    dialog.get_by_label("API key", exact=True).fill(KEY)
    dialog.get_by_label("API key", exact=True).press("Tab")
    assert workbench.key_store.get(f"comfy:{CLOUD}") is None  # a key waits for "store key"
    dialog.get_by_role("button", name="store key").click()

    expect(page.locator(".toast", has_text="key stored")).to_be_visible()
    expect(dialog.get_by_label("API key", exact=True)).to_have_count(0)
    expect(dialog.locator(".set-stored")).to_have_text("stored")
    assert workbench.key_store.get(f"comfy:{CLOUD}") == KEY
    shown = get_json(workbench.base, "/settings.json")
    assert shown["comfy_host"] == CLOUD and shown["comfy_key_set"] is True
    assert KEY not in str(shown)

    workbench.fakes.comfy = RefusedKey
    dialog.get_by_role("button", name="test connection").click()
    status = dialog.locator(".set-input-end .conn")
    expect(status).to_contain_text("key refused")
    expect(dialog.locator(".set-row-error")).to_contain_text("ComfyUI refused the API key")

    # Removed, the row offers the field again and the keyring has let go of it.
    dialog.get_by_role("button", name="remove…").click()
    page.get_by_role("alertdialog", name="remove the stored ComfyUI key?").get_by_role(
        "button", name="remove"
    ).click()
    expect(page.locator(".toast", has_text="key removed")).to_be_visible()
    expect(dialog.get_by_label("API key", exact=True)).to_be_visible()
    assert workbench.key_store.get(f"comfy:{CLOUD}") is None


def test_the_status_panel_says_the_key_was_refused_not_that_comfyui_is_offline(workbench, page):
    features_on(workbench.base, "comfy-cloud")
    workbench.fakes.comfy = RefusedKey
    get_json(workbench.base, "/comfy/health?force=true")

    open_stage(page, workbench, "generate")

    status = page.locator(".title-bar").get_by_role("button", name=re.compile("^status"))
    expect(status).to_have_accessible_name("status: 1 needs a look")
    status.click()
    row = page.get_by_role("dialog", name="status").get_by_role("group", name="ComfyUI")
    expect(row).to_contain_text("key refused")
    expect(row).not_to_contain_text("offline")
    expect(row).not_to_contain_text("no answer")
    expect(row.get_by_role("button", name="ComfyUI settings…")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator(".render-bar .service-notice")).to_contain_text(
        "would not take the API key"
    )


def test_the_key_row_is_there_only_while_comfy_cloud_is_on_and_says_it_is_experimental(
    workbench, page
):
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page, "ComfyUI")
    host = dialog.locator(".set-row", has=page.get_by_label("ComfyUI host", exact=True))
    expect(host.locator(".set-row-hint")).to_have_text("the address ComfyUI serves on")
    expect(dialog.get_by_label("API key", exact=True)).to_have_count(0)
    expect(dialog.locator(".set-row-name", has_text="API key")).to_have_count(0)
    page.keyboard.press("Escape")

    features_on(workbench.base, "comfy-cloud")
    page.reload()
    dialog = open_settings(page, "ComfyUI")

    expect(host.locator(".set-row-hint")).to_contain_text("https://cloud.comfy.org")
    expect(dialog.get_by_label("API key", exact=True)).to_be_visible()
    name = dialog.locator(".set-row-name", has_text="API key")
    expect(name.locator(".badge.warn")).to_have_text("experimental")
    expect(host.locator(".badge")).to_have_count(0)
