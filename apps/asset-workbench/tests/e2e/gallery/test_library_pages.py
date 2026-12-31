"""The assets ask the server for a page at a time, and for their counts: the next page comes as
the end is scrolled near, and a filter is a search term with the server's count."""

from __future__ import annotations

import re

from PIL import Image
from playwright.sync_api import expect

from asset_workbench.services.catalog_database import for_project
from asset_workbench.services.gallery_service import GalleryService
from e2e.conftest import filter_group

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


def test_the_kept_come_a_page_at_a_time_and_count_on_the_server(workbench, page, tmp_path):
    _library(workbench, tmp_path)

    page.goto(f"{workbench.base}/#/library")  # the old address: the assets, on what is kept
    tiles = page.locator(".gallery-grid .gallery-tile")
    expect(tiles).to_have_count(120)
    expect(page.locator(".lib-more")).to_contain_text(f"showing 120 of {COUNT}")
    state = page.get_by_role("group", name="review state")
    expect(state.get_by_role("button", name=re.compile("^kept"))).to_contain_text(str(COUNT))

    page.locator(".lib-more").scroll_into_view_if_needed()
    expect(tiles).to_have_count(COUNT)
    expect(page.locator(".lib-more")).to_have_count(0)

    marks = filter_group(page, "marks")
    expect(marks.locator(".check-row", has_text="starred")).to_contain_text(str(COUNT // 10))
    marks.get_by_role("checkbox", name=re.compile("^starred")).click()
    expect(tiles).to_have_count(COUNT // 10)
    box = page.get_by_role("combobox", name="search the assets")
    box.press_sequentially("tag:odd ")  # starred ones are all even
    expect(tiles).to_have_count(0)
    filter_group(page, "tags")  # what the search asks stays ticked, though none has it
    expect(page.get_by_role("checkbox", name=re.compile("^odd"))).to_be_checked()
    page.keyboard.press("Escape")

    box.focus()
    for _ in range(2):
        box.press("Backspace")  # a chip back into text
        box.fill("")
    expect(page.locator(".query-chip")).to_have_count(0)
    expect(tiles).to_have_count(120)
    box.fill("number 7")
    expect(tiles).to_have_count(22)  # each word anywhere: every prompt with a 7 in it
    box.fill('"number 7"')
    expect(tiles).to_have_count(11)  # the phrase: 7 and 70 to 79


def test_the_kinds_count_within_the_search_and_the_filters_do_not(workbench, page, tmp_path):
    _library(workbench, tmp_path)
    page.goto(f"{workbench.base}/#/assets?state=kept")
    kinds = page.get_by_role("radiogroup", name="kind", exact=True)
    everything = kinds.get_by_role("radio", name=re.compile("^all"))
    expect(everything).to_contain_text(str(COUNT))

    box = page.get_by_role("combobox", name="search the assets")
    box.fill('"number 7"')
    expect(everything).to_have_text(re.compile(r"^all\s*11$"))
    expect(kinds.get_by_role("radio", name=re.compile("^stills"))).to_contain_text("11")
    marks = filter_group(page, "marks")  # what is offered stays whole, so a tick takes none away
    expect(marks.locator(".check-row", has_text="starred")).to_contain_text(str(COUNT // 10))
    page.keyboard.press("Escape")

    box.fill("nothinglikethis")
    expect(everything).to_have_text(re.compile(r"^all\s*0$"))
