"""A character's sheets and scenes in the real page: the sheet animation each slot points at,
assigning a library sheet and one of its animations to an anim type (from the sheets view) or an
animation file (from a library tile), the slot drawer's sheet and animation links, and a scene
made and given a layer."""

from __future__ import annotations

import re

from conftest import get_json, post_json, render, save_animation
from playwright.sync_api import expect

from e2e.catalog.test_catalog_page import enemy, open_catalog


def built(workbench, directions=1):
    """Moss Imp's idle linked to deer-walk, and a pack and an animate save of that set."""
    ids = [image["id"] for image in render(workbench)][:3]
    assert (
        post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"})[
            0
        ]
        == 200
    )
    goblin, kinds = enemy(workbench, directions=directions)
    post_json(
        workbench.base,
        "/catalog/animations/save",
        {
            "character_id": goblin,
            "anim_type_id": kinds["idle"],
            "directions": [""] if directions == 1 else ["left", "right"],
            "status": "in_progress",
            "source": {"kind": "frameset", "ref": "deer-walk", "project": str(workbench.project)},
        },
    )
    post_json(workbench.base, "/build/pack/save", {"mode": "grid", "columns": 3})
    save_animation(workbench.base)
    return goblin, kinds


def entries(workbench):
    return {e["kind"]: e for e in get_json(workbench.base, "/library.json")["entries"]}


def slots(workbench, goblin, kind_id):
    return [
        a
        for a in get_json(workbench.base, "/catalog.json")["animations"]
        if a["character_id"] == goblin and a["anim_type_id"] == kind_id
    ]


def open_view(workbench, page, view):
    open_catalog(workbench, page, "characters")
    page.locator(".cat-item").filter(has_text="Moss Imp").click()
    page.locator(".cat-views").get_by_role("button", name=re.compile(rf"^\W*{view}")).click()


def picture(card):
    """A card's picture, the button that opens the player."""
    return card.locator("button.cat-sheet-pic")


def test_the_sheets_view_shows_the_files_a_save_linked_and_offers_to_assign_the_rest(
    workbench, page
):
    built(workbench)
    open_view(workbench, page, "sheets")

    cards = page.locator(".cat-sheet-card")
    expect(cards).to_have_count(2)
    idle = cards.filter(has_text="idle")
    expect(idle.locator("canvas.anim-sprite")).to_have_count(1)
    # The save named the slot after the sheet's animation, the set's only anim type.
    expect(picture(idle)).to_have_attribute("title", "deer-walk-deer-walk.png › anim")
    attack = cards.filter(has_text="attack")
    expect(attack).to_contain_text("no sheet yet")
    expect(page.locator(".cat-views")).to_contain_text("sheets 1/2")

    # The idle plays until "sheet" is chosen, which shows its sheet's picture.
    page.get_by_role("group", name="show", exact=True).last.get_by_role(
        "button", name="sheet"
    ).click()
    sheet = entries(workbench)["sheet"]["id"]
    expect(idle.locator("img")).to_have_attribute("src", re.compile(re.escape(sheet)))
    expect(idle.locator("canvas")).to_have_count(0)


def test_a_card_opens_the_player_its_frames_in_edit_and_a_menu_with_the_rest(workbench, page):
    built(workbench)
    open_view(workbench, page, "sheets")
    idle = page.locator(".cat-sheet-card").filter(has_text="idle")

    picture(idle).click()
    player = page.get_by_role("dialog")
    expect(player.locator(".anim-stage")).to_be_visible()
    page.keyboard.press("Escape")
    expect(player).to_have_count(0)

    # The same menu under ⋯ and under a right-click on the picture.
    menu = page.get_by_role("menu", name="Moss Imp idle")
    idle.get_by_role("button", name="more for Moss Imp idle").click()
    expect(menu).to_be_visible()
    page.keyboard.press("Escape")
    expect(menu).to_have_count(0)
    picture(idle).click(button="right")
    for name in ("open the player", "edit its frames →", "pick its frames →", "open the sheet →"):
        expect(menu.get_by_role("menuitem", name=name)).to_be_enabled()
    for name in ("open the slot", "assign another file…"):
        expect(menu.get_by_role("menuitem", name=name)).to_be_visible()
    page.keyboard.press("Escape")

    idle.get_by_role("button", name="edit", exact=True).click()
    expect(page.locator(".set-tabs .run-tab.on")).to_contain_text("deer-walk")


def test_a_card_with_directions_has_a_picture_and_buttons_for_each(workbench, page):
    built(workbench, directions=2)
    open_view(workbench, page, "sheets")
    idle = page.locator(".cat-sheet-card").filter(has_text="idle")

    expect(idle.locator(".cat-sheet-side")).to_have_text(["left", "right"])
    expect(idle.locator("canvas.anim-sprite")).to_have_count(2)
    idle.get_by_role("button", name="more for Moss Imp idle right").click()
    expect(page.get_by_role("menu", name="Moss Imp idle right")).to_be_visible()


def test_an_empty_card_assigns_an_animation_from_its_menu(workbench, page):
    goblin, kinds = built(workbench)
    open_view(workbench, page, "sheets")
    card = page.locator(".cat-sheet-card").filter(has_text="attack")
    button = card.get_by_role("button", name="assign a sheet…")
    button.click()

    # The button says who, which anim type and which direction: a pick is all that is left.
    menu = page.get_by_role("menu", name="assign an animation")
    row = menu.get_by_role("menuitem", name=re.compile("^anim"))
    expect(row).to_have_count(1)
    expect(row).to_contain_text("3 frames · 8 fps")
    expect(row.locator("img")).to_have_count(1)
    expect(page.get_by_role("dialog", name="assign to the catalog")).to_have_count(0)
    page.keyboard.press("Escape")
    expect(menu).to_have_count(0)
    assert slots(workbench, goblin, kinds["attack"]) == []

    button.click()
    row.click()
    expect(picture(card)).to_have_attribute("title", "deer-walk-deer-walk.png › anim")
    expect(card.locator(".cat-sheet-foot")).to_contain_text("3 frames · 8 fps")
    expect(page.locator(".toast")).to_contain_text("attack")
    attack = slots(workbench, goblin, kinds["attack"])
    assert len(attack) == 1 and attack[0]["sheet_ref"] == entries(workbench)["sheet"]["id"]

    # Once assigned, another file goes on it from its menu.
    card.get_by_role("button", name="more for Moss Imp attack").click()
    page.get_by_role("menuitem", name="assign another file…").click()
    dialog = page.get_by_role("dialog", name="assign to the catalog")
    expect(dialog.get_by_role("radio", name=re.compile(r"^attack"))).to_have_attribute(
        "aria-checked", "true"
    )


def test_the_menus_all_sheets_assigns_in_the_dialog_and_the_card_shows_it(workbench, page):
    goblin, kinds = built(workbench)
    open_view(workbench, page, "sheets")

    page.locator(".cat-sheet-card").filter(has_text="attack").get_by_role(
        "button", name="assign a sheet…"
    ).click()
    page.get_by_role("menuitem", name="all sheets…").click()
    dialog = page.get_by_role("dialog", name="assign to the catalog")
    expect(dialog.get_by_role("radio", name=re.compile(r"^attack"))).to_have_attribute(
        "aria-checked", "true"
    )
    # Only sheets are offered; once one is picked, its animations are.
    expect(dialog.locator(".ptile")).to_have_count(1)
    dialog.locator(".ptile").first.locator(".ptile-pick").click()
    anims = dialog.get_by_role("radiogroup", name="animation")
    expect(anims.get_by_role("radio")).to_have_count(1)
    expect(anims.get_by_role("radio", name="anim · 3 · 8 fps")).to_have_attribute(
        "aria-checked", "true"
    )
    expect(dialog).to_contain_text("anim is used by Moss Imp › idle")
    dialog.get_by_role("button", name="assign to 1 slot", exact=True).click()

    expect(dialog).to_have_count(0)
    attack_card = page.locator(".cat-sheet-card").filter(has_text="attack")
    expect(picture(attack_card)).to_have_attribute("title", "deer-walk-deer-walk.png › anim")
    attack = slots(workbench, goblin, kinds["attack"])
    assert len(attack) == 1 and attack[0]["sheet_ref"] == entries(workbench)["sheet"]["id"]
    assert attack[0]["anim_name"] == "anim" and attack[0]["status"] == "planned"


def test_a_library_tile_assigns_its_animation_and_asks_before_replacing_one(workbench, page):
    goblin, kinds = built(workbench, directions=2)
    animation = entries(workbench)["animation"]["id"]
    # The save linked both directions; left is then pointed at another file by hand.
    post_json(
        workbench.base,
        "/catalog/animations/save",
        {
            "character_id": goblin,
            "anim_type_id": kinds["idle"],
            "directions": ["left"],
            "anim_ref": "another",
        },
    )
    page.goto(f"{workbench.base}/#/assets?state=kept")

    # Newest first: the animation, then the sheet.
    tiles = page.locator(".assets .gallery-tile")
    expect(tiles).to_have_count(2)
    tiles.first.click(button="right")
    page.get_by_role("menuitem", name="assign to catalog…").click()
    dialog = page.get_by_role("dialog", name="assign to the catalog")
    expect(dialog).to_be_visible()

    dialog.get_by_role("combobox", name="character or asset").click()
    page.get_by_role("option", name=re.compile(r"^Moss Imp")).click()
    dialog.get_by_role("radio", name=re.compile(r"^idle")).click()
    expect(dialog.get_by_role("status")).to_contain_text("left already points at another animation")
    dialog.get_by_role("button", name="replace 2 slots").click()

    expect(dialog).to_have_count(0)
    expect(page.locator(".toast", has_text="assigned to 2 slots in the catalog")).to_be_visible()
    assert {a["direction"]: a["anim_ref"] for a in slots(workbench, goblin, kinds["idle"])} == {
        "left": animation,
        "right": animation,
    }


def test_the_drawer_shows_the_slot_s_files_and_clearing_one_saves_it_empty(workbench, page):
    goblin, kinds = built(workbench)
    open_catalog(workbench, page)

    page.get_by_role("button", name=re.compile("Moss Imp idle")).click()
    drawer = page.get_by_role("dialog", name="Moss Imp idle")
    field = lambda name: drawer.locator(".cat-field").filter(
        has=page.locator(".knob-label", has_text=re.compile(rf"^{name}( |$)"))
    )
    expect(field("sheet").locator(".cat-linkname")).to_be_visible()
    expect(field("sheet")).to_contain_text("plays its animation anim")
    expect(field("animation").locator(".cat-linkname")).to_be_visible()

    field("sheet").get_by_role("button", name="clear").click()
    expect(field("sheet")).to_contain_text("nothing linked")
    drawer.get_by_role("button", name=re.compile(r"^save")).click()

    expect(drawer).to_have_count(0)
    slot = slots(workbench, goblin, kinds["idle"])[0]
    # Another sheet (or none) is another link: the animation's name goes with it.
    assert slot["sheet_ref"] is None and slot["anim_name"] is None
    assert slot["anim_ref"] == entries(workbench)["animation"]["id"]


def test_a_scene_is_added_by_name_given_a_layer_and_saved(workbench, page):
    goblin, kinds = built(workbench)
    open_view(workbench, page, "scenes")

    page.get_by_placeholder("a new scene's name, like sword swing").fill("sword swing")
    page.get_by_role("button", name="scene", exact=True).click()
    drawer = page.get_by_role("dialog", name="Moss Imp sword swing")
    expect(drawer).to_contain_text("no sounds yet")

    drawer.get_by_role("combobox", name="add a slot as a layer").click()
    page.get_by_role("option", name=re.compile(r"^Moss Imp · idle")).click()
    drawer.get_by_placeholder("or a name, for a sprite with no slot").fill("sword")
    drawer.get_by_role("button", name="add", exact=True).click()
    expect(drawer.locator(".cat-scene-layer")).to_have_count(2)
    drawer.get_by_role("button", name="save", exact=True).click()

    expect(drawer).to_have_count(0)
    card = page.locator(".cat-scene-card").filter(has_text="sword swing")
    expect(card.locator(".badge")).to_have_count(2)
    expect(page.locator(".cat-views")).to_contain_text("scenes 1")
    scene = get_json(workbench.base, "/catalog.json")["scenes"][0]
    assert [(l["animation_id"] is not None, l["label"]) for l in scene["layers"]] == [
        (True, ""),
        (False, "sword"),
    ]


def test_a_sheet_assigned_by_hand_plays_in_the_reel(workbench, page):
    goblin, kinds = built(workbench)
    open_view(workbench, page, "reel")

    # Attack is required but nothing is linked yet: its slot says so and offers to assign one.
    reel = page.locator(".cat-reel")
    empty = reel.locator(".reel-empty")
    expect(empty).to_have_count(1)
    expect(empty).to_contain_text("not made")
    empty.get_by_role("button", name="assign a sheet…").click()
    page.get_by_role("menuitem", name=re.compile("^anim")).click()
    expect(reel.locator(".reel-empty")).to_have_count(0)

    # The slot has no animation file of its own, so it plays the sheet's animation.
    attack = slots(workbench, goblin, kinds["attack"])[0]
    assert attack.get("anim_ref") is None
    assert len(attack["draw"]["frames"]) == 3 and attack["draw"]["loop"] is True
    expect(reel.locator(".reel-empty")).to_have_count(0)
    expect(reel.locator(".reel-tile canvas.anim-sprite")).to_have_count(2)
