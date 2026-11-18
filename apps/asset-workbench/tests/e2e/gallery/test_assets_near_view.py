"""A long grid holds only the pictures near the view (TODO 2026-11-18): a tile far off screen keeps
its square, without its picture, and gets it back as it scrolls near. An animation's tile shows
its first frame and plays while pointed at, as a clip's does."""

from __future__ import annotations

import re

from PIL import Image
from playwright.sync_api import expect

from asset_workbench.services.catalog_database import for_project
from asset_workbench.services.gallery_service import GalleryService

COUNT = 360  # three pages of 120


def _library(workbench, tmp_path, count: int = COUNT) -> None:
    pictures = [tmp_path / f"kept-{i:03d}.png" for i in range(count)]
    for picture in pictures:
        Image.new("RGB", (8, 8), "orange").save(picture)
    GalleryService(for_project(workbench.project)).append(
        [
            {
                "id": f"e{i:03d}",
                "file": str(pictures[i]),
                "prompt": f"fox number {i}",
                "project": "Foxes",
                "created": f"2026-10-01T00:{i // 60:02d}:{i % 60:02d}",
            }
            for i in range(count)
        ]
    )


def _animation(workbench, tmp_path) -> None:
    # See-through frames, as a sheet's are: the still under the playing file must not show.
    frames = [Image.new("RGBA", (16, 16), (0, 0, 0, 0)) for _ in range(3)]
    for index, frame in enumerate(frames):
        frame.paste((255, 0, 0, 255), (index * 5, 4, index * 5 + 5, 12))
    gif = tmp_path / "walk.gif"
    frames[0].save(gif, save_all=True, append_images=frames[1:], duration=120, loop=0, disposal=2)
    GalleryService(for_project(workbench.project)).append(
        [
            {
                "id": "anim01",
                "file": str(gif),
                "kind": "animation",
                "format": "gif",
                "width": 16,
                "height": 16,
                "count": 3,
                "prompt": "a fox walking",
                "label": "walk",
                "project": "Foxes",
                "created": "2026-10-02T00:00:00",
            }
        ]
    )


def test_only_the_pictures_near_the_view_are_drawn(workbench, page, tmp_path):
    _library(workbench, tmp_path)
    page.goto(f"{workbench.base}/#/assets?state=kept")
    tiles = page.locator(".gallery-grid .gallery-tile")
    pictures = page.locator(".gallery-grid .gallery-tile .thumb > img")
    expect(tiles).to_have_count(120)
    # Scrolled to the end, page after page, until every tile is there.
    for shown in (240, COUNT):
        page.locator(".lib-more").scroll_into_view_if_needed()
        expect(tiles).to_have_count(shown)
    tiles.last.scroll_into_view_if_needed()

    expect(tiles.last.locator(".thumb > img")).to_have_count(1)
    expect(tiles.first.locator(".thumb > img")).to_have_count(0)
    page.wait_for_function(
        "(max) => document.querySelectorAll('.gallery-grid .gallery-tile .thumb > img').length < max",
        arg=COUNT // 2,
    )
    # Every tile keeps its square: the first is as tall as the last.
    first, last = tiles.first.bounding_box(), tiles.last.bounding_box()
    assert first and last and abs(first["height"] - last["height"]) < 1
    assert pictures.count() < COUNT // 2

    # Back at the top, its pictures are drawn again.
    tiles.first.scroll_into_view_if_needed()
    expect(tiles.first.locator(".thumb > img")).to_have_count(1)
    expect(tiles.last.locator(".thumb > img")).to_have_count(0)


def test_the_cursor_reaches_a_tile_whose_picture_was_not_drawn(workbench, page, tmp_path):
    _library(workbench, tmp_path, count=200)
    page.goto(f"{workbench.base}/#/assets?state=kept")
    tiles = page.locator(".gallery-grid .gallery-tile")
    expect(tiles).to_have_count(120)
    page.locator(".lib-more").scroll_into_view_if_needed()
    expect(tiles).to_have_count(200)
    tiles.last.scroll_into_view_if_needed()
    expect(tiles.first.locator(".thumb > img")).to_have_count(0)

    page.keyboard.press("ArrowRight")  # the cursor starts on the first tile, scrolled to
    expect(tiles.first).to_have_class(re.compile(r"\bcursor\b"))
    expect(tiles.first.locator(".thumb > img")).to_have_count(1)


def test_an_animation_plays_while_pointed_at(workbench, page, tmp_path):
    _animation(workbench, tmp_path)
    page.goto(f"{workbench.base}/#/assets?state=kept")
    tile = page.locator(".gallery-tile").first
    still = tile.locator(".thumb > img").first
    expect(still).to_have_attribute("src", re.compile(r"/library/thumb/anim01"))
    expect(tile.locator(".clip-hover-anim")).to_have_count(0)

    tile.locator(".thumb").hover()
    playing = tile.locator("img.clip-hover-anim")
    expect(playing).to_have_count(1)
    expect(playing).to_have_attribute("src", re.compile(r"/library/image/anim01$"))
    expect(tile.locator(".clip-hover-bar")).to_have_count(0)
    # Once the file has loaded, its first frame (the still) is hidden, or it would trail through.
    expect(playing).to_have_class(re.compile(r"\bis-ready\b"))
    expect(still).to_have_css("visibility", "hidden")

    page.mouse.move(0, 0)
    expect(tile.locator(".clip-hover-anim")).to_have_count(0)
    expect(still).to_have_css("visibility", "visible")
