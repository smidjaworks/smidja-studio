"""The generate view's "this run" list stars and tags renders the way the gallery does."""

from __future__ import annotations

from conftest import get_json, post_json
from playwright.sync_api import expect

from e2e.conftest import open_stage, rendered


def _starred(workbench) -> list[str]:
    return [
        i["id"] for i in get_json(workbench.base, "/generate/images.json")["images"] if i["starred"]
    ]


def test_a_render_in_this_run_is_starred_from_its_tile(workbench, page):
    ids = rendered(workbench)
    open_stage(page, workbench, "generate")
    page.wait_for_load_state("networkidle")
    tile = page.locator(".rtile").first
    expect(tile).to_be_visible()

    tile.hover()
    tile.get_by_role("button", name="star this image").click()

    expect(tile.get_by_role("button", name="unstar this image")).to_be_visible()
    assert _starred(workbench) == [ids[0]]

    tile.get_by_role("button", name="unstar this image").click()
    expect(tile.get_by_role("button", name="star this image")).to_have_count(1)
    assert _starred(workbench) == []


def test_the_lightbox_opened_from_this_run_stars_and_tags(workbench, page):
    ids = rendered(workbench)
    open_stage(page, workbench, "generate")
    # The page's own loads settle first, so a late one cannot land over the star.
    page.wait_for_load_state("networkidle")
    page.locator(".rbox.lbx-open").first.click()
    dialog = page.get_by_role("dialog", name="image details")
    expect(dialog).to_be_visible()

    dialog.get_by_role("button", name="star this image", exact=True).click()
    expect(dialog.get_by_role("button", name="unstar this image")).to_be_visible()
    assert _starred(workbench) == [ids[0]]

    # The key works too (by now the viewer is listening): s takes the star off, and puts it back.
    page.keyboard.press("s")
    expect(dialog.get_by_role("button", name="star this image", exact=True)).to_be_visible()
    page.keyboard.press("s")
    expect(dialog.get_by_role("button", name="unstar this image")).to_be_visible()
    assert _starred(workbench) == [ids[0]]

    dialog.get_by_placeholder("add a tag, press Enter").fill("front")
    page.keyboard.press("Enter")
    expect(dialog.locator(".tag-chip", has_text="front")).to_be_visible()
    page.keyboard.press("Escape")

    # The tile behind it shows the star without a reload.
    expect(
        page.locator(".rtile").first.get_by_role("button", name="unstar this image")
    ).to_have_count(1)


def test_the_picture_clicked_opens_when_an_earlier_one_of_the_run_is_gone(workbench, page):
    ids = rendered(workbench)
    open_stage(page, workbench, "generate")
    page.wait_for_load_state("networkidle")
    tiles = page.locator(".rbox.lbx-open")
    expect(tiles).to_have_count(len(ids))
    # Removed in another window: the run's list still has it.
    assert post_json(workbench.base, "/generate/delete", {"ids": ids[:1]})[0] == 200

    tiles.nth(1).click()

    dialog = page.get_by_role("dialog", name="image details")
    dialog.get_by_role("button", name="star this image", exact=True).click()
    expect(dialog.get_by_role("button", name="unstar this image")).to_be_visible()
    assert _starred(workbench) == [ids[1]]
