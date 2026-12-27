"""Work that lives only on the page is not thrown away silently: a character's form typed into
says *not saved*, keeps what was typed while another character or tab is looked at, and *revert*
puts it back; a reload asks first, for the form and for steps the writer wrote and nobody added.
An area's form and the drawers (a cell, a background, an asset, a scene) do the same."""

from __future__ import annotations

import json
import re

from conftest import get_json, post_json
from playwright.sync_api import expect

from e2e.catalog.test_catalog_page import enemy, open_catalog
from e2e.catalog.test_catalog_sounds import choose_files, sounds_of
from e2e.catalog.test_story_steps_task import WROTE
from e2e.conftest import open_assets


def _characters(workbench, page):
    for name in ("Moss Imp", "Old Tinker"):
        post_json(
            workbench.base,
            "/catalog/characters/save",
            {"name": name, "role": "npc", "directions": 1},
        )
    open_assets(page, workbench)
    page.locator(".place-catalog").click()
    page.get_by_role("tab", name=re.compile(r"^characters")).click()


def _reload_asks(page) -> list[str]:
    """Reload the page, answering yes to whatever it asks; what it asked."""
    asked = []

    def answer(dialog):
        asked.append(dialog.type)
        dialog.accept()

    page.once("dialog", answer)
    page.reload()
    return asked


def test_a_character_form_typed_into_says_so_and_keeps_it_until_saved_or_reverted(workbench, page):
    _characters(workbench, page)
    imp = page.locator(".cat-item", has_text="Moss Imp")
    imp.click()
    form = page.locator(".cat-form")
    name = form.get_by_label("name", exact=True)
    expect(form.get_by_role("status")).to_have_count(0)

    name.fill("Moss Imp the Elder")
    expect(form.get_by_role("status")).to_have_text("not saved")
    expect(imp.get_by_label("unsaved changes")).to_be_visible()

    # Another character, another tab: what was typed waits, and the list marks whose it is.
    page.locator(".cat-item", has_text="Old Tinker").click()
    expect(form.get_by_role("status")).to_have_count(0)
    expect(imp.get_by_label("unsaved changes")).to_be_visible()
    page.get_by_role("tab", name=re.compile(r"^coverage")).click()
    page.get_by_role("tab", name=re.compile(r"^characters")).click()
    page.locator(".cat-item", has_text="Moss Imp").click()
    expect(name).to_have_value("Moss Imp the Elder")

    # Typed back to what is saved, nothing is unsaved; revert does the same in one click.
    name.fill("Moss Imp")
    expect(form.get_by_role("status")).to_have_count(0)
    name.fill("Imp")
    form.get_by_role("button", name="revert").click()
    expect(name).to_have_value("Moss Imp")
    expect(page.get_by_label("unsaved changes")).to_have_count(0)

    # Saved, the mark goes with it.
    name.fill("Marsh Imp")
    form.get_by_role("button", name="save", exact=True).click()
    expect(page.locator(".toast", has_text="saved Marsh Imp")).to_be_visible()
    expect(form.get_by_role("status")).to_have_count(0)
    expect(page.get_by_label("unsaved changes")).to_have_count(0)


def test_a_reload_asks_while_a_form_holds_something_unsaved_and_not_otherwise(workbench, page):
    _characters(workbench, page)
    page.locator(".cat-item", has_text="Moss Imp").click()
    assert _reload_asks(page) == []

    page.locator(".place-catalog").click()
    page.get_by_role("tab", name=re.compile(r"^characters")).click()
    page.locator(".cat-item", has_text="Moss Imp").click()
    page.locator(".cat-form").get_by_label("name", exact=True).fill("Moss Imp the Elder")
    expect(page.locator(".cat-form").get_by_role("status")).to_have_text("not saved")
    assert _reload_asks(page) == ["beforeunload"]


def _close(drawer):
    drawer.get_by_role("button", name="close", exact=True).click()
    expect(drawer).to_have_count(0)


def test_an_areas_form_and_its_backgrounds_drawer_keep_what_was_typed(workbench, page):
    areas = [
        post_json(workbench.base, "/catalog/areas/save", {"name": name, "kind": "biome"})[1]
        for name in ("Whispering Woods", "Amber Caves")
    ]
    status, _ = post_json(
        workbench.base, "/catalog/backgrounds/save", {"area_id": areas[0]["id"], "name": "hills"}
    )
    assert status == 200
    open_catalog(workbench, page, "backgrounds")
    detail = page.locator(".cat-detail")
    woods = page.locator(".cat-item", has_text="Whispering Woods")
    woods.click()

    # The area's form: another area looked at in between throws nothing away.
    detail.get_by_role("textbox", name="notes").fill("mist at dawn")
    expect(detail.get_by_role("status")).to_have_text("not saved")
    page.locator(".cat-item", has_text="Amber Caves").click()
    expect(detail.get_by_role("textbox", name="notes")).to_have_value("")
    expect(woods.get_by_label("unsaved changes")).to_be_visible()
    woods.click()
    expect(detail.get_by_role("textbox", name="notes")).to_have_value("mist at dawn")
    detail.get_by_role("button", name="revert").click()
    expect(detail.get_by_role("textbox", name="notes")).to_have_value("")
    expect(page.get_by_label("unsaved changes")).to_have_count(0)

    # A background's drawer: closed by mistake, it opens again on what was typed.
    hills = page.get_by_role("table", name="layers").locator("tbody tr").filter(has_text="hills")
    hills.click()
    drawer = page.get_by_role("dialog", name=re.compile("Whispering Woods · hills"))
    expect(drawer.get_by_role("status")).to_have_count(0)
    drawer.get_by_role("textbox", name="notes").fill("two ridges")
    expect(drawer.get_by_role("status")).to_have_text("not saved")
    page.keyboard.press("Escape")
    expect(drawer).to_have_count(0)
    hills.click()
    expect(drawer.get_by_role("textbox", name="notes")).to_have_value("two ridges")

    # Saved, nothing is held any more.
    drawer.get_by_role("button", name="save", exact=True).click()
    expect(drawer).to_have_count(0)
    [saved] = get_json(workbench.base, "/catalog.json")["backgrounds"]
    assert saved["notes"] == "two ridges"
    hills.click()
    expect(drawer.get_by_role("textbox", name="notes")).to_have_value("two ridges")
    expect(drawer.get_by_role("status")).to_have_count(0)


def test_a_cells_drawer_keeps_what_was_typed_for_the_directions_it_was_typed_for(workbench, page):
    goblin, kinds = enemy(workbench, directions=2)
    open_catalog(workbench, page)
    idle = page.get_by_role("dialog", name="Moss Imp idle")
    attack = page.get_by_role("dialog", name="Moss Imp attack")
    right = idle.get_by_role("button", name=re.compile("^right"))

    page.get_by_role("button", name=re.compile("Moss Imp idle")).click()
    right.click()
    idle.get_by_role("textbox", name="notes").fill("tail up")
    choose_files(page, idle.get_by_role("button", name="+ sound"), "hum.wav")
    expect(idle.locator(".snd-row")).to_have_count(1)
    _close(idle)

    # Another cell of the character has its own, sounds too.
    page.get_by_role("button", name=re.compile("Moss Imp attack")).click()
    expect(attack.get_by_role("status")).to_have_count(0)
    expect(attack.get_by_role("textbox", name="notes")).to_have_value("")
    choose_files(page, attack.get_by_role("button", name="+ sound"), "swish.wav")
    expect(attack.locator(".snd-row")).to_have_count(1)
    _close(attack)

    page.get_by_role("button", name=re.compile("Moss Imp idle")).click()
    expect(idle.get_by_role("status")).to_have_text("not saved")
    expect(right).to_have_attribute("aria-pressed", "false")
    expect(idle.get_by_role("textbox", name="notes")).to_have_value("tail up")
    expect(idle.locator(".snd-row")).to_have_count(1)
    idle.get_by_role("button", name="save", exact=True).click()
    expect(idle).to_have_count(0)
    rows = get_json(workbench.base, "/catalog.json")["animations"]
    assert [(a["direction"], a["notes"]) for a in rows] == [("left", "tail up")]

    # The other cell's sound, chosen before that save, does not put the list back as it was then.
    page.get_by_role("button", name=re.compile("Moss Imp attack")).click()
    attack.get_by_role("button", name=re.compile("^save")).click()
    expect(attack).to_have_count(0)
    kept = {sound["anim_type_id"] for sound in sounds_of(workbench, goblin)}
    assert kept == {kinds["idle"], kinds["attack"]}


def test_a_scenes_and_a_new_assets_drawer_keep_what_was_typed_and_a_reload_asks(workbench, page):
    _, fox = post_json(
        workbench.base, "/catalog/characters/save", {"name": "Fox Girl", "directions": 1}
    )
    post_json(
        workbench.base, "/catalog/scenes/save", {"character_id": fox["id"], "name": "sword swing"}
    )
    open_catalog(workbench, page, "characters")
    page.locator(".cat-item", has_text="Fox Girl").click()
    page.locator(".cat-views").get_by_role("button", name=re.compile(r"^\W*scenes")).click()
    card = page.locator(".cat-scene-card", has_text="sword swing")
    card.click()
    scene = page.get_by_role("dialog", name="Fox Girl sword swing")
    scene.get_by_role("textbox", name="notes").fill("ends on one knee")
    _close(scene)
    card.click()
    expect(scene.get_by_role("textbox", name="notes")).to_have_value("ends on one knee")
    scene.get_by_role("button", name="revert").click()
    expect(scene.get_by_role("textbox", name="notes")).to_have_value("")
    expect(scene.get_by_role("status")).to_have_count(0)
    _close(scene)

    page.get_by_role("tab", name=re.compile(r"^assets")).click()
    page.get_by_role("button", name=re.compile(r"^\+?\s*asset$")).first.click()
    asset = page.get_by_role("dialog", name="New asset")
    asset.get_by_label("name", exact=True).fill("Lantern")
    _close(asset)
    page.get_by_role("button", name=re.compile(r"^\+?\s*asset$")).first.click()
    expect(asset.get_by_label("name", exact=True)).to_have_value("Lantern")
    assert _reload_asks(page) == ["beforeunload"]


def test_a_reload_asks_while_steps_the_writer_wrote_wait_to_be_added(workbench, page):
    _, quest = post_json(workbench.base, "/story/quests/save", {"name": "the miller's key"})
    page.route(
        "**/story/steps/from-sentence",
        lambda route: route.fulfill(
            status=200, content_type="application/json", body=json.dumps(WROTE)
        ),
    )
    page.goto(workbench.base + f"/#/story?quest={quest['id']}")
    page.locator(".story-card").get_by_role("button", name="steps from writing…").click()
    dialog = page.get_by_role("dialog", name="steps from writing")
    dialog.get_by_role("textbox", name="what happens in the quest").fill("She asks for the key.")
    dialog.get_by_role("button", name="write steps").click()
    expect(dialog.get_by_role("button", name="add 1 step")).to_be_enabled()
    # Closed, the steps still wait (the place opens the dialog on them again): a reload asks.
    dialog.get_by_role("button", name="cancel").click()
    assert _reload_asks(page) == ["beforeunload"]


def test_what_was_typed_for_an_area_removed_is_not_asked_about(workbench, page):
    post_json(workbench.base, "/catalog/areas/save", {"name": "Whispering Woods", "kind": "biome"})
    open_catalog(workbench, page, "backgrounds")
    page.locator(".cat-item", has_text="Whispering Woods").click()
    detail = page.locator(".cat-detail")
    detail.get_by_role("textbox", name="notes").fill("mist at dawn")
    expect(detail.get_by_role("status")).to_have_text("not saved")
    page.locator(".place-levels").click()
    page.locator(".lv-card").get_by_role("button", name="more for Whispering Woods").click()
    page.get_by_role("menuitem", name="remove…").click()
    page.get_by_role("alertdialog", name="remove Whispering Woods?").get_by_role(
        "button", name="remove Whispering Woods"
    ).click()
    expect(page.locator(".lv-card")).to_have_count(0)
    assert _reload_asks(page) == []
