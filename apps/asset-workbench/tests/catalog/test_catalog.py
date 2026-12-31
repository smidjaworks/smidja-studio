"""The catalog's file, its migrations, and the arithmetic over what it holds.

Each test has its own catalog file in a temporary home, created by the first write, so
what a test sees is what the service did.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from conftest import PerCall, refused
from sqlalchemy import event, func, inspect, text
from sqlmodel import SQLModel, select

from asset_workbench import sqlite_upgrade
from asset_workbench.catalog import coverage, seed
from asset_workbench.catalog.db import (
    MIGRATIONS,
    CatalogUnreadable,
    LibraryEntry,
    open_engine,
    upgrade,
    words,
)
from asset_workbench.catalog.repository import CatalogRepository, library
from asset_workbench.catalog.repository.library_search import order_of
from asset_workbench.exports import handoff
from asset_workbench.features.catalog.catalog_service import CatalogService
from asset_workbench.services.catalog_database import CatalogDatabase


def CatalogHandle(path):
    return PerCall(
        CatalogDatabase(path), lambda s: CatalogService(None if s is None else CatalogRepository(s))
    )


@pytest.fixture
def catalog(tmp_path):
    service = CatalogHandle(tmp_path / "catalog.sqlite3")
    yield service
    service.close()


def types_by_name(catalog):
    return {a["name"]: a["id"] for a in catalog.snapshot()["anim_types"]}


def make_enemy(catalog, directions=4, names=("idle", "walk", "attack")):
    types = types_by_name(catalog)
    template = catalog.save_template(
        {"name": "Basic Enemy", "anim_type_ids": [types[n] for n in names]}
    )
    character = catalog.save_character(
        {
            "name": "Moss Imp",
            "role": "enemy",
            "directions": directions,
            "template_id": template["id"],
        }
    )
    return template["id"], character["id"], types


def slot(catalog, character_id, type_id, direction="", **fields):
    return catalog.save_animation(
        {"character_id": character_id, "anim_type_id": type_id, "direction": direction, **fields}
    )


# ---- the file ------------------------------------------------------------------------


def test_a_catalog_with_no_file_reads_the_seeded_lists_and_makes_none(catalog):
    data = catalog.snapshot()

    assert [a["name"] for a in data["anim_types"]] == [
        "idle",
        "walk",
        "run",
        "jump",
        "attack",
        "hurt",
        "death",
    ]
    assert data["characters"] == [] and data["assets"] == []
    assert catalog.exists() is False


def test_the_first_write_makes_the_file_with_the_same_seeded_ids_the_empty_read_showed(catalog):
    before = catalog.snapshot()["anim_types"]

    catalog.save_area({"name": "Whispering Woods"})

    assert catalog.exists() is True
    assert catalog.snapshot()["anim_types"] == before


@pytest.fixture
def engine(tmp_path):
    """An engine over a fresh file, disposed of even when the test fails."""
    made = open_engine(tmp_path / "c.sqlite3")
    yield made
    made.dispose()


def test_the_migrations_run_from_an_empty_file_and_a_second_run_changes_nothing(tmp_path, engine):
    path = tmp_path / "c.sqlite3"

    upgrade(engine, path)
    upgrade(engine, path)

    with engine.connect() as connection:
        assert connection.execute(text("select count(*) from anim_types")).scalar() == 7
        assert (
            connection.execute(text("select version_num from alembic_version")).scalar() == "0009"
        )


def _described(_object, name, kind, _reflected, _compared) -> bool:
    return kind != "table" or not words.is_index_table(name)


def test_the_models_and_the_migrations_describe_the_same_schema(tmp_path, engine):
    path = tmp_path / "c.sqlite3"
    upgrade(engine, path)

    with engine.connect() as connection:
        described = {"compare_type": False, "include_object": _described}
        context = MigrationContext.configure(connection, opts=described)
        assert compare_metadata(context, SQLModel.metadata) == []


def _plan(connection, statement) -> str:
    compiled = statement.compile(connection, compile_kwargs={"render_postcompile": True})
    params = tuple(compiled.params[k] for k in compiled.positiontup or ())
    rows = connection.exec_driver_sql(f"EXPLAIN QUERY PLAN {compiled}", params)
    return " ".join(str(row[3]) for row in rows)


def test_the_library_list_and_search_use_their_indexes(tmp_path, engine):
    # compare_metadata skips an index over an expression on SQLite, and SQLite uses one only when
    # the query writes the expression exactly as the index does: the plans say both hold.
    upgrade(engine, tmp_path / "c.sqlite3")
    entry = LibraryEntry

    with engine.connect() as connection:
        listed = select(entry.id).where(entry.state == "kept").order_by(*order_of("newest"))
        every = select(entry.id).order_by(*order_of("newest"))
        by_project = select(entry.id).where(library.PROJECT == "forest")
        by_prompt = select(entry.id).where(func.lower(entry.prompt).in_(["a fox", "a hare"]))

        assert "ix_library_entries_state_created" in _plan(connection, listed)
        assert "TEMP B-TREE" not in _plan(connection, listed)
        assert "ix_library_entries_created" in _plan(connection, every)
        assert "TEMP B-TREE" not in _plan(connection, every)
        assert "ix_library_entries_project_key" in _plan(connection, by_project)
        assert "ix_library_entries_prompt_key" in _plan(connection, by_prompt)


def test_foreign_keys_are_enforced_on_every_connection(tmp_path, engine):
    path = tmp_path / "c.sqlite3"
    upgrade(engine, path)

    with engine.connect() as connection:
        assert connection.execute(text("PRAGMA foreign_keys")).scalar() == 1
        assert inspect(connection).get_foreign_keys("animations")


def test_a_file_that_is_not_a_database_is_refused_and_left_as_it_is(tmp_path):
    service = CatalogHandle(tmp_path / "catalog.sqlite3")
    service.path.parent.mkdir(parents=True, exist_ok=True)
    service.path.write_bytes(b"this is not a database at all, just some prose in a file " * 8)

    with pytest.raises(CatalogUnreadable):
        service.snapshot()

    assert service.path.read_bytes().startswith(b"this is not a database")


def _dump(path) -> list[str]:
    with closing(sqlite3.connect(path)) as raw:
        return list(raw.iterdump())


def _file_at(path, revision: str) -> None:
    """A catalog file of an older app: the schema at ``revision``."""
    engine = open_engine(path)
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, revision)
    engine.dispose()


def _revision(path) -> str:
    with closing(sqlite3.connect(path)) as raw:
        return raw.execute("select version_num from alembic_version").fetchone()[0]


@pytest.mark.parametrize("statements", [3, 12, 40])
def test_an_upgrade_cut_off_leaves_the_file_as_it_was_and_the_next_open_finishes_it(
    tmp_path, monkeypatch, statements
):
    path = tmp_path / "c.sqlite3"
    _file_at(path, "0001")
    before = _dump(path)
    whole = sqlite_upgrade._upgrading

    def cut_off(*args):
        engine, run = whole(*args), []

        @event.listens_for(engine, "before_cursor_execute")
        def _stop(*_):
            run.append(1)
            if len(run) > statements:
                raise OSError("the disk is full")

        return engine

    monkeypatch.setattr(sqlite_upgrade, "_upgrading", cut_off)
    engine = open_engine(path)
    with pytest.raises(CatalogUnreadable, match="the disk is full"):
        upgrade(engine, path)
    assert _dump(path) == before

    monkeypatch.setattr(sqlite_upgrade, "_upgrading", whole)
    upgrade(engine, path)
    engine.dispose()
    assert _revision(path) == "0009"


def test_an_older_file_is_copied_before_it_is_upgraded_and_a_current_one_is_not(tmp_path):
    path = tmp_path / "c.sqlite3"
    _file_at(path, "0004")

    engine = open_engine(path)
    upgrade(engine, path)
    upgrade(engine, path)
    engine.dispose()

    copies = list((tmp_path / "backups").iterdir())
    assert [c.name for c in copies] == ["c-0004.sqlite3"]
    assert (_revision(copies[0]), _revision(path)) == ("0004", "0009")


def test_a_comma_in_an_older_lines_expression_becomes_its_intent(tmp_path):
    path = tmp_path / "c.sqlite3"
    _file_at(path, "0005")
    with closing(sqlite3.connect(path)) as raw, raw:
        columns = [row for row in raw.execute("pragma table_info(dialog_lines)") if row[3]]
        for line, said in (("one", "gruff, wants her gone"), ("two", "gruff")):
            values = {name: 0 if "INT" in kind else "" for _, name, kind, *_ in columns}
            values |= {"id": line, "dialog_id": "none", "kind": "say", "expression": said}
            raw.execute(
                f"insert into dialog_lines ({', '.join(values)})"
                f" values ({', '.join('?' * len(values))})",
                list(values.values()),
            )

    engine = open_engine(path)
    upgrade(engine, path)
    engine.dispose()
    with closing(sqlite3.connect(path)) as raw:
        rows = raw.execute("select expression, intent from dialog_lines order by id").fetchall()
    assert rows == [("gruff", "wants her gone"), ("gruff", "")]


def test_a_newer_file_is_refused_naming_the_copy_this_app_can_open(tmp_path):
    path = tmp_path / "c.sqlite3"
    _file_at(path, "0004")
    engine = open_engine(path)
    upgrade(engine, path)
    with closing(sqlite3.connect(path)) as raw, raw:
        raw.execute("update alembic_version set version_num = '9999'")

    with pytest.raises(CatalogUnreadable) as refused:
        upgrade(engine, path)
    engine.dispose()

    assert str(tmp_path / "backups" / "c-0004.sqlite3") in str(refused.value)
    assert "lacks everything changed since" in str(refused.value)


def test_a_file_from_a_newer_app_is_refused_and_left_alone(tmp_path):
    service = CatalogHandle(tmp_path / "catalog.sqlite3")
    service.save_area({"name": "Whispering Woods"})
    service.close()
    with closing(sqlite3.connect(service.path)) as raw, raw:
        raw.execute("update alembic_version set version_num = '9999'")
    service = CatalogHandle(tmp_path / "catalog.sqlite3")

    with pytest.raises(CatalogUnreadable):
        service.snapshot()
    service.close()
    with closing(sqlite3.connect(service.path)) as raw, raw:
        assert raw.execute("select count(*) from areas").fetchone() == (1,)


# ---- what a character requires -----------------------------------------------------------


def test_a_character_requires_what_its_template_lists(catalog):
    template, character, types = make_enemy(catalog)

    required = coverage.required_types(
        next(c for c in catalog.snapshot()["characters"] if c["id"] == character),
        {t["id"]: t for t in catalog.snapshot()["templates"]},
    )

    assert required == {types["idle"], types["walk"], types["attack"]}


def test_added_and_removed_requirements_adjust_the_template(catalog):
    template, character, types = make_enemy(catalog)
    catalog.set_requirement(character, types["run"], "add")
    catalog.set_requirement(character, types["walk"], "remove")

    row = catalog.coverage()["rows"][0]

    assert {t for t, cell in row["cells"].items() if cell["required"]} == {
        types["idle"],
        types["attack"],
        types["run"],
    }


def test_going_back_to_default_forgets_an_override(catalog):
    template, character, types = make_enemy(catalog)
    catalog.set_requirement(character, types["walk"], "remove")

    catalog.set_requirement(character, types["walk"], "default")

    assert types["walk"] in catalog.coverage()["rows"][0]["cells"]
    assert catalog.coverage()["rows"][0]["cells"][types["walk"]]["required"] is True


def test_editing_a_template_changes_every_character_using_it(catalog):
    template, character, types = make_enemy(catalog, names=("idle",))
    catalog.save_character({"name": "Stag King", "template_id": template})

    catalog.save_template({"id": template, "anim_type_ids": [types["idle"], types["death"]]})

    for row in catalog.coverage()["rows"]:
        assert set(row["cells"]) == {types["idle"], types["death"]}


def test_a_variant_starts_with_the_template_directions_and_role_of_its_original(catalog):
    template, character, types = make_enemy(catalog, directions=8)

    variant = catalog.save_character({"name": "Moss Imp - Pale", "variant_of": character})

    saved = next(c for c in catalog.snapshot()["characters"] if c["id"] == variant["id"])
    assert (saved["template_id"], saved["directions"], saved["role"]) == (template, 8, "enemy")


def test_a_variant_of_a_variant_is_refused(catalog):
    template, character, types = make_enemy(catalog)
    variant = catalog.save_character({"name": "Red", "variant_of": character})

    with pytest.raises(ValueError, match="variation of a variation"):
        catalog.save_character({"name": "Dark red", "variant_of": variant["id"]})


def test_a_variation_is_a_sub_row_of_its_base_never_a_row_of_its_own(catalog):
    template, character, types = make_enemy(catalog)
    catalog.save_character({"name": "Zed", "template_id": template})
    catalog.save_character({"name": "Pale", "variant_of": character})

    rows = catalog.coverage()["rows"]

    assert [row["name"] for row in rows] == ["Moss Imp", "Zed"]
    assert [v["full_name"] for v in rows[0]["variations"]] == ["Moss Imp · Pale"]


# ---- slots, cells and percentages ------------------------------------------------------------


def test_an_unrecorded_slot_reads_as_missing(catalog):
    template, character, types = make_enemy(catalog)

    cell = catalog.coverage()["rows"][0]["cells"][types["idle"]]

    assert (cell["status"], cell["done"], cell["total"]) == ("missing", 0, 4)
    assert {s["status"] for s in cell["slots"]} == {"missing"}


def test_a_cell_shows_the_lowest_status_among_its_directions(catalog):
    template, character, types = make_enemy(catalog)
    for direction, status in (
        ("up", "approved"),
        ("down", "approved"),
        ("left", "needs_review"),
        ("right", "in_progress"),
    ):
        slot(catalog, character, types["idle"], direction, status=status)

    cell = catalog.coverage()["rows"][0]["cells"][types["idle"]]

    assert cell["status"] == "in_progress"
    assert cell["done"] == 2


def test_the_percentage_counts_slots_not_cells(catalog):
    template, character, types = make_enemy(catalog, directions=4, names=("idle", "walk"))
    for direction in ("up", "down"):
        slot(catalog, character, types["idle"], direction, status="approved")

    row = catalog.coverage()["rows"][0]

    assert (row["done"], row["total"], row["percent"]) == (2, 8, 25)


def test_a_removed_requirement_keeps_the_work_already_done_visible_as_extra(catalog):
    template, character, types = make_enemy(catalog, directions=1)
    slot(catalog, character, types["walk"], "", status="approved")
    catalog.set_requirement(character, types["walk"], "remove")

    cell = catalog.coverage()["rows"][0]["cells"][types["walk"]]

    assert cell["required"] is False and cell["extra"] is True and cell["status"] == "approved"


def test_a_slot_for_a_direction_the_character_does_not_have_is_refused(catalog):
    template, character, types = make_enemy(catalog, directions=2)

    with pytest.raises(ValueError, match="2 directions"):
        slot(catalog, character, types["idle"], "up")


def test_saving_a_slot_again_updates_it_instead_of_adding_another(catalog):
    template, character, types = make_enemy(catalog, directions=1)
    slot(catalog, character, types["idle"], "", status="planned")

    slot(catalog, character, types["idle"], "", status="approved")

    assert [a["status"] for a in catalog.snapshot()["animations"]] == ["approved"]


def test_removing_a_slot_puts_it_back_to_missing(catalog):
    template, character, types = make_enemy(catalog, directions=1)
    saved = slot(catalog, character, types["idle"], "", status="approved")

    catalog.remove_animation(saved["id"])

    assert catalog.coverage()["rows"][0]["cells"][types["idle"]]["status"] == "missing"


def test_a_status_change_is_written_to_the_history(catalog):
    template, character, types = make_enemy(catalog, directions=1)
    saved = slot(catalog, character, types["idle"], "", status="in_progress")
    slot(catalog, character, types["idle"], "", status="approved")

    history = catalog.history("animation", saved["id"])

    # Both changes land in one second, so the order between them is not promised.
    assert {(h["from_status"], h["to_status"]) for h in history} == {
        ("missing", "in_progress"),
        ("in_progress", "approved"),
    }
    assert "Moss Imp" in history[0]["label"]


def test_a_bad_status_or_priority_is_refused(catalog):
    template, character, types = make_enemy(catalog, directions=1)

    with pytest.raises(ValueError, match="status must be one of"):
        slot(catalog, character, types["idle"], "", status="done")
    with pytest.raises(ValueError, match="priority must be one of"):
        slot(catalog, character, types["idle"], "", priority="urgent")


# ---- deleting ------------------------------------------------------------------------------


def test_deleting_a_character_deletes_its_animations_and_tags(catalog):
    template, character, types = make_enemy(catalog, directions=1)
    catalog.save_character({"id": character, "tags": ["forest"]})
    slot(catalog, character, types["idle"], "", status="approved")

    catalog.remove_character(character)

    data = catalog.snapshot()
    assert data["characters"] == [] and data["animations"] == []
    assert catalog.dump()["tables"]["tags"] == []


def test_deleting_a_template_keeps_its_characters_without_a_template(catalog):
    template, character, types = make_enemy(catalog)

    catalog.remove_template(template)

    kept = catalog.snapshot()["characters"][0]
    assert kept["template_id"] is None
    assert catalog.coverage()["rows"][0]["cells"] == {}


def test_deleting_an_animation_type_removes_it_from_templates_and_slots(catalog):
    template, character, types = make_enemy(catalog, directions=1)
    slot(catalog, character, types["idle"], "", status="approved")

    catalog.remove_anim_type(types["idle"])

    assert types["idle"] not in catalog.snapshot()["templates"][0]["anim_type_ids"]
    assert catalog.snapshot()["animations"] == []


def test_a_name_that_is_taken_is_refused(catalog):
    catalog.save_area({"name": "Whispering Woods"})

    with pytest.raises(ValueError, match="already a area named 'Whispering Woods'"):
        catalog.save_area({"name": "Whispering Woods"})


def test_a_failed_write_leaves_nothing_half_saved(catalog):
    types = types_by_name(catalog)

    # One request: both calls share its transaction.
    with pytest.raises(KeyError), catalog._db.writing() as session:
        service = CatalogService(CatalogRepository(session))
        service.save_area({"name": "Cave"})
        service.set_requirement("nobody", types["idle"], "add")

    assert catalog.snapshot()["areas"] == []


def test_an_update_that_leaves_out_the_name_keeps_it(catalog):
    area = catalog.save_area({"name": "Whispering Woods"})

    catalog.save_area({"id": area["id"], "kind": "biome"})

    assert [(a["name"], a["kind"]) for a in catalog.snapshot()["areas"]] == [
        ("Whispering Woods", "biome")
    ]


# ---- backgrounds ----------------------------------------------------------------------------


def test_applying_a_layer_preset_makes_one_missing_background_per_layer(catalog):
    area = catalog.save_area({"name": "Whispering Woods"})
    preset = catalog.snapshot()["layer_presets"][0]

    made = catalog.apply_layer_preset(area["id"], preset["id"])

    assert [b["name"] for b in made] == [
        "sky",
        "far hills",
        "mid trees",
        "near trees",
        "foreground",
    ]
    assert {b["status"] for b in made} == {"missing"}


def test_applying_a_preset_twice_does_not_add_the_layers_again(catalog):
    area = catalog.save_area({"name": "Whispering Woods"})
    preset = catalog.snapshot()["layer_presets"][0]
    catalog.apply_layer_preset(area["id"], preset["id"])

    again = catalog.apply_layer_preset(area["id"], preset["id"])

    assert again == [] and len(catalog.snapshot()["backgrounds"]) == 5


def test_deleting_an_area_deletes_its_backgrounds(catalog):
    area = catalog.save_area({"name": "Whispering Woods"})
    catalog.save_background({"area_id": area["id"], "name": "sky", "type": "skybox"})

    catalog.remove_area(area["id"])

    assert catalog.snapshot()["backgrounds"] == []


def test_a_background_needs_an_area_and_a_known_type(catalog):
    with pytest.raises(ValueError, match="belongs to an area"):
        catalog.save_background({"name": "sky"})
    area = catalog.save_area({"name": "Whispering Woods"})
    with pytest.raises(ValueError, match="type must be one of"):
        catalog.save_background({"area_id": area["id"], "name": "sky", "type": "mural"})


# ---- assets ---------------------------------------------------------------------------------


def test_the_asset_types_start_as_a_tree_under_sprite(catalog):
    kinds = catalog.snapshot()["asset_types"]
    root = next(k for k in kinds if k["name"] == "Sprite")

    assert root["parent_id"] is None
    assert {k["name"] for k in kinds if k["parent_id"] == root["id"]} >= {"Prop", "Item", "VFX"}


def test_a_new_asset_starts_with_its_types_default_status(catalog):
    kinds = {k["name"]: k["id"] for k in catalog.snapshot()["asset_types"]}
    catalog.save_asset_type({"id": kinds["Prop"], "default_status": "planned"})

    catalog.save_asset({"name": "Lantern", "type_id": kinds["Prop"]})

    assert catalog.snapshot()["assets"][0]["status"] == "planned"


def test_an_asset_type_cannot_sit_under_itself(catalog):
    kinds = {k["name"]: k["id"] for k in catalog.snapshot()["asset_types"]}
    sprite, prop = kinds["Sprite"], kinds["Prop"]

    with pytest.raises(ValueError, match="under itself"):
        catalog.save_asset_type({"id": sprite, "parent_id": prop})


def test_deleting_an_asset_type_leaves_its_assets_untyped(catalog):
    kinds = {k["name"]: k["id"] for k in catalog.snapshot()["asset_types"]}
    catalog.save_asset({"name": "Lantern", "type_id": kinds["Prop"]})

    catalog.remove_asset_type(kinds["Prop"])

    assert catalog.snapshot()["assets"][0]["type_id"] is None


def test_an_asset_can_carry_an_animation_with_the_same_slots_as_a_character(catalog):
    asset = catalog.save_asset({"name": "Lantern", "status": "approved"})
    idle = types_by_name(catalog)["idle"]

    catalog.save_animation({"asset_id": asset["id"], "anim_type_id": idle, "status": "planned"})

    items = catalog.gaps("assets")["items"]
    assert [(i["kind"], i["what"]) for i in items] == [("asset_animation", "idle")]


def test_tags_are_cleaned_the_way_the_images_tags_are(catalog):
    asset = catalog.save_asset({"name": "Lantern", "tags": ["  Wood ", "wood", "Loot"]})

    assert catalog.snapshot()["assets"][0]["tags"] == ["loot", "wood"]
    with pytest.raises(ValueError, match="at most 24 characters"):
        catalog.save_asset({"id": asset["id"], "tags": ["x" * 30]})


# ---- gaps and the hand-off ------------------------------------------------------------------


def test_gaps_put_must_before_nice_and_missing_before_planned(catalog):
    template, character, types = make_enemy(catalog, directions=1, names=("idle", "walk", "attack"))
    slot(catalog, character, types["idle"], "", status="planned", priority="must")
    slot(catalog, character, types["walk"], "", status="missing", priority="nice")

    order = [(i["what"], i["status"], i["priority"]) for i in catalog.gaps()["items"]]

    assert order == [
        ("attack", "missing", "must"),
        ("idle", "planned", "must"),
        ("walk", "missing", "nice"),
    ]


def test_approved_work_is_not_a_gap(catalog):
    template, character, types = make_enemy(catalog, directions=1, names=("idle",))
    slot(catalog, character, types["idle"], "", status="approved")

    assert catalog.gaps() == {"items": [], "total": 0, "must": 0}


def test_gaps_scoped_to_one_character_leave_the_rest_out(catalog):
    template, character, types = make_enemy(catalog, directions=1, names=("idle",))
    other = catalog.save_character({"name": "Stag King", "template_id": template})

    scoped = catalog.gaps(f"character:{other['id']}")

    assert {i["owner"] for i in scoped["items"]} == {"Stag King"}


def test_gaps_can_be_narrowed_by_priority_and_status(catalog):
    template, character, types = make_enemy(catalog, directions=1, names=("idle", "walk"))
    slot(catalog, character, types["idle"], "", status="planned", priority="nice")

    assert [i["what"] for i in catalog.gaps(priority="nice")["items"]] == ["idle"]
    assert [i["what"] for i in catalog.gaps(statuses=["missing"])["items"]] == ["walk"]
    with pytest.raises(ValueError, match="scope is"):
        catalog.gaps("everything")


def test_the_markdown_hand_off_folds_directions_and_says_all_when_a_set_is_whole(catalog):
    template, character, types = make_enemy(catalog, directions=4, names=("idle", "attack"))
    for direction in ("up", "down"):
        slot(catalog, character, types["idle"], direction, status="approved")

    text, extension = catalog.export("fox-quest", "md", "character", "gaps", "project")

    assert extension == "md"
    assert "# Hand-off: fox-quest" in text
    assert "## Moss Imp (enemy, 4 directions)" in text
    assert "| attack | all 4 | missing | must |" in text
    # Compass order, clockwise from up: of the four, the two left to do read "right, left".
    assert "| idle | right, left | missing | must |" in text


def test_the_hand_off_says_so_when_nothing_is_missing(catalog):
    assert "Nothing is missing." in catalog.export("p", "md", "character", "gaps", "project")[0]


def test_the_csv_hand_off_has_one_row_per_slot_and_can_include_finished_work(catalog):
    template, character, types = make_enemy(catalog, directions=1, names=("idle",))
    slot(catalog, character, types["idle"], "", status="approved")

    gaps_only = handoff.to_csv(coverage.listing(catalog.snapshot()))
    everything, extension = catalog.export("p", "csv", "none", "all", "project")

    assert gaps_only.count("\n") == 1  # the header alone
    assert extension == "csv" and "characters,Moss Imp,enemy,idle,,approved,must," in everything


def test_an_unknown_export_option_is_refused(catalog):
    for args in (("pdf", "character", "gaps"), ("md", "team", "gaps"), ("md", "character", "some")):
        with pytest.raises(ValueError):
            catalog.export("p", *args, "project")


# ---- links ----------------------------------------------------------------------------------


def test_a_link_is_stored_as_a_pointer_and_told_whether_it_still_resolves(catalog):
    template, character, types = make_enemy(catalog, directions=1)
    slot(
        catalog,
        character,
        types["idle"],
        "",
        source={"kind": "frameset", "ref": "walk-cycle", "project": "C:/forest"},
    )

    seen = catalog.snapshot(lambda link: link["ref"] == "walk-cycle")["animations"][0]["source"]
    gone = catalog.snapshot(lambda link: False)["animations"][0]["source"]

    assert seen == {"kind": "frameset", "ref": "walk-cycle", "project": "C:/forest", "ok": True}
    assert gone["ok"] is False
    assert catalog.snapshot()["animations"][0]["source"] == {
        "kind": "frameset",
        "ref": "walk-cycle",
        "project": "C:/forest",
    }


def test_a_frame_set_link_must_name_its_project_and_a_library_link_keeps_none(catalog):
    template, character, types = make_enemy(catalog, directions=1)

    with pytest.raises(ValueError, match="names the project"):
        slot(
            catalog, character, types["idle"], "", source={"kind": "frameset", "ref": "walk-cycle"}
        )
    slot(
        catalog,
        character,
        types["idle"],
        "",
        source={"kind": "library", "ref": "abc", "project": "C:/forest"},
    )

    assert catalog.snapshot()["animations"][0]["source"] == {
        "kind": "library",
        "ref": "abc",
        "project": None,
    }


def test_a_link_of_an_unknown_kind_is_refused(catalog):
    template, character, types = make_enemy(catalog, directions=1)

    with pytest.raises(ValueError, match="a link is"):
        slot(catalog, character, types["idle"], "", source={"kind": "url", "ref": "http://x"})


# ---- dump and restore ---------------------------------------------------------------------------


def test_a_dump_restores_to_the_same_catalog(catalog, tmp_path):
    template, character, types = make_enemy(catalog, directions=2)
    slot(
        catalog,
        character,
        types["idle"],
        "left",
        status="approved",
        source={"kind": "library", "ref": "abc"},
    )
    area = catalog.save_area({"name": "Whispering Woods"})
    catalog.apply_layer_preset(area["id"], catalog.snapshot()["layer_presets"][0]["id"])
    catalog.save_asset({"name": "Lantern", "tags": ["loot"]})
    other = CatalogHandle(tmp_path / "other" / "catalog.sqlite3")

    other.restore(catalog.dump())

    assert other.snapshot() == catalog.snapshot()
    assert other.dump()["tables"].keys() == catalog.dump()["tables"].keys()
    other.close()


def test_restore_refuses_to_replace_a_catalog_that_has_content_unless_told_to(catalog, tmp_path):
    make_enemy(catalog)
    dump = catalog.dump()

    with pytest.raises(FileExistsError):
        catalog.restore(dump)
    catalog.save_area({"name": "Extra"})
    catalog.restore(dump, overwrite=True)

    assert catalog.snapshot()["areas"] == []


def test_a_dump_that_is_wrong_changes_nothing(catalog):
    make_enemy(catalog)
    before = catalog.snapshot()

    with pytest.raises(ValueError, match="not a catalog dump"):
        catalog.restore({"format": "something else"}, overwrite=True)
    with pytest.raises(ValueError):
        catalog.restore(
            {
                "format": "asset-workbench-catalog",
                "version": 1,
                "tables": {"characters": [{"id": "x", "bogus": 1}]},
            },
            overwrite=True,
        )

    assert catalog.snapshot() == before


@pytest.mark.parametrize(
    "change, code",
    [
        (lambda d: d["tables"]["areas"][0].update(position="tall"), "catalog.dump.bad_row"),
        (lambda d: d["tables"].update(characters=None), "catalog.dump.bad_row"),
        (lambda d: d["tables"].update(areas={"id": "x"}), "catalog.dump.bad_row"),
        (lambda d: d["tables"].update(areas=["x"]), "catalog.dump.bad_row"),
        (lambda d: d.update(version=2), "catalog.dump.newer"),
    ],
)
def test_a_damaged_dump_is_refused_and_leaves_the_catalog(catalog, change, code):
    make_enemy(catalog)
    catalog.save_area({"name": "Woods"})
    before, dump = catalog.snapshot(), json.loads(json.dumps(catalog.dump(), default=str))
    change(dump)

    refused(code, catalog.restore, dump, overwrite=True)

    assert catalog.snapshot() == before


def test_a_dump_from_before_a_table_was_made_restores(catalog):
    make_enemy(catalog)
    dump = json.loads(json.dumps(catalog.dump(), default=str))
    del dump["tables"]["quests"], dump["version"]

    catalog.restore(dump, overwrite=True)

    assert [c["name"] for c in catalog.snapshot()["characters"]] == ["Moss Imp"]


def test_the_summary_counts_what_is_there_and_what_is_open(catalog):
    template, character, types = make_enemy(catalog, directions=1, names=("idle", "walk"))
    slot(catalog, character, types["idle"], "", status="approved")
    catalog.save_asset({"name": "Lantern"})

    assert catalog.summary() == {
        "characters": 1,
        "areas": 0,
        "backgrounds": 0,
        "assets": 1,
        "gaps": 2,
        "must": 2,
    }


def test_the_empty_catalog_has_the_shape_the_repository_loads(catalog):
    catalog.save_area({"name": "x"})
    catalog.remove_area(catalog.snapshot()["areas"][0]["id"])

    assert catalog.snapshot() == seed.empty_catalog()


def test_directions_are_listed_in_compass_order_wherever_they_appear(catalog):
    template, character, types = make_enemy(catalog, directions=8, names=("idle",))
    for direction in ("left", "up_right", "down"):
        slot(catalog, character, types["idle"], direction, status="approved")

    items = catalog.gaps()["items"]
    compass = ["up", "up_right", "right", "down_right", "down", "down_left", "left", "up_left"]

    assert [i["direction"] for i in items] == [
        d for d in compass if d not in ("left", "up_right", "down")
    ]
    cells = catalog.coverage()["rows"][0]["cells"][types["idle"]]["slots"]
    assert [s["direction"] for s in cells] == compass


def test_four_directions_read_up_right_down_left(catalog):
    template, character, types = make_enemy(catalog, directions=4, names=("idle",))

    cells = catalog.coverage()["rows"][0]["cells"][types["idle"]]["slots"]

    assert [s["direction"] for s in cells] == ["up", "right", "down", "left"]
