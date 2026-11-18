"""A tag is a row (revision 0029): the migration from the name columns and back, and
``TagRepository`` as the one writer (rename is one row, merge and remove cascade, the old
spellings apply to every write, removing an owner leaves no tag behind, a full owner keeps
what was typed)."""

from __future__ import annotations

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlmodel import Session

from asset_workbench.catalog.db import MIGRATIONS, open_engine, upgrade
from asset_workbench.catalog.db.database import MIGRATING
from asset_workbench.catalog.repository import (
    CatalogRepository,
    LibraryRepository,
    Owner,
    PromptRepository,
    TagRepository,
)
from asset_workbench.marks import MAX_TAGS
from asset_workbench.services.tag_service import TagService


def _migrate(engine, target: str, *, down: bool = False) -> None:
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    with MIGRATING, engine.begin() as connection:
        config.attributes["connection"] = connection
        (command.downgrade if down else command.upgrade)(config, target)


def _insert(connection, table: str, **values) -> None:
    """A row of ``table`` with ``values``; every other NOT NULL column without a default gets a
    blank of its type, so the test names only what it is about."""
    for _, name, kind, notnull, default, pk in connection.execute(
        text(f"PRAGMA table_info({table})")
    ).all():
        if name in values or not notnull or default is not None or pk:
            continue
        values[name] = 0 if kind.upper() in ("INTEGER", "BOOLEAN", "FLOAT") else ""
    names = ", ".join(values)
    marks = ", ".join(f":{n}" for n in values)
    connection.execute(text(f"INSERT INTO {table} ({names}) VALUES ({marks})"), values)


def _all(connection, query: str) -> list[tuple]:
    return [tuple(r) for r in connection.execute(text(query)).all()]


@pytest.fixture
def engine(tmp_path):
    made = open_engine(tmp_path / "c.sqlite3")
    yield made
    made.dispose()


def _seed_0028(engine) -> None:
    """Every old store: catalog tags (one an orphan of a background removed with its area),
    assets' and prompts' tags, a rule, a tag made by hand, an alias and a pair."""
    with engine.begin() as c:
        _insert(c, "characters", id="c1", name="Fox", role="player", directions=4)
        _insert(c, "areas", id="a1", name="Woods")
        _insert(c, "backgrounds", id="b1", area_id="a1", name="Sky", type="sky")
        _insert(c, "asset_types", id="t1", name="Props")
        _insert(c, "assets", id="s1", name="Lantern", type_id="t1")
        _insert(c, "library_entries", id="e1", position=1, file="/a.png", kind="still", extra="{}")
        _insert(c, "library_entries", id="e2", position=2, file="/b.png", kind="still", extra="{}")
        _insert(c, "saved_prompts", id="p1", position=1, prompt="a fox", key="a fox", created="x")
        for kind, owner, tag in [
            ("character", "c1", "Fox  Girl"),
            ("character", "c1", "castle"),
            ("background", "b1", "sky only"),
            ("asset", "s1", "castle"),
        ]:
            _insert(c, "tags", owner_kind=kind, owner_id=owner, tag=tag)
        for entry, tag, ordinal in [
            ("e1", "fox girl", 0),
            ("e1", "Moves", 1),
            ("e1", "sprite", 2),
            ("e2", "castle", 0),
            ("e2", "FOX GIRL", 1),
        ]:
            _insert(c, "library_tags", entry_id=entry, tag=tag, ordinal=ordinal)
        _insert(c, "prompt_tags", prompt_id="p1", tag="foxgirl")
        _insert(c, "game_tags", tag="wine")
        _insert(
            c, "tag_rules", id="r1", position=0, field="kind", op="is", value="still", tag="sprite"
        )
        _insert(c, "tag_aliases", alias="foxgirl", tag="fox girl")
        _insert(c, "tag_pairs", a="castle", b="fox girl")
        # The area goes, its background with it; the old catalog tag stays behind.
        c.execute(text("DELETE FROM areas WHERE id = 'a1'"))


def test_the_migration_makes_every_tag_a_row_and_points_every_store_at_it(tmp_path, engine):
    _migrate(engine, "0028")
    _seed_0028(engine)

    _migrate(engine, "0029")

    with engine.connect() as c:
        names = dict(_all(c, "SELECT name, made FROM tags"))
        assert names == {"fox girl": 0, "castle": 0, "moves": 0, "sprite": 0, "wine": 1}
        library = _all(
            c,
            "SELECT entry_id, name, ordinal, source FROM library_tags JOIN tags ON tags.id = tag_id"
            " ORDER BY entry_id, ordinal",
        )
        assert library == [
            ("e1", "fox girl", 0, "hand"),
            ("e1", "moves", 1, "app"),
            ("e1", "sprite", 2, "rule"),
            ("e2", "castle", 0, "hand"),
            ("e2", "fox girl", 1, "hand"),
        ]
        # A name stored under an old spelling is the tag kept for it, as a write would save it.
        prompts = _all(c, "SELECT name FROM prompt_tags JOIN tags ON tags.id = tag_id")
        assert prompts == [("fox girl",)]
        characters = _all(
            c,
            "SELECT character_id, name FROM character_tags JOIN tags ON tags.id = tag_id"
            " ORDER BY name",
        )
        assert characters == [("c1", "castle"), ("c1", "fox girl")]
        assert _all(c, "SELECT count(*) FROM background_tags") == [(0,)]
        assert "sky only" not in names
        assert _all(c, "SELECT name FROM tag_rules JOIN tags ON tags.id = tag_id") == [("sprite",)]
        assert _all(
            c, "SELECT alias, name FROM tag_aliases JOIN tags ON tags.id = tag_aliases.tag_id"
        ) == [("foxgirl", "fox girl")]
        pairs = _all(
            c,
            "SELECT a.name, b.name FROM tag_pairs JOIN tags a ON a.id = a_id"
            " JOIN tags b ON b.id = b_id",
        )
        assert [tuple(sorted(p)) for p in pairs] == [("castle", "fox girl")]
        assert _all(c, "SELECT count(*) FROM sqlite_master WHERE name = 'game_tags'") == [(0,)]


def test_the_migration_goes_back_to_the_name_columns(tmp_path, engine):
    _migrate(engine, "0028")
    _seed_0028(engine)
    _migrate(engine, "0029")

    _migrate(engine, "0028", down=True)

    with engine.connect() as c:
        assert _all(
            c, "SELECT entry_id, tag, ordinal FROM library_tags ORDER BY entry_id, ordinal"
        ) == [
            ("e1", "fox girl", 0),
            ("e1", "moves", 1),
            ("e1", "sprite", 2),
            ("e2", "castle", 0),
            ("e2", "fox girl", 1),
        ]
        assert sorted(_all(c, "SELECT owner_kind, owner_id, tag FROM tags")) == [
            ("asset", "s1", "castle"),
            ("character", "c1", "castle"),
            ("character", "c1", "fox girl"),
        ]
        assert _all(c, "SELECT tag FROM game_tags") == [("wine",)]
        assert _all(c, "SELECT tag FROM tag_rules") == [("sprite",)]
        assert _all(c, "SELECT alias, tag FROM tag_aliases") == [("foxgirl", "fox girl")]
        assert _all(c, "SELECT a, b FROM tag_pairs") == [("castle", "fox girl")]
    # And forward again: nothing lost but where each tag came from.
    _migrate(engine, "head")
    with engine.connect() as c:
        assert _all(c, "SELECT count(*) FROM library_tags") == [(5,)]


# ---- the one writer --------------------------------------------------------------------------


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
