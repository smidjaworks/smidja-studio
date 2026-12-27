"""Frame sets as catalog rows (ADR 0007): revision 0002 on a catalog from before, and links by id."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlmodel import Session

from asset_workbench.catalog.db import MIGRATIONS, open_engine, upgrade
from asset_workbench.catalog.repository import CatalogRepository, FrameSetRepository
from sprite_workbench.web.errors import Gone, Missing

NOW = "2026-11-01T00:00:00Z"


def _set(game: Path, name: str, source: dict | None = None) -> None:
    folder = game / "frames" / name
    folder.mkdir(parents=True)
    manifest = {"name": name, "frames": [], "created": "2026-10-01T10:00:00+00:00"}
    if source is not None:
        manifest["source"] = source
    (folder / "frameset.json").write_text(json.dumps(manifest), encoding="utf-8")


def _at_0001(path: Path):
    """A catalog file as it was before frame sets were rows: migrated to 0001 only."""
    engine = open_engine(path)
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "0001")
    return engine


def _anim_type(connection) -> str:
    return connection.execute(text("SELECT id FROM anim_types LIMIT 1")).scalar_one()


def _character(connection, cid: str, name: str, portrait: tuple | None = None) -> None:
    kind, ref, project = portrait or (None, None, None)
    connection.execute(
        text(
            "INSERT INTO characters (id, name, description, role, directions, artist, license, "
            "notes, created, updated, portrait_kind, portrait_ref, portrait_project) VALUES "
            "(:id, :name, '', 'other', 1, '', '', '', :now, :now, :k, :r, :p)"
        ),
        {"id": cid, "name": name, "now": NOW, "k": kind, "r": ref, "p": project},
    )


def _slot(connection, sid: str, cid: str, kind: str, ref: str, project: str | None) -> None:
    connection.execute(
        text(
            "INSERT INTO animations (id, character_id, anim_type_id, direction, status, priority, "
            "source_kind, source_ref, source_project, notes, created, updated) VALUES "
            "(:id, :c, :t, :d, 'planned', 'must', :k, :r, :p, '', :now, :now)"
        ),
        {
            "id": sid,
            "c": cid,
            "t": _anim_type(connection),
            "d": sid,
            "k": kind,
            "r": ref,
            "p": project,
            "now": NOW,
        },
    )


@pytest.fixture
def old_game(tmp_path):
    """A game with sets on disk and a catalog from before: links by name and absolute folder."""
    game = tmp_path / "game"
    _set(game, "Fox")
    _set(game, "Fox-nobg", {"kind": "remove-background", "set": "Fox"})
    _set(game, "clip", {"kind": "video", "path": "x.mp4", "render_id": "r1"})
    _set(game, "picture-abc", {"kind": "picture", "library": "abc"})
    footage = tmp_path / "walk-footage"
    footage.mkdir()
    state = game / ".asset-workbench"
    state.mkdir()
    (state / "sources.json").write_text(
        json.dumps([{"id": "s1", "label": "walk", "path": str(footage)}]), encoding="utf-8"
    )
    path = state / "catalog.sqlite3"
    engine = _at_0001(path)
    with engine.begin() as c:
        _character(c, "c1", "Fox", ("frameset", "Fox", str(game)))
        _slot(c, "a1", "c1", "frameset", "Fox", str(game))
        _slot(c, "a2", "c1", "frameset", "walk-footage", str(footage))
        _slot(c, "a3", "c1", "frameset", "Elsewhere", str(tmp_path / "other-game"))
        c.execute(
            text(
                "INSERT INTO character_refs (id, character_id, position, kind, ref, project, "
                "role, caption) VALUES ('r1', 'c1', 0, 'frameset', 'Fox-nobg', :p, "
                "'reference', '')"
            ),
            {"p": str(game)},
        )
        c.execute(
            text(
                "INSERT INTO library_entries (id, position, file, kind, starred, state, extra) "
                "VALUES ('e1', 0, 'sheet.png', 'sheet', 0, 'kept', :extra)"
            ),
            {"extra": json.dumps({"provenance": {"set": "Fox", "project_path": str(game)}})},
        )
        c.execute(
            text(
                "INSERT INTO lineage_items (kind, project, item_id, label, at) VALUES "
                "('frameset', :p, 'Fox', 'Fox', :now)"
            ),
            {"p": str(game.resolve()), "now": NOW},
        )
    upgrade(engine, path)
    yield game, engine
    engine.dispose()


def _ids(engine) -> dict[str, str]:
    with engine.connect() as c:
        return dict(c.execute(text("SELECT name, id FROM frame_sets")).all())


def test_every_set_on_disk_and_every_footage_folder_becomes_a_row(old_game):
    game, engine = old_game
    with engine.connect() as c:
        rows = {
            r.name: r
            for r in c.execute(
                text("SELECT name, folder, footage, made_how, source_render_id FROM frame_sets")
            ).all()
        }
    assert set(rows) == {
        "Fox",
        "Fox-nobg",
        "clip",
        "walk-footage",
    }  # a picture's working set is not one
    assert rows["Fox"].folder == "frames/Fox"
    assert rows["Fox-nobg"].made_how == "remove-background"
    assert rows["clip"].source_render_id == "r1"
    assert rows["walk-footage"].footage == "s1"
    assert rows["walk-footage"].made_how == "footage"


def test_made_from_and_the_character_are_read_once(old_game):
    _game, engine = old_game
    ids = _ids(engine)
    with engine.connect() as c:
        held = dict(c.execute(text("SELECT id, made_from_set FROM frame_sets")).all())
        whose = dict(c.execute(text("SELECT id, character_id FROM frame_sets")).all())
    assert held[ids["Fox-nobg"]] == ids["Fox"]
    # Fox's slot and portrait are c1's; the set made from it is too; the footage has c1's slot.
    assert whose[ids["Fox"]] == "c1"
    assert whose[ids["Fox-nobg"]] == "c1"
    assert whose[ids["walk-footage"]] == "c1"
    assert whose[ids["clip"]] is None


def test_links_by_name_and_folder_take_the_sets_id_and_one_that_matches_nothing_stays(old_game):
    _game, engine = old_game
    ids = _ids(engine)
    with engine.connect() as c:
        slots = {
            r.id: r
            for r in c.execute(
                text("SELECT id, source_set, source_ref, source_project FROM animations")
            )
        }
        portrait = c.execute(text("SELECT portrait_set FROM characters WHERE id = 'c1'")).scalar()
        ref = c.execute(text("SELECT set_id FROM character_refs WHERE id = 'r1'")).scalar()
    assert slots["a1"].source_set == ids["Fox"]
    assert slots["a2"].source_set == ids["walk-footage"]
    assert slots["a3"].source_set is None
    assert slots["a3"].source_ref == "Elsewhere" and slots["a3"].source_project
    assert portrait == ids["Fox"]
    assert ref == ids["Fox-nobg"]


def test_the_library_and_the_history_name_the_set_by_id(old_game):
    _game, engine = old_game
    ids = _ids(engine)
    with engine.connect() as c:
        extra = c.execute(text("SELECT extra FROM library_entries WHERE id = 'e1'")).scalar()
        item = c.execute(text("SELECT item_id FROM lineage_items WHERE kind = 'frameset'")).scalar()
    held = json.loads(extra) if isinstance(extra, str) else extra
    assert held["provenance"]["set_id"] == ids["Fox"]
    assert held["provenance"]["set"] == "Fox"
    assert item == ids["Fox"]


def test_a_catalog_outside_a_game_gets_the_table_and_no_rows(tmp_path):
    path = tmp_path / "catalog.sqlite3"
    engine = _at_0001(path)
    upgrade(engine, path)
    with engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM frame_sets")).scalar() == 0
    engine.dispose()


# ---- links by id, read and written ------------------------------------------------------


def _slot_link(engine, slot_id: str) -> dict:
    with Session(engine) as session:
        data = CatalogRepository(session).load()
    return next(a for a in data["animations"] if a["id"] == slot_id)["source"]


def test_a_link_by_id_answers_the_sets_name_as_it_is_now(old_game):
    game, engine = old_game
    ids = _ids(engine)
    with Session(engine) as session:
        FrameSetRepository(session).renamed("Fox", "Vixen")
        session.commit()
    link = _slot_link(engine, "a1")
    assert link["set_id"] == ids["Fox"]
    assert link["ref"] == "Vixen"
    assert Path(link["project"]).resolve() == game.resolve()
    assert link["removed"] is False


def test_a_removed_sets_links_say_removed_and_a_new_set_of_its_name_inherits_none(old_game):
    _game, engine = old_game
    ids = _ids(engine)
    with Session(engine) as session:
        sets = FrameSetRepository(session)
        sets.removed("Fox")
        again = sets.made("Fox", "frames/Fox", {"made_how": "renders"})
        session.commit()
        new_id = again.id
    assert new_id != ids["Fox"]
    link = _slot_link(engine, "a1")
    assert link["set_id"] == ids["Fox"]
    assert link["removed"] is True


def test_a_gallery_holding_a_picture_of_a_removed_set_takes_another(old_game):
    game, engine = old_game
    ids = _ids(engine)
    clip = {"kind": "frameset", "ref": "clip", "project": str(game)}
    with Session(engine) as session:
        FrameSetRepository(session).removed("Fox-nobg")
        repo = CatalogRepository(session)
        assert repo.add_references("c1", [{"kind": "library", "ref": "e1"}, clip]) == 2
        # Named by its id now, it is the one just linked by its name.
        assert repo.add_references("c1", [{"kind": "frameset", "set_id": ids["clip"]}]) == 0
        session.commit()
    with engine.connect() as c:
        held = c.execute(text("SELECT id, ref, set_id FROM character_refs ORDER BY position")).all()
    assert held[0].id == "r1"
    assert [r.set_id for r in held] == [ids["Fox-nobg"], None, ids["clip"]]


def test_a_link_sent_by_name_is_kept_by_id_and_by_an_unknown_or_removed_id_is_refused(old_game):
    game, engine = old_game
    ids = _ids(engine)
    with Session(engine) as session:
        repo = CatalogRepository(session)
        saved = repo.save_animation(
            {"id": "a3", "source": {"kind": "frameset", "ref": "clip", "project": str(game)}}
        )
        assert saved["source"]["set_id"] == ids["clip"]
        saved = repo.save_animation(
            {"id": "a3", "source": {"kind": "frameset", "set_id": ids["Fox"], "version": 2}}
        )
        assert saved["source"]["ref"] == "Fox" and saved["source"]["version"] == 2
        with pytest.raises(Missing):
            repo.save_animation({"id": "a3", "source": {"kind": "frameset", "set_id": "nope"}})
        FrameSetRepository(session).removed("clip")
        with pytest.raises(Gone):
            CatalogRepository(session).save_animation(
                {"id": "a3", "source": {"kind": "frameset", "set_id": ids["clip"]}}
            )
        session.commit()
    with engine.connect() as c:
        held = c.execute(
            text("SELECT source_set, source_project FROM animations WHERE id = 'a3'")
        ).one()
    assert held.source_set == ids["Fox"] and held.source_project is None
