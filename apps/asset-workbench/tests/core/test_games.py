"""A project is a game: footage folders as its sources, and other games' libraries to copy from."""

from __future__ import annotations

from conftest import get_json, post_json
from PIL import Image

from asset_workbench.services.catalog_database import shared
from asset_workbench.services.gallery_service import GalleryService


def frames(folder, count=3):
    folder.mkdir(parents=True)
    for i in range(count):
        Image.new("RGB", (8, 8), "orange").save(folder / f"frame_{i:03d}.png")
    return folder


def test_a_footage_folder_opens_as_a_set_of_the_game_and_builds_into_its_own_out(
    workbench, tmp_path
):
    footage = frames(tmp_path / "clips" / "sleeping")

    status, answer = post_json(workbench.base, "/sources/add", {"path": str(footage)})

    assert status == 200 and answer["source"]["label"] == "sleeping"
    assert answer["source"]["output_root"] == str((footage / "out").resolve())
    sets = get_json(workbench.base, "/state.json")["build"]["sets"]
    assert [(s["name"], s["source"], s["count"]) for s in sets] == [("sleeping", "sleeping", 3)]
    post_json(workbench.base, "/build/frames/open", {"name": "sleeping"})
    post_json(workbench.base, "/build/pick/save", {"indices": [0, 2]})
    assert sorted(
        p.name
        for p in (footage / "out" / "versions" / "sleeping" / "2").iterdir()
        if p.suffix == ".png"
    ) == ["frame_000.png", "frame_002.png"]


def test_adding_the_same_folder_twice_keeps_one_and_the_games_own_folder_is_refused(
    workbench, tmp_path
):
    footage = frames(tmp_path / "clips" / "resting")
    post_json(workbench.base, "/sources/add", {"path": str(footage)})
    post_json(workbench.base, "/sources/add", {"path": str(footage)})

    assert len(get_json(workbench.base, "/sources.json")["sources"]) == 1
    status, body = post_json(workbench.base, "/sources/add", {"path": str(workbench.project)})
    assert status == 400 and "own folder" in body["message"]


def test_removing_footage_stops_reading_it_and_leaves_its_files(workbench, tmp_path):
    footage = frames(tmp_path / "clips" / "resting")
    added = post_json(workbench.base, "/sources/add", {"path": str(footage)})[1]["source"]
    post_json(workbench.base, "/build/frames/open", {"name": "resting"})

    status, answer = post_json(workbench.base, "/sources/remove", {"id": added["id"]})

    assert status == 200 and answer["sources"] == []
    state = get_json(workbench.base, "/state.json")["build"]
    assert state["sets"] == [] and state["active"] is None
    assert len(list(footage.iterdir())) == 3


def test_the_frame_sets_place_shows_the_game_and_its_footage_and_no_other_game(
    bare_workbench, tmp_path
):
    ids = {}
    for name in ("fox", "deer"):
        (tmp_path / name).mkdir()
        ids[name] = post_json(bare_workbench.base, "/projects/add", {"path": str(tmp_path / name)})[
            1
        ]["id"]
    post_json(bare_workbench.base, "/projects/open", {"id": ids["fox"]})
    post_json(
        bare_workbench.base, "/sources/add", {"path": str(frames(tmp_path / "clips" / "sleeping"))}
    )

    shown = get_json(bare_workbench.base, "/framesets/overview.json")["projects"]

    assert [(p["label"], [s["name"] for s in p["sets"]]) for p in shown] == [
        ("fox", []),
        ("sleeping", ["sleeping"]),
    ]


def two_games(bare_workbench, tmp_path):
    ids = {}
    for name in ("fox", "deer"):
        (tmp_path / name).mkdir()
        ids[name] = post_json(bare_workbench.base, "/projects/add", {"path": str(tmp_path / name)})[
            1
        ]["id"]
    return ids


def test_another_games_library_is_read_and_copied_into_the_open_one(bare_workbench, tmp_path):
    ids = two_games(bare_workbench, tmp_path)
    picture = tmp_path / "deer.png"
    Image.new("RGB", (8, 8), "brown").save(picture)
    post_json(bare_workbench.base, "/projects/open", {"id": ids["deer"]})
    GalleryService(shared(tmp_path / "deer" / ".asset-workbench" / "catalog.sqlite3")).append(
        [
            {
                "id": "d0",
                "file": str(picture),
                "prompt": "a deer",
                "project": "deer",
                "created": "2026-10-02T00:00:00",
            }
        ]
    )
    post_json(bare_workbench.base, "/projects/open", {"id": ids["fox"]})

    found = get_json(bare_workbench.base, f"/games/{ids['deer']}/library.json")
    assert [e["id"] for e in found["entries"]] == ["d0"]
    status, copied = post_json(
        bare_workbench.base, "/library/copy", {"game": ids["deer"], "ids": ["d0"]}
    )

    assert status == 200 and copied == {"copied": 1}
    assert [e["prompt"] for e in get_json(bare_workbench.base, "/library.json")["entries"]] == [
        "a deer"
    ]
    status, _ = post_json(bare_workbench.base, "/library/copy", {"game": ids["fox"], "ids": ["d0"]})
    assert status == 400  # the open game is not another game


def test_another_games_prompts_are_saved_in_the_open_ones_library(bare_workbench, tmp_path):
    ids = two_games(bare_workbench, tmp_path)
    post_json(bare_workbench.base, "/projects/open", {"id": ids["deer"]})
    post_json(
        bare_workbench.base,
        "/prompt-library/add",
        {"prompts": [{"prompt": "a deer at dawn", "label": "dawn"}]},
    )
    post_json(bare_workbench.base, "/projects/open", {"id": ids["fox"]})
    assert get_json(bare_workbench.base, "/prompt-library.json")["entries"] == []

    (prompt,) = get_json(bare_workbench.base, f"/games/{ids['deer']}/prompts.json")["entries"]
    status, _ = post_json(
        bare_workbench.base, "/prompt-library/copy", {"game": ids["deer"], "ids": [prompt["id"]]}
    )

    assert status == 200
    assert [
        (e["prompt"], e["label"])
        for e in get_json(bare_workbench.base, "/prompt-library.json")["entries"]
    ] == [("a deer at dawn", "dawn")]
