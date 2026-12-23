"""Two windows on one server, each on its own game (ADR 0009): the page is served at
``/games/<id>/`` and asks for its game's routes under that prefix, so once another window opens
another game this one goes on reading and writing its own."""

from __future__ import annotations

import re

from conftest import post_json
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage, open_tab, page_until, shown_game, switch_game


def test_a_window_keeps_its_game_when_another_opens_another(workbench, page, tmp_path):
    meadow = tmp_path / "meadow"
    meadow.mkdir()
    post_json(workbench.base, "/projects/add", {"path": str(meadow)})
    plain = Image.new("RGBA", (16, 12), (40, 0, 0, 255))
    import_set(workbench, tmp_path, lambda n: plain, count=2, name="deer", prefix="f")
    asked: list[str] = []
    page.on("request", lambda request: asked.append(request.url))
    open_stage(page, workbench, "pick")
    expect(open_tab(page)).to_have_text("deer")
    # The open game's address, taken on load: its routes are asked for under its prefix.
    expect(page).to_have_url(re.compile(r"/games/[^/]+/"))
    first = page.url.split("/games/")[1].split("/")[0]
    assert any(f"/games/{first}/state.json" in url for url in asked)

    other = page.context.new_page()
    other.goto(f"{workbench.base}/")
    switch_game(other, "meadow")
    expect(shown_game(other)).to_have_text("meadow")
    # Opening a game moves the page's address to it.
    expect(other).to_have_url(re.compile(r"/games/(?!" + re.escape(first) + r"/)[^/]+/"))

    page.get_by_role("button", name="this set").click()
    page.get_by_role("menuitem", name="duplicate").click()
    # The copy's own folder, not a search: it is built beside itself and renamed, under a search's feet.
    assert page_until(page, (tmp_path / "project" / "frames" / "deer-copy").is_dir)
    assert not list(meadow.rglob("deer-copy*"))
    expect(page.locator(".toast.error")).to_have_count(0)
    expect(shown_game(page)).not_to_have_text("meadow")


def test_a_page_at_a_games_address_shows_that_game(workbench, page, tmp_path):
    meadow = tmp_path / "meadow"
    meadow.mkdir()
    _, entry = post_json(workbench.base, "/projects/add", {"path": str(meadow)})
    page.goto(f"{workbench.root}/games/{entry['id']}/#/board")
    expect(shown_game(page)).to_have_text("meadow")
    expect(page).to_have_url(re.compile(rf"/games/{re.escape(entry['id'])}/#/board"))
