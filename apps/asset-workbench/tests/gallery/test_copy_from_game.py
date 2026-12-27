"""Copying another game's pictures brings each file too: what is here already is skipped, and
nothing done to a picture in one game reaches the other. Copies made before that listed the other
game's own file, which that game then leaves on the disk; copied again they get one of their own."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest
from conftest import get_json, open_game, png, post_json, render

from asset_workbench import lineage
from asset_workbench.keystore import InMemoryKeyStore
from asset_workbench.services.catalog_database import (
    FILENAME,
    GameDatabase,
    close_shared,
    release,
    shared,
)
from asset_workbench.services.gallery_service import GalleryService, shown_elsewhere
from asset_workbench.services.registry import Registry
from asset_workbench.services.saves import SaveFlow
from asset_workbench.services.settings_service import SettingsService
from asset_workbench.sources import norm_file


@pytest.fixture
def games(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[SimpleNamespace]:
    """Two listed games, deer and fox, with no library folder set; ``copy`` copies entries of
    deer's library into fox's."""
    registry = Registry(tmp_path / "projects.json")
    for name in ("deer", "fox"):
        (tmp_path / name).mkdir()
        registry.add(tmp_path / name)
    monkeypatch.setattr(lineage, "_active", None)
    monkeypatch.setattr(lineage, "_known", registry.games)
    gallery = GalleryService(GameDatabase(shared(tmp_path / "home" / FILENAME)))
    settings = SettingsService(tmp_path / "settings.json", InMemoryKeyStore())
    flow = SaveFlow(registry, gallery, settings)
    deer, fox = gallery.pinned(tmp_path / "deer"), gallery.pinned(tmp_path / "fox")
    studio = registry.open(next(e["id"] for e in registry.entries() if e["label"] == "fox"))
    yield SimpleNamespace(
        deer=deer,
        fox=fox,
        studio=studio,
        flow=flow,
        settings=settings,
        root=tmp_path,
        copy=lambda *ids: flow.copied_entries(
            studio, [deer.require(i) for i in ids], tmp_path / "deer"
        ),
    )
    registry.close_all()
    close_shared()


def kept(
    games: SimpleNamespace,
    entry_id: str,
    colour: tuple[int, int, int] = (200, 80, 40),
    atlas: dict[str, object] | None = None,
    **said: object,
) -> Path:
    """A picture of ``colour`` deer keeps as ``entry_id``, its file in a render's folder; a sheet's
    ``atlas`` beside it."""
    file = games.root / "deer" / "renders" / "run-1" / f"{entry_id}.png"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(png(colour=colour))
    if atlas is not None:
        manifest = file.with_suffix(".json")
        manifest.write_text(json.dumps(atlas), encoding="utf-8")
        said["manifest_file"] = str(manifest)
    games.deer.append([{"id": entry_id, "file": str(file), "prompt": "a deer", **said}])
    return file


def test_a_copy_is_a_file_of_this_game_under_an_id_of_its_own(games):
    file = kept(games, "d0", label="dawn", tags=["forest"], starred=True, seed=7, render_id="r0")

    assert games.copy("d0") == {"copied": 1, "already": 0, "gone": 0}

    (entry,) = games.fox.entries()
    assert entry["id"] != "d0"
    assert Path(entry["file"]).is_relative_to((games.root / "fox").resolve())
    assert Path(entry["file"]).read_bytes() == file.read_bytes()
    assert (entry["label"], entry["prompt"], entry["tags"]) == ("dawn", "a deer", ["forest"])
    assert entry["starred"] is True and entry["seed"] == 7
    # The render it was made as is deer's, never taken for one of fox's.
    assert entry["project_path"] == str((games.root / "deer").resolve())
    file.unlink()
    assert games.fox.annotated_entries()[0]["exists"] is True


def test_with_a_library_folder_the_copy_goes_there_too(games):
    folder = games.root / "library"
    games.settings.update({"library_path": str(folder)})
    kept(games, "d0")

    games.copy("d0")

    (entry,) = games.fox.entries()
    assert Path(entry["file"]).parent == folder.resolve()
    assert games.copy("d0") == {"copied": 0, "already": 1, "gone": 0}


def test_copied_again_a_picture_is_skipped_and_keeps_what_was_said_of_it_here(games):
    kept(games, "d0", label="dawn")
    games.copy("d0")
    (mine,) = games.fox.entries()
    games.fox.mark([mine["id"]], starred=True, tags=["mine"])

    assert games.copy("d0", "d0") == {"copied": 0, "already": 2, "gone": 0}

    (entry,) = games.fox.entries()
    assert entry["id"] == mine["id"] and entry["tags"] == ["mine"] and entry["starred"] is True


@pytest.mark.parametrize("folder", [None, "library"])
def test_a_copy_from_before_files_were_copied_gets_a_file_of_its_own_when_copied_again(
    games, folder
):
    if folder:
        games.settings.update({"library_path": str(games.root / folder)})
    file = kept(games, "s0", atlas={"animations": []}, kind="sheet")
    old = {k: v for k, v in games.deer.require("s0").items() if k != "label"}
    games.fox.append([{**old, "label": "mine", "tags": ["here"]}])

    assert games.copy("s0", "s0") == {"copied": 1, "already": 1, "gone": 0}

    (entry,) = games.fox.entries()
    assert (entry["id"], entry["label"], entry["tags"]) == ("s0", "mine", ["here"])
    own = Path(entry["file"])
    assert own.is_relative_to((games.root / (folder or "fox")).resolve())
    assert own.read_bytes() == file.read_bytes()
    assert (
        Path(entry["manifest_file"]) == own.with_suffix(".json")
        and own.with_suffix(".json").is_file()
    )
    # It has its own now: nothing to mend.
    assert games.copy("s0") == {"copied": 0, "already": 1, "gone": 0}


def test_a_picture_edited_in_place_since_comes_as_a_new_one_and_stops_nothing(games):
    file = kept(games, "d0")
    kept(games, "d1", colour=(0, 0, 200))
    # As copies were made before: deer's id and deer's file.
    games.fox.append([{"id": "d0", "file": str(file), "prompt": "a deer"}])
    edited = file.with_name("edited.png")
    edited.write_bytes(png(colour=(0, 200, 0)))
    before = {"id": "b0", "file": str(file), "label": "before", "state": "dropped"}
    games.deer.replace_file("d0", edited, before)

    assert games.copy("d0", "d1") == {"copied": 2, "already": 0, "gone": 0}

    first, second, third = games.fox.entries()
    assert first["id"] == "d0" and first["file"] == str(file)
    assert Path(second["file"]).read_bytes() == edited.read_bytes()
    assert len({first["id"], second["id"], third["id"]}) == 3


def test_a_picture_whose_file_is_gone_is_left_out_and_the_others_come(games):
    kept(games, "d0").unlink()
    kept(games, "d1", colour=(0, 0, 200))

    assert games.copy("d0", "d1") == {"copied": 1, "already": 0, "gone": 1}


def test_a_copy_dropped_here_comes_back(games):
    kept(games, "d0")
    games.copy("d0")
    (entry,) = games.fox.entries()
    games.fox.append([{**entry, "state": "dropped"}])
    assert games.fox.entries() == []

    assert games.copy("d0") == {"copied": 1, "already": 0, "gone": 0}
    assert [e["id"] for e in games.fox.entries()] == [entry["id"]]


def test_a_sheet_comes_with_its_manifest_and_stays_as_it_was_when_packed_again(games):
    atlas: dict[str, object] = {"sheet": {"file": "walk.png"}, "animations": [{"name": "walk"}]}
    file = kept(games, "s0", atlas=atlas, kind="sheet", count=4)

    games.copy("s0")
    file.write_bytes(png(colour=(9, 9, 9)))
    file.with_suffix(".json").write_text("{}", encoding="utf-8")

    (entry,) = games.fox.entries()
    manifest = Path(entry["manifest_file"])
    assert entry["kind"] == "sheet" and entry["count"] == 4
    assert manifest == Path(entry["file"]).with_suffix(".json")
    assert json.loads(manifest.read_text(encoding="utf-8")) == atlas


def test_a_still_and_a_sheet_of_the_same_bytes_are_two(games):
    kept(games, "d0")
    kept(games, "s0", kind="sheet")

    assert games.copy("d0", "s0") == {"copied": 2, "already": 0, "gone": 0}

    entries = games.fox.entries()
    assert [e["kind"] for e in entries] == ["still", "sheet"]
    assert entries[0]["file"] != entries[1]["file"]


def test_a_file_another_game_lists_is_found_without_touching_that_game(games):
    listed, own = kept(games, "d0"), kept(games, "d1", colour=(0, 0, 200))
    games.fox.append([{"id": "d0", "file": str(listed)}])
    catalog = games.root / "fox" / ".asset-workbench" / FILENAME
    deer = games.root / "deer"

    # Open in the server, its last writes still in the log beside it.
    assert shown_elsewhere(deer, [listed, own]) == {norm_file(listed)}

    # Let go: read as it lies, with nothing written there.
    release(catalog)
    held, there = catalog.read_bytes(), sorted(p.name for p in catalog.parent.iterdir())
    assert shown_elsewhere(deer, [listed, own]) == {norm_file(listed)}
    assert catalog.read_bytes() == held
    assert sorted(p.name for p in catalog.parent.iterdir()) == there


def test_a_library_that_cannot_be_read_holds_every_file(games):
    file = kept(games, "d0")
    catalog = games.root / "fox" / ".asset-workbench" / FILENAME
    release(catalog)
    catalog.parent.mkdir(exist_ok=True)
    catalog.write_bytes(b"no catalog at all" * 100)

    assert shown_elsewhere(games.root / "deer", [file]) == {norm_file(file)}


@pytest.mark.parametrize("route", ["/assets/remove", "/generate/delete"])
def test_a_render_another_game_lists_keeps_its_file_when_it_is_removed(
    bare_workbench, tmp_path, route
):
    wb = bare_workbench
    ids = {}
    for name in ("fox", "deer"):
        (tmp_path / name).mkdir()
        ids[name] = post_json(wb.root, "/projects/add", {"path": str(tmp_path / name)})[1]["id"]
    open_game(wb, ids["deer"])
    copied, own = render(wb, count=2)[:2]
    # As a copy was made before copying brought the file.
    GalleryService(shared(tmp_path / "fox" / ".asset-workbench" / FILENAME)).append(
        [{"id": copied["id"], "file": copied["file"], "prompt": "a deer"}]
    )
    both = {"ids": [copied["id"], own["id"]]}
    get_json(wb.base, "/assets.json")

    status, uses = post_json(wb.base, "/assets/uses", both)
    assert status == 200 and uses["other_games"] == 1
    status, answer = post_json(wb.base, route, both)

    assert status == 200 and answer["left"] == []
    assert Path(copied["file"]).is_file() and not Path(own["file"]).exists()
    if route == "/generate/delete":
        assert answer["in_library"] == 1
