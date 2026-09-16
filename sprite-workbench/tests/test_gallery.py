"""The persisted gallery: load/save round-tripping and entry shape."""

from __future__ import annotations

from pathlib import Path

from sprite_workbench import gallery

PACK_MANIFEST = {
    "sheet": {"width": 512, "height": 256, "layout": "grid"},
    "source": {"count": 24},
    "occupancy": 0.8,
}

ANIMATE_MANIFEST = {
    "animation": {
        "format": "gif",
        "width": 64,
        "height": 64,
        "frames": 12,
        "duration_ms": 1200,
        "loop": 0,
    },
}


def test_loading_a_missing_file_is_an_empty_list(tmp_path):
    assert gallery.load(tmp_path / "nope" / "gallery.json") == []


def test_loading_a_corrupt_file_is_an_empty_list(tmp_path):
    path = tmp_path / "gallery.json"
    path.write_text("not json", encoding="utf-8")
    assert gallery.load(path) == []


def test_loading_a_file_that_is_not_a_list_is_an_empty_list(tmp_path):
    path = tmp_path / "gallery.json"
    path.write_text("{}", encoding="utf-8")
    assert gallery.load(path) == []


def test_saving_and_loading_round_trips(tmp_path):
    output = tmp_path / "sheet.png"
    output.write_bytes(b"fake-png")
    path = tmp_path / "config" / "gallery.json"
    entries = [
        gallery.make_entry(
            "pack",
            PACK_MANIFEST,
            output,
            project_path=tmp_path / "frames",
            project_output_root=tmp_path / "out",
            project_label="walk-cycle",
            project_id="abc123",
        )
    ]

    gallery.save(entries, path)

    assert path.is_file()
    assert gallery.load(path) == entries


def test_a_pack_entry_reads_sheet_metadata(tmp_path):
    output = tmp_path / "sheet.png"
    output.write_bytes(b"12345")

    entry = gallery.make_entry(
        "pack",
        PACK_MANIFEST,
        output,
        project_path=tmp_path / "frames",
        project_output_root=tmp_path / "out",
        project_label="walk-cycle",
        project_id="abc123",
    )

    assert entry["kind"] == "sheet"
    assert entry["width"] == 512
    assert entry["height"] == 256
    assert entry["count"] == 24
    assert entry["file_size"] == 5
    assert entry["file"] == str(output)
    assert entry["manifest_file"] == str(output.with_suffix(".json"))
    assert entry["project_id"] == "abc123"
    assert entry["project_label"] == "walk-cycle"
    assert len(entry["id"]) == 12
    assert entry["created"]


def test_an_animate_entry_reads_animation_metadata(tmp_path):
    output = tmp_path / "jump.gif"
    output.write_bytes(b"gif-bytes!")

    entry = gallery.make_entry(
        "animate",
        ANIMATE_MANIFEST,
        output,
        project_path=tmp_path / "frames",
        project_output_root=tmp_path / "out",
        project_label="jump",
        project_id=None,
    )

    assert entry["kind"] == "gif"
    assert entry["width"] == 64
    assert entry["height"] == 64
    assert entry["count"] == 12
    assert entry["project_id"] is None
    assert entry["project_label"] == "jump"


def test_two_entries_never_collide_on_id(tmp_path):
    output = tmp_path / "sheet.png"
    output.write_bytes(b"x")
    a = gallery.make_entry(
        "pack", PACK_MANIFEST, output,
        project_path=tmp_path, project_output_root=tmp_path,
        project_label="a", project_id=None,
    )
    b = gallery.make_entry(
        "pack", PACK_MANIFEST, output,
        project_path=tmp_path, project_output_root=tmp_path,
        project_label="b", project_id=None,
    )
    assert a["id"] != b["id"]


def test_default_path_branches_on_platform(monkeypatch, tmp_path):
    monkeypatch.setattr(gallery.sys, "platform", "win32")
    monkeypatch.setenv("APPDATA", str(tmp_path / "roaming"))
    assert gallery.default_path() == tmp_path / "roaming" / "sprite-workbench" / "gallery.json"

    monkeypatch.setattr(gallery.sys, "platform", "darwin")
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "mac-home")
    assert (
        gallery.default_path()
        == tmp_path / "mac-home" / "Library" / "Application Support" / "sprite-workbench" / "gallery.json"
    )

    monkeypatch.setattr(gallery.sys, "platform", "linux")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    assert gallery.default_path() == tmp_path / "xdg" / "sprite-workbench" / "gallery.json"
