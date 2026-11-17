"""A character's variations and items (docs/spec/catalog.md, Variations and items): the game's
slots, what a character holds, what a variation owns, follows or does not need, the family it
shares, its routes, the migration that turned looks into variations, its export names and
``give_item``."""

from __future__ import annotations

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from conftest import PerCall, get_json, post_json

from asset_workbench.catalog import coverage, family, seed
from asset_workbench.catalog.db import MIGRATIONS, open_engine
from asset_workbench.catalog.repository import CatalogRepository
from asset_workbench.features.catalog.catalog_service import CatalogService
from asset_workbench.features.catalog.exports import game
from asset_workbench.services.catalog_database import CatalogDatabase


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
    assert "looks" not in data


def test_the_first_write_keeps_the_seeded_slot_ids_the_empty_read_showed(catalog):
    before = catalog.snapshot()["item_slots"]

    catalog.save_area({"name": "Woods"})

    assert catalog.snapshot()["item_slots"] == before


# ---- the migration ------------------------------------------------------------------------


def _config(connection):
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    config.attributes["connection"] = connection
    return config


LOOK_ROWS = (
    "INSERT INTO characters (id, name, description, role, directions, template_id, artist,"
    " license, notes, created, updated) VALUES ('c1', 'Fox', '', 'player', 2, NULL, '', '', '',"
    " 'x', 'x')",
    "INSERT INTO character_looks (id, character_id, name, slug, is_default, picture_kind,"
    " picture_ref, note, position, created, updated) VALUES ('k1', 'c1', 'with the staff',"
    " 'staff', 0, 'library', 'e1', 'a staff', 0, 'x', 'x')",
    "INSERT INTO assets (id, name, status, priority, artist, license, notes, created, updated)"
    " VALUES ('s1', 'Staff', 'missing', 'must', '', '', '', 'x', 'x')",
    "INSERT INTO look_slots (look_id, slot_id, asset_id, how, layer)"
    " SELECT 'k1', id, 's1', 'drawn_in', 'front' FROM item_slots WHERE name = 'main hand'",
    "INSERT INTO animations (id, character_id, anim_type_id, direction, status, priority, notes,"
    " created, updated) VALUES ('a1', 'c1', '{idle}', 'left', 'approved', 'must', '', 'x', 'x')",
    "INSERT INTO animations (id, look_id, anim_type_id, direction, status, priority, notes,"
    " created, updated) VALUES ('a2', 'k1', '{idle}', 'left', 'planned', 'must', '', 'x', 'x')",
    "INSERT INTO scenes (id, character_id, name, status, priority, notes, created, updated)"
    " VALUES ('sc', 'c1', 'swing', 'planned', 'must', '', 'x', 'x')",
    "INSERT INTO scene_layers (id, scene_id, position, animation_id, label)"
    " VALUES ('l1', 'sc', 0, 'a1', '')",
)


def test_the_migration_makes_each_look_a_variation_and_goes_back(tmp_path):
    engine = open_engine(tmp_path / "c.sqlite3")
    idle = seed.anim_types()[0]["id"]
    try:
        with engine.begin() as connection:
            command.upgrade(_config(connection), "0027")
            for sql in LOOK_ROWS:
                connection.execute(sa.text(sql.replace("{idle}", idle)))
        with engine.begin() as connection:
            command.upgrade(_config(connection), "head")
        with engine.connect() as connection:
            run = connection.execute
            made = run(
                sa.text(
                    "SELECT id, name, variant_of, role, directions, portrait_ref, notes"
                    " FROM characters WHERE variant_of = 'c1'"
                )
            ).one()
            assert tuple(made)[1:] == ("with the staff", "c1", "player", 2, "e1", "a staff")
            held = run(sa.text("SELECT character_id, asset_id, how FROM character_items")).one()
            assert tuple(held) == (made.id, "s1", "drawn_in")
            owner = run(sa.text("SELECT character_id FROM animations WHERE id = 'a2'")).scalar()
            assert owner == made.id
            layer = "SELECT animation_id FROM scene_layers WHERE id = 'l1'"
            assert run(sa.text(layer)).scalar() == "a1"
            names = sa.inspect(connection).get_table_names()
            assert "character_looks" not in names and "look_slots" not in names
            columns = {c["name"] for c in sa.inspect(connection).get_columns("animations")}
            assert "look_id" not in columns
        with engine.begin() as connection:
            command.downgrade(_config(connection), "0026")
        with engine.connect() as connection:
            assert connection.execute(sa.text(layer)).scalar() == "a1"
            names = sa.inspect(connection).get_table_names()
            assert "character_items" not in names and "item_slots" not in names
    finally:
        engine.dispose()


def test_a_dump_from_before_variations_restores_its_looks_as_variations(catalog):
    character, items, types = fox(catalog)
    dump = catalog.dump()
    tables = dump["tables"]
    tables["character_looks"] = [
        {"id": "k1", "character_id": character, "name": "with the staff", "note": "staff"}
    ]
    slot = slots_by_name(catalog)["main hand"]
    tables["look_slots"] = [
        {"look_id": "k1", "slot_id": slot, "asset_id": items["Frost staff"], "how": "attached"}
    ]
    tables["animations"] = [
        {"id": "a9", "character_id": None, "asset_id": None, "look_id": "k1", "direction": ""}
        | {"anim_type_id": types["walk"], "status": "planned", "priority": "must", "notes": ""}
        | {"created": "x", "updated": "x"}
    ]

    catalog.restore(dump, overwrite=True)

    data = catalog.snapshot()
    (variation,) = [c for c in data["characters"] if c["variant_of"] == character]
    assert variation["name"] == "with the staff" and variation["notes"] == "staff"
    assert [i["asset_id"] for i in variation["items"]] == [items["Frost staff"]]
    assert data["animations"][0]["character_id"] == variation["id"]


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


# ---- export names ---------------------------------------------------------------------------


def _family_snapshot():
    """Fox (idle, walk; walk approved) with Ice (its own walk, idle followed) and Ash (idle not
    needed), and Moth with no variations."""
    character = {"template_id": "t", "extras": {}, "variation_label": None, "portrait": None}
    return {
        "templates": [{"id": "t", "anim_type_ids": ["idle", "walk"]}],
        "characters": [
            {**character, "id": "c1", "name": "Snow Fox", "variant_of": None},
            {**character, "id": "c2", "name": "Ice", "variant_of": "c1"}
            | {"portrait": {"kind": "library", "ref": "e2"}},
            {**character, "id": "c3", "name": "Snow Fox · Ash", "variant_of": "c1"}
            | {"extras": {"idle": "remove"}},
            {**character, "id": "c4", "name": "Moth", "variant_of": None},
        ],
        "animations": [
            {"id": "a1", "character_id": "c1", "anim_type_id": "idle"},
            {"id": "a2", "character_id": "c2", "anim_type_id": "walk"},
            {"id": "a3", "character_id": "c3", "anim_type_id": "idle"},
        ],
    }


def test_a_variation_is_exported_under_the_base_in_a_folder_of_its_own():
    kin = game.families(_family_snapshot())
    opts = {"pattern": game.DEFAULT_PATTERN, "engine": "plain"}
    walk = {"id": "a1", "direction": "down", "status": "approved"}

    def sheet(who):
        return game._row(walk, {"name": "walk"}, "x", opts, kin[who])["id"]

    assert [sheet(c) for c in ("c1", "c2", "c3", "c4")] == [
        "snow_fox/base/walk_down",
        "snow_fox/ice/walk_down",
        "snow_fox/ash/walk_down",
        "moth/walk_down",
    ]
    assert kin["c2"]["follows"] == ["idle"] and kin["c3"]["not_needed"] == ["idle"]
    assert kin["c1"]["followers"]["idle"] == ["c2"]
    each = {"variations": "each"}
    assert not game._written(kin["c3"], {"anim_type_id": "idle"}, each)
    assert not game._written(kin["c2"], {"anim_type_id": "walk"}, {"variations": "base_only"})
    assert game._following(kin["c1"], {"anim_type_id": "idle"}, each) == ["c2"]


def test_the_manifest_groups_a_family_and_keeps_a_lone_character_as_it_was():
    kin = game.families(_family_snapshot())
    opts = {"pattern": game.DEFAULT_PATTERN, "engine": "plain"}

    def row(animation_id, who, name, **extra):
        made = game._row(
            {"id": animation_id, "direction": "", "status": "approved"},
            {"name": name},
            "x",
            opts,
            kin[who],
        )
        return {**made, "folder": "x", "frames": 4, "cell": [8, 8], **extra}

    followed = [game._variation_node(kin["c2"])]
    manifest = game._manifest(
        {},
        [
            row("a1", "c1", "idle", followed_by=followed),
            row("a2", "c2", "walk"),
            row("a4", "c4", "idle"),
        ],
        {"frame_data": False},
    )

    fox = manifest["snow_fox"]
    assert fox["base"] == "base" and fox["idle"]["default"]["sheet"] == "snow_fox/base/idle.png"
    ice = fox["variations"]["ice"]
    assert ice["portrait"] == "e2"
    assert ice["own"]["walk"]["default"]["sheet"] == "snow_fox/ice/walk.png"
    assert ice["follows"]["idle"]["default"]["sheet"] == "snow_fox/base/idle.png"
    assert manifest["moth"] == {"idle": {"default": manifest["moth"]["idle"]["default"]}}
    assert manifest["moth"]["idle"]["default"]["sheet"] == "moth/idle.png"


# ---- over HTTP --------------------------------------------------------------------------------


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


def test_give_item_puts_an_item_on_a_variation_made_for_it(workbench):
    base = workbench.base
    post_json(base, "/catalog/characters/save", {"name": "Snow Fox"})
    post_json(base, "/catalog/assets/save", {"name": "Cloak"})

    status, body = post_json(
        base,
        "/agent/tools/give_item",
        {"character": "snow fox", "variation": "winter coat", "slot": "shoulders", "item": "Cloak"},
    )

    assert status == 200, body
    assert body["result"]["made"] is True
    assert body["result"]["character"] == "Snow Fox · winter coat"
    assert (body["result"]["how"], body["result"]["layer"]) == ("attached", "behind")
    status, again = post_json(
        base,
        "/agent/tools/give_item",
        {"character": "Snow Fox", "variation": "Winter Coat", "slot": "head", "item": "Cloak"},
    )
    assert status == 200 and again["result"]["made"] is False
    assert again["result"]["character_id"] == body["result"]["character_id"]
    status, missing = post_json(
        base,
        "/agent/tools/give_item",
        {"character": "nobody", "slot": "head", "item": "Cloak"},
    )
    assert status == 404 and missing["code"] == "agent.character.missing"


def test_a_recolour_variation_kept_under_its_old_name_is_answered_by_that_name(catalog):
    from asset_workbench.features.catalog.variations_made import make_variation

    character, _, _ = fox(catalog)
    old = catalog.save_character({"name": "Snow Fox · ice", "variant_of": character})["id"]

    made = make_variation(catalog, character, "ice", "/game", {})

    assert (made["id"], made["name"]) == (old, "Snow Fox · ice")
