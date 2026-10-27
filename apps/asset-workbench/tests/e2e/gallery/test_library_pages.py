"""The library place asks the server for a page at a time, and for its counts: the next page comes
as the end is scrolled near, and the star filter is a search term with the server's count."""

from __future__ import annotations

import re

from PIL import Image
from playwright.sync_api import expect

from asset_workbench.services.catalog_database import for_project
from asset_workbench.services.gallery_service import GalleryService

COUNT = 130  # more than one page of 120


def _library(workbench, tmp_path):
    # A file is in the library once, so each entry has a picture of its own.
    pictures = [tmp_path / f"kept-{i:03d}.png" for i in range(COUNT)]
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
                "starred": i % 10 == 0,
                "tags": ["fox"] + (["odd"] if i % 2 else []),
            }
            for i in range(COUNT)
        ]
    )


def test_the_library_comes_a_page_at_a_time_and_counts_on_the_server(workbench, page, tmp_path):
    _library(workbench, tmp_path)

    page.goto(f"{workbench.base}/#/library")
    tiles = page.locator(".gallery-grid .gallery-tile")
    expect(tiles).to_have_count(120)
    expect(page.locator(".lib-more")).to_contain_text(f"showing 120 of {COUNT}")
    expect(page.locator(".fbar")).to_contain_text(re.compile(rf"all\s*{COUNT}"))

    page.locator(".lib-more").scroll_into_view_if_needed()
    expect(tiles).to_have_count(COUNT)
    expect(page.locator(".lib-more")).to_have_count(0)

    page.locator(".fbar").get_by_text("starred").click()
    expect(tiles).to_have_count(COUNT // 10)
    page.locator(".fbar .fchip", has_text="odd").click()  # starred ones are all even
    expect(tiles).to_have_count(0)
    expect(page.get_by_role("button", name=re.compile(r"clear filters, show all"))).to_contain_text(
        str(COUNT)
    )

    page.get_by_role("button", name=re.compile(r"clear filters, show all")).click()
    box = page.get_by_label("search prompts and tags")
    box.fill("number 7")
    expect(tiles).to_have_count(22)  # each word anywhere: every prompt with a 7 in it
    box.fill('"number 7"')
    expect(tiles).to_have_count(11)  # the phrase: 7 and 70 to 79
