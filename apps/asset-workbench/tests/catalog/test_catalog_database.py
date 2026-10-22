from concurrent.futures import ThreadPoolExecutor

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


def test_a_writing_session_may_end_on_another_thread_than_the_one_it_began_on(tmp_path):
    # FastAPI runs a generator dependency's start and its end as two jobs on the worker
    # pool, and nothing makes them the same thread. The writers' lock must not mind.
    # Not the `db` fixture: if the lock were left held, its close() would wait for ever.
    database = CatalogDatabase(tmp_path / "catalog.sqlite3")
    session = database.writing()
    with ThreadPoolExecutor(max_workers=1) as began, ThreadPoolExecutor(max_workers=1) as ended:
        began.submit(session.__enter__).result()
        ended.submit(session.__exit__, None, None, None).result()

    with database.writing():  # would wait for ever if the lock were still held
        pass
    database.close()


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
