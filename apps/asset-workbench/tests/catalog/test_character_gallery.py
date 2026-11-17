"""A character's gallery (catalog canvas 2026-11-17, G2a): each picture says what it is, a
reference or promotional or concept art, and carries a caption; only a reference is drawn from,
so nothing else reaches a render, a board's character card or the board tools."""

from __future__ import annotations

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from conftest import PerCall, get_json, post_json

from asset_workbench.catalog.db import open_engine, upgrade
from asset_workbench.catalog.db.database import MIGRATIONS
from asset_workbench.catalog.repository import CatalogRepository
from asset_workbench.features.catalog.catalog_service import CatalogService
from asset_workbench.features.core.board_characters import characters_of
from asset_workbench.services.catalog_database import CatalogDatabase
from sprite_workbench.web.errors import Invalid, Missing


@pytest.fixture
def catalog(tmp_path):
    service = PerCall(
        CatalogDatabase(tmp_path / "catalog.sqlite3"),
        lambda s: CatalogService(None if s is None else CatalogRepository(s)),
    )
    yield service
    service.close()


def fox(catalog, *links):
    made = catalog.save_character({"name": "Fox Girl", "references": list(links)})
    return made["id"]


def gallery(catalog, character_id):
    (found,) = [c for c in catalog.snapshot()["characters"] if c["id"] == character_id]
    return found["references"]


LIB = [{"kind": "library", "ref": ref} for ref in ("a1", "b2", "c3")]


# ---- the migration ---------------------------------------------------------------------


def test_the_references_a_file_had_stay_references_with_no_caption(tmp_path):
    path = tmp_path / "c.sqlite3"
    engine = open_engine(path)
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    try:
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "0024")
            connection.execute(
                sa.text(
                    "INSERT INTO characters (id, name, description, role, "
                    "directions, artist, license, notes, created, updated) "
                    "VALUES ('c1', 'Fox', '', 'player', 1, '', '', '', '', '')"
                )
            )
            connection.execute(
                sa.text(
                    "INSERT INTO character_refs (id, character_id, position, "
                    "kind, ref) VALUES ('r1', 'c1', 0, 'library', 'a1')"
                )
            )
        upgrade(engine, path)
        with engine.connect() as connection:
            row = connection.execute(sa.text("SELECT role, caption FROM character_refs")).one()
        assert tuple(row) == ("reference", "")
    finally:
        engine.dispose()


def test_the_migration_goes_back_down(tmp_path):
    path = tmp_path / "c.sqlite3"
    engine = open_engine(path)
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    try:
        upgrade(engine, path)
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            command.downgrade(config, "0024")
            columns = {c["name"] for c in sa.inspect(connection).get_columns("character_refs")}
        assert "role" not in columns and "caption" not in columns
    finally:
        engine.dispose()


# ---- the repository --------------------------------------------------------------------


def test_a_new_picture_is_a_reference_and_a_link_may_say_otherwise(catalog):
    character = fox(catalog, LIB[0], {**LIB[1], "role": "promotional", "caption": "  box   art "})

    first, second = gallery(catalog, character)

    assert (first["role"], first["caption"]) == ("reference", "")
    assert (second["role"], second["caption"]) == ("promotional", "box art")
    assert first["id"] and first["id"] != second["id"]


def test_a_save_that_only_drops_a_picture_keeps_the_others_roles_and_captions(catalog):
    character = fox(catalog, LIB[0], {**LIB[1], "role": "concept", "caption": "early"}, LIB[2])

    catalog.save_character({"id": character, "references": [LIB[1], LIB[2]]})

    kept = gallery(catalog, character)
    assert [(r["ref"], r["role"], r["caption"]) for r in kept] == [
        ("b2", "concept", "early"),
        ("c3", "reference", ""),
    ]


def test_roles_and_captions_are_set_on_one_or_many(catalog):
    character = fox(catalog, *LIB)
    ids = [r["id"] for r in gallery(catalog, character)]

    assert catalog.update_refs(character, ids[:2], "promotional", None) == 2
    assert catalog.update_refs(character, ids[:2], "promotional", None) == 0  # nothing changed
    assert catalog.update_refs(character, [ids[2]], None, "a turnaround") == 1

    rows = gallery(catalog, character)
    assert [r["role"] for r in rows] == ["promotional", "promotional", "reference"]
    assert rows[2]["caption"] == "a turnaround"


def test_an_unknown_role_a_long_caption_or_a_picture_not_its_own_is_refused(catalog):
    character = fox(catalog, LIB[0])
    other = catalog.save_character({"name": "Moss Imp", "references": [LIB[1]]})["id"]
    (mine,) = gallery(catalog, character)
    (theirs,) = gallery(catalog, other)

    with pytest.raises(Invalid) as role:
        catalog.update_refs(character, [mine["id"]], "poster", None)
    with pytest.raises(Invalid) as caption:
        catalog.update_refs(character, [mine["id"]], None, "x" * 121)
    with pytest.raises(Missing) as missing:
        catalog.update_refs(character, [theirs["id"]], "concept", None)

    assert role.value.code == "catalog.reference_role"
    assert caption.value.code == "catalog.reference_caption"
    assert missing.value.code == "catalog.reference_missing"
    assert gallery(catalog, character)[0]["role"] == "reference"


def test_added_pictures_take_the_role_asked_and_one_it_has_keeps_its_own(catalog):
    character = fox(catalog, {**LIB[0], "role": "concept"})

    added = catalog.add_references(
        character, [{**LIB[0], "role": "promotional"}, {**LIB[1], "role": "promotional"}]
    )

    assert added == 1
    assert [r["role"] for r in gallery(catalog, character)] == ["concept", "promotional"]


def test_a_dump_carries_the_roles_and_restores_them(catalog):
    character = fox(catalog, {**LIB[0], "role": "promotional", "caption": "poster"})
    dump = catalog.dump()

    catalog.restore(dump, overwrite=True)

    (row,) = gallery(catalog, character)
    assert (row["role"], row["caption"]) == ("promotional", "poster")


# ---- what a render, a card and the board tools are given -------------------------------


def test_the_board_tools_name_only_its_references(catalog):
    character = fox(
        catalog, LIB[0], {**LIB[1], "role": "promotional"}, {**LIB[2], "role": "concept"}
    )
    entries = {ref: {"id": ref, "file": f"{ref}.png", "label": ref} for ref in ("a1", "b2", "c3")}

    (row,) = [c for c in characters_of(catalog.snapshot(), entries) if c["id"] == character]

    assert [linked["library_id"] for linked in row["references"]] == ["a1"]


# ---- the route -------------------------------------------------------------------------


def test_the_route_sets_a_role_and_says_no_with_a_code(workbench):
    _, made = post_json(
        workbench.base,
        "/catalog/characters/save",
        {"name": "Fox Girl", "references": [LIB[0], LIB[1]]},
    )
    (character,) = get_json(workbench.base, "/catalog.json")["characters"]
    ids = [r["id"] for r in character["references"]]

    status, answer = post_json(
        workbench.base,
        "/catalog/characters/refs/update",
        {"character_id": made["id"], "ids": ids, "role": "concept", "caption": "sketch"},
    )
    assert (status, answer) == (200, {"id": made["id"], "changed": 2})
    (character,) = get_json(workbench.base, "/catalog.json")["characters"]
    assert {(r["role"], r["caption"]) for r in character["references"]} == {("concept", "sketch")}

    refused = [
        ({"character_id": made["id"], "ids": ids}, 400, "catalog.reference_no_change"),
        ({"character_id": made["id"], "ids": ids, "role": "x"}, 400, "catalog.reference_role"),
        (
            {"character_id": made["id"], "ids": ["nope"], "role": "concept"},
            404,
            "catalog.reference_missing",
        ),
        ({"character_id": "nobody", "ids": ids, "role": "concept"}, 404, "catalog.missing"),
    ]
    for body, want, code in refused:
        status, answer = post_json(workbench.base, "/catalog/characters/refs/update", body)
        assert (status, answer["code"]) == (want, code)
