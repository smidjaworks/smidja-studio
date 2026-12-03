"""The page inside the desktop window (lib/shell.ts): WebView2's `chrome.webview` is faked, and what
the page would post to the window is kept. New-window links go out as `open:<url>`, and the window
hears whether closing now would lose work only the page holds, and the theme painted, for its title
bar. In a browser nothing is posted."""

from __future__ import annotations

from conftest import post_json
from playwright.sync_api import expect

from e2e.conftest import page_until

FAKE_WEBVIEW = """
window.__posted = [];
window.chrome = Object.assign(window.chrome || {}, {
  webview: { postMessage: (message) => window.__posted.push(message) },
});
"""


def posted(page) -> list[str]:
    return page.evaluate("window.__posted")


def last_unsaved(page) -> str:
    return [m for m in posted(page) if m.startswith("unsaved:")][-1]


def open_in_window(page, workbench) -> None:
    page.add_init_script(FAKE_WEBVIEW)
    page.goto(f"{workbench.base}/")
    page_until(page, lambda: "unsaved:0" in posted(page))


def test_new_window_links_go_to_the_browser_and_the_page_stays(workbench, page):
    open_in_window(page, workbench)
    pages_before = len(page.context.pages)

    page.evaluate(
        """() => { const link = document.createElement('a');
            link.href = '/guide/docs/index.html'; link.target = '_blank'; link.textContent = 'out';
            document.body.appendChild(link); }"""
    )
    # A click event, not a pointer: the start page may hold a dialog over the link.
    page.get_by_text("out", exact=True).dispatch_event("click")
    page.evaluate("window.open('/logo.svg', '_blank', 'noopener')")
    page.evaluate("window.open('javascript:alert(1)')")

    sent = [m for m in posted(page) if m.startswith("open:")]
    assert sent == [
        f"open:{workbench.base}/guide/docs/index.html",
        f"open:{workbench.base}/logo.svg",
    ]
    assert len(page.context.pages) == pages_before


def test_the_window_hears_when_work_only_the_page_holds_comes_and_goes(workbench, page, tmp_path):
    game = tmp_path / "meadow"
    game.mkdir()
    post_json(workbench.base, "/projects/add", {"path": str(game)})
    open_in_window(page, workbench)

    page.evaluate(
        """() => import('/lib/unsaved.js').then(({ guardUnload }) => {
            window.__held = true; guardUnload(() => window.__held); })"""
    )
    page.mouse.click(5, 5)
    page_until(page, lambda: last_unsaved(page) == "unsaved:1")

    page.evaluate("window.__held = false")
    page_until(page, lambda: last_unsaved(page) == "unsaved:0", seconds=5)


def test_the_window_is_told_the_theme_painted_and_each_change_of_it(workbench, page):
    open_in_window(page, workbench)
    page_until(page, lambda: any(m.startswith("theme:") for m in posted(page)))
    assert (
        next(m for m in posted(page) if m.startswith("theme:"))
        == "theme:dark:#2a2226:#2f262a:#f2e6df:#4a3c40"
    )

    page.evaluate("document.documentElement.dataset.theme = 'light'")
    page_until(page, lambda: posted(page)[-1] == "theme:light:#f4f4f2:#ffffff:#1c1d1f:#d4d5d2")


def test_in_a_browser_nothing_is_posted_and_links_open_as_ever(workbench, page):
    page.goto(f"{workbench.base}/")
    expect(page.locator("#app")).not_to_be_empty()

    assert page.evaluate("typeof window.__posted") == "undefined"
    assert page.evaluate("window.open.toString()").find("[native code]") >= 0
