"""What the sheet's save says and where it leads: the catalog slots it filled, and a way on (the
catalog, through the set bar's own *assign to catalog…*, or the sheet's animations)."""

from __future__ import annotations

from conftest import post_json, render
from playwright.sync_api import expect

from e2e.catalog.test_catalog_page import enemy
from e2e.conftest import open_stage


def deer_walk(workbench) -> None:
    ids = [image["id"] for image in render(workbench)][:3]
    body = {"render_ids": ids, "name": "deer-walk"}
    assert post_json(workbench.base, "/build/frames/build", body)[0] == 200


def save_sheet(page, workbench):
    open_stage(page, workbench, "pack")
    page.get_by_role("button", name="save sheet").click()
    toast = page.locator(".toast").filter(has_text="written to")
    expect(toast).to_be_visible()
    return toast


def test_a_saved_sheet_offers_the_catalog_through_the_set_bars_assign(workbench, page):
    deer_walk(workbench)

    toast = save_sheet(page, workbench)

    expect(toast).not_to_contain_text("catalog slot")
    toast.get_by_role("button", name="assign to catalog…").click()
    expect(page.get_by_role("dialog", name="assign to the catalog")).to_be_visible()


def test_a_save_that_filled_catalog_slots_says_so_and_leads_to_the_animations(workbench, page):
    deer_walk(workbench)
    goblin, kinds = enemy(workbench, directions=1)
    slot = {
        "character_id": goblin,
        "anim_type_id": kinds["idle"],
        "directions": [""],
        "source": {"kind": "frameset", "ref": "deer-walk", "project": str(workbench.project)},
    }
    assert post_json(workbench.base, "/catalog/animations/save", slot)[0] == 200

    toast = save_sheet(page, workbench)

    expect(toast).to_contain_text("1 catalog slot built from this set now shows it")
    toast.get_by_role("button", name="make an animation →").click()
    expect(page.get_by_role("option", name="+ new animation")).to_be_visible()
