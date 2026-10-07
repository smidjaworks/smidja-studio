"""The one-time copy of sprite-workbench's state into this app."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from PIL import Image

from asset_workbench import gallery, migrate, projects, settings
from asset_workbench.studio import Studio


@pytest.fixture()
def old(tmp_path: Path) -> Path:
    """A sprite-workbench home with one project, two library entries and a library folder."""
    home = tmp_path / "sprite-home"
    home.mkdir()
    frames = tmp_path / "capture"
    frames.mkdir()
    for index in range(3):
        Image.new("RGB", (8, 8), (index * 40, 0, 0)).save(frames / f"frame_{index}.png")

    library = tmp_path / "sprite-library"
    (library / "sheets").mkdir(parents=True)
    Image.new("RGB", (16, 8)).save(library / "sheets" / "capture-capture.png")
    (home / "projects.json").write_text(
        json.dumps(
            [
                {
                    "id": "abc123def456",
                    "path": str(frames),
                    "output_root": str(tmp_path / "out"),
                    "label": "capture",
                    "created": "2026-01-01T00:00:00+00:00",
                    "last_opened": None,
                }
            ]
        )
    )
    (home / "settings.json").write_text(json.dumps({"library_path": str(library)}))
    (library / "library.json").write_text(
        json.dumps(
            [
                {
                    "id": "s1",
                    "kind": "sheet",
                    "file": "sheets/capture-capture.png",
                    "manifest_file": "sheets/capture-capture.json",
                    "width": 16, "height": 8, "count": 3, "file_size": 99,
                    "created": "2026-01-02T00:00:00+00:00",
                    "project_label": "capture",
                },
                {
                    "id": "a1",
                    "kind": "gif",
                    "file": str(tmp_path / "anim.gif"),
                    "manifest_file": None,
                    "width": 8, "height": 8, "count": 3, "file_size": 50,
                    "created": "2026-01-03T00:00:00+00:00",
                    "project_label": "capture",
                },
            ]
        )
    )
    return home


def run(old: Path, tmp_path: Path):
    return migrate.migrate(
        source=old,
        projects_path=tmp_path / "projects.json",
        library_path=tmp_path / "library.json",
        settings_path=tmp_path / "settings.json",
        marker_path=tmp_path / "marker.json",
    )


def test_projects_libraries_and_the_library_folder_come_across(old, tmp_path):
    summary = run(old, tmp_path)

    assert summary == {"projects": 1, "library": 2, "library_folder": True}
    [project] = projects.load(tmp_path / "projects.json")
    assert project["id"] == "abc123def456"
    assert project["frames"] == project["path"]
    assert project["output_root"] == str(tmp_path / "out")

    entries = {e["id"]: e for e in gallery.load(tmp_path / "library.json")}
    assert entries["s1"]["kind"] == "sheet"
    # A relative path is resolved against sprite-workbench's library folder.
    assert Path(entries["s1"]["file"]) == tmp_path / "sprite-library" / "sheets" / "capture-capture.png"
    assert entries["a1"]["kind"] == "animation" and entries["a1"]["format"] == "gif"
    assert entries["a1"]["project"] == "capture"
    assert settings.load(tmp_path / "settings.json")["library_path"] == str(tmp_path / "sprite-library")


def test_the_old_files_are_left_exactly_as_they_were(old, tmp_path):
    before = {p.name: p.read_bytes() for p in old.iterdir()}
    index = tmp_path / "sprite-library" / "library.json"
    index_before = index.read_bytes()

    run(old, tmp_path)

    assert {p.name: p.read_bytes() for p in old.iterdir()} == before
    assert index.read_bytes() == index_before


def test_a_second_run_copies_nothing_and_never_duplicates(old, tmp_path):
    run(old, tmp_path)

    assert run(old, tmp_path) is None
    assert len(projects.load(tmp_path / "projects.json")) == 1
    assert len(gallery.load(tmp_path / "library.json")) == 2


def test_entries_already_here_are_not_replaced(old, tmp_path):
    existing = projects.make_entry(tmp_path / "capture", label="mine")
    projects.save([existing], tmp_path / "projects.json")
    gallery.save([{"id": "s1", "file": "keep-me.png", "label": "mine"}], tmp_path / "library.json")
    settings.save({**settings.DEFAULTS, "library_path": "elsewhere"}, tmp_path / "settings.json")

    summary = run(old, tmp_path)

    assert summary == {"projects": 0, "library": 1, "library_folder": False}
    assert projects.load(tmp_path / "projects.json")[0]["label"] == "mine"
    kept = {e["id"]: e for e in gallery.load(tmp_path / "library.json")}
    assert kept["s1"]["file"] == "keep-me.png"
    assert settings.load(tmp_path / "settings.json")["library_path"] == "elsewhere"


def test_no_sprite_workbench_home_means_nothing_to_do(tmp_path):
    assert run(tmp_path / "nowhere", tmp_path) is None
    assert not (tmp_path / "marker.json").exists()


def test_a_migrated_project_opens_its_frame_folder_as_a_set(old, tmp_path):
    run(old, tmp_path)
    [entry] = projects.load(tmp_path / "projects.json")

    studio = Studio(entry["path"], entry["output_root"], entry["frames"])

    [only] = studio.sets()
    assert only["name"] == "capture" and only["count"] == 3 and only["external"] is True
    assert studio.bench("capture").pick.count == 3
    studio.open_set("capture")
    assert studio.state()["build"]["active"] == "capture"
