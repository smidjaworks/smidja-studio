"""Renaming a frame set: its folder and what the stages wrote move, and what names it follows."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import get_json, make_set, post_json
from PIL import Image

from asset_workbench import frameset, lineage
from asset_workbench.catalog.repository import CatalogRepository, LibraryRepository
from asset_workbench.features.catalog.catalog_service import CatalogService
from asset_workbench.projectdir import project_file
from asset_workbench.services import set_admin
from asset_workbench.services.catalog_database import for_project


def picture(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGBA", (8, 8)).save(path)


def write(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def built_outputs(out: Path, name: str) -> None:
    """What the stages write for a set: picks, cutouts, a sheet with its atlas and an engine
    file, an animation, a composed scene."""
    picture(out / "picked" / name / "frame_000.png")
    picture(out / "cutouts" / name / "frame_000.png")
    picture(out / "sheets" / f"{name}.png")
    write(
        out / "sheets" / f"{name}.json",
        {
            "sheet": {"image": f"{name}.png", "width": 8, "height": 8},
            "source": {"dir": f"../cutouts/{name}", "count": 1},
            "sets": [{"set": name, "folder": str(out / "cutouts" / name), "own": True}],
        },
    )
    (out / "sheets" / f"{name}.tres").write_text(f'path="res://{name}.png"', encoding="utf-8")
    picture(out / "anims" / f"{name}.gif")
    write(out / "anims" / f"{name}.json", {"source": {"dir": f"../cutouts/{name}"}})
    write(out / "compose" / f"{name}.json", {"layers": [{"set": name, "use": [0]}]})


def seed_the_game(folder: Path, name: str) -> None:
    """What names the set outside its folders: a catalog link, a sheet kept in assets as the
    project's own file, its history, and a recolour look made on it."""
    with for_project(folder).writing() as session:
        CatalogService(CatalogRepository(session)).save_character(
            {"name": "Fox", "portrait": {"kind": "frameset", "ref": name, "project": str(folder)}}
        )
        LibraryRepository(session).add(
            [
                {
                    "id": "sheet01",
                    "file": str(folder / "out" / "sheets" / f"{name}.png"),
                    "manifest_file": str(folder / "out" / "sheets" / f"{name}.json"),
                    "kind": "sheet",
                    "label": name,
                    "provenance": {"set": name, "project_path": str(folder)},
                }
            ]
        )
    child = lineage.node(lineage.ref("frameset", folder, name), label=name)
    parent = {**lineage.node(lineage.ref("render", folder, "r1"), label="r1"), "role": "frames of"}
    lineage.default(folder).record(child, [parent], op="build")
    key = lineage.key_of(lineage.ref("frameset", folder, name))
    project_file(folder, "recolours").write(
        {
            "v": 1,
            "looks": [{"name": "snow", "groups": {}, "table": {}, "set": name, "family": [key]}],
        }
    )


def test_the_open_set_moves_with_everything_built_from_it_and_what_names_it(workbench):
    folder = Path(workbench.project)
    out = folder / "out"
    make_set(folder, "walk")
    make_set(folder, "run")
    built_outputs(out, "walk")
    # run's sheet joins walk's frames in, and run was mirrored from walk.
    write(
        out / "sheets" / "run.json",
        {
            "sets": [
                {"set": "run", "own": True},
                {"set": "walk", "folder": str(out / "cutouts" / "walk")},
            ],
            "settings": {
                "knobs": {
                    "frame_order": {"walk": ["frame_000.png"]},
                    "left_out": {"walk": ["frame_001.png"]},
                }
            },
        },
    )
    # run's scene plays walk's frames, and one of walk's sheet animations.
    played = [{"set": "walk"}, {"set": "anim:walk:strut"}, {"set": "anim:walk"}]
    write(out / "compose" / "run.json", {"layers": played})
    run = frameset.set_path(folder, "run") / frameset.MANIFEST
    write(run, {**read(run), "source": {"kind": "mirror", "set": "walk"}})
    seed_the_game(folder, "walk")
    post_json(workbench.base, "/build/frames/open", {"name": "walk"})

    status, renamed = post_json(
        workbench.base, "/build/frames/sets/walk/rename", {"to": "hero-walk"}
    )

    assert status == 200, renamed
    assert (renamed["name"], renamed["was"], renamed["active"], renamed["links"]) == (
        "hero-walk",
        "walk",
        "hero-walk",
        1,
    )
    assert {s["name"] for s in renamed["sets"]} == {"hero-walk", "run"}
    assert read(frameset.set_path(folder, "hero-walk") / frameset.MANIFEST)["name"] == "hero-walk"
    assert not (folder / "frames" / "walk").exists()
    for moved in (
        "picked/hero-walk/frame_000.png",
        "cutouts/hero-walk/frame_000.png",
        "sheets/hero-walk.png",
        "sheets/hero-walk.tres",
        "anims/hero-walk.gif",
        "compose/hero-walk.json",
    ):
        assert (out / moved).is_file(), moved
    assert not (out / "picked" / "walk").exists() and not (out / "sheets" / "walk.png").exists()
    atlas = read(out / "sheets" / "hero-walk.json")
    assert atlas["sheet"]["image"] == "hero-walk.png"
    assert atlas["source"]["dir"] == "../cutouts/hero-walk"
    assert atlas["sets"][0]["set"] == "hero-walk"
    assert Path(atlas["sets"][0]["folder"]) == out / "cutouts" / "hero-walk"
    assert "hero-walk.png" in (out / "sheets" / "hero-walk.tres").read_text(encoding="utf-8")
    assert read(out / "anims" / "hero-walk.json")["source"]["dir"] == "../cutouts/hero-walk"
    assert read(out / "compose" / "hero-walk.json")["layers"][0]["set"] == "hero-walk"
    joined = read(out / "sheets" / "run.json")
    assert joined["sets"][1]["set"] == "hero-walk"
    assert joined["settings"]["knobs"] == {
        "frame_order": {"hero-walk": ["frame_000.png"]},
        "left_out": {"hero-walk": ["frame_001.png"]},
    }
    # anim:walk is an animation of the open sheet called walk, not the set.
    assert [layer["set"] for layer in read(out / "compose" / "run.json")["layers"]] == [
        "hero-walk",
        "anim:hero-walk:strut",
        "anim:walk",
    ]
    assert read(run)["source"]["set"] == "hero-walk"
    assert get_json(workbench.base, "/build/frames/footprint?name=hero-walk")["used_by"] == [
        "character Fox (portrait)"
    ]
    with for_project(folder).reading() as session:
        (entry,) = LibraryRepository(session).entries()
    assert entry["provenance"]["set"] == "hero-walk" and entry["label"] == "hero-walk"
    assert entry["file"] == str(out / "sheets" / "hero-walk.png")
    history = lineage.default(folder).walk(lineage.ref("frameset", folder, "hero-walk"), "up", 2)
    assert len(history["edges"]) == 1
    (look,) = project_file(folder, "recolours").read()["looks"]
    assert look["set"] == "hero-walk"
    assert look["family"] == [lineage.key_of(lineage.ref("frameset", folder, "hero-walk"))]


def test_a_closed_games_set_is_renamed_from_the_frame_sets_place(bare_workbench, tmp_path):
    meadow = tmp_path / "meadow"
    make_set(meadow, "meadow-walk")
    built_outputs(meadow / "out", "meadow-walk")
    seed_the_game(meadow, "meadow-walk")
    post_json(bare_workbench.base, "/projects/add", {"path": str(meadow)})

    status, renamed = post_json(
        bare_workbench.base,
        f"/framesets/rename?project={meadow}&name=meadow-walk",
        {"to": "meadow-stroll"},
    )

    assert status == 200, renamed
    assert (renamed["name"], renamed["active"], renamed["links"]) == ("meadow-stroll", None, 1)
    assert (meadow / "frames" / "meadow-stroll").is_dir()
    assert (meadow / "out" / "cutouts" / "meadow-stroll" / "frame_000.png").is_file()
    overview = get_json(bare_workbench.base, "/framesets/overview.json")
    (held,) = next(p for p in overview["projects"] if p["label"] == "meadow")["sets"]
    assert held["name"] == "meadow-stroll" and held["used_by"] == ["character Fox (portrait)"]


def test_a_footage_folder_keeps_its_name(workbench, tmp_path):
    footage = tmp_path / "clips"
    picture(footage / "a.png")
    post_json(workbench.base, "/sources/add", {"path": str(footage)})

    status, refused = post_json(workbench.base, "/build/frames/sets/clips/rename", {"to": "other"})

    assert status == 400 and refused["code"] == "frameset.rename_footage"
    assert (footage / "a.png").is_file()


def test_a_taken_bad_or_same_name_is_refused_and_nothing_moves(workbench):
    folder = Path(workbench.project)
    make_set(folder, "walk")
    make_set(folder, "run")
    picture(folder / "out" / "picked" / "walk" / "frame_000.png")

    def rename(to: str) -> tuple[int, str]:
        status, answer = post_json(workbench.base, "/build/frames/sets/walk/rename", {"to": to})
        return status, answer.get("code")

    assert rename("run") == (409, "frameset.exists")
    assert rename("../up") == (400, "frameset.bad_name")
    assert rename("walk") == (400, "frameset.rename_same")
    # An earlier set called jog left its picks behind: walk's would land on them.
    picture(folder / "out" / "picked" / "jog" / "frame_000.png")
    assert rename("jog") == (409, "frameset.outputs_taken")
    assert (folder / "frames" / "walk").is_dir()
    assert (folder / "out" / "picked" / "walk" / "frame_000.png").is_file()


def test_a_set_an_edit_waits_to_make_is_not_renamed_under_it(bare_workbench, tmp_path):
    meadow = tmp_path / "meadow"
    make_set(meadow, "walk")
    project_file(meadow, "queue").write(
        [{"id": "rq-1", "kind": "edit", "body": {"set": "walk"}, "state": "waiting", "label": ""}]
    )
    post_json(bare_workbench.base, "/projects/add", {"path": str(meadow)})

    status, refused = post_json(
        bare_workbench.base, f"/framesets/rename?project={meadow}&name=walk", {"to": "stroll"}
    )

    assert status == 409 and refused["code"] == "frameset.rename_queued"
    assert (meadow / "frames" / "walk").is_dir()


def test_a_rename_one_file_refuses_moves_nothing_and_can_be_asked_again(tmp_path, monkeypatch):
    folder, out = tmp_path / "game", tmp_path / "game" / "out"
    make_set(folder, "walk")
    built_outputs(out, "walk")
    before = {f.relative_to(folder) for f in folder.rglob("*")}
    rename = Path.rename

    def gif_open(self, target):
        if self.suffix == ".gif":
            raise PermissionError(13, "open in another program", str(self))
        return rename(self, target)

    with monkeypatch.context() as open_elsewhere:
        open_elsewhere.setattr(Path, "rename", gif_open)
        with pytest.raises(PermissionError):
            set_admin.rename(folder, out, "walk", "stroll")

    assert {f.relative_to(folder) for f in folder.rglob("*")} == before
    assert frameset.read_set(folder, "walk")["name"] == "walk"

    set_admin.rename(folder, out, "walk", "stroll")
    assert (out / "anims" / "stroll.gif").is_file() and not (folder / "frames" / "walk").exists()


@pytest.mark.parametrize("sheet", ["walk", "forest"])
def test_a_renamed_sets_sheet_still_reaches_its_copy_in_the_library_folder(
    workbench, tmp_path, sheet
):
    folder = Path(workbench.project)
    library = tmp_path / "kept"
    library.mkdir()
    post_json(workbench.base, "/settings", {"library_path": str(library)})
    make_set(folder, "walk")
    post_json(workbench.base, "/build/frames/open", {"name": "walk"})
    if sheet != "walk":
        post_json(workbench.base, "/build/sheets/new", {"name": sheet, "set": "walk"})

    def saved(**knobs: object) -> dict:
        status, answer = post_json(
            workbench.base,
            "/build/pack/save",
            {"mode": "grid", **knobs},
            headers={"X-Overwrite": "1"},
        )
        assert status == 200 and answer["note"] is None, answer
        return answer

    def entry() -> dict:
        (kept,) = [
            e
            for e in get_json(workbench.base, "/library.json")["entries"]
            if e["kind"] == "sheet" and Path(e["file"]).is_relative_to(library)
        ]
        return kept

    saved()
    before = entry()
    status, _ = post_json(workbench.base, "/build/frames/sets/walk/rename", {"to": "stroll"})
    assert status == 200

    moved = entry()
    assert moved["id"] == before["id"] and Path(moved["file"]).is_file()
    again = saved(padding=3)
    # The same entry and the same file: what names it plays the sheet as it is saved now.
    assert (entry()["id"], Path(again["library_copy"])) == (before["id"], Path(moved["file"]))
    assert len(list((library / "sheets").glob("*.png"))) == 1
