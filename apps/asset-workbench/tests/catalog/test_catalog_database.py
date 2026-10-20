import pytest

from asset_workbench.catalog.repository import CatalogRepository, PromptRepository
from asset_workbench.services.catalog_database import CatalogDatabase


@pytest.fixture
def db(tmp_path):
    database = CatalogDatabase(tmp_path / "catalog.sqlite3")
    yield database
    database.close()


def test_reading_without_a_file_gives_no_session_and_makes_no_file(db):
    with db.reading() as session:
        assert session is None

    assert not db.exists()


def test_a_writing_session_that_raises_undoes_everything_it_did(db):
    with pytest.raises(RuntimeError):
        with db.writing() as session:
            CatalogRepository(session).save_area({"name": "Whispering Woods"})
            raise RuntimeError("the route failed")

    with db.reading() as session:
        assert [a["name"] for a in CatalogRepository(session).load()["areas"]] == []


def test_one_request_writing_a_prompt_and_a_catalog_row_commits_both(db):
    with db.writing() as session:
        CatalogRepository(session).save_area({"name": "Whispering Woods"})
        PromptRepository(session).add([{"prompt": "a deer"}], project="forest")

    with db.reading() as session:
        assert [a["name"] for a in CatalogRepository(session).load()["areas"]] == ["Whispering Woods"]
        assert [e["prompt"] for e in PromptRepository(session).search()["entries"]] == ["a deer"]


def test_one_request_that_fails_after_writing_both_keeps_neither(db):
    with pytest.raises(RuntimeError):
        with db.writing() as session:
            CatalogRepository(session).save_area({"name": "Whispering Woods"})
            PromptRepository(session).add([{"prompt": "a deer"}], project="forest")
            raise RuntimeError("the route failed")

    with db.reading() as session:
        assert CatalogRepository(session).load()["areas"] == []
        assert PromptRepository(session).search()["entries"] == []
