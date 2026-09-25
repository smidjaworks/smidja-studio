"""The persisted library index: load/save round-tripping, entry shape,
relative paths inside a library, and the move/merge helpers relocation uses."""

from __future__ import annotations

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


def entry_kwargs(home, label="walk-cycle", project_id="abc123"):
    return {
        "project_path": home / "frames",
        "project_output_root": home / "out",
        "project_label": label,
        "project_id": project_id,
    }


def test_loading_a_missing_file_is_an_empty_list(tmp_path):
    assert gallery.load(tmp_path / "nope" / "library.json") == []


def test_loading_a_corrupt_file_is_an_empty_list(tmp_path):
    path = tmp_path / "library.json"
    path.write_text("not json", encoding="utf-8")
    assert gallery.load(path) == []


def test_loading_a_file_that_is_not_a_list_is_an_empty_list(tmp_path):
    path = tmp_path / "library.json"
    path.write_text("{}", encoding="utf-8")
    assert gallery.load(path) == []


def test_saving_and_loading_round_trips(tmp_path):
    output = tmp_path / "sheet.png"
    output.write_bytes(b"fake-png")
    path = tmp_path / "config" / "library.json"
    entries = [
        gallery.make_entry("pack", PACK_MANIFEST, output, **entry_kwargs(tmp_path))
    ]

    gallery.save(entries, path)

    assert path.is_file()
    assert gallery.load(path) == entries


def test_saving_writes_sorted_keys_so_an_index_in_a_repo_diffs_cleanly(tmp_path):
    path = tmp_path / "library.json"
    output = tmp_path / "sheet.png"
    output.write_bytes(b"x")

    gallery.save(
        [gallery.make_entry("pack", PACK_MANIFEST, output, **entry_kwargs(tmp_path))],
        path,
    )

    text = path.read_text(encoding="utf-8")
    assert text.index('"created"') < text.index('"file"')
    assert text.index('"file"') < text.index('"project_label"')


def test_default_path_is_the_workbench_home_until_a_library_is_set(monkeypatch, tmp_path):
    monkeypatch.setattr(gallery, "home", lambda: tmp_path / "wb")
    assert gallery.default_path() == tmp_path / "wb" / "library.json"


def test_the_index_of_a_library_lives_beside_its_files(tmp_path):
    assert (
        gallery.library_index_path(tmp_path / "assets")
        == tmp_path / "assets" / "library.json"
    )


def test_a_platform_config_dir_gallery_json_moves_in(monkeypatch, tmp_path):
    home = tmp_path / "wb"
    monkeypatch.setattr(gallery, "home", lambda: home)
    monkeypatch.setattr(gallery, "legacy_home", lambda: tmp_path / "old")
    old = tmp_path / "old" / "gallery.json"
    output = tmp_path / "sheet.png"
    output.write_bytes(b"fake-png")
    entries = [
        gallery.make_entry("pack", PACK_MANIFEST, output, **entry_kwargs(tmp_path))
    ]
    gallery.save(entries, old)

    assert gallery.load(home / "library.json") == entries
    assert not old.exists()


def test_a_pack_entry_reads_sheet_metadata(tmp_path):
    output = tmp_path / "sheet.png"
    output.write_bytes(b"12345")

    entry = gallery.make_entry("pack", PACK_MANIFEST, output, **entry_kwargs(tmp_path))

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
        **entry_kwargs(tmp_path, label="jump", project_id=None),
    )

    assert entry["kind"] == "gif"
    assert entry["width"] == 64
    assert entry["height"] == 64
    assert entry["count"] == 12
    assert entry["project_id"] is None
    assert entry["project_label"] == "jump"


def test_an_entry_inside_a_library_stores_posix_paths_relative_to_it(tmp_path):
    root = tmp_path / "assets"
    output = root / "sheets" / "walk-cycle-capture.png"
    output.parent.mkdir(parents=True)
    output.write_bytes(b"12345")

    entry = gallery.make_entry(
        "pack", PACK_MANIFEST, output, **entry_kwargs(tmp_path), library_root=root
    )

    assert entry["file"] == "sheets/walk-cycle-capture.png"
    assert entry["manifest_file"] == "sheets/walk-cycle-capture.json"


def test_two_entries_never_collide_on_id(tmp_path):
    output = tmp_path / "sheet.png"
    output.write_bytes(b"x")
    a = gallery.make_entry("pack", PACK_MANIFEST, output, **entry_kwargs(tmp_path, label="a", project_id=None))
    b = gallery.make_entry("pack", PACK_MANIFEST, output, **entry_kwargs(tmp_path, label="b", project_id=None))
    assert a["id"] != b["id"]


# ---- relative paths, read back and written out -------------------------------


def test_resolved_writes_a_relative_entry_out_against_the_library_root(tmp_path):
    root = tmp_path / "assets"
    entry = {
        "id": "x",
        "file": "sheets/walk-cycle-capture.png",
        "manifest_file": "sheets/walk-cycle-capture.json",
    }

    resolved = gallery.resolved(entry, root)

    assert resolved["file"] == str(root / "sheets" / "walk-cycle-capture.png")
    assert resolved["manifest_file"] == str(root / "sheets" / "walk-cycle-capture.json")
    assert entry["file"] == "sheets/walk-cycle-capture.png"  # the original is untouched


def test_resolved_leaves_absolute_paths_alone(tmp_path):
    entry = {
        "id": "x",
        "file": str(tmp_path / "out" / "sheets" / "capture.png"),
        "manifest_file": str(tmp_path / "out" / "sheets" / "capture.json"),
    }

    assert gallery.resolved(entry, tmp_path / "assets") == entry


def test_merged_unions_by_id_and_keeps_what_was_already_there(tmp_path):
    kept = {"id": "kept", "file": "a"}
    same_id_newer = {"id": "kept", "file": "b"}
    arriving = {"id": "arriving", "file": "c"}

    assert gallery.merged([kept], [same_id_newer, arriving]) == [kept, arriving]
