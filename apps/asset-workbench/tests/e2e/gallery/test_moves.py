"""Make moves (moves canvas 2026-11-02, M1-M5): one picture, a clip per move through an image to
video pipeline, a clip picked per move, each picked clip extracted, picked and cut out as a frame
set of its own and the moves packed onto one sheet, then assigned to a catalog character. The fake
ComfyUI answers the pictures, then the fox clip for every move."""

from __future__ import annotations

import re

import pytest
from conftest import SAMPLES, MediaComfyClient, get_json, post_json
from make.test_h3_pipeline import _h3
from make.test_source_images import _img2img
from playwright.sync_api import expect

from e2e.catalog.test_catalog_page import open_catalog, pick
from e2e.conftest import rendered, reopen
from e2e.gallery.test_add_to_catalog import _gallery


@pytest.fixture
def fox(monkeypatch):
    """Clips that are the fox-girl clip, 124 frames at 24 fps, once the fake renders video."""
    monkeypatch.setattr(
        MediaComfyClient, "_bytes", {"video": (SAMPLES / "fox-girl.mp4").read_bytes()}
    )


PICK = {
    "unique": False,
    "threshold": 5,
    "compare": "last",
    "scenes": False,
    "scene_threshold": 0.25,
    "pick": "first",
}


def _only(dialog, keep):
    """Tick only the moves named."""
    rows = dialog.get_by_role("list", name="moves")
    expect(rows.get_by_role("listitem")).to_have_count(7)
    for name in ("idle", "walk", "run", "jump", "attack", "hurt", "death"):
        box = rows.get_by_role("checkbox", name=name, exact=True)
        if name in keep:
            box.check()
        else:
            box.uncheck()


def _render(dialog, keep):
    _only(dialog, keep)
    dialog.get_by_role("group", name="seeds each").get_by_role("button", name="1").click()
    expect(dialog).to_contain_text(f"{len(keep)} moves × 1 seed = {len(keep)} clips")
    dialog.get_by_role("button", name=f"render {len(keep)} moves").click()
    # The clips are on the line: the dialog closes, and its toast opens it again.
    expect(dialog).to_have_count(0)
    reopen(dialog.page, "pick the clips…")
    # One clip per move has nothing to choose between: it is picked as it lands.
    expect(dialog).to_contain_text(f"{len(keep)} / {len(keep)} picked", timeout=30000)


def test_a_picture_makes_moves_onto_one_sheet(workbench, page, tmp_path, fox):
    post_json(workbench.base, "/preferences", {"values": {"pick.knobs": PICK}})
    _img2img(workbench, tmp_path)
    _gallery(workbench, page)
    first = get_json(workbench.base, "/generate/images.json")["images"][0]["id"]
    post_json(
        workbench.base, "/catalog/characters/from-images", {"name": "Fox", "render_ids": [first]}
    )
    _h3(workbench, tmp_path)
    workbench.fakes.comfy = MediaComfyClient
    page.locator(".gallery-tile").nth(1).locator(".item-menu button").click()
    page.get_by_role("menuitem", name="make moves…").click()

    dialog = page.get_by_role("dialog", name="make moves")
    expect(dialog.get_by_role("textbox", name="how walk moves")).to_have_value(
        re.compile("walks to the right")
    )
    _render(dialog, ["idle", "walk"])
    images = get_json(workbench.base, "/generate/images.json")["images"]
    clips = [i for i in images if (i.get("tags") or [])[:1] == ["moves"]]
    assert sorted(c["tags"][1] for c in clips) == ["idle", "walk"]
    # A looping move shows how far its last frame is from its first.
    expect(dialog.get_by_role("region", name="idle clips")).to_contain_text(
        re.compile(r"seam \d+ %"), timeout=20000
    )
    expect(dialog.get_by_role("region", name="walk clips").locator(".seam")).to_be_visible()

    dialog.get_by_role("button", name="keep and build the sheet…").click()
    dialog.get_by_role("button", name="build 2 moves").click()
    done = dialog.get_by_role("button", name="done")
    expect(done).to_be_enabled(timeout=120000)
    steps = dialog.get_by_role("list", name="moves to the sheet").get_by_role("listitem")
    expect(steps).to_have_count(2)
    said = [steps.nth(i).inner_text() for i in range(2)]
    # Each move reaches the sheet, or stops where a person decides (heights that differ).
    # The fox clip's frames are alike in height: both moves reach the sheet.
    assert all("on the sheet" in s for s in said), said
    expect(dialog).to_contain_text("the sheet holds idle, walk")
    sets = {s["name"] for s in get_json(workbench.base, "/build/frames/sets")["sets"]}
    for move in ("idle", "walk"):
        assert any(name.endswith(f"-{move}-nobg") for name in sets), sets

    # Then the moves go to a catalog character, each to its anim type.
    pick(page, "character", "Fox")
    expect(dialog.locator(".moves-assign-list li")).to_have_count(2)
    dialog.get_by_role("button", name="assign 2 to Fox").click()
    expect(dialog).to_contain_text("2 moves assigned; their slots wait for review")
    catalog = get_json(workbench.base, "/catalog.json")
    fox_id = next(c["id"] for c in catalog["characters"] if c["name"] == "Fox")
    matrix = get_json(workbench.base, "/catalog/coverage.json")
    row = next(r for r in matrix["rows"] if r["character_id"] == fox_id)
    kinds = {a["name"]: a["id"] for a in catalog["anim_types"]}
    assert row["cells"][kinds["idle"]]["status"] != "missing", row["cells"][kinds["idle"]]
    done.click()
    expect(dialog).to_have_count(0)


def test_the_catalog_portrait_makes_the_moves_its_character_owes(workbench, page, tmp_path):
    _img2img(workbench, tmp_path)
    ids = rendered(workbench)
    _h3(workbench, tmp_path)
    post_json(
        workbench.base, "/catalog/characters/from-images", {"name": "Mira", "render_ids": ids[:1]}
    )
    page.set_viewport_size({"width": 1400, "height": 900})
    open_catalog(workbench, page, tab="Characters")
    page.get_by_role("button", name=re.compile("^Mira")).first.click()
    page.get_by_role("button", name="make", exact=True).click()
    expect(page.get_by_role("menuitem")).to_have_text(
        [
            re.compile("^a variant…"),
            re.compile("^edit with a pipeline…"),
            re.compile("^change view…the other sides of the portrait"),
            re.compile("^make moves…"),
        ]
    )
    page.get_by_role("menuitem", name=re.compile("^make moves…")).click()

    dialog = page.get_by_role("dialog", name="make moves")
    expect(dialog).to_contain_text("make moves of Mira")
    rows = dialog.get_by_role("list", name="moves")
    expect(rows.get_by_role("listitem")).to_have_count(7)
    dialog.get_by_role("button", name="cancel").click()
    expect(dialog).to_have_count(0)
