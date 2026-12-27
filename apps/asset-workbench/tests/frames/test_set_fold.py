"""A set made the old way folded back into its source as versions (sets and characters canvas
2026-11-22, A1): offered once, its versions the next ones there, its links, library sheets and
sheets following, what names it on disk naming its source, and it removed; or kept, and not
offered again."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from conftest import get_answer, get_json, make_set, post_json

from asset_workbench.catalog.repository import CatalogRepository
from asset_workbench.features.catalog.catalog_service import CatalogService
from asset_workbench.features.frames import set_fold
from asset_workbench.features.frames.build_flow import BuildFlow
from asset_workbench.features.frames.layers import StudioLayers
from asset_workbench.keystore import InMemoryKeyStore
from asset_workbench.services.catalog_database import (
    GameDatabase,
    close_shared,
    for_project,
    shared,
)
from asset_workbench.services.gallery_service import GalleryService
from asset_workbench.services.registry import Registry
from asset_workbench.services.settings_service import SettingsService
from sprite_workbench import work as kept_work


def sets_by_name(base: str) -> dict[str, dict]:
    return {s["name"]: s for s in get_json(base, "/build/frames/sets")["sets"]}


def made_the_old_way(base: str, folder: Path) -> dict[str, dict]:
    """``walk`` and ``walk-nobg``, made from it as a set of its own, as before A1."""
    post_json(base, "/catalog/characters/save", {"name": "Nobody"})  # the catalog file
    make_set(folder, "walk")
    post_json(base, "/build/frames/open", {"name": "walk"})
    status, made = post_json(
        base,
        "/build/frames/derive",
        {"op": "remove-background", "knobs": {"method": "smooth"}, "into": "set"},
    )
    assert status == 200 and made["name"] == "walk-nobg", made
    return sets_by_name(base)


def test_a_set_made_the_old_way_is_offered_to_fold_into_its_source(workbench):
    sets = made_the_old_way(workbench.base, Path(workbench.project))

    assert sets["walk-nobg"]["fold"] == {
        "into": "walk",
        "into_id": sets["walk"]["id"],
        "version": 2,
        "last": 2,
    }
    assert sets["walk"]["fold"] is None
    # A mirror is another thing, never offered.
    post_json(workbench.base, "/build/frames/mirror", {"name": "walk-left", "source": "walk"})
    assert sets_by_name(workbench.base)["walk-left"]["fold"] is None


def test_folding_makes_its_frames_the_next_version_and_its_links_and_sheets_follow(workbench):
    folder = Path(workbench.project)
    sets = made_the_old_way(workbench.base, folder)
    child, parent = sets["walk-nobg"]["id"], sets["walk"]["id"]
    status, fox = post_json(
        workbench.base,
        "/catalog/characters/save",
        {"name": "Fox", "portrait": {"kind": "frameset", "set_id": child}},
    )
    assert status == 200, fox
    # Its own sheet, packed while it is open.
    assert post_json(workbench.base, "/build/pack/save", {"mode": "grid"})[0] == 200

    status, answer = post_json(
        workbench.base, "/build/frames/sets/walk-nobg/fold", {"answer": "fold"}
    )

    assert status == 200, answer
    folded = answer["folded"]
    assert folded["set"] == "walk" and folded["links"] == 1 and folded["sheets"] == ["walk-nobg"]
    assert folded["versions"] == [2]
    version = folded["version"]
    assert (version["n"], version["by"], version["mark"], version["detail"]) == (
        2,
        "fold",
        "nobg",
        "was walk-nobg",
    )
    assert version["what"] == "background removed · smooth"
    assert answer["active"] == "walk"
    assert [s["name"] for s in answer["sets"]] == ["walk"]
    assert not (folder / "frames" / "walk-nobg").exists()
    # The portrait names the set it was folded into, at that version.
    (held,) = [
        c for c in get_json(workbench.base, "/catalog.json")["characters"] if c["id"] == fox["id"]
    ]
    portrait = held["portrait"]
    assert (portrait["set_id"], portrait["version"], portrait["ref"]) == (parent, 2, "walk")
    # Its sheet is walk's now, kept with its picture.
    sheets = {s["name"]: s for s in get_json(workbench.base, "/build/sheets")["sheets"]}
    assert sheets["walk-nobg"]["set"] == "walk"
    assert (workbench.project / "out" / "sheets" / "walk-nobg.png").is_file()
    state = get_json(workbench.base, "/build/state.json")
    assert state["versions"]["current"] == 2 and state["stages"]["pack"]["count"] == 3


def test_kept_the_set_stays_and_is_not_offered_again(workbench):
    made_the_old_way(workbench.base, Path(workbench.project))

    status, answer = post_json(
        workbench.base, "/build/frames/sets/walk-nobg/fold", {"answer": "keep"}
    )

    assert status == 200 and answer["folded"] is None
    sets = sets_by_name(workbench.base)
    assert sets["walk-nobg"]["fold"] is None and sets["walk-nobg"]["from"] == "walk"
    status, refused = post_json(
        workbench.base, "/build/frames/sets/walk-nobg/fold", {"answer": "fold"}
    )
    assert (status, refused["code"]) == (400, "frameset.fold_not_offered")
    status, refused = post_json(workbench.base, "/build/frames/sets/walk/fold", {"answer": "x"})
    assert (status, refused["code"]) == (400, "frameset.fold_answer")


# ---- what names the set, and what comes along ----------------------------------------------------


@pytest.fixture()
def game(tmp_path):
    """The game forest with ``walk``, ``walk-nobg`` made from it the old way, and ``torch``, the
    flow its saves go through, and a library folder that keeps a copy of each sheet."""
    registry = Registry(tmp_path / "projects.json")
    forest = tmp_path / "forest"
    make_set(forest, "walk", count=4)
    make_set(forest, "torch")
    entry = registry.add(forest)["id"]
    studio = registry.open(entry)
    with for_project(forest).writing():
        pass  # the game's catalog file, so its sets are rows
    studio.sets()
    made = studio.derive("remove-background", key={"method": "smooth"}, source="walk", into="set")
    assert made["name"] == "walk-nobg"
    db = GameDatabase(shared(tmp_path / "home" / "catalog.sqlite3"))
    settings = SettingsService(tmp_path / "settings.json", InMemoryKeyStore())
    (tmp_path / "library").mkdir()
    settings.update({"library_path": str(tmp_path / "library")})
    flow = BuildFlow(registry, GalleryService(db), settings, db)
    with registry.serving(entry, studio):
        yield flow, studio
    registry.close_all()
    close_shared()


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def picked(flow: BuildFlow, studio, name: str, indices: list[int]) -> None:
    """The next version of the set ``name``: these of its frames."""
    flow.pick(studio.bench(name), indices)


def test_a_folded_sheet_with_a_frame_left_off_keeps_its_animations_when_it_is_saved_again(game):
    flow, studio = game
    bench = studio.bench("walk-nobg")
    names = [p.name for p in bench.pack.paths]
    knobs = {"mode": "grid"}
    flow.pack(bench, {**knobs, "left_out": {"walk-nobg": [names[1]]}})
    flow.animate(bench, "strut", {"frames": [0, 2], "fps": 5})
    flow.animate(bench, "strut-left", {}, flip_of="strut")

    set_fold.fold_in(studio, "walk-nobg")

    studio.open_sheet("walk-nobg")
    walk = studio.bench("walk")
    assert (walk.name, walk.sheet_name) == ("walk", "walk-nobg")
    atlas = read(walk.sheet_output().with_suffix(".json"))
    assert atlas["sets"][0]["set"] == "walk"
    # The sheet is of the version its frames are now, and not behind it.
    assert not walk.sheet_behind()
    assert {s["name"]: s["version"] for s in studio.sheets()} == {"walk-nobg": 2}
    before = {a["name"]: (a["frames"], a["durations"]) for a in walk.animate.animations}
    again = flow.pack(walk, {**knobs, "left_out": {"walk": [names[1]]}}, overwrite=True)
    assert again["changed"] == []
    assert {"strut", "strut-left"} <= set(again["animations"])
    kept = {a["name"]: (a["frames"], a["durations"]) for a in walk.animate.animations}
    assert kept["strut"] == before["strut"]
    # Its copy in the library folder is still its own, renewed by the save.
    assert again["note"] is None and Path(again["library_copy"]).name == "forest-walk-nobg.png"


def test_another_sets_sheet_and_scene_that_hold_the_folded_set_name_its_source(game):
    flow, studio = game
    knobs = {"mode": "grid", "sets": [{"set": "walk-nobg", "animation": "glow"}]}
    flow.pack(studio.bench("torch"), knobs, layers=StudioLayers(studio))
    scene = studio.output_root / "compose" / "torch.json"
    layers = [{"set": "walk-nobg"}, {"set": "anim:walk-nobg:strut"}, {"set": "anim:strut"}]
    write(scene, {"layers": layers})

    set_fold.fold_in(studio, "walk-nobg")

    spans = {s["animation"]: s for s in read(studio.output_root / "sheets" / "torch.json")["sets"]}
    assert spans["glow"]["set"] == "walk"
    assert Path(spans["glow"]["folder"]) == studio.output_root / "versions" / "walk" / "2"
    assert [layer["set"] for layer in read(scene)["layers"]] == [
        "walk",
        "anim:walk:strut",
        "anim:strut",
    ]
    again = {"mode": "grid", "sets": [{"set": "walk", "animation": "glow"}]}
    saved = flow.pack(studio.bench("torch"), again, layers=StudioLayers(studio), overwrite=True)
    assert "glow" in saved["animations"] and saved["changed"] == []


def test_every_version_comes_along_with_the_links_and_the_sheet_on_the_one_they_named(game):
    flow, studio = game
    rows = studio.set_rows.by_name()
    picked(flow, studio, "walk", [0, 1, 2])  # walk's own v2
    picked(flow, studio, "walk-nobg", [0, 1])
    flow.pack(studio.bench("walk-nobg"), {"mode": "grid"})
    picked(flow, studio, "walk-nobg", [3])
    link = {"kind": "frameset", "set_id": rows["walk-nobg"]["id"], "version": 1}

    with for_project(studio.folder).writing() as session:
        CatalogService(CatalogRepository(session)).save_character({"name": "Fox", "portrait": link})
    offer = {s["name"]: s for s in studio.sets()}["walk-nobg"]["fold"]
    assert (offer["version"], offer["last"]) == (3, 5)

    folded = set_fold.fold_in(studio, "walk-nobg")

    assert folded["versions"] == [3, 4, 5] and folded["version"]["n"] == 5
    walk = studio.bench("walk").versions
    assert [(v.n, v.by, v.count, v.base, v.detail) for v in walk.all()][:3] == [
        (5, "pick", 1, 3, "was walk-nobg v3"),
        (4, "pick", 2, 3, "was walk-nobg v2"),
        (3, "fold", 4, 2, "was walk-nobg"),
    ]
    assert walk.current == 5
    held = studio.version_holds("walk")
    assert held[4]["why"] == "sheet" and held[3] == {"why": "link", "name": "Fox"}


def test_a_family_folded_from_its_end_keeps_every_step(game):
    _, studio = game
    studio.derive(
        "resize",
        size={"width": 4, "height": 4, "method": "nearest"},
        source="walk-nobg",
        into="set",
        name="walk-nobg-4",
    )
    set_fold.fold_in(studio, "walk-nobg-4")

    set_fold.fold_in(studio, "walk-nobg")

    marks = {v.n: (v.mark, v.count) for v in studio.bench("walk").versions.all()}
    assert marks == {1: (None, 4), 2: ("nobg", 4), 3: ("4", 4)}


def test_the_scene_moves_to_a_source_that_has_none_and_is_named_when_it_cannot(game):
    _, studio = game
    compose = studio.output_root / "compose"
    write(compose / "walk-nobg.json", {"layers": [{"set": "image:hat"}, {"set": "torch"}]})
    write(compose / "walk-nobg-images" / "hat.png", "a picture")
    nothing = {"hand_work": 0, "scenes": 0, "pictures": 0}
    assert set_fold.left_behind(studio, "walk-nobg") == nothing
    write(compose / "walk.json", {"layers": [{"set": "torch"}]})
    assert set_fold.left_behind(studio, "walk-nobg") == {**nothing, "scenes": 1, "pictures": 1}
    (compose / "walk.json").unlink()

    set_fold.fold_in(studio, "walk-nobg")

    assert [layer["set"] for layer in read(compose / "walk.json")["layers"]] == [
        "image:hat",
        "torch",
    ]
    assert (compose / "walk-images" / "hat.png").is_file()
    assert not list(compose.glob("walk-nobg*"))


def test_hand_work_not_saved_is_named_and_saved_it_comes_along(game):
    flow, studio = game
    bench = studio.bench("walk-nobg")
    spec = {"key": {"method": "smooth", "color": "#280000"}}
    kept_work.keep(bench.cutouts_folder(), bench.edit.paths, {1: spec})
    assert set_fold.left_behind(studio, "walk-nobg")["hand_work"] == 1

    flow.edit(bench, {1: spec}, overwrite=True)
    assert set_fold.left_behind(studio, "walk-nobg")["hand_work"] == 0
    set_fold.fold_in(studio, "walk-nobg")

    walk = studio.bench("walk")
    assert (walk.versions.current, walk.versions.edit_base) == (3, 2)
    assert list(walk.edit.work()["frames"]) == [1]


def test_what_a_fold_leaves_is_asked_over_http_and_refused_for_a_set_with_no_offer(workbench):
    made_the_old_way(workbench.base, Path(workbench.project))

    found = get_json(workbench.base, "/build/frames/sets/walk-nobg/fold")
    assert found == {"hand_work": 0, "scenes": 0, "pictures": 0}
    status, refused = get_answer(workbench.base, "/build/frames/sets/walk/fold")
    assert (status, refused["code"]) == (400, "frameset.fold_not_offered")


@pytest.mark.parametrize("stopped", ["a frame open elsewhere", "the catalog"])
def test_a_fold_that_is_stopped_changes_nothing_and_asked_again_adds_its_versions_once(
    game, monkeypatch, stopped
):
    flow, studio = game
    picked(flow, studio, "walk-nobg", [0, 1])
    write(studio.output_root / "compose" / "walk-nobg.json", {"layers": [{"set": "torch"}]})
    frames, rename = studio.folder / "frames" / "walk-nobg", os.rename

    def refused(source, target):
        if Path(source) == frames:
            raise PermissionError(13, "open in another program", str(source))
        return rename(source, target)

    def broken(*_args):
        raise PermissionError(13, "the catalog is locked")

    with monkeypatch.context() as held:
        if stopped == "the catalog":
            held.setattr(set_fold, "_named_in_catalog", broken)
        else:
            held.setattr(os, "rename", refused)
        for _ in range(2):
            with pytest.raises(PermissionError):
                set_fold.fold_in(studio, "walk-nobg")

    assert [v.n for v in studio.bench("walk").versions.all()] == [1]
    assert studio.bench("walk").versions.current == 1
    assert studio.bench("walk-nobg").versions.current == 2 and len(list(frames.glob("*.png"))) == 4
    assert (studio.output_root / "compose" / "walk-nobg.json").is_file()
    assert not list(studio.output_root.glob(".removing*"))

    set_fold.fold_in(studio, "walk-nobg")
    assert [v.detail for v in studio.bench("walk").versions.all()] == [
        "was walk-nobg v2",
        "was walk-nobg",
        None,
    ]
    assert not frames.exists() and (studio.output_root / "compose" / "walk.json").is_file()
