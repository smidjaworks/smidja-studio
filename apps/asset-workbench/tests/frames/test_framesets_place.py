"""The frame sets place: the open game's sets and its footage's, sized and removable."""

from __future__ import annotations

import json
from pathlib import Path

from conftest import get_json, post_json
from PIL import Image

from asset_workbench import frameset
from asset_workbench.catalog.repository import CatalogRepository
from asset_workbench.features.catalog.catalog_links import links_into, used_by
from asset_workbench.features.catalog.catalog_service import CatalogService
from asset_workbench.services import set_admin
from asset_workbench.services.catalog_database import for_project


def make_set(project: Path, name: str, count: int = 3) -> None:
    project.mkdir(parents=True, exist_ok=True)
    renders = []
    for i in range(count):
        file = project / f"r{i}.png"
        Image.new("RGBA", (8, 8), (i * 40, 0, 0, 255)).save(file)
        renders.append({"file": str(file), "id": f"{name}-{i}"})
    frameset.build_set(project, renders, name)


def two_projects(bare_workbench, tmp_path):
    """forest (opened) and meadow (listed, never opened), each with one set."""
    paths = {}
    for name in ("forest", "meadow"):
        make_set(tmp_path / name, f"{name}-walk")
        paths[name] = str(tmp_path / name)
    forest = post_json(bare_workbench.base, "/projects/add", {"path": paths["forest"]})[1]["id"]
    post_json(bare_workbench.base, "/projects/add", {"path": paths["meadow"]})
    post_json(bare_workbench.base, "/projects/open", {"id": forest})
    return paths


def test_the_overview_lists_the_open_games_sets_with_their_size(bare_workbench, tmp_path):
    paths = two_projects(bare_workbench, tmp_path)

    found = get_json(bare_workbench.base, "/framesets/overview.json")

    assert [p["label"] for p in found["projects"]] == ["forest"]
    (held,) = found["projects"][0]["sets"]
    assert held["name"] == "forest-walk" and held["count"] == 3 and held["bytes"] > 0
    assert held["used_by"] == []
    assert found["active"]["project"] == str(Path(paths["forest"]))

    one = get_json(bare_workbench.base, f"/framesets/overview.json?project={paths['forest']}")
    assert [p["label"] for p in one["projects"]] == ["forest"]


def test_a_set_built_in_a_footage_folder_is_removed_with_what_its_out_holds(
    bare_workbench, tmp_path
):
    two_projects(bare_workbench, tmp_path)
    footage = tmp_path / "clips"
    make_set(footage, "clips-walk")
    post_json(bare_workbench.base, "/sources/add", {"path": str(footage)})
    out = footage / "out" / "picked" / "clips-walk"
    out.mkdir(parents=True)
    Image.new("RGBA", (8, 8)).save(out / "frame_000.png")

    found = get_json(bare_workbench.base, f"/framesets/footprint?project={footage}&name=clips-walk")
    assert (found["frames"], found["versions"]) == (3, 1)

    status, gone = post_json(
        bare_workbench.base, f"/framesets?project={footage}&name=clips-walk", {}, method="DELETE"
    )

    assert status == 200 and gone["frames"] == 3
    assert not (footage / "frames" / "clips-walk").exists() and not out.exists()
    assert (tmp_path / "forest" / "frames" / "forest-walk").is_dir()


def test_another_games_set_is_not_reached_from_here(bare_workbench, tmp_path):
    paths = two_projects(bare_workbench, tmp_path)

    status, _ = post_json(
        bare_workbench.base,
        f"/framesets?project={paths['meadow']}&name=meadow-walk",
        {},
        method="DELETE",
    )

    assert status == 404
    assert (tmp_path / "meadow" / "frames" / "meadow-walk").is_dir()


def test_a_set_in_the_open_project_goes_through_its_studio(bare_workbench, tmp_path):
    paths = two_projects(bare_workbench, tmp_path)
    post_json(bare_workbench.base, "/build/frames/open", {"name": "forest-walk"})

    status, _ = post_json(
        bare_workbench.base,
        f"/framesets?project={paths['forest']}&name=forest-walk",
        {},
        method="DELETE",
    )

    assert status == 200
    assert get_json(bare_workbench.base, "/state.json")["build"] == {
        "sets": [],
        "active": None,
        "sheet": None,
    }
    assert get_json(bare_workbench.base, "/events.json")["events"][0]["kind"] == "removed"


def test_a_folder_that_is_not_a_known_project_and_a_missing_set_are_refused(
    bare_workbench, tmp_path
):
    paths = two_projects(bare_workbench, tmp_path)

    assert (
        post_json(
            bare_workbench.base,
            f"/framesets?project={tmp_path / 'elsewhere'}&name=x",
            {},
            method="DELETE",
        )[0]
        == 404
    )
    assert (
        post_json(
            bare_workbench.base,
            f"/framesets?project={paths['meadow']}&name=nope",
            {},
            method="DELETE",
        )[0]
        == 404
    )


def test_the_catalog_entries_that_link_to_a_set_are_named():
    snapshot = {
        "characters": [
            {
                "id": "c1",
                "name": "Fox",
                "portrait": {"kind": "frameset", "ref": "walk", "project": "/p"},
                "references": [{"kind": "library", "ref": "x"}],
            }
        ],
        "animations": [
            {
                "id": "a1",
                "name": "idle",
                "source": {"kind": "frameset", "ref": "walk", "project": "/other"},
            }
        ],
    }

    assert used_by(snapshot, "/p", "walk") == ["character Fox (portrait)"]
    assert used_by(snapshot, "/p", "run") == []


def test_a_slot_and_a_scene_are_named_under_their_owner():
    link = {"kind": "frameset", "ref": "walk", "project": "/p"}
    snapshot = {
        "characters": [{"id": "c1", "name": "Fox", "portrait": None, "references": []}],
        "anim_types": [{"id": "t1", "name": "run"}],
        "animations": [
            {
                "id": "a1",
                "character_id": "c1",
                "anim_type_id": "t1",
                "direction": "left",
                "source": link,
            }
        ],
        "scenes": [{"id": "s1", "character_id": "c1", "name": "sword swing", "source": link}],
    }

    assert used_by(snapshot, "/p", "walk") == [
        "animation Fox › run left (source)",
        "scene Fox › sword swing (source)",
    ]
    assert links_into(snapshot, "/p") == 2 and links_into(snapshot, "/elsewhere") == 0


def _fox_with_portrait(folder: Path, project: Path, name: str) -> None:
    """A character in the catalog of the game in ``folder`` whose portrait is ``project``'s set."""
    with for_project(folder).writing() as session:
        CatalogService(CatalogRepository(session)).save_character(
            {"name": "Fox", "portrait": {"kind": "frameset", "ref": name, "project": str(project)}}
        )


def test_the_footprint_names_the_catalog_entries_that_lose_the_set(bare_workbench, tmp_path):
    paths = two_projects(bare_workbench, tmp_path)
    forest = Path(paths["forest"])
    _fox_with_portrait(forest, forest, "forest-walk")

    by_folder = get_json(
        bare_workbench.base, f"/framesets/footprint?project={forest}&name=forest-walk"
    )
    open_set = get_json(bare_workbench.base, "/build/frames/footprint?name=forest-walk")

    assert by_folder["used_by"] == ["character Fox (portrait)"]
    assert open_set["used_by"] == ["character Fox (portrait)"]


def test_a_sets_scene_and_added_pictures_are_counted_and_go_with_it(tmp_path):
    folder = tmp_path / "forest"
    make_set(folder, "walk")
    make_set(folder, "run")
    out = folder / "out"
    kept = []
    for name in ("walk", "run"):
        (out / "compose" / f"{name}-images").mkdir(parents=True)
        (out / "compose" / f"{name}-drawn").mkdir()
        (out / "pack" / f"{name}-pictures").mkdir(parents=True)
        (out / "compose" / f"{name}.json").write_text("{}", encoding="utf-8")
        for held in (f"compose/{name}-images/hat.png", f"pack/{name}-pictures/coin.png"):
            Image.new("RGBA", (4, 4)).save(out / held)
        Image.new("RGBA", (4, 4)).save(out / "compose" / f"{name}-drawn" / "f0.png")
        kept.append(name)

    (out / "sheets").mkdir()
    spans = [{"set": "run", "first": 0, "count": 3}, {"set": "walk", "first": 3, "count": 3}]
    (out / "sheets" / "run.json").write_text(json.dumps({"sets": spans}), encoding="utf-8")
    (out / "sheets" / "walk.json").write_text(json.dumps({"sets": spans[1:]}), encoding="utf-8")
    Image.new("RGBA", (4, 4)).save(out / "sheets" / "walk.png")

    found = set_admin.footprint(folder, out, "walk")
    assert (found["scenes"], found["pictures"]) == (1, 2)
    assert found["joined_into"] == ["run"]
    assert set_admin.footprint(folder, out, "run")["joined_into"] == []
    sized = set_admin.breakdown(folder, out, "walk")
    assert sum(sized.values()) == set_admin.disk_bytes(folder, out, "walk")

    set_admin.remove(folder, out, "walk")

    assert sorted(p.name for p in (out / "compose").iterdir()) == [
        "run-drawn",
        "run-images",
        "run.json",
    ]
    assert [p.name for p in (out / "pack").iterdir()] == ["run-pictures"]
    assert [p.name for p in (out / "sheets").iterdir()] == ["run.json"]


def test_a_footage_folder_says_how_many_catalog_links_name_its_sets(bare_workbench, tmp_path):
    paths = two_projects(bare_workbench, tmp_path)
    footage = tmp_path / "clips"
    make_set(footage, "clips-walk")
    post_json(bare_workbench.base, "/sources/add", {"path": str(footage)})
    _fox_with_portrait(Path(paths["forest"]), footage, "clips-walk")

    (listed,) = get_json(bare_workbench.base, "/sources.json")["sources"]

    assert (listed["sets"], listed["used"]) == (1, 1)
