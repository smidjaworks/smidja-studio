from asset_workbench import gallery
from asset_workbench.services.gallery_service import GalleryService


def test_appending_and_reading_entries(tmp_path):
    index = tmp_path / "library.json"
    service = GalleryService(index)
    image = {"prompt": "a fox", "seed": 5, "label": "Fox"}
    kept = tmp_path / "fox.png"
    kept.write_bytes(b"\x89PNG")

    service.append([gallery.make_entry(image, kept, project_label="demo")])

    entries = service.annotated_entries()
    assert len(entries) == 1
    assert entries[0]["prompt"] == "a fox"
    assert entries[0]["exists"] is True


def test_a_removed_entry_is_gone_and_a_missing_file_is_flagged(tmp_path):
    index = tmp_path / "library.json"
    service = GalleryService(index)
    entry = gallery.make_entry({"prompt": "x"}, tmp_path / "gone.png", project_label="p")
    service.append([entry])

    assert service.annotated_entries()[0]["exists"] is False

    service.remove(entry["id"])
    assert service.annotated_entries() == []


def test_a_library_entry_without_an_id_or_file_is_skipped_not_fatal(tmp_path):
    index = tmp_path / "library.json"
    index.write_text(
        '[{"id": "a"}, "junk", {"file": "x"}, {"id": "ok", "file": "x.png"}]', encoding="utf-8"
    )
    service = GalleryService(index)

    assert [e["id"] for e in service.annotated_entries()] == ["ok"]
    assert service.entry("a") is None
