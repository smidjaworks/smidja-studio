"""A hosted ComfyUI's key on the page: typed in its host's dialog on settings › ComfyUI and stored
for that host, and a host that will not take it said as that, in settings and in the title bar's status
panel, not as ComfyUI being offline. ComfyUI here is the suite's fake: nothing asks the real
cloud. Comfy Cloud is experimental and off until turned on (settings › features): off, the row is
not there."""

from __future__ import annotations

import re

from conftest import FakeComfyClient, features_on, get_json
from playwright.sync_api import expect

from comfy_batch import Refused
from e2e.conftest import open_stage
from e2e.core.test_shell import more, open_settings, saved_row

KEY = "the-stand-in-s-key"
CLOUD = "https://cloud.comfy.org"


class RefusedKey(FakeComfyClient):
    def system_stats(self, timeout=None):
        raise Refused("Comfy Cloud refused the API key", keyed=True)


def _add_cloud(dialog, key=KEY):
    dialog.get_by_role("button", name="add a host…").click()
    adding = dialog.page.get_by_role("dialog", name="add a ComfyUI host")
    adding.get_by_label("name", exact=True).fill("Comfy Cloud")
    adding.get_by_label("address", exact=True).fill(CLOUD)
    adding.get_by_label("API key", exact=True).fill(key)
    adding.get_by_role("button", name="add the host").click()
    expect(adding).to_have_count(0)


def test_a_key_is_stored_for_the_host_added_and_a_refused_one_is_said(workbench, page):
    features_on(workbench.base, "comfy-cloud")
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page, "ComfyUI")

    _add_cloud(dialog)
    assert workbench.key_store.get(f"comfy:{CLOUD}") == KEY
    cloud = saved_row(dialog, "ComfyUI hosts", "Comfy Cloud")
    cloud.get_by_role("button", name="use this").click()
    expect(cloud.locator(".chip.info")).to_have_text("in use")
    shown = get_json(workbench.base, "/settings.json")
    assert shown["comfy_host"] == CLOUD and shown["comfy_key_set"] is True
    assert KEY not in str(shown)

    workbench.fakes.comfy = RefusedKey
    more(cloud, "Comfy Cloud", "test")
    expect(cloud.locator(".conn")).to_contain_text("key refused")
    expect(cloud.locator(".set-row-error")).to_contain_text("ComfyUI refused the API key")

    # Removed (another host in use first), the keyring has let go of its key.
    saved_row(dialog, "ComfyUI hosts", "this PC").get_by_role("button", name="use this").click()
    more(cloud, "Comfy Cloud", "remove…")
    page.get_by_role("alertdialog", name=re.compile("^remove Comfy Cloud")).get_by_role(
        "button", name="remove"
    ).click()
    expect(cloud).to_have_count(0)
    assert workbench.key_store.get(f"comfy:{CLOUD}") is None


def test_the_status_panel_says_the_key_was_refused_not_that_comfyui_is_offline(workbench, page):
    features_on(workbench.base, "comfy-cloud")
    workbench.fakes.comfy = RefusedKey
    get_json(workbench.base, "/comfy/health?force=true")

    open_stage(page, workbench, "generate")

    status = page.locator(".status-bar").get_by_role("button", name=re.compile("^ComfyUI"))
    expect(status).to_have_accessible_name("ComfyUI · not answering")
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


def test_a_hosts_key_is_asked_for_only_while_comfy_cloud_is_on(workbench, page):
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page, "ComfyUI")
    dialog.get_by_role("button", name="add a host…").click()
    adding = page.get_by_role("dialog", name="add a ComfyUI host")
    expect(adding).to_contain_text("the address ComfyUI serves on")
    expect(adding.get_by_label("API key", exact=True)).to_have_count(0)
    page.keyboard.press("Escape")
    expect(adding).to_have_count(0)
    page.keyboard.press("Escape")

    features_on(workbench.base, "comfy-cloud")
    page.reload()
    dialog = open_settings(page, "ComfyUI")
    dialog.get_by_role("button", name="add a host…").click()
    adding = page.get_by_role("dialog", name="add a ComfyUI host")
    expect(adding).to_contain_text("https://cloud.comfy.org")
    expect(adding.get_by_label("API key", exact=True)).to_be_visible()
