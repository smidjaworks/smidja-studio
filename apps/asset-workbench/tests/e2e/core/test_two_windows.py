"""Two windows on one server: once the other opens another game, what this one sends is refused
instead of landing in a game it does not show, and it says so and shows the game that is open."""

from __future__ import annotations

import pytest
from conftest import post_json
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage, shown_game, switch_game


@pytest.mark.allow_problems
def test_a_change_sent_after_another_window_opened_another_game_is_not_made(
    workbench, page, tmp_path
):
    meadow = tmp_path / "meadow"
    meadow.mkdir()
    post_json(workbench.base, "/projects/add", {"path": str(meadow)})
    plain = Image.new("RGBA", (16, 12), (40, 0, 0, 255))
    import_set(workbench, tmp_path, lambda n: plain, count=2, name="deer", prefix="f")
    open_stage(page, workbench, "pick")
    expect(page.locator(".setbar-select")).to_contain_text("deer")

    other = page.context.new_page()
    other.goto(f"{workbench.base}/")
    switch_game(other, "meadow")

    page.get_by_role("button", name="this set").click()
    page.get_by_role("menuitem", name="duplicate").click()

    expect(page.locator(".toast.error")).to_contain_text(
        "another game was opened in another window; nothing was changed"
    )
    expect(page.locator(".toast.warn")).to_contain_text(
        "Another window opened another game. This window shows that game now."
    )
    expect(shown_game(page)).to_have_text("meadow")
    assert not list(tmp_path.rglob("deer-copy"))
