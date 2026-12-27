"""A character's variations, made and exported (variations canvas 2026-11-17, N1 + N2).

catalog › make › describe it… opens a bar docked at the catalog's foot that takes one sentence (dialog review
2026-12-17); its *other ways…* opens the variant dialog aimed at a new variation: from her picture
it makes the variation (owning the types ticked) and puts the edit on the line, and the server
gives it the first picture as the render lands; from a picture already kept nothing is rendered.
The export dialog folders each variation under the base, and copies what one follows when asked.
The fake ComfyUI answers every render."""

from __future__ import annotations

import json
import re

from conftest import get_json, post_json
from make.test_source_images import _edit_pipeline
from playwright.sync_api import expect

from e2e.catalog.test_catalog_page import enemy, open_catalog
from e2e.catalog.test_catalog_portrait import library_of_three, open_characters
from e2e.conftest import eventually, import_set, render_options
from e2e.export.test_game_export import link, steady


def _imp_with_portrait(workbench, entry):
    character, kinds = enemy(workbench, directions=1)
    post_json(
        workbench.base,
        "/catalog/characters/save",
        {"id": character, "portrait": {"kind": "library", "ref": entry["id"]}},
    )
    return character, kinds


def _variation_bar(page):
    page.get_by_role("button", name="make a variation").click()
    page.get_by_role("menuitem", name=re.compile("^describe it…")).click()
    return page.get_by_role("group", name="a new variation")


def _new_variation(page):
    _variation_bar(page).get_by_role("button", name="other ways…").click()
    return page.get_by_role("dialog", name="a new variation · Moss Imp")


def _variations(workbench, base):
    characters = get_json(workbench.base, "/catalog.json")["characters"]
    return [c for c in characters if c["variant_of"] == base]


def test_a_variation_from_her_picture_is_made_owning_what_was_ticked_and_gets_the_render(
    workbench, page, tmp_path
):
    entries = library_of_three(workbench)
    _edit_pipeline(workbench, tmp_path)
    base, kinds = _imp_with_portrait(workbench, entries[0])
    open_characters(workbench, page)
    dialog = _new_variation(page)

    # Her picture is picture 1; her own prompt is in the box to change; a preset names it.
    start = dialog.get_by_role("group", name="start from")
    expect(start.get_by_role("button", name="her picture")).to_have_attribute(
        "aria-pressed", "true"
    )
    box = dialog.get_by_label(re.compile("^prompt · the words that made it"))
    expect(box).to_have_value(re.compile("a sprite variation"))
    dialog.get_by_role("button", name="fire form").click()
    expect(dialog.get_by_label("name", exact=True)).to_have_value("Fire form")
    expect(box).to_have_value(re.compile("fire spirit"))
    own = dialog.get_by_role("group", name="its own from the start")
    expect(own.get_by_role("button")).to_have_count(2)
    own.get_by_role("button", name="idle").click()
    render_options(dialog).get_by_role("group", name="seeds").get_by_role(
        "button", name="1", exact=True
    ).click()

    # A tool (approved 2026-12-19, D24): start from heads the left, name and prompt lead the column.
    expect(dialog).to_have_class(re.compile(r"\btool\b"))
    expect(dialog.locator(".two-pane-main .pane-bar")).to_contain_text("start from")
    side = dialog.locator(".two-pane-side")
    expect(side.get_by_label("name", exact=True)).to_be_visible()
    expect(side).to_contain_text("another person (a sister, a rival) is a character of their own")
    expect(dialog.locator(".dialog-footer")).to_contain_text(
        "the first becomes the variation's picture; all wait in assets"
    )
    dialog.get_by_role("button", name="render 1", exact=True).click()
    expect(dialog).to_have_count(0)
    toast = page.locator(".toast", has_text="rendering 1 picture of the variation")
    expect(toast.get_by_role("button", name="see the pictures…")).to_be_visible()

    (made,) = _variations(workbench, base)
    assert made["name"] == "Fire form"
    rows = get_json(workbench.base, "/catalog.json")["animations"]
    assert [r["anim_type_id"] for r in rows if r["character_id"] == made["id"]] == [kinds["idle"]]
    # The server gives the first picture to the variation as the render lands.
    eventually(lambda: _variations(workbench, base)[0]["portrait"] is not None, seconds=20)
    (made,) = _variations(workbench, base)
    assert made["portrait"]["kind"] == "library"
    assert [r["ref"] for r in made["references"]] == [made["portrait"]["ref"]]


def test_a_closed_dialog_keeps_the_variations_name_words_and_types_until_it_is_made(
    workbench, page, tmp_path
):
    entries = library_of_three(workbench)
    _edit_pipeline(workbench, tmp_path)
    base, _ = _imp_with_portrait(workbench, entries[0])
    open_characters(workbench, page)
    dialog = _new_variation(page)
    box = dialog.get_by_label(re.compile("^prompt · the words that made it"))
    expect(box).to_have_value(re.compile("a sprite variation"))
    box.fill("the same imp, made of frost")
    name = dialog.get_by_label("name", exact=True)
    name.fill("Frost form")
    own = dialog.get_by_role("group", name="its own from the start")
    own.get_by_role("button", name="idle").click()
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)

    dialog = _new_variation(page)
    expect(name).to_have_value("Frost form")
    expect(box).to_have_value("the same imp, made of frost")
    expect(own.get_by_role("button", name="idle")).to_have_attribute("aria-pressed", "true")
    dialog.get_by_role("button", name=re.compile(r"^render \d+$")).click()
    expect(dialog).to_have_count(0)
    eventually(lambda: [c["name"] for c in _variations(workbench, base)] == ["Frost form"])


def test_a_variation_from_items_shows_her_and_the_item_with_the_nodes_they_go_into(
    workbench, page, tmp_path
):
    """D24 from items (Q19): the stage's pictures carry their node names, as the board shows."""
    entries = library_of_three(workbench)
    _edit_pipeline(workbench, tmp_path)
    _imp_with_portrait(workbench, entries[0])
    hand = {s["name"]: s["id"] for s in get_json(workbench.base, "/catalog.json")["item_slots"]}
    post_json(
        workbench.base,
        "/catalog/assets/save",
        {
            "name": "Lantern",
            "slot_id": hand["main hand"],
            "source": {"kind": "library", "ref": entries[1]["id"]},
        },
    )
    open_characters(workbench, page)
    dialog = _new_variation(page)
    dialog.get_by_role("group", name="start from").get_by_role("button", name="items").click()

    figures = dialog.locator(".two-pane-main figure.fedit-fig")
    expect(figures).to_have_count(2)
    expect(figures.nth(0).locator("figcaption")).to_contain_text("picture 1 · her picture")
    expect(figures.nth(0).locator("figcaption .mono")).to_have_text(re.compile(r" · 20$"))
    expect(figures.nth(1).locator("figcaption")).to_contain_text("picture 2 · the item, Lantern")
    expect(figures.nth(1).locator("figcaption .mono")).to_have_text(re.compile(r" · 21$"))


def test_a_variation_in_one_sentence_is_named_from_it_chosen_and_gets_the_render(
    workbench, page, tmp_path
):
    entries = library_of_three(workbench)
    _edit_pipeline(workbench, tmp_path)
    base, _ = _imp_with_portrait(workbench, entries[0])
    open_characters(workbench, page)
    bar = _variation_bar(page)

    words = bar.get_by_role("textbox", name="Moss Imp, but…")
    expect(words).to_be_focused()
    go = bar.get_by_role("button", name=re.compile(r"^render \d+$"))
    expect(go).to_be_disabled()
    words.fill("made of embers, glowing cracks")
    go.click()

    expect(bar).to_have_count(0)
    expect(page.locator(".toast", has_text="of the variation")).to_be_visible()
    (made,) = _variations(workbench, base)
    assert made["name"] == "Made of embers"
    # It owns nothing from the start, and it is the one shown now.
    rows = get_json(workbench.base, "/catalog.json")["animations"]
    assert [r for r in rows if r["character_id"] == made["id"]] == []
    expect(page.locator(".cat-form h2")).to_have_text("Moss Imp · Made of embers")
    eventually(lambda: _variations(workbench, base)[0]["portrait"] is not None, seconds=20)


def test_the_variation_bar_of_a_base_with_no_picture_offers_the_other_ways(workbench, page):
    enemy(workbench, directions=1)
    open_characters(workbench, page)
    bar = _variation_bar(page)

    expect(bar).to_contain_text("Moss Imp has no picture yet")
    expect(bar.get_by_role("textbox")).to_have_count(0)
    bar.get_by_role("button", name="other ways…").click()
    expect(page.get_by_role("dialog", name="a new variation · Moss Imp")).to_be_visible()
    expect(bar).to_have_count(0)


def test_a_variation_from_a_picture_i_have_renders_nothing(workbench, page):
    entries = library_of_three(workbench)
    base, _ = _imp_with_portrait(workbench, entries[0])
    open_characters(workbench, page)
    dialog = _new_variation(page)

    dialog.get_by_role("group", name="start from").get_by_role(
        "button", name="a picture I have"
    ).click()
    expect(
        dialog.get_by_text("the picture becomes its portrait; nothing is rendered")
    ).to_be_visible()
    go = dialog.get_by_role("button", name="make the variation")
    expect(go).to_be_disabled()  # no name yet
    dialog.get_by_label("name", exact=True).fill("Court robe")
    dialog.get_by_role("button", name=re.compile("choose a portrait…$")).click()
    picker = page.get_by_role("dialog", name="choose a file to link")
    picker.locator(".ptile").nth(1).locator(".ptile-pick").click()
    picker.get_by_role("button", name="use as portrait").click()
    go.click()

    expect(dialog).to_have_count(0)
    expect(page.locator(".toast", has_text="made the variation Court robe")).to_be_visible()
    (made,) = _variations(workbench, base)
    assert made["name"] == "Court robe"
    assert made["portrait"]["kind"] == "library"
    assert made["portrait"]["ref"] != entries[0]["id"]


def test_the_export_folders_each_variation_and_copies_what_one_follows_when_asked(
    workbench, page, tmp_path
):
    entries = library_of_three(workbench)
    import_set(workbench, tmp_path, steady, count=4, name="idle-set")
    import_set(workbench, tmp_path, steady, count=4, name="fire-set")
    base, kinds = enemy(workbench, directions=1)
    post_json(workbench.base, "/catalog/characters/save", {"id": base, "standing_height": 64})
    portrait = {"kind": "library", "ref": entries[0]["id"]}
    for name, picture in (("Fire form", portrait), ("Ash form", None)):
        post_json(
            workbench.base,
            "/catalog/characters/variation",
            {"base_id": base, "name": name, "portrait": picture},
        )
    fire = next(c["id"] for c in _variations(workbench, base) if c["name"] == "Fire form")
    link(workbench, base, kinds["idle"], "idle-set")
    link(workbench, fire, kinds["idle"], "fire-set")
    game = tmp_path / "knight-quest"
    game.mkdir()

    open_catalog(workbench, page, "coverage")
    page.get_by_role("button", name="export").click()
    page.get_by_role("menuitem", name=re.compile("^game assets")).click()
    dialog = page.get_by_role("dialog", name="export game assets")
    dialog.get_by_role("button", name=re.compile("^more")).click()  # the id pattern and variations
    expect(dialog.get_by_text("{character} {variation} {animation} {direction}")).to_be_visible()

    # Each its own folder: the base's sheet names who follows it; the fire form's own shows its face.
    rows = dialog.locator(".game-table tbody tr")
    expect(rows).to_have_count(2)
    own = rows.filter(has_text="moss_imp/fire_form/idle")
    expect(own.locator(".av img")).to_have_count(1)
    expect(rows.filter(has_text="moss_imp/base/idle")).to_contain_text("followed by Ash form")

    # Ticked, what the ash form follows is written again under its folder, as the base's copy.
    write = dialog.get_by_label("write what one follows from the base too")
    write.check()
    expect(rows).to_have_count(3)
    expect(rows.filter(has_text="moss_imp/ash_form/idle")).to_contain_text("the base's, copied")
    variations = dialog.get_by_role("group", name="variations")
    variations.get_by_role("button", name="the base only").click()
    expect(rows).to_have_count(1)
    expect(write).to_be_disabled()
    variations.get_by_role("button", name="each its own folder").click()
    expect(rows).to_have_count(3)

    dialog.get_by_title("type or paste a path").fill(str(game))
    with page.expect_response("**/catalog/export/game") as answer:
        dialog.get_by_role("button", name="export 3 sheets").click()
    assert answer.value.status == 200, answer.value.text()
    manifest = json.loads((game / "assets.json").read_text(encoding="utf-8"))
    assert set(manifest["moss_imp"]["variations"]) == {"fire_form", "ash_form"}
    assert (game / "moss_imp" / "ash_form" / "idle.png").stat().st_size > 0


def test_the_bars_sentence_stays_when_it_is_closed_and_is_in_the_dialog_too(
    workbench, page, tmp_path
):
    entries = library_of_three(workbench)
    _edit_pipeline(workbench, tmp_path)
    _imp_with_portrait(workbench, entries[0])
    open_characters(workbench, page)
    bar = _variation_bar(page)
    words = bar.get_by_role("textbox", name="Moss Imp, but…")
    words.fill("made of embers")
    page.keyboard.press("Escape")
    expect(bar).to_have_count(0)

    dialog = _new_variation(page)
    expect(dialog.get_by_label(re.compile("^prompt · the words that made it"))).to_have_value(
        "made of embers"
    )
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)
    _variation_bar(page)
    expect(words).to_have_value("made of embers")
