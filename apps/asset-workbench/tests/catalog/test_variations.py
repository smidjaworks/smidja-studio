"""A character's variations and items (docs/spec/catalog.md, Variations and items): the game's
slots, what a character holds, what a variation owns, follows or does not need, the family it
shares, its routes, its export names and ``give_item``."""

from __future__ import annotations

import pytest
from conftest import PerCall, get_json, make_set, post_json

from asset_workbench.catalog import coverage, family, seed
from asset_workbench.catalog.repository import CatalogRepository
from asset_workbench.features.catalog.catalog_service import CatalogService
from asset_workbench.services.catalog_database import CatalogDatabase
from asset_workbench.set_rows import SetRows


@pytest.fixture
def catalog(tmp_path):
    service = PerCall(
        CatalogDatabase(tmp_path / "catalog.sqlite3"),
        lambda s: CatalogService(None if s is None else CatalogRepository(s)),
    )
    yield service
    service.close()


def slots_by_name(catalog):
    return {s["name"]: s["id"] for s in catalog.snapshot()["item_slots"]}


def fox(catalog, directions=1):
    """Snow Fox, who requires idle and walk; a staff, a cloak, a circlet and a robe."""
    types = {a["name"]: a["id"] for a in catalog.snapshot()["anim_types"]}
    template = catalog.save_template(
        {"name": "Hero", "anim_type_ids": [types["idle"], types["walk"]]}
    )
    character = catalog.save_character(
        {"name": "Snow Fox", "directions": directions, "template_id": template["id"]}
    )["id"]
    items = {
        name: catalog.save_asset({"name": name})["id"]
        for name in ("Frost staff", "Cloak", "Circlet", "Robe")
    }
    return character, items, types


def character_of(catalog, character_id):
    return next(c for c in catalog.snapshot()["characters"] if c["id"] == character_id)


# ---- the seeded lists ----------------------------------------------------------------------


def test_a_new_catalog_offers_the_slots_and_the_kinds_of_item(catalog):
    data = catalog.snapshot()

    assert [s["name"] for s in data["item_slots"]] == [
        "main hand",
        "off hand",
        "head",
        "shoulders",
        "back",
        "waist",
        "outfit",
    ]
    by_name = {s["name"]: s for s in data["item_slots"]}
    assert (by_name["main hand"]["point"], by_name["main hand"]["layer"]) == ("hand", "front")
    assert by_name["outfit"]["drawn_only"] is True and by_name["outfit"]["point"] is None
    kinds = {t["name"]: t for t in data["asset_types"]}
    assert {kinds[n]["parent_id"] for n in ("Weapon", "Accessory", "Outfit")} == {
        kinds["Item"]["id"]
    }
    # The page knows an item by this id, whatever the type is called.
    assert data["item_type_id"] == kinds["Item"]["id"]
    assert "looks" not in data


def test_the_first_write_keeps_the_seeded_slot_ids_the_empty_read_showed(catalog):
    before = catalog.snapshot()["item_slots"]

    catalog.save_area({"name": "Woods"})

    assert catalog.snapshot()["item_slots"] == before


# ---- making a variation, and what its family shares -----------------------------------------


def test_a_variation_is_made_with_planned_rows_for_what_it_owns(catalog):
    character, _items, types = fox(catalog, directions=2)

    made = catalog.make_variation(
        {"base_id": character, "name": " Fire  form ", "own": [types["walk"]]}
    )

    variation = character_of(catalog, made["id"])
    assert (made["name"], variation["variant_of"]) == ("Fire form", character)
    assert variation["full_name"] == "Snow Fox · Fire form"
    assert (variation["directions"], variation["role"]) == (2, "other")
    rows = [a for a in catalog.snapshot()["animations"] if a["character_id"] == made["id"]]
    assert sorted((a["anim_type_id"], a["direction"], a["status"]) for a in rows) == [
        (types["walk"], "left", "planned"),
        (types["walk"], "right", "planned"),
    ]


def test_a_variation_of_a_variation_and_a_base_with_variations_as_one_are_refused(catalog):
    character, _items, _types = fox(catalog)
    variation = catalog.make_variation({"base_id": character, "name": "Fire form"})["id"]
    other = catalog.save_character({"name": "Moth"})["id"]

    with pytest.raises(ValueError) as of_variation:
        catalog.make_variation({"base_id": variation, "name": "Ash"})
    with pytest.raises(ValueError) as with_variations:
        catalog.save_character({"id": character, "variant_of": other})

    assert of_variation.value.code == "catalog.variation_of_variation"
    assert with_variations.value.code == "catalog.variation_has_variations"


def test_a_name_held_in_its_family_is_refused_in_any_case_with_spaces_folded(catalog):
    character, _items, _types = fox(catalog)
    catalog.make_variation({"base_id": character, "name": "Fire form"})
    moth = catalog.save_character({"name": "Moth"})["id"]
    long = catalog.save_character({"name": "x" * 64 + "a"})["id"]
    for save in (
        lambda: catalog.save_character({"name": " snow  FOX "}),
        lambda: catalog.save_character({"id": moth, "name": "Snow Fox"}),
        lambda: catalog.make_variation({"base_id": character, "name": "fire  FORM"}),
        lambda: catalog.save_character({"name": "FIRE form", "variant_of": character}),
        lambda: catalog.save_character({"name": "x" * 64 + "b"}),
    ):
        with pytest.raises(ValueError) as refused:
            save()
        assert refused.value.code == "catalog.name_taken"

    # Its own name in another case, a variation of another base, a variation named as a base.
    catalog.save_character({"id": character, "name": "snow fox"})
    catalog.save_character({"id": long, "description": "kept"})
    assert catalog.make_variation({"base_id": moth, "name": "Fire form"})["name"] == "Fire form"
    assert catalog.make_variation({"base_id": character, "name": "Moth"})["name"] == "Moth"


def test_the_page_meets_the_same_name_check(workbench):
    status, _ = post_json(workbench.base, "/catalog/characters/save", {"name": "Ember"})
    assert status == 200

    status, answer = post_json(workbench.base, "/catalog/characters/save", {"name": "ember "})

    assert (status, answer["code"]) == (400, "catalog.name_taken"), answer
    assert answer["params"] == {"what": "character", "name": "ember"}


def test_a_family_shares_its_role_directions_and_template(catalog):
    character, _items, _types = fox(catalog)
    variation = catalog.make_variation({"base_id": character, "name": "Fire form"})["id"]
    other = catalog.save_template({"name": "Boss", "anim_type_ids": []})["id"]

    catalog.save_character({"id": character, "role": "boss", "directions": 4})
    catalog.save_character({"id": variation, "role": "npc", "directions": 8})
    catalog.apply_template(variation, other, False)

    base, varied = character_of(catalog, character), character_of(catalog, variation)
    shared = ("role", "directions", "template_id")
    assert [base[k] for k in shared] == [varied[k] for k in shared] == ["boss", 4, other]


def test_a_base_is_labelled_among_its_variations_and_a_name_is_never_prefixed_twice(catalog):
    character, _items, _types = fox(catalog)

    catalog.save_character({"id": character, "variation_label": "  Court   robe "})

    assert character_of(catalog, character)["variation_label"] == "Court robe"
    assert family.full_name("Snow Fox · Ice", "Snow Fox") == "Snow Fox · Ice"
    assert family.full_name("Ice", "Snow Fox") == "Snow Fox · Ice"
    assert family.full_name("Snow Fox", None) == "Snow Fox"


def test_removing_a_base_keeps_its_variations_unlinked(catalog):
    character, _items, _types = fox(catalog)
    variation = catalog.make_variation({"base_id": character, "name": "Fire form"})["id"]

    catalog.remove_character(character)

    assert character_of(catalog, variation)["variant_of"] is None


# ---- items ---------------------------------------------------------------------------------


def test_an_item_takes_its_usual_how_and_side_else_the_slots(catalog):
    character, items, _types = fox(catalog)
    slots = slots_by_name(catalog)
    catalog.save_asset(
        {"id": items["Circlet"], "usually": "drawn_in", "grip": {"x": 0.5, "y": 0.9}}
    )

    catalog.save_character_item(
        {"character_id": character, "slot_id": slots["shoulders"], "asset_id": items["Cloak"]}
    )
    catalog.save_character_item(
        {"character_id": character, "slot_id": slots["head"], "asset_id": items["Circlet"]}
    )

    held = {f["slot_id"]: f for f in character_of(catalog, character)["items"]}
    assert (held[slots["shoulders"]]["how"], held[slots["shoulders"]]["layer"]) == (
        "attached",
        "behind",
    )
    assert held[slots["head"]]["how"] == "drawn_in"
    circlet = next(a for a in catalog.snapshot()["assets"] if a["id"] == items["Circlet"])
    assert circlet["grip"] == {"x": 0.5, "y": 0.9} and circlet["usually"] == "drawn_in"


def test_an_outfit_is_never_attached(catalog):
    character, items, _types = fox(catalog)
    outfit = slots_by_name(catalog)["outfit"]
    body = {"character_id": character, "slot_id": outfit, "asset_id": items["Robe"]}

    with pytest.raises(ValueError) as refused:
        catalog.save_character_item({**body, "how": "attached"})
    catalog.save_character_item(body)

    assert refused.value.code == "catalog.item_drawn_only"
    assert character_of(catalog, character)["items"][0]["how"] == "drawn_in"


def test_one_item_per_slot_none_empties_it_and_a_removed_item_leaves_it(catalog):
    character, items, _types = fox(catalog)
    variation = catalog.make_variation({"base_id": character, "name": "Fire form"})["id"]
    hand = slots_by_name(catalog)["main hand"]

    catalog.save_character_item(
        {"character_id": variation, "slot_id": hand, "asset_id": items["Frost staff"]}
    )
    catalog.save_character_item(
        {"character_id": variation, "slot_id": hand, "asset_id": items["Circlet"]}
    )
    assert [f["asset_id"] for f in character_of(catalog, variation)["items"]] == [items["Circlet"]]
    catalog.save_character_item({"character_id": variation, "slot_id": hand})
    assert character_of(catalog, variation)["items"] == []
    catalog.save_character_item(
        {"character_id": variation, "slot_id": hand, "asset_id": items["Cloak"]}
    )

    catalog.remove_asset(items["Cloak"])

    assert character_of(catalog, variation)["items"] == []


# ---- what a variation owns, follows or does not need ---------------------------------------


def test_a_variation_follows_the_base_owns_what_it_has_rows_of_and_may_not_need_one(catalog):
    character, _items, types = fox(catalog, directions=2)
    catalog.save_animation(
        {
            "character_id": character,
            "anim_type_id": types["idle"],
            "direction": "left",
            "status": "approved",
        }
    )
    variation = catalog.make_variation({"base_id": character, "name": "Fire form"})["id"]

    (row,) = catalog.coverage()["rows"]
    (following,) = row["variations"]
    assert (following["total"], following["follows"], following["own"]) == (0, 2, 0)
    idle = following["cells"][types["idle"]]
    assert idle["follows"] is True and idle["status"] == row["cells"][types["idle"]]["status"]
    assert not [i for i in catalog.gaps()["items"] if i["owner_id"] == variation]

    catalog.save_animation(
        {
            "character_id": variation,
            "anim_type_id": types["walk"],
            "direction": "left",
            "status": "approved",
        }
    )
    catalog.set_requirement(variation, types["idle"], "remove")

    (varied,) = catalog.coverage()["rows"][0]["variations"]
    assert (varied["done"], varied["total"], varied["own"], varied["not_needed"]) == (1, 2, 1, 1)
    assert "follows" not in varied["cells"][types["walk"]]
    assert varied["cells"][types["idle"]]["not_needed"] is True
    owed = [
        i for i in catalog.gaps(f"character:{character}")["items"] if i["owner_id"] == variation
    ]
    assert [(i["kind"], i["direction"]) for i in owed] == [("slot", "right")]
    assert owed[0]["owner"] == "Snow Fox · Fire form" and owed[0]["variation_of"] == character


def test_an_animation_only_the_variation_requires_is_its_own_from_the_start(catalog):
    character, _items, types = fox(catalog)
    variation = catalog.make_variation({"base_id": character, "name": "Fire form"})["id"]

    catalog.set_requirement(variation, types["attack"], "add")

    (varied,) = catalog.coverage()["rows"][0]["variations"]
    assert varied["cells"][types["attack"]]["required"] is True and varied["total"] == 1
    assert [i["what"] for i in catalog.gaps(f"character:{variation}")["items"]] == ["attack"]


def test_the_matrix_of_an_empty_catalog_has_no_rows():
    assert coverage.coverage(seed.empty_catalog())["rows"] == []


# ---- over HTTP --------------------------------------------------------------------------------


def test_a_set_that_is_a_new_variations_portrait_is_the_variations(workbench):
    make_set(workbench.project, "fire")
    rows = SetRows(workbench.project)
    assert rows.made("fire", {"made_how": "render"}) is not None
    _, fox = post_json(workbench.base, "/catalog/characters/save", {"name": "Snow Fox"})

    status, made = post_json(
        workbench.base,
        "/catalog/characters/variation",
        {
            "base_id": fox["id"],
            "name": "Fire form",
            "portrait": {"kind": "frameset", "ref": "fire", "project": str(workbench.project)},
        },
    )

    assert status == 200, made
    assert rows.by_name()["fire"]["character_id"] == made["id"]


def test_variations_and_items_over_http(workbench):
    base = workbench.base
    _, character = post_json(base, "/catalog/characters/save", {"name": "Snow Fox"})
    _, staff = post_json(base, "/catalog/assets/save", {"name": "Frost staff", "slot_id": None})
    status, made = post_json(
        base, "/catalog/characters/variation", {"base_id": character["id"], "name": "Fire form"}
    )
    assert status == 200 and made["variant_of"] == character["id"] and made["own"] == []
    data = get_json(base, "/catalog.json")
    slots = {s["name"]: s["id"] for s in data["item_slots"]}

    status, filled = post_json(
        base,
        "/catalog/characters/items/save",
        {"character_id": made["id"], "slot_id": slots["main hand"], "asset_id": staff["id"]},
    )
    assert status == 200 and filled["filled"]["how"] == "attached"
    status, refused = post_json(
        base,
        "/catalog/characters/items/save",
        {
            "character_id": made["id"],
            "slot_id": slots["outfit"],
            "asset_id": staff["id"],
            "how": "attached",
        },
    )
    assert status == 400 and refused["code"] == "catalog.item_drawn_only"
    status, slot = post_json(base, "/catalog/item-slots/save", {"name": "tail", "point": "tail"})
    assert status == 200 and slot["layer"] == "front"
    assert post_json(base, "/catalog/item-slots/remove", {"id": slot["id"]})[0] == 200
    (row,) = get_json(base, "/catalog/coverage.json")["rows"]
    assert [v["full_name"] for v in row["variations"]] == ["Snow Fox · Fire form"]
    status, refused = post_json(
        base, "/catalog/characters/variation", {"base_id": made["id"], "name": "Ash"}
    )
    assert status == 400 and refused["code"] == "catalog.variation_of_variation"


def test_give_item_puts_an_item_on_a_variation_and_never_makes_one(workbench):
    base = workbench.base
    post_json(base, "/catalog/characters/save", {"name": "Snow Fox"})
    post_json(base, "/catalog/assets/save", {"name": "Cloak"})
    coat = {
        "character": "snow fox",
        "variation": "winter coat",
        "slot": "shoulders",
        "item": "Cloak",
    }

    status, refused = post_json(base, "/agent/tools/give_item", coat)
    assert (status, refused["code"]) == (404, "item.variation_missing"), refused
    assert refused["params"] == {"character": "Snow Fox", "name": "winter coat"}
    assert "add_variation" in refused["message"]
    assert [c["name"] for c in get_json(base, "/catalog.json")["characters"]] == ["Snow Fox"]

    status, made = post_json(
        base, "/agent/tools/add_variation", {"character": "Snow Fox", "name": "winter coat"}
    )
    assert status == 200, made
    status, body = post_json(base, "/agent/tools/give_item", coat)

    assert status == 200, body
    assert "made" not in body["result"]
    assert body["result"]["character"] == "Snow Fox · winter coat"
    assert body["result"]["character_id"] == made["result"]["id"]
    assert (body["result"]["how"], body["result"]["layer"]) == ("attached", "behind")
    status, again = post_json(
        base,
        "/agent/tools/give_item",
        {"character": "Snow Fox", "variation": "Winter Coat", "slot": "head", "item": "Cloak"},
    )
    assert status == 200 and again["result"]["character_id"] == made["result"]["id"]
    status, missing = post_json(
        base,
        "/agent/tools/give_item",
        {"character": "nobody", "slot": "head", "item": "Cloak"},
    )
    assert status == 404 and missing["code"] == "agent.character.missing"


def test_list_characters_reads_back_what_a_variation_owns_and_holds(workbench):
    base = workbench.base
    post_json(base, "/catalog/characters/save", {"name": "Snow Fox", "tags": ["hero"]})
    post_json(base, "/catalog/assets/save", {"name": "Cloak"})
    post_json(
        base,
        "/agent/tools/add_variation",
        {"character": "Snow Fox", "name": "winter coat", "own": ["walk"]},
    )
    post_json(
        base,
        "/agent/tools/give_item",
        {"character": "Snow Fox · winter coat", "slot": "shoulders", "item": "Cloak"},
    )

    status, listed = post_json(base, "/agent/tools/list_characters", {"character": "winter coat"})

    assert status == 200, listed
    [coat] = listed["result"]["characters"]
    assert (coat["variation_of"], coat["own"]) == ("Snow Fox", ["walk"])
    [held] = coat["holds"]
    assert (held["slot"], held["item"], held["how"]) == ("shoulders", "Cloak", "attached")
    assert "owns · walk" in listed["text"] and '"Cloak"' in listed["text"]
    _, every = post_json(base, "/agent/tools/list_characters", {})
    fox = next(c for c in every["result"]["characters"] if c["name"] == "Snow Fox")
    assert fox["tags"] == ["hero"] and "own" not in fox and fox["holds"] == []
    assert coat["variation_of_id"] == fox["id"]


def test_a_recolour_variation_kept_under_its_old_name_is_answered_by_that_name(catalog):
    from asset_workbench.features.catalog.variations_made import make_variation

    character, _, _ = fox(catalog)
    old = catalog.save_character({"name": "Snow Fox · ice", "variant_of": character})["id"]

    made = make_variation(catalog, character, "ice", "/game", {})

    assert (made["id"], made["name"]) == (old, "Snow Fox · ice")
