import sqlite3

import pytest

from asset_workbench import gallery
from asset_workbench.services.catalog_database import CatalogDatabase
from asset_workbench.services.gallery_service import GalleryService


@pytest.fixture
def db(tmp_path):
    database = CatalogDatabase(tmp_path / "catalog.sqlite3")
    yield database
    database.close()


def test_appending_and_reading_entries(tmp_path, db):
    service = GalleryService(db)
    image = {"prompt": "a fox", "seed": 5, "label": "Fox"}
    kept = tmp_path / "fox.png"
    kept.write_bytes(b"\x89PNG")

    service.append([gallery.make_entry(image, kept, project_label="demo")])

    entries = service.annotated_entries()
    assert len(entries) == 1
    assert entries[0]["prompt"] == "a fox"
    assert entries[0]["seed"] == 5
    assert entries[0]["exists"] is True


def test_reading_an_empty_library_makes_no_file(tmp_path, db):
    service = GalleryService(db)

    assert service.annotated_entries() == []
    assert service.entry("nope") is None
    service.remove("nope")
    assert not db.exists()


def test_a_removed_entry_is_gone_and_a_missing_file_is_flagged(tmp_path, db):
    service = GalleryService(db)
    entry = gallery.make_entry({"prompt": "x"}, tmp_path / "gone.png", project_label="p")
    service.append([entry])

    assert service.annotated_entries()[0]["exists"] is False

    service.remove(entry["id"])
    assert service.annotated_entries() == []


def test_an_entry_reads_back_as_it_was_recorded_in_the_order_kept(tmp_path, db):
    service = GalleryService(db)
    first = {
        "id": "a1",
        "file": "a.png",
        "seed": None,
        "params": {"width": 64},
        "provenance": {"set": "walk"},
    }
    second = {"id": "b2", "file": "b.png", "kind": "sheet", "width": 128, "render_id": "r9"}
    service.append([first])
    service.append([second])

    assert [e["id"] for e in service.annotated_entries()] == ["a1", "b2"]
    assert service.entry("a1") == {**first, "starred": False, "tags": [], "state": "kept"}
    assert service.entry("b2") == {**second, "starred": False, "tags": [], "state": "kept"}
    assert service.annotated_entries()[0]["kind"] == "still"  # saved before kinds existed


def test_an_id_already_held_is_refused(tmp_path, db):
    service = GalleryService(db)
    service.append([{"id": "a1", "file": "a.png"}])

    with pytest.raises(ValueError):
        service.append([{"id": "a1", "file": "other.png"}])
    assert [e["file"] for e in service.annotated_entries()] == ["a.png"]


def test_a_saved_entry_carries_the_images_star_and_tags_and_can_be_marked(tmp_path, db):
    service = GalleryService(db)
    image = {"prompt": "a fox", "starred": True, "tags": ["frost"]}
    entry = gallery.make_entry(image, tmp_path / "fox.png", project_label="demo")
    service.append([entry])

    assert service.annotated_entries()[0]["starred"] is True
    assert service.annotated_entries()[0]["tags"] == ["frost"]

    service.mark([entry["id"]], starred=False, add_tags=["redo", "alpha"])

    after = service.annotated_entries()[0]
    assert after["starred"] is False
    assert after["tags"] == ["frost", "redo", "alpha"]  # in the order given, not sorted


def test_marking_an_unknown_id_changes_nothing(tmp_path, db):
    service = GalleryService(db)
    service.append([{"id": "a1", "file": "a.png"}])

    with pytest.raises(KeyError):
        service.mark(["a1", "zz"], starred=True)
    assert service.entry("a1")["starred"] is False


def test_a_file_already_in_the_library_is_updated_in_place(tmp_path, db):
    service = GalleryService(db)
    service.append(
        [
            {
                "id": "s1",
                "file": "sheet.png",
                "kind": "sheet",
                "count": 4,
                "tags": ["idle"],
                "starred": True,
            }
        ]
    )
    service.append([{"id": "s2", "file": "other.png"}])

    # Packed again to the same file.
    service.append(
        [{"id": "s3", "file": "sheet.png", "kind": "sheet", "count": 6, "tags": ["fox"]}]
    )

    entries = service.annotated_entries()
    assert [e["id"] for e in entries] == ["s1", "s2"]
    assert (entries[0]["count"], entries[0]["starred"], entries[0]["tags"]) == (
        6,
        True,
        ["idle", "fox"],
    )
    assert service.id_of("sheet.png") == "s1" and service.id_of("nothing.png") is None


def test_removing_an_entry_takes_its_tags_with_it(tmp_path, db):
    service = GalleryService(db)
    service.append([{"id": "a1", "file": "a.png", "tags": ["fox", "red"]}])

    service.remove("a1")

    with sqlite3.connect(db.path) as raw:
        assert raw.execute("select count(*) from library_tags").fetchone() == (0,)


def test_a_sheet_s_tags_are_its_frames_renders_most_shared_first():
    carried = {"a": ["red", "fox"], "b": ["fox"], "c": ["fox", "blue"]}

    # A frame imported from disk (no render) and one whose render has no row bring none.
    assert gallery.frame_tags(["a", None, "b", "gone", "c"], carried) == ["fox", "red", "blue"]
