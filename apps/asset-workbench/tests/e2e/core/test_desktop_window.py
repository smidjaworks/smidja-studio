"""The page inside the desktop window (lib/shell.ts): WebView2's `chrome.webview` is faked, and what
the page would post to the window is kept. New-window links go out as `open:<url>`, and the window
hears whether closing now would lose work only the page holds, and the theme painted, for its title
bar. In a browser nothing is posted."""

from __future__ import annotations

from conftest import post_json
from playwright.sync_api import expect

from e2e.conftest import choose_pipeline, page_until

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


# A headless page fills its screen, which reads as a maximised window: a larger screen makes it a
# window that is not, so its edges resize and its button maximises.
NOT_MAXIMISED = """
Object.defineProperty(screen, "availWidth", { get: () => 4000 });
Object.defineProperty(screen, "availHeight", { get: () => 3000 });
"""


def _open_framed(page, workbench) -> None:
    choose_pipeline(workbench)  # no "choose a pipeline" dialog over the caption
    page.add_init_script(NOT_MAXIMISED)
    open_in_window(page, workbench)


def test_the_title_bar_is_the_windows_caption_and_its_buttons_ask_the_window(workbench, page):
    _open_framed(page, workbench)
    bar = page.locator(".title-bar")
    drag = "el => getComputedStyle(el).getPropertyValue('--wails-draggable').trim()"
    assert bar.evaluate(drag) == "drag"
    assert bar.locator(".title").evaluate(drag) == "drag"
    search = bar.get_by_role("button", name="search or run a command")
    assert search.evaluate(drag) == "no-drag"

    controls = bar.get_by_role("group", name="window")
    for name in ("minimise", "maximise", "close"):
        expect(controls.get_by_role("button", name=name)).to_be_visible()
    assert round(controls.get_by_role("button", name="close").bounding_box()["width"]) == 46

    controls.get_by_role("button", name="minimise").click()
    controls.get_by_role("button", name="maximise").click()
    controls.get_by_role("button", name="close").click()
    sent = [m for m in posted(page) if m.startswith("window:")]
    assert sent == ["window:minimise", "window:maximise", "window:close"]

    # A double-click on the caption maximises; one on a control is the control's.
    bar.locator(".title").dblclick()
    search.dblclick()
    page.keyboard.press("Escape")
    assert [m for m in posted(page) if m.startswith("window:")][3:] == ["window:maximise"]


def test_a_press_that_moves_on_the_caption_drags_and_the_edge_resizes(workbench, page):
    _open_framed(page, workbench)
    title = page.locator(".title-bar .title").bounding_box()
    page.mouse.move(title["x"] + 4, title["y"] + 4)
    page.mouse.down()
    page.mouse.move(title["x"] + 40, title["y"] + 8)
    page.mouse.up()
    assert [m for m in posted(page) if m.startswith("window:")] == ["window:drag"]

    width = page.evaluate("innerWidth")
    page.mouse.move(width - 2, 300)
    assert page.evaluate("document.documentElement.style.cursor") == "ew-resize"
    page.mouse.down()
    page.mouse.up()
    assert [m for m in posted(page) if m.startswith("window:")][-1] == "window:resize:e"


def test_in_a_browser_the_title_bar_has_no_window_buttons_and_does_not_drag(workbench, page):
    page.goto(f"{workbench.base}/")
    bar = page.locator(".title-bar")
    expect(bar.get_by_role("button", name="search or run a command")).to_be_visible()
    expect(bar.get_by_role("group", name="window")).to_have_count(0)
    drag = "el => getComputedStyle(el).getPropertyValue('--wails-draggable').trim()"
    assert bar.evaluate(drag) == ""
    assert page.evaluate("document.documentElement.classList.contains('in-window')") is False
