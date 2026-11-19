"""A tag is a row, and ``TagRepository`` its one writer: rename is one row, merge and remove
cascade, the old spellings apply to every write, removing an owner leaves no tag behind, a full
owner keeps what was typed."""

from __future__ import annotations

import pytest
from sqlalchemy import text
from sqlmodel import Session

from asset_workbench.catalog.db import open_engine, upgrade
from asset_workbench.catalog.repository import (
    CatalogRepository,
    LibraryRepository,
    Owner,
    PromptRepository,
    TagRepository,
)
from asset_workbench.marks import MAX_TAGS
from asset_workbench.services.tag_service import TagService


def _all(connection, query: str) -> list[tuple]:
    return [tuple(r) for r in connection.execute(text(query)).all()]


@pytest.fixture
def engine(tmp_path):
    made = open_engine(tmp_path / "c.sqlite3")
    yield made
    made.dispose()


@pytest.fixture
def session(tmp_path, engine):
    upgrade(engine, tmp_path / "c.sqlite3")
    with Session(engine) as made:
        yield made


def _entry(session, entry_id: str, tags: list[str]) -> None:
    LibraryRepository(session).add(
        [{"id": entry_id, "file": f"/{entry_id}.png", "kind": "still", "tags": tags}]
    )
    session.flush()


def _ids(session) -> dict[str, str]:
    return dict(_all(session.connection(), "SELECT name, id FROM tags"))


def test_a_rename_is_one_row_and_every_store_follows(session):
    _entry(session, "e1", ["fox", "snow"])
    PromptRepository(session).add([{"prompt": "a fox", "tags": ["fox"]}], project="g")
    character = CatalogRepository(session).save_character(
        {"name": "Fox", "role": "player", "tags": ["fox"]}
    )
    before = _ids(session)

    changed = TagRepository(session).rewrite({"fox": "vixen"})

    after = _ids(session)
    assert changed == {"catalog": 1, "assets": 1, "prompts": 1}
    assert after["vixen"] == before["fox"] and "fox" not in after and len(after) == len(before)
    assert LibraryRepository(session).entry("e1")["tags"] == ["vixen", "snow"]
    tags = CatalogRepository(session).tags_by_owner()[("character", character["id"])]
    assert tags == ["vixen"]


def test_a_merge_points_everything_at_the_kept_tag_and_the_old_row_goes(session):
    _entry(session, "e1", ["a", "b"])
    _entry(session, "e2", ["a"])
    catalog = CatalogRepository(session)
    catalog.save_tag_rule({"field": "kind", "value": "still", "tag": "a"})
    tags = TagRepository(session)
    tags.alias("x", "a")
    tags.keep_apart(["a", "c"])

    changed = tags.rewrite({"a": "b"})

    assert changed["assets"] == 2
    assert "a" not in _ids(session)
    library = LibraryRepository(session)
    assert library.entry("e1")["tags"] == ["b"] and library.entry("e2")["tags"] == ["b"]
    assert [r["tag"] for r in catalog.tag_rules()] == ["b"]
    assert tags.aliases() == {"x": "b"} and tags.apart() == [("b", "c")]


def test_a_remove_deletes_the_row_and_the_cascades_take_the_rest(session):
    _entry(session, "e1", ["a", "keep"])
    CatalogRepository(session).save_tag_rule({"field": "kind", "value": "still", "tag": "a"})
    tags = TagRepository(session)
    tags.alias("x", "a")
    tags.keep_apart(["a", "keep"])

    tags.rewrite({"a": None})

    c = session.connection()
    assert "a" not in _ids(session)
    assert LibraryRepository(session).entry("e1")["tags"] == ["keep"]
    assert _all(c, "SELECT count(*) FROM tag_rules") == [(0,)]
    assert _all(c, "SELECT count(*) FROM tag_aliases") == [(0,)]
    assert _all(c, "SELECT count(*) FROM tag_pairs") == [(0,)]


def test_every_write_reads_an_old_spelling_as_the_kept_tag(session):
    TagRepository(session).alias("foxgirl", "fox-girl")

    _entry(session, "e1", ["FoxGirl"])  # an import, a copy from another game, a keep
    prompts = PromptRepository(session).add([{"prompt": "x", "tags": ["foxgirl"]}], project="g")
    rule = CatalogRepository(session).save_tag_rule(
        {"field": "kind", "value": "still", "tag": "foxgirl"}
    )

    assert LibraryRepository(session).entry("e1")["tags"] == ["fox-girl"]
    assert prompts["added"][0]["tags"] == ["fox-girl"]
    assert rule["tag"] == "fox-girl"


def test_removing_an_area_leaves_no_tag_of_its_backgrounds(session):
    catalog = CatalogRepository(session)
    area = catalog.save_area({"name": "Woods"})
    catalog.save_background(
        {"area_id": area["id"], "name": "Sky", "type": "skybox", "tags": ["dusk"]}
    )
    assert TagRepository(session).counts()["catalog"]["dusk"] == 1

    catalog.remove_area(area["id"])

    c = session.connection()
    assert _all(c, "SELECT count(*) FROM background_tags") == [(0,)]
    assert "dusk" not in _ids(session)
    assert "dusk" not in TagRepository(session).counts()["catalog"]


def test_a_full_owner_keeps_what_was_typed_when_the_app_adds_a_word(session):
    typed = [f"t{n}" for n in range(MAX_TAGS)]
    _entry(session, "e1", typed)
    tags = TagRepository(session)
    owner = Owner("library", "e1")

    added = tags.add_tags(owner, ["rotate"], "app")

    assert added.added == [] and added.cut == ["rotate"] and added.tags == typed
    # A whole list with the app's word first: what was typed is kept, the word is the cut.
    replaced = tags.set_tags(owner, ["moves", *typed], None, strict=False)
    assert replaced.tags == typed and replaced.cut == ["moves"]
    assert "rotate" not in _ids(session) and "moves" not in _ids(session)
    # Typed by hand past the limit is refused, as it always was.
    with pytest.raises(ValueError):
        tags.add_tags(owner, ["one more"], "hand")


def test_a_tag_nothing_carries_goes_unless_it_was_made_by_hand(session):
    tags = TagRepository(session)
    tags.make("wine")
    _entry(session, "e1", ["beer"])

    TagService(session).tag([Owner("library", "e1")], set=[])

    assert set(_ids(session)) == {"wine"}
