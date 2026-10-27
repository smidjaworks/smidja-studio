"""The page's language (lib/i18n.js): chosen in settings, kept by the server, and a server's no
said in it by its code and params."""

from __future__ import annotations

import pytest
from conftest import get_json, post_json
from playwright.sync_api import expect

from e2e.conftest import open_stage


def lang(page):
    return page.evaluate("document.documentElement.lang")


def in_czech(workbench, page):
    post_json(workbench.base, "/preferences", {"values": {"language": "cs"}, "scope": "global"})
    page.goto(f"{workbench.base}/")
    page.wait_for_function("() => document.documentElement.lang === 'cs'")


def test_the_page_is_english_until_another_language_is_chosen(workbench, page):
    open_stage(page, workbench, "prompts")
    assert lang(page) == "en"


def test_picking_czech_in_settings_keeps_it_and_reloads_in_it(workbench, page):
    open_stage(page, workbench, "prompts")
    page.get_by_title("settings", exact=True).click()
    dialog = page.locator(".dialog").filter(has=page.locator(".dialog-header", has_text="settings"))
    dialog.get_by_role("tab", name="appearance").click()
    dialog.get_by_role("combobox", name="language").click()
    page.get_by_role("option", name="čeština").click()
    page.wait_for_function("() => document.documentElement.lang === 'cs'")
    assert get_json(workbench.base, "/preferences.json")["global"]["language"] == "cs"


def test_a_page_served_elsewhere_follows_the_language_the_server_keeps(workbench, page):
    in_czech(workbench, page)
    page.evaluate("localStorage.removeItem('asset-workbench:language')")
    page.reload()
    page.wait_for_function("() => document.documentElement.lang === 'cs'")


@pytest.mark.allow_problems  # the 404 it asks for
def test_a_refusal_is_said_in_czech_by_its_code_and_params(workbench, page):
    in_czech(workbench, page)
    said = page.evaluate("""async () => {
      const api = await import("/lib/api.js");
      const { errorText } = await import("/lib/i18n.js");
      const no = await api.getJson("/no-such-thing").catch((e) => e);
      return [no.code, no.message, errorText(no)];
    }""")
    assert said == ["no_route", "no /no-such-thing", "nic na /no-such-thing"]


def test_a_toast_shows_a_refusal_in_czech(workbench, page):
    in_czech(workbench, page)
    page.evaluate("""async () => {
      const { render } = await import("/vendor/preact.module.js");
      const { html } = await import("/lib/html.js");
      const { BannerProvider, useBanner } = await import("/ui/banner.js");
      const box = document.createElement("div");
      box.id = "toast-probe";
      document.body.append(box);
      function Probe() { window.toaster = useBanner(); return null; }
      render(html`<${BannerProvider}><${Probe} /><//>`, box);
    }""")
    page.wait_for_function("() => !!window.toaster")
    page.evaluate("""async () => {
      const { ServerError } = await import("/lib/api.js");
      window.toaster.error(new ServerError(409, {
        code: "board.limit_reached", message: "a game holds at most 8 boards; remove one first", params: { max: 8 },
      }));
    }""")
    expect(page.locator("#toast-probe .toast.error")).to_contain_text(
        "hra má nejvýš 8 nástěnek; nejdřív jednu odstraňte"
    )


def test_the_shell_reads_in_czech(workbench, page):
    in_czech(workbench, page)
    page.goto(f"{workbench.base}/?stage=prompts")
    page.wait_for_function("() => document.documentElement.lang === 'cs'")
    expect(page.get_by_title("nastavení", exact=True)).to_be_visible()
    expect(page.locator(".places .place-label").first).to_have_text("nástěnka")
    page.get_by_title("nastavení", exact=True).click()
    dialog = page.locator(".dialog").filter(
        has=page.locator(".dialog-header", has_text="nastavení")
    )
    expect(dialog.get_by_role("tab", name="vzhled")).to_be_visible()
