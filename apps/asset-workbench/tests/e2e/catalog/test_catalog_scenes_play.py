"""A catalog scene's composed file playing (catalog canvas C1): on its card while pointed at, at
the top of its drawer with the transport, the full player and the way back to the scene step;
and compose's save offering itself to the scene it was opened from."""

from __future__ import annotations

import re

import pytest
from conftest import get_json, post_json
from playwright.sync_api import expect

from e2e.catalog.test_catalog_page import open_catalog
from e2e.conftest import open_stage
from e2e.frames.test_animate_seam import dot_sheet


def composed_scene(workbench, tmp_path):
    """A swing composed on a sheet animation, and Fox Girl's scene playing it with one cue."""
    dot_sheet(workbench, tmp_path, [20, 34, 48, 62], "swing-set")
    stored = post_json(
        workbench.base, "/build/animate/save", {"name": "swing", "knobs": {"fps": 8}}
    )
    assert stored[0] == 200, stored
    status, saved = post_json(workbench.base, "/build/compose/save", {"format": "gif"})
    assert status == 200, saved
    _, fox = post_json(
        workbench.base, "/catalog/characters/save", {"name": "Fox Girl", "directions": 1}
    )
    status, scene = post_json(
        workbench.base,
        "/catalog/scenes/save",
        {
            "character_id": fox["id"],
            "name": "sword swing",
            "source": {"kind": "library", "ref": saved["library_id"]},
            "length_ms": saved["animation"]["duration_ms"],
            "cues": [{"label": "swish", "at_ms": 125}],
        },
    )
    assert status == 200, scene
    return saved, scene


def open_scenes(workbench, page):
    open_catalog(workbench, page, "Characters")
    page.locator(".cat-item").filter(has_text="Fox Girl").click()
    page.locator(".cat-views").get_by_role("button", name=re.compile(r"^\W*scenes")).click()


def drawn(locator):
    """What a canvas shows, as a data url, to tell one frame from another."""
    return locator.evaluate("c => c.toDataURL()")


def test_the_card_plays_while_pointed_at_and_the_drawer_has_a_player(workbench, page, tmp_path):
    composed_scene(workbench, tmp_path)
    open_scenes(workbench, page)

    card = page.locator(".cat-scene-card").filter(has_text="sword swing")
    sprite = card.locator("canvas.anim-sprite")
    expect(sprite).to_be_visible()
    still = drawn(sprite)
    card.hover()
    page.wait_for_function(
        "([c, still]) => c.toDataURL() !== still", arg=[sprite.element_handle(), still]
    )
    # Let go, it is the first frame again.
    page.mouse.move(0, 0)
    page.wait_for_function(
        "([c, still]) => c.toDataURL() === still", arg=[sprite.element_handle(), still]
    )

    card.click()
    drawer = page.get_by_role("dialog", name="Fox Girl sword swing")
    player = drawer.locator(".cat-scene-player")
    expect(player.locator("canvas.anim-sprite")).to_be_visible()
    expect(player.locator(".cat-scene-ruler i")).to_have_count(1)
    player.get_by_role("button", name="pause").click()
    at = player.locator(".anim-at")
    expect(at).to_have_text(re.compile(r"^\d+ / 4$"))
    shown = at.inner_text()
    player.get_by_role("button", name="a frame on").click()
    expect(at).not_to_have_text(shown)

    # "view…" opens the full player over the drawer; Escape closes the player, not the drawer.
    player.get_by_role("button", name="view…").click()
    full = page.get_by_role("dialog", name="Fox Girl · sword swing: player")
    expect(full).to_be_visible()
    expect(full.get_by_role("listbox", name="frames").get_by_role("option")).to_have_count(4)
    page.keyboard.press("Escape")
    expect(full).to_have_count(0)
    expect(drawer).to_be_visible()


@pytest.mark.allow_problems
def test_open_in_scene_and_a_save_there_offers_to_update_that_scene(workbench, page, tmp_path):
    saved, scene = composed_scene(workbench, tmp_path)
    open_scenes(workbench, page)
    page.locator(".cat-scene-card").filter(has_text="sword swing").click()

    page.get_by_role("dialog", name="Fox Girl sword swing").get_by_role(
        "button", name="open in scene →"
    ).click()
    base = page.get_by_role("combobox", name=re.compile(r"^on .*swing-set.* ›"))
    expect(base).to_contain_text("swing")

    # The composed file is there already: asked, then replaced, library copy and all.
    page.get_by_role("button", name="save composed animation").click()
    page.locator(".replace-ask").get_by_role("button", name="replace", exact=True).click()
    page.get_by_role("button", name="update the scene sword swing…").click()
    offer = page.get_by_role("dialog", name="add to catalog as a scene")
    expect(offer.get_by_role("combobox", name="character or asset")).to_contain_text("Fox Girl")
    expect(offer).to_contain_text("Its composed file is replaced by this one.")
    offer.get_by_role("button", name="update sword swing").click()
    expect(offer).to_have_count(0)

    # Opened by its path, the game is listed now, so the copy is filed under its name: a new
    # entry, which the scene it came from points at.
    (kept,) = get_json(workbench.base, "/catalog.json")["scenes"]
    entries = {e["id"]: e for e in get_json(workbench.base, "/library.json")["entries"]}
    assert kept["id"] == scene["id"] and kept["source"]["ok"] is True
    assert entries[kept["source"]["ref"]]["file"].endswith("swing-set.swing-compose.gif")
    assert saved["library_id"] in entries
    assert [p for p in page.problems if not p.startswith("409 ")] == []


def test_a_compose_save_adds_a_new_scene_to_the_catalog(workbench, page, tmp_path):
    dot_sheet(workbench, tmp_path, [20, 34, 48], "jab-set")
    post_json(workbench.base, "/build/animate/save", {"name": "jab", "knobs": {"fps": 8}})
    post_json(workbench.base, "/catalog/characters/save", {"name": "Moss Imp", "directions": 1})
    open_stage(page, workbench, "compose")
    page.get_by_role("button", name="save composed animation").click()
    page.get_by_role("button", name="add to catalog as a scene…").click()
    offer = page.get_by_role("dialog", name="add to catalog as a scene")
    offer.get_by_role("combobox", name="character or asset").click()
    page.get_by_role("option", name=re.compile("^Moss Imp")).click()
    expect(offer.get_by_role("textbox", name="name")).to_have_value("jab")
    offer.get_by_role("button", name="add scene").click()
    expect(offer).to_have_count(0)

    (scene,) = get_json(workbench.base, "/catalog.json")["scenes"]
    assert scene["name"] == "jab" and scene["source"]["ok"] is True and scene["length_ms"] > 0


def test_with_the_catalog_off_a_save_and_the_set_menu_offer_nothing_that_leads_into_it(
    workbench, page, tmp_path
):
    dot_sheet(workbench, tmp_path, [20, 34, 48], "jab-set")
    post_json(workbench.base, "/build/animate/save", {"name": "jab", "knobs": {"fps": 8}})
    post_json(workbench.base, "/features", {"changes": {"catalog": False}})

    open_stage(page, workbench, "compose")
    page.get_by_role("button", name="save composed animation").click()
    expect(page.locator(".toast", has_text="written to")).to_be_visible()
    expect(page.get_by_role("button", name="add to catalog as a scene…")).to_have_count(0)

    open_stage(page, workbench, "pack")
    page.get_by_role("button", name="this set").click()
    expect(page.get_by_role("menuitem", name="mirrored copy…")).to_be_visible()
    expect(page.get_by_role("menuitem", name="assign to catalog…")).to_have_count(0)

    # Turned on again, the sheet step's menu has the row back.
    post_json(workbench.base, "/features", {"changes": {"catalog": True}})
    page.reload()
    page.get_by_role("button", name="this set").click()
    expect(page.get_by_role("menuitem", name="assign to catalog…")).to_be_visible()
