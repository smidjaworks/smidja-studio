"""The catalog in the real page: its place in the rail, the matrix and the cell drawer, the gap list and its hand-off, backgrounds, assets and the setup lists. The data is made
through the routes where that is only setting the scene, and through the page where the page is
what is being tested."""

from __future__ import annotations

import re

import pytest
from conftest import get_json, post_json, problems_beyond_no_project
from playwright.sync_api import expect

from e2e.conftest import open_assets, open_stage, page_until, shown_game


def open_catalog(workbench, page, tab="coverage"):
    open_assets(page, workbench)
    page.locator(".place-catalog").click()
    page.get_by_role("tab", name=re.compile(rf"^{tab}")).click()


def pick(page, combobox, option):
    page.get_by_role("combobox", name=combobox, exact=True).click()
    # An option may carry a second line (a count, a kind), which is part of its name.
    page.get_by_role("option", name=re.compile(rf"^{re.escape(option)}( |$)")).first.click()


def enemy(workbench, directions=2):
    kinds = {a["name"]: a["id"] for a in get_json(workbench.base, "/catalog.json")["anim_types"]}
    _, template = post_json(
        workbench.base,
        "/catalog/templates/save",
        {"name": "Basic Enemy", "anim_type_ids": [kinds["idle"], kinds["attack"]]},
    )
    _, goblin = post_json(
        workbench.base,
        "/catalog/characters/save",
        {
            "name": "Moss Imp",
            "role": "enemy",
            "directions": directions,
            "template_id": template["id"],
        },
    )
    return goblin["id"], kinds


def test_the_catalog_is_a_place_in_the_rail_whose_tabs_sit_where_the_steps_were(workbench, page):
    open_stage(page, workbench, "generate")
    steps = page.get_by_role("navigation", name="stages")
    expect(steps).to_be_visible()
    # The generate tabs come in after the steps and sit over them: measure once they are there.
    # The catalog's row takes the place of both, so it starts where they start.
    tabs = page.get_by_label("generate tabs")
    expect(tabs).to_be_visible()
    row = {"y": tabs.bounding_box()["y"], "height": steps.bounding_box()["height"]}

    page.locator(".place-catalog").click()

    catalog_row = page.get_by_role("navigation", name="catalog")
    expect(page.locator(".place-catalog")).to_have_attribute("aria-current", "page")
    expect(catalog_row).to_be_visible()
    expect(steps).to_have_count(0)
    expect(page.get_by_role("heading", name="No characters yet")).to_be_visible()
    # A row of its own height in the steps' place; the game stays named in the title bar.
    assert (
        catalog_row.bounding_box()["y"] == row["y"]
        and catalog_row.bounding_box()["height"] == row["height"]
    )
    expect(page.locator(".cat-tabs")).to_have_count(1)
    expect(shown_game(page)).to_have_count(1)

    page.locator(".place-generate").click()
    expect(steps).to_be_visible()
    expect(page.locator(".cat-view")).to_have_count(0)


@pytest.mark.allow_problems
def test_with_no_game_open_a_catalog_link_lands_on_the_games(bare_workbench, page):
    page.goto(f"{bare_workbench.base}/#/catalog")

    expect(page.get_by_role("heading", name="make something worth animating")).to_be_visible()
    expect(page.locator(".places")).to_have_count(0)
    expect(page.locator(".cat-nav")).to_have_count(0)
    assert problems_beyond_no_project(page) == []


def test_every_row_of_the_matrix_and_every_cell_has_the_same_height(workbench, page):
    kinds = {a["name"]: a["id"] for a in get_json(workbench.base, "/catalog.json")["anim_types"]}
    _, template = post_json(
        workbench.base,
        "/catalog/templates/save",
        {"name": "Hero", "anim_type_ids": [kinds["idle"], kinds["walk"], kinds["attack"]]},
    )
    for name, directions in (("Fox Girl", 8), ("Moss Imp", 4), ("Old Tinker", 2), ("Stag King", 1)):
        post_json(
            workbench.base,
            "/catalog/characters/save",
            {
                "name": name,
                "role": "other",
                "directions": directions,
                "template_id": template["id"],
            },
        )
    open_catalog(workbench, page)

    rows = page.locator(".cat-r[role=row]:not(.head)")
    expect(rows).to_have_count(4)
    heights = {round(rows.nth(i).bounding_box()["height"]) for i in range(4)}
    cells = page.locator(".cat-cell")
    cell_heights = {round(cells.nth(i).bounding_box()["height"]) for i in range(cells.count())}

    assert heights == {68}
    assert cell_heights == {48}


def test_a_character_added_in_the_page_shows_in_the_matrix_and_editing_a_cell_moves_its_percentage(
    workbench, page
):
    kinds = {a["name"]: a["id"] for a in get_json(workbench.base, "/catalog.json")["anim_types"]}
    post_json(
        workbench.base,
        "/catalog/templates/save",
        {"name": "Basic Enemy", "anim_type_ids": [kinds["idle"], kinds["attack"]]},
    )
    open_catalog(workbench, page, "characters")

    page.get_by_label("name", exact=True).fill("Moss Imp")
    pick(page, "role", "enemy")
    page.get_by_role("group", name="directions").get_by_role("button", name="2").click()
    pick(page, "template", "Basic Enemy")
    page.get_by_role("button", name="add", exact=True).click()
    expect(page.locator(".toast", has_text="added Moss Imp")).to_be_visible()
    expect(page.get_by_role("heading", name="Moss Imp")).to_be_visible()

    page.get_by_role("tab", name=re.compile(r"^coverage")).click()
    row = page.locator(".cat-r[role=row]").filter(has_text="Moss Imp")
    expect(row.locator(".cat-pct")).to_contain_text("0 / 4")
    expect(
        row.get_by_role("button", name="Moss Imp idle: missing, 0 of 2 approved")
    ).to_be_visible()

    row.get_by_role("button", name=re.compile("Moss Imp idle")).click()
    drawer = page.get_by_role("dialog", name="Moss Imp idle")
    expect(drawer).to_be_visible()
    pick(page, "status", "approved")
    drawer.get_by_role("button", name=re.compile(r"^save")).click()

    expect(drawer).to_have_count(0)
    expect(row.locator(".cat-pct")).to_contain_text("2 / 4")
    expect(
        row.get_by_role("button", name="Moss Imp idle: approved, 2 of 2 approved")
    ).to_be_visible()


def test_one_direction_of_a_cell_can_be_set_by_itself_and_the_cell_shows_the_lowest(
    workbench, page
):
    goblin, kinds = enemy(workbench, directions=2)
    open_catalog(workbench, page)

    page.get_by_role("button", name=re.compile("Moss Imp idle")).click()
    drawer = page.get_by_role("dialog", name="Moss Imp idle")
    drawer.get_by_role("button", name="none", exact=True).click()
    drawer.get_by_role("button", name=re.compile("^left")).click()
    pick(page, "status", "approved")
    drawer.get_by_role("button", name="save", exact=True).click()

    expect(drawer).to_have_count(0)
    cell = page.get_by_role("button", name=re.compile("Moss Imp idle"))
    expect(cell).to_have_attribute("aria-label", "Moss Imp idle: missing, 1 of 2 approved")
    saved = [
        a
        for a in get_json(workbench.base, "/catalog.json")["animations"]
        if a["character_id"] == goblin
    ]
    assert [(a["direction"], a["status"]) for a in saved] == [("left", "approved")]


def test_directions_changed_together_keep_what_each_has_of_its_own(workbench, page):
    from PIL import Image

    from e2e.catalog.test_catalog_sheets import built

    goblin, kinds = built(workbench, directions=2)
    # Every stage of the left one's frame set is reached; the right one has no frame set.
    for folder in ("picked", "cutouts"):
        made = workbench.project / "out" / folder / "deer-walk"
        made.mkdir(parents=True, exist_ok=True)
        Image.new("RGBA", (8, 8), (200, 80, 40, 255)).save(made / "frame_001.png")
    slot = {"character_id": goblin, "anim_type_id": kinds["idle"]}
    for own in (
        {"directions": ["left"], "status": "in_progress", "frames": 6},
        {"directions": ["right"], "status": "planned", "frames": 4, "source": None},
    ):
        assert post_json(workbench.base, "/catalog/animations/save", {**slot, **own})[0] == 200

    def saved():
        rows = get_json(workbench.base, "/catalog.json")["animations"]
        return {
            a["direction"]: (
                a["status"],
                a["frames"],
                a["source"] and a["source"]["ref"],
                a["notes"],
            )
            for a in rows
            if a["character_id"] == goblin and a["anim_type_id"] == kinds["idle"]
        }

    open_catalog(workbench, page)
    page.get_by_role("button", name=re.compile("Moss Imp idle")).click()
    drawer = page.get_by_role("dialog", name="Moss Imp idle")
    status = drawer.get_by_role("combobox", name="status", exact=True)
    expect(status).to_contain_text("mixed")
    expect(drawer.get_by_role("textbox", name="frames", exact=True)).to_have_value("")
    # The form follows the directions picked.
    drawer.get_by_role("button", name=re.compile("^right")).click()
    expect(status).to_contain_text("in progress")
    expect(drawer.get_by_role("textbox", name="frames", exact=True)).to_have_value("6")
    drawer.get_by_role("button", name=re.compile("^right")).click()

    drawer.get_by_role("textbox", name="notes").fill("tail up")
    drawer.get_by_role("button", name="save 2 directions").click()
    expect(drawer).to_have_count(0)
    assert saved() == {
        "left": ("in_progress", 6, "deer-walk", "tail up"),
        "right": ("planned", 4, None, "tail up"),
    }

    page.get_by_role("button", name=re.compile("Moss Imp idle")).click()
    drawer.get_by_role("button", name="mark approved").click()
    expect(drawer).to_have_count(0)
    assert saved() == {
        "left": ("approved", 6, "deer-walk", "tail up"),
        "right": ("approved", 4, None, "tail up"),
    }


def test_removing_a_requirement_in_the_page_keeps_it_visible_as_extra_when_work_exists(
    workbench, page
):
    goblin, kinds = enemy(workbench, directions=1)
    post_json(
        workbench.base,
        "/catalog/animations/save",
        {"character_id": goblin, "anim_type_id": kinds["attack"], "status": "approved"},
    )
    open_catalog(workbench, page, "characters")

    page.get_by_role("button", name="stop requiring attack").click()
    page.get_by_role("tab", name=re.compile(r"^coverage")).click()

    cell = page.get_by_role("button", name=re.compile("Moss Imp attack"))
    expect(cell).to_be_visible()
    expect(page.locator(".cat-r[role=row]").filter(has_text="Moss Imp")).to_contain_text("extra")


def test_the_gap_list_is_ordered_narrowed_and_opens_the_cell_it_names(workbench, page):
    goblin, kinds = enemy(workbench, directions=1)
    post_json(
        workbench.base,
        "/catalog/animations/save",
        {
            "character_id": goblin,
            "anim_type_id": kinds["idle"],
            "status": "planned",
            "priority": "nice",
        },
    )
    open_catalog(workbench, page, "gaps")

    rows = page.locator(".cat-gaps .dt-row")
    expect(rows).to_have_count(2)
    expect(rows.first).to_contain_text("attack")
    expect(rows.last).to_contain_text("idle")

    page.get_by_role("group", name="priority").get_by_role("button", name="nice").click()
    expect(rows).to_have_count(1)
    expect(rows.first).to_contain_text("idle")

    rows.first.click()
    expect(page.get_by_role("dialog", name="Moss Imp idle")).to_be_visible()


def test_the_hand_off_previews_the_markdown_and_downloads_it(workbench, page):
    enemy(workbench, directions=2)
    open_catalog(workbench, page, "gaps")

    page.get_by_role("button", name="hand-off…").click()
    dialog = page.get_by_role("dialog", name="hand-off")
    preview = dialog.get_by_label("preview")
    expect(preview).to_contain_text("## Moss Imp (enemy, 2 directions)")
    expect(preview).to_contain_text("| attack | all 2 | missing | must |")

    formats = dialog.get_by_role("radiogroup", name="format")
    formats.get_by_role("radio", name=re.compile("^CSV")).click()
    expect(preview).to_contain_text("kind,owner,detail,asset,direction,status,priority,notes")
    formats.get_by_role("radio", name=re.compile("^Markdown")).click()
    with page.expect_download() as download:
        dialog.get_by_role("button", name="download .md").click()
    assert download.value.suggested_filename == "hand-off.md"
    expect(dialog).to_have_count(0)


def test_a_layer_preset_applied_to_an_area_fills_its_layers_and_one_can_be_approved(
    workbench, page
):
    """backgrounds is the catalog's frame (TODO canvas 2026-12-19, ok-k4): the areas in the list,
    the chosen one's layers in the table, its form under them; coverage's backgrounds switch is the
    matrix of every area against every layer (ok-k7)."""
    for name in ("Whispering Woods", "Amber Caves"):
        post_json(workbench.base, "/catalog/areas/save", {"name": name, "kind": "biome"})
    open_catalog(workbench, page, "backgrounds")

    expect(page.locator(".cat-detail h2")).to_have_text("Whispering Woods")
    pick(page, "layer preset", "Parallax forest")
    page.locator(".cat-detail").get_by_role("button", name="save", exact=True).click()
    expect(page.locator(".toast", has_text="layers added to Whispering Woods")).to_be_visible()
    layers = page.get_by_role("table", name="layers")
    expect(layers.locator("tbody tr")).to_have_count(5)
    expect(page.locator(".cat-item.on")).to_contain_text("0/5")

    layers.locator("tbody tr").filter(has_text="sky").first.click()
    drawer = page.get_by_role("dialog", name=re.compile("Whispering Woods · sky"))
    pick(page, "status", "approved")
    drawer.get_by_role("button", name="save", exact=True).click()
    expect(page.locator(".cat-item.on")).to_contain_text("1/5")

    page.get_by_role("tab", name=re.compile("^coverage")).click()
    page.get_by_role("group", name="coverage of").get_by_role("button", name="backgrounds").click()
    row = page.locator(".cat-r[role=row]").filter(has_text="Whispering Woods")
    expect(row.locator(".cat-pct")).to_contain_text("1 / 5")
    expect(row.get_by_role("button", name="Whispering Woods sky: approved")).to_be_visible()

    # An area's name opens that area, not the first of the list.
    page.get_by_role("button", name="Amber Caves", exact=True).click()
    expect(page.locator(".cat-detail h2")).to_have_text("Amber Caves")


def test_an_asset_is_added_under_a_type_and_given_an_animation(workbench, page):
    open_catalog(workbench, page, "assets")

    page.get_by_role("button", name="Prop", exact=False).first.click()
    page.get_by_role("button", name=re.compile(r"^\+?\s*asset$")).first.click()
    drawer = page.get_by_role("dialog", name="New asset")
    drawer.get_by_label("name", exact=True).fill("Lantern")
    drawer.get_by_role("button", name="add", exact=True).click()

    drawer = page.get_by_role("dialog", name="Lantern")
    expect(drawer).to_be_visible()
    pick(page, "add an animation", "idle")
    cell = page.get_by_role("dialog", name="Lantern idle")
    pick(page, "status", "in progress")
    cell.get_by_role("button", name="save", exact=True).click()

    page.keyboard.press("Escape")
    expect(
        page.get_by_role("table", name="assets").locator("tbody tr").filter(has_text="Lantern")
    ).to_contain_text("0 of 1 approved")
    assets = get_json(workbench.base, "/catalog.json")
    assert [a["name"] for a in assets["assets"]] == ["Lantern"]
    assert [(a["status"], a["direction"]) for a in assets["animations"]] == [("in_progress", "")]


def test_an_asset_filed_under_weapon_is_an_item_a_character_can_be_given(workbench, page):
    goblin, _kinds = enemy(workbench, directions=1)
    open_catalog(workbench, page, "assets")

    page.locator(".cat-item").filter(has_text="Weapon").click()
    page.get_by_role("button", name=re.compile(r"^\+?\s*asset$")).first.click()
    drawer = page.get_by_role("dialog", name="New asset")
    drawer.get_by_label("name", exact=True).fill("Oak staff")
    pick(drawer, "asset type", "no type")
    expect(drawer.get_by_role("combobox", name="held in / worn on")).to_have_count(0)
    pick(drawer, "asset type", "Sprite › Item › Weapon")
    pick(drawer, "held in / worn on", "main hand")
    drawer.get_by_role("button", name="add", exact=True).click()

    drawer = page.get_by_role("dialog", name="Oak staff")
    drawer.get_by_role("button", name="give it to…").click()
    page.get_by_role("menuitem", name="Moss Imp").click()
    expect(page.locator(".toast", has_text="gave Oak staff")).to_be_visible()
    expect(drawer.locator(".cat-chips").get_by_text("Moss Imp")).to_be_visible()

    catalog = get_json(workbench.base, "/catalog.json")
    [staff] = catalog["assets"]
    [holder] = [c for c in catalog["characters"] if c["id"] == goblin]
    assert [held["asset_id"] for held in holder["items"]] == [staff["id"]]


def setup_rows(page, table):
    """The rows of one of setup's tables (TODO canvas 2026-12-19, ok-k6)."""
    return page.get_by_role("table", name=table).locator("tbody tr.dt-row")


def test_setup_adds_an_animation_type_and_a_template_the_characters_tab_can_use(workbench, page):
    open_catalog(workbench, page, "setup")

    page.get_by_role("button", name="animation type", exact=True).click()
    page.get_by_label("name", exact=True).fill("block")
    page.get_by_role("button", name="add", exact=True).click()
    expect(setup_rows(page, "animation types").filter(has_text="block")).to_be_visible()

    # setup is a list of its lists; the chosen one fills the detail (ok-k6).
    page.get_by_role("group", name="setup").get_by_role(
        "button", name=re.compile("^requirement templates")
    ).click()
    page.get_by_role("button", name="template", exact=True).click()
    page.get_by_label("name", exact=True).fill("Shielded")
    page.get_by_role("button", name="block", exact=True).click()
    page.get_by_role("button", name="add", exact=True).click()

    expect(setup_rows(page, "requirement templates").filter(has_text="Shielded")).to_contain_text(
        "block"
    )
    data = get_json(workbench.base, "/catalog.json")
    assert [t["name"] for t in data["templates"]] == ["Shielded"]
    assert "block" in [a["name"] for a in data["anim_types"]]


def test_a_setup_row_is_edited_in_place_and_moved_and_removed_from_its_menu(workbench, page):
    open_catalog(workbench, page, "setup")
    page.get_by_role("button", name="animation type", exact=True).click()
    page.get_by_label("name", exact=True).fill("block")
    page.get_by_role("button", name="add", exact=True).click()
    rows = setup_rows(page, "animation types")
    expect(rows.filter(has_text="block")).to_be_visible()

    # a click on the row opens it in the row, with its own save (ok-a2)
    rows.filter(has_text="block").locator("td").first.click()
    page.get_by_label("fps", exact=True).fill("15")
    page.get_by_role("button", name="save", exact=True).click()
    expect(rows.filter(has_text="block")).to_contain_text("15")

    # moving and removing sit behind the row's ⋯
    rows.filter(has_text="block").get_by_role("button", name="more").click()
    page.get_by_role("menuitem", name="move up").click()
    # The reorder is written after the click returns: wait for it.
    page_until(
        page,
        lambda: (
            [a["name"] for a in get_json(workbench.base, "/catalog.json")["anim_types"]][-2]
            == "block"
        ),
    )
    rows.filter(has_text="block").get_by_role("button", name="more").click()
    page.get_by_role("menuitem", name="remove…").click()
    page.get_by_role("alertdialog").get_by_role("button", name="remove animation type").click()
    expect(rows.filter(has_text="block")).to_have_count(0)
    assert "block" not in [
        a["name"] for a in get_json(workbench.base, "/catalog.json")["anim_types"]
    ]


def test_an_auto_tag_rule_is_added_in_setup_and_run_on_what_the_library_already_holds(
    workbench, page
):
    from conftest import render

    images = render(workbench, count=2)
    post_json(workbench.base, "/assets/state", {"ids": [images[0]["id"]], "state": "kept"})
    open_catalog(workbench, page, "setup")
    page.get_by_role("group", name="setup").get_by_role(
        "button", name=re.compile("^auto-tag rules")
    ).click()

    page.get_by_role("button", name="rule", exact=True).click()
    page.get_by_label("rule value").fill("sprite")
    page.get_by_label("rule tag").fill("sprites")
    page.get_by_role("button", name="add", exact=True).click()
    expect(
        setup_rows(page, "auto-tag rules").filter(has_text="prompt contains sprite")
    ).to_contain_text("sprites")

    page.get_by_role("button", name="run on kept assets").click()
    expect(page.locator(".hint[role=status]")).to_contain_text("1 of 1 kept asset gained a tag")
    assert get_json(workbench.base, "/library.json")["entries"][0]["tags"] == ["sprites"]


def test_a_link_to_a_frame_set_that_is_gone_is_shown_as_missing_in_the_drawer(workbench, page):
    goblin, kinds = enemy(workbench, directions=1)
    post_json(
        workbench.base,
        "/catalog/animations/save",
        {
            "character_id": goblin,
            "anim_type_id": kinds["idle"],
            "status": "needs_review",
            "source": {"kind": "frameset", "ref": "goblin-idle", "project": str(workbench.project)},
        },
    )
    open_catalog(workbench, page)

    page.get_by_role("button", name=re.compile("Moss Imp idle")).click()

    expect(page.get_by_role("dialog", name="Moss Imp idle")).to_contain_text(
        "goblin-idle · project (missing)"
    )


def test_a_linked_frame_set_shows_its_stages_in_the_cell_and_the_drawer_and_names_the_next_step(
    workbench, page
):
    import json

    from PIL import Image

    folder = workbench.project / "frames" / "goblin-idle"
    folder.mkdir(parents=True)
    Image.new("RGBA", (8, 8), (200, 80, 40, 255)).save(folder / "frame_001.png")
    # Entries are the manifest's own shape: "open in the editor →" ends on a page that asks
    # /build/frames/newer, which reads each entry's render_id.
    entry = {"file": "frame_001.png", "render_id": None}
    (folder / "frameset.json").write_text(json.dumps({"frames": [entry]}), encoding="utf-8")
    picked = workbench.project / "out" / "picked" / "goblin-idle"
    picked.mkdir(parents=True)
    Image.new("RGBA", (8, 8), (200, 80, 40, 255)).save(picked / "frame_001.png")
    goblin, kinds = enemy(workbench, directions=1)
    post_json(
        workbench.base,
        "/catalog/animations/save",
        {
            "character_id": goblin,
            "anim_type_id": kinds["idle"],
            "status": "in_progress",
            "source": {"kind": "frameset", "ref": "goblin-idle", "project": str(workbench.project)},
        },
    )
    open_catalog(workbench, page)

    pips = page.get_by_role("button", name=re.compile("Moss Imp idle")).get_by_role("img")
    expect(pips).to_have_attribute("title", "reached: frames, picked · next: cutout")
    # An unlinked cell has marks too, switched off, so the cells stay the same size.
    expect(
        page.get_by_role("button", name=re.compile("Moss Imp attack")).get_by_role("img")
    ).to_have_attribute("title", "no frame set linked")

    page.get_by_role("button", name=re.compile("Moss Imp idle")).click()
    drawer = page.get_by_role("dialog", name="Moss Imp idle")
    expect(drawer.locator(".cat-stage.done")).to_have_text(["frames", "picked"])
    expect(drawer.locator(".cat-stage.next")).to_have_text("cutout")
    expect(drawer.get_by_role("button", name="open in the editor →")).to_be_visible()
    expect(drawer.get_by_role("button", name="mark approved")).to_have_count(
        0
    )  # not every stage is done

    drawer.get_by_role("button", name="open in the editor →").click()
    expect(page.locator(".places .place-edit")).to_have_attribute("aria-current", "page")
    expect(page).to_have_url(re.compile(r"/edit/edit$"))


def test_the_catalog_is_a_file_in_the_games_folder_and_comes_back_after_a_reload(workbench, page):
    enemy(workbench)
    open_catalog(workbench, page)
    expect(page.locator(".cat-r[role=row]").filter(has_text="Moss Imp")).to_be_visible()

    page.reload()

    expect(page.locator(".cat-r[role=row]").filter(has_text="Moss Imp")).to_be_visible()
    assert (workbench.project / ".asset-workbench" / "catalog.sqlite3").is_file()
