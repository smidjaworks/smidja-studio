"""A project is a game: footage folders as its sources, and the shared catalog split into games once."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing

from conftest import get_json, post_json
from PIL import Image

from asset_workbench import lineage
from asset_workbench.services.catalog_database import shared
from asset_workbench.services.gallery_service import GalleryService


def frames(folder, count=3):
    folder.mkdir(parents=True)
    for i in range(count):
        Image.new("RGB", (8, 8), "orange").save(folder / f"frame_{i:03d}.png")
    return folder


def rows(path, sql):
    with closing(sqlite3.connect(path)) as con:
        return con.execute(sql).fetchall()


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


def seed_home(home, project_label, extra_label=None):
    """The shared catalog of before: library rows filed by project label, a prompt, an area,
    and a history link between two library entries."""
    db = shared(home / "catalog.sqlite3")
    entries = [
        {
            "id": f"e{i}",
            "file": str(home / f"e{i}.png"),
            "prompt": "fox",
            "project": project_label,
            "created": f"2026-10-01T00:00:0{i}",
        }
        for i in range(3)
    ]
    if extra_label:
        entries.append(
            {
                "id": "lost",
                "file": str(home / "lost.png"),
                "prompt": "?",
                "project": extra_label,
                "created": "2026-10-01T00:01:00",
            }
        )
    GalleryService(db).append(entries)
    store = lineage.Lineage(db, home / "lineage-thumbs")
    store.record(
        lineage.node(lineage.ref("library", None, "e1"), label="e1"),
        [{**lineage.node(lineage.ref("library", None, "e0"), label="e0"), "role": "made from"}],
        op="edit",
    )
    return db


def test_with_shared_rows_the_split_is_proposed_with_footage_inside_its_game(
    bare_workbench, tmp_path
):
    fox = tmp_path / "fox"
    footage = frames(fox / "frames" / "sleeping")
    ids = {}
    for name, path, extra in (
        ("fox", fox, {}),
        ("sleeping", footage, {"output_root": str(footage / "out")}),
    ):
        ids[name] = post_json(bare_workbench.base, "/projects/add", {"path": str(path), **extra})[
            1
        ]["id"]
    seed_home(bare_workbench.home, "fox", extra_label="input")

    proposal = get_json(bare_workbench.base, "/games/merge.json")

    assert proposal["needed"] is True
    assert {r["label"]: r["becomes"] for r in proposal["rows"]} == {
        "fox": None,
        "sleeping": ids["fox"],
    }
    assert proposal["rest"] == [{"label": "input", "library": 1, "prompts": 0}]
    assert proposal["moves"]["library"] == 4


def test_making_one_game_moves_its_rows_files_its_footage_and_keeps_a_copy(
    bare_workbench, tmp_path
):
    fox = tmp_path / "fox"
    footage = frames(fox / "frames" / "sleeping")
    ids = {}
    for name, path in (("fox", fox), ("sleeping", footage)):
        ids[name] = post_json(bare_workbench.base, "/projects/add", {"path": str(path)})[1]["id"]
    seed_home(bare_workbench.home, "fox", extra_label="input")
    status, _ = post_json(bare_workbench.base, "/catalog/areas/save", {"name": "Whispering Woods"})
    assert status == 200

    status, done = post_json(
        bare_workbench.base, "/games/merge", {"becomes": {ids["sleeping"]: ids["fox"]}}
    )

    assert status == 200 and done["games"] == [ids["fox"]] and done["footage"] == [ids["sleeping"]]
    game_file = fox / ".asset-workbench" / "catalog.sqlite3"
    assert sorted(r[0] for r in rows(game_file, "SELECT id FROM library_entries")) == [
        "e0",
        "e1",
        "e2",
        "lost",
    ]
    assert rows(game_file, "SELECT name FROM areas") == [("Whispering Woods",)]
    assert rows(game_file, "SELECT count(*) FROM lineage_links") == [(1,)]
    assert rows(game_file, "SELECT count(*) FROM activity_events") == [(0,)]
    # The home's file is left as it was, beside a copy.
    assert rows(
        bare_workbench.home / "catalog.sqlite3", "SELECT count(*) FROM library_entries"
    ) == [(4,)]
    assert list(bare_workbench.home.glob("catalog.before-games-*.sqlite3"))
    assert [e["label"] for e in get_json(bare_workbench.base, "/projects.json")["entries"]] == [
        "fox"
    ]
    assert get_json(bare_workbench.base, "/projects/closed.json")["entries"] == []
    assert (
        json.loads((fox / ".asset-workbench" / "sources.json").read_text())[0]["label"]
        == "sleeping"
    )
    assert get_json(bare_workbench.base, "/games/merge.json")["needed"] is False

    post_json(bare_workbench.base, "/projects/open", {"id": ids["fox"]})
    library = get_json(bare_workbench.base, "/library.json")
    assert sorted(e["id"] for e in library["entries"]) == ["e0", "e1", "e2", "lost"]


def test_two_games_each_take_their_own_rows(bare_workbench, tmp_path):
    ids = {}
    for name in ("fox", "deer"):
        (tmp_path / name).mkdir()
        ids[name] = post_json(bare_workbench.base, "/projects/add", {"path": str(tmp_path / name)})[
            1
        ]["id"]
    db = seed_home(bare_workbench.home, "fox")
    GalleryService(db).append(
        [
            {
                "id": "d0",
                "file": str(bare_workbench.home / "d0.png"),
                "prompt": "deer",
                "project": "deer",
                "created": "2026-10-02T00:00:00",
            }
        ]
    )

    status, _ = post_json(
        bare_workbench.base, "/games/merge", {"becomes": {}, "rest_to": ids["deer"]}
    )

    assert status == 200
    fox_rows = rows(
        tmp_path / "fox" / ".asset-workbench" / "catalog.sqlite3", "SELECT id FROM library_entries"
    )
    deer_rows = rows(
        tmp_path / "deer" / ".asset-workbench" / "catalog.sqlite3", "SELECT id FROM library_entries"
    )
    assert sorted(r[0] for r in fox_rows) == ["e0", "e1", "e2"] and deer_rows == [("d0",)]


def test_footage_can_only_join_a_game_that_stays_one(bare_workbench, tmp_path):
    ids = {}
    for name in ("a", "b"):
        (tmp_path / name).mkdir()
        ids[name] = post_json(bare_workbench.base, "/projects/add", {"path": str(tmp_path / name)})[
            1
        ]["id"]

    status, body = post_json(
        bare_workbench.base, "/games/merge", {"becomes": {ids["a"]: ids["b"], ids["b"]: ids["a"]}}
    )

    assert status == 400 and "stays one" in body["message"]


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
