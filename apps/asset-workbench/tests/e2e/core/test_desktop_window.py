"""The page inside the desktop window (lib/shell.ts): WebView2's `chrome.webview` is faked, and what
the page would post to the window is kept. New-window links go out as `open:<url>`, and the window
hears whether closing now would lose work only the page holds, and the theme painted, for its title
bar. In a browser nothing is posted."""

from __future__ import annotations

import json
import re

from conftest import get_json, post_json
from playwright.sync_api import expect

from e2e.conftest import (
    choose_pipeline,
    game_menu_item,
    open_assets,
    page_until,
    rendered,
    shown_game,
)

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


# WebKitGTK's host, as the Linux window hands it to every frame (lib/window_host.ts).
FAKE_WEBKIT = """
window.__posted = [];
window.webkit = { messageHandlers: { external: { postMessage: (message) => window.__posted.push(message) } } };
"""


def test_the_linux_windows_webkit_host_is_found_and_told_as_webview2_is(workbench, page):
    page.add_init_script(FAKE_WEBKIT)
    page.goto(f"{workbench.base}/")
    page_until(page, lambda: "unsaved:0" in posted(page))
    assert any(m.startswith("theme:") for m in posted(page))

    page.evaluate("window.open('/logo.svg', '_blank', 'noopener')")
    assert f"open:{workbench.root}/logo.svg" in posted(page)


def test_webkits_host_is_found_by_the_top_document_only(workbench, page):
    # WebKitGTK says nothing of which frame posted: a frame inside the page must not find the host.
    page.add_init_script(FAKE_WEBKIT)
    page.goto(f"{workbench.base}/")
    page_until(page, lambda: "unsaved:0" in posted(page))
    found = page.evaluate(
        """() => import('/lib/window_host.js').then(({ findWindowHost }) => {
            const frame = document.createElement('iframe'); document.body.appendChild(frame);
            const inner = frame.contentWindow;
            inner.webkit = { messageHandlers: { external: { postMessage: () => {} } } };
            const result = [findWindowHost(window) !== null, findWindowHost(inner) !== null];
            frame.remove();
            return result;
        })"""
    )
    assert found == [True, False]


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
        f"open:{workbench.root}/guide/docs/index.html",
        f"open:{workbench.root}/logo.svg",
    ]
    assert len(page.context.pages) == pages_before


def test_a_link_to_another_site_goes_to_the_browser_and_one_of_the_page_stays(workbench, page):
    open_in_window(page, workbench)
    page.evaluate(
        """() => { for (const [href, text] of [['https://example.com/a', 'away'], ['#/settings', 'here']]) {
            const link = document.createElement('a'); link.href = href; link.textContent = text;
            document.body.appendChild(link); } }"""
    )
    page.get_by_text("away", exact=True).dispatch_event("click")
    page.get_by_text("here", exact=True).dispatch_event("click")
    assert [m for m in posted(page) if m.startswith("open:")] == ["open:https://example.com/a"]
    assert page.url.startswith(workbench.base)


# Whether a contextmenu, dragover or drop event dispatched on the element was cancelled (the
# guards listen on the document, so the event bubbles to them).
CANCELLED = """([kind, html, files]) => {
    const holder = document.createElement('div'); holder.innerHTML = html; document.body.appendChild(holder);
    const target = holder.firstElementChild;
    let event;
    if (kind === 'contextmenu') event = new MouseEvent(kind, { bubbles: true, cancelable: true });
    else { const data = new DataTransfer(); if (files) data.items.add(new File(['x'], 'x.png'));
           event = new DragEvent(kind, { bubbles: true, cancelable: true, dataTransfer: data }); }
    target.dispatchEvent(event); holder.remove(); return event.defaultPrevented; }"""


def test_the_browser_menu_shows_only_on_text_and_a_stray_file_drop_is_refused(workbench, page):
    open_in_window(page, workbench)
    assert page.evaluate(CANCELLED, ["contextmenu", "<div>plain</div>", False])
    assert not page.evaluate(CANCELLED, ["contextmenu", "<input value='x'>", False])
    assert not page.evaluate(CANCELLED, ["contextmenu", "<textarea></textarea>", False])
    assert page.evaluate(CANCELLED, ["dragover", "<div>nowhere</div>", True])
    assert page.evaluate(CANCELLED, ["drop", "<div>nowhere</div>", True])
    assert not page.evaluate(CANCELLED, ["dragover", "<div>a row moved</div>", False])


def test_in_a_browser_the_menu_and_drops_are_left_alone(workbench, page):
    page.goto(f"{workbench.base}/")
    page.wait_for_selector(".title-bar")
    assert not page.evaluate(CANCELLED, ["contextmenu", "<div>plain</div>", False])
    assert not page.evaluate(CANCELLED, ["drop", "<div>nowhere</div>", True])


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


def overlap(one: dict, other: dict) -> bool:
    across = one["x"] < other["x"] + other["width"] and other["x"] < one["x"] + one["width"]
    down = one["y"] < other["y"] + other["height"] and other["y"] < one["y"] + one["height"]
    return across and down


def test_an_opened_assets_tools_or_a_dialogs_close_are_never_under_the_windows_close(
    workbench, page
):
    # The window's buttons stay over every scrim; what covers the page starts under the title bar.
    rendered(workbench)
    choose_pipeline(workbench)
    page.set_viewport_size({"width": 1280, "height": 764})
    page.add_init_script(FAKE_WEBVIEW)
    open_assets(page, workbench)
    window_close = page.get_by_role("group", name="window").get_by_role("button", name="close")

    page.locator(".gallery-tile").first.get_by_role(
        "button", name="enlarge and show details"
    ).click()
    head = page.locator(".pic-head")
    assert not overlap(head.bounding_box(), window_close.bounding_box())
    head.get_by_role("button", name="back").click()
    expect(head).to_have_count(0)

    page.get_by_role("button", name="settings", exact=True).click()
    dialog_close = page.locator(".dialog.page").get_by_role("button", name="close").first
    assert not overlap(dialog_close.bounding_box(), window_close.bounding_box())
    assert not [m for m in posted(page) if m == "window:close"]


def asked_to_pick(page, count: int = 1) -> dict:
    """The newest ask for the system's file window, once ``count`` have been posted."""

    def asks() -> list[str]:
        return [m for m in posted(page) if m.startswith("pick:")]

    page_until(page, lambda: len(asks()) == count)
    return json.loads(asks()[-1].removeprefix("pick:"))


def answer_pick(page, ask: dict, path: str) -> None:
    page.evaluate(
        "detail => window.dispatchEvent(new CustomEvent('smidja:picked', { detail }))",
        {"id": ask["id"], "path": path},
    )


def open_on_tabs(page, workbench) -> None:
    """In the window, with the dialog an empty game starts on put away, so the title bar can be pressed."""
    open_in_window(page, workbench)
    expect(page.get_by_role("dialog")).to_have_count(1)
    page.keyboard.press("Escape")
    expect(page.get_by_role("dialog")).to_have_count(0)


def open_menu_item(page, name: str) -> None:
    game_menu_item(page, name)


def test_a_game_is_opened_from_the_systems_window_with_no_dialog(workbench, page, tmp_path):
    game = tmp_path / "meadow"
    game.mkdir()
    open_on_tabs(page, workbench)

    open_menu_item(page, "open a folder…")
    ask = asked_to_pick(page)
    assert "files" not in ask and ask["title"] == "open a game"
    expect(page.get_by_role("dialog")).to_have_count(0)
    answer_pick(page, ask, "")  # cancelled: nothing changes
    expect(shown_game(page)).not_to_have_text("meadow")

    open_menu_item(page, "open a folder…")
    answer_pick(page, asked_to_pick(page, 2), str(game))
    expect(shown_game(page)).to_have_text("meadow")
    expect(page.get_by_role("dialog")).to_have_count(0)
    # The page moved to it by itself: the window is told, once.
    listed = get_json(workbench.root, "/projects.json")["entries"]
    meadow = next(entry["id"] for entry in listed if entry["label"] == "meadow")
    page_until(page, lambda: f"game:shows:{meadow}" in posted(page))
    assert len([m for m in posted(page) if m.startswith("game:shows:")]) == 1
    # Nothing is made in it yet, so it begins on its board.
    page_until(page, lambda: "#/board" in page.url)


def test_a_godot_project_is_asked_about_its_gitignore_before_it_opens(workbench, page, tmp_path):
    project = tmp_path / "fox-run"
    project.mkdir()
    (project / "project.godot").write_text(
        'config_version=5\n[application]\nconfig/name="Fox Run"\n', encoding="utf-8"
    )
    open_on_tabs(page, workbench)
    open_menu_item(page, "open a folder…")
    answer_pick(page, asked_to_pick(page), str(project))

    dialog = page.get_by_role("dialog", name="open a game")
    expect(dialog).to_contain_text("Fox Run")
    assert not (project / ".gitignore").exists()
    dialog.get_by_role("button", name="open game").click()
    expect(dialog).to_have_count(0)
    page_until(page, lambda: (project / ".gitignore").is_file())
    assert "smidja/renders/" in (project / ".gitignore").read_text(encoding="utf-8")


def test_choose_asks_the_systems_window_and_puts_the_path_in_the_field(workbench, page, tmp_path):
    footage = tmp_path / "footage"
    footage.mkdir()
    open_on_tabs(page, workbench)
    game_menu_item(page, "sources…")
    dialog = page.get_by_role("dialog")
    dialog.get_by_role("button", name="+ add a folder…").click()
    answer_pick(page, asked_to_pick(page), str(footage))
    expect(dialog.get_by_role("textbox").first).to_have_value(str(footage))
    expect(dialog.get_by_role("button", name="choose…")).to_be_visible()


def test_another_game_asks_where_it_opens_and_a_new_window_is_the_shells(workbench, page, tmp_path):
    meadow = tmp_path / "meadow"
    meadow.mkdir()
    post_json(workbench.base, "/projects/add", {"path": str(meadow)})
    open_on_tabs(page, workbench)

    game_menu_item(page, re.compile("^meadow"))
    dialog = page.get_by_role("dialog", name="open meadow")
    expect(dialog.get_by_role("button", name="this window")).to_be_visible()
    dialog.get_by_role("button", name="new window").click()
    expect(dialog).to_have_count(0)
    page_until(page, lambda: any(m.startswith("game:open:") for m in posted(page)))
    # This window stays on its game; nothing was asked of the server.
    expect(shown_game(page)).not_to_have_text("meadow")

    # This window: the shell loads the game into it; the page does not move by itself.
    game_menu_item(page, re.compile("^meadow"))
    page.get_by_role("dialog", name="open meadow").get_by_role("button", name="this window").click()
    page_until(page, lambda: any(m.startswith("game:here:") for m in posted(page)))
    expect(shown_game(page)).not_to_have_text("meadow")

    game_menu_item(page, "all games…")
    page_until(page, lambda: "game:games" in posted(page))


def test_a_card_of_the_games_page_opens_its_game_in_this_window(bare_workbench, page, tmp_path):
    meadow = tmp_path / "meadow"
    meadow.mkdir()
    entry = post_json(bare_workbench.base, "/projects/add", {"path": str(meadow)})[1]
    page.add_init_script(FAKE_WEBVIEW)
    page.goto(f"{bare_workbench.root}/")
    card = page.locator(".proj-card", has_text="meadow")
    card.click(button="right")
    expect(page.get_by_role("menuitem", name="continue")).to_be_visible()
    page.keyboard.press("Escape")
    card.click()
    # No game is open here, so the shell loads it into this window (TODO 2026-12-21).
    page_until(page, lambda: f"game:here:{entry['id']}" in posted(page))
    assert not any(m.startswith("game:open:") for m in posted(page))
