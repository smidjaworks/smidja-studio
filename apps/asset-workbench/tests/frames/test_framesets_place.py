"""The frame sets place: the open game's sets and its footage's, sized and removable."""

from __future__ import annotations

from pathlib import Path

from conftest import get_json, post_json
from PIL import Image

from asset_workbench import frameset
from asset_workbench.features.catalog.catalog_links import used_by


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
    assert (found["frames"], found["picks"]) == (3, 1)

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
    assert get_json(bare_workbench.base, "/state.json")["build"] == {"sets": [], "active": None}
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
