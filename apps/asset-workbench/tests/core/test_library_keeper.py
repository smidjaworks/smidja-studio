"""Keeping a file in the library (services/library_keeper.py): written whole, linked, appended."""

from __future__ import annotations

from asset_workbench import lineage
from asset_workbench.services.library_keeper import LibraryKeeper, library_node, write_whole


class Kept:
    def __init__(self) -> None:
        self.appended: list[dict] = []

    def append(self, entries: list[dict]) -> None:
        self.appended.extend(entries)


def test_a_file_or_bytes_is_written_whole_and_leaves_no_part_behind(tmp_path):
    source = tmp_path / "a.png"
    source.write_bytes(b"png")

    copied = write_whole(source, tmp_path / "library" / "b.png")
    written = write_whole(b"bytes", tmp_path / "library" / "c.png")

    assert copied.read_bytes() == b"png" and written.read_bytes() == b"bytes"
    assert sorted(p.name for p in (tmp_path / "library").iterdir()) == ["b.png", "c.png"]


def test_a_library_node_names_the_entry_by_its_library_kind():
    node = library_node({"id": "e1", "file": "x.png", "label": "fox", "kind": "still"})
    assert node["kind"] == "library" and node["id"] == "e1"
    assert node["media"] == "still" and node["label"] == "fox"


def test_an_entry_is_kept_with_the_origin_its_link_answers(monkeypatch):
    calls = []

    def link(game, child, parents, *, op, detail=None):
        calls.append((game, child["id"], op, detail))
        return {"op": op}

    monkeypatch.setattr(lineage, "link", link)
    gallery = Kept()
    entry = {"id": "e1", "file": "x.png", "kind": "sheet"}

    LibraryKeeper(gallery).keep(entry, [{"id": "s", "role": "packed from"}], op="pack", game="g")

    assert entry["origin"] == {"op": "pack"} and gallery.appended == [entry]
    assert calls == [("g", "e1", "pack", None)]


def test_no_parents_or_a_history_that_cannot_be_written_keeps_the_entry_without_an_origin(
    monkeypatch,
):
    monkeypatch.setattr(lineage, "link", lambda *a, **k: None)
    gallery = Kept()
    keeper = LibraryKeeper(gallery)

    alone = keeper.keep({"id": "a", "kind": "still"}, op="keep")
    unwritten = keeper.keep({"id": "b", "kind": "still"}, [{"id": "p"}], op="keep")

    assert "origin" not in alone and "origin" not in unwritten
    assert [e["id"] for e in gallery.appended] == ["a", "b"]
