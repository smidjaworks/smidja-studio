"""A project is a game: the merge asked once over the shared catalog of before, the sources dialog
from the game's tab, and the set list grouped by where each set comes from."""

from __future__ import annotations

import re
import sqlite3
from contextlib import closing

import pytest
from conftest import get_json, post_json
from PIL import Image
from playwright.sync_api import expect

from asset_workbench.services.catalog_database import shared
from asset_workbench.services.gallery_service import GalleryService
from e2e.conftest import open_stage


def frames(folder, count=3):
    folder.mkdir(parents=True)
    for i in range(count):
        Image.new("RGB", (8, 8), "orange").save(folder / f"frame_{i:03d}.png")
    return folder


@pytest.mark.allow_problems
def test_the_shared_catalog_is_split_once_with_footage_joining_its_game(
    bare_workbench, page, tmp_path
):
    fox = tmp_path / "fox"
    footage = frames(fox / "frames" / "sleeping")
    ids = {
        name: post_json(bare_workbench.base, "/projects/add", {"path": str(path)})[1]["id"]
        for name, path in (("fox", fox), ("sleeping", footage))
    }
    GalleryService(shared(bare_workbench.home / "catalog.sqlite3")).append(
        [
            {
                "id": "e0",
                "file": str(tmp_path / "e0.png"),
                "prompt": "fox",
                "project": "fox",
                "created": "2026-10-01T00:00:00",
            },
        ]
    )

    page.goto(f"{bare_workbench.base}/")
    dialog = page.get_by_role("dialog", name="projects are games now")
    expect(dialog).to_be_visible()
    expect(dialog.get_by_role("combobox", name="sleeping becomes")).to_have_attribute(
        "data-value", ids["fox"]
    )
    expect(dialog.get_by_role("combobox", name="fox becomes")).to_have_attribute("data-value", "")
    dialog.get_by_role("button", name="make 1 game").click()

    expect(dialog).to_have_count(0)
    assert [e["label"] for e in get_json(bare_workbench.base, "/projects.json")["entries"]] == [
        "fox"
    ]
    with closing(sqlite3.connect(fox / ".asset-workbench" / "catalog.sqlite3")) as con:
        assert con.execute("SELECT id FROM library_entries").fetchall() == [("e0",)]
    page.reload()
    expect(page.locator(".tabs-bar, .landing").first).to_be_visible()
    expect(page.get_by_role("dialog", name="projects are games now")).to_have_count(0)


@pytest.mark.allow_problems
def test_not_now_leaves_everything_as_it_was(bare_workbench, page, tmp_path):
    (tmp_path / "fox").mkdir()
    post_json(bare_workbench.base, "/projects/add", {"path": str(tmp_path / "fox")})
    GalleryService(shared(bare_workbench.home / "catalog.sqlite3")).append(
        [
            {
                "id": "e0",
                "file": str(tmp_path / "e0.png"),
                "prompt": "fox",
                "project": "fox",
                "created": "2026-10-01T00:00:00",
            },
        ]
    )

    page.goto(f"{bare_workbench.base}/")
    page.get_by_role("dialog", name="projects are games now").get_by_role(
        "button", name="not now"
    ).click()

    expect(page.get_by_role("dialog", name="projects are games now")).to_have_count(0)
    assert get_json(bare_workbench.base, "/games/merge.json")["needed"] is True


def test_the_tab_menu_opens_the_sources_and_a_folder_added_there_is_a_set(
    workbench, page, tmp_path
):
    footage = frames(tmp_path / "clips" / "sleeping")
    open_stage(page, workbench, "pick")

    page.locator(".tabs .tab.on").get_by_role("button", name="this game").click()
    page.get_by_role("menuitem", name=re.compile("^sources")).click()
    dialog = page.get_by_role("dialog", name=re.compile("sources$"))
    expect(dialog.locator(".list-row")).to_have_count(1)
    dialog.get_by_role("button", name="+ add a folder…").click()
    field = dialog.get_by_label("footage folder", exact=True)
    field.fill(str(footage))
    field.press("Enter")
    expect(field).to_have_value(str(footage))
    # One foot: while a folder is chosen it is cancel and add this folder, not close (board 2 A).
    expect(dialog.locator(".dialog-footer").get_by_role("button", name="close")).to_have_count(0)
    dialog.locator(".dialog-footer").get_by_role("button", name="add this folder").click()

    expect(dialog.locator(".list-row")).to_have_count(2)
    expect(dialog.locator(".list-row").nth(1)).to_contain_text("sleeping")
    dialog.get_by_role("button", name="close").last.click()
    page.get_by_role("combobox", name="frame set").click()
    expect(page.locator(".dd-group")).to_have_text(["sleeping · footage"])
    expect(page.get_by_role("option", name=re.compile("^sleeping · 3 frames"))).to_be_visible()
    expect(page.get_by_role("option", name=re.compile("^\\+ add footage to"))).to_be_visible()
