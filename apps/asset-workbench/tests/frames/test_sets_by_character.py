"""The frame sets by character (sets and characters canvas 2026-11-23, C1): the overview says whose
each set is, what it was made from, its versions as kept and the version each sheet was packed
from, with the game's characters; *belongs to…* says whose a set is by hand."""

from __future__ import annotations

import json
from pathlib import Path

from conftest import get_json, make_set, post_json
from PIL import Image

from asset_workbench.services import sheets


def overview_sets(base: str) -> dict[str, dict]:
    (project,) = get_json(base, "/framesets/overview.json")["projects"]
    return {s["name"]: s for s in project["sets"]}


def walk_with_a_row(workbench) -> dict:
    """The set ``walk`` in a game with a catalog file, listed once so it has its row."""
    post_json(workbench.base, "/catalog/characters/save", {"name": "Nobody"})
    make_set(Path(workbench.project), "walk")
    (walk,) = get_json(workbench.base, "/build/frames/sets")["sets"]
    assert walk["id"]
    return walk


def test_the_overview_says_whose_each_set_is_and_names_the_games_characters(workbench):
    walk = walk_with_a_row(workbench)
    status, fox = post_json(
        workbench.base,
        "/catalog/characters/save",
        {"name": "Fox", "portrait": {"kind": "frameset", "set_id": walk["id"]}},
    )
    assert status == 200, fox
    status, ice = post_json(
        workbench.base, "/catalog/characters/variation", {"base_id": fox["id"], "name": "ice"}
    )
    assert status == 200, ice
    post_json(workbench.base, "/build/frames/mirror", {"name": "walk-left", "source": "walk"})

    found = get_json(workbench.base, "/framesets/overview.json")
    sets = overview_sets(workbench.base)

    characters = {c["name"]: c for c in found["projects"][0]["characters"]}
    assert characters["Fox"]["variant_of"] is None
    assert any(c["variant_of"] == fox["id"] for c in characters.values())
    assert sets["walk"]["character_id"] == fox["id"]
    left = sets["walk-left"]
    assert (left["made_from_set"], left["character_id"]) == (walk["id"], fox["id"])
    assert sets["walk"]["versions"] is None or sets["walk"]["versions"]["current"] >= 1


def test_belongs_to_gives_a_set_its_character_and_takes_it_away(workbench):
    folder = Path(workbench.project)
    walk = walk_with_a_row(workbench)
    status, fox = post_json(workbench.base, "/catalog/characters/save", {"name": "Fox"})
    assert status == 200, fox
    assert overview_sets(workbench.base)["walk"]["character_id"] is None

    status, row = post_json(
        workbench.base,
        f"/framesets/character?project={folder}",
        {"set_id": walk["id"], "character_id": fox["id"]},
    )

    assert status == 200, row
    assert (row["id"], row["character_id"]) == (walk["id"], fox["id"])
    assert overview_sets(workbench.base)["walk"]["character_id"] == fox["id"]
    bar = {s["name"]: s for s in get_json(workbench.base, "/build/frames/sets")["sets"]}
    assert bar["walk"]["character_id"] == fox["id"]

    # Without a project: the open game's catalog (the set bar's).
    status, row = post_json(workbench.base, "/framesets/character", {"set_id": walk["id"]})
    assert (status, row["character_id"]) == (200, None)


def test_belongs_to_refuses_a_character_or_a_set_the_game_does_not_have(workbench):
    folder = Path(workbench.project)
    walk = walk_with_a_row(workbench)

    status, refused = post_json(
        workbench.base,
        f"/framesets/character?project={folder}",
        {"set_id": walk["id"], "character_id": "nope1234"},
    )
    assert (status, refused["code"], refused["params"]) == (
        404,
        "frameset.unknown_character",
        {"id": "nope1234"},
    )
    status, refused = post_json(
        workbench.base, f"/framesets/character?project={folder}", {"set_id": "nope1234"}
    )
    assert (status, refused["code"]) == (404, "frameset.unknown")


def _sheet(output_root: Path, name: str, source_dir: str | None) -> None:
    folder = output_root / "sheets"
    folder.mkdir(parents=True, exist_ok=True)
    Image.new("RGBA", (8, 8)).save(folder / f"{name}.png")
    atlas = {
        "source": {"dir": source_dir, "count": 2},
        "frames": [{"name": "a"}, {"name": "b"}],
        "animations": [{"name": "idle"}, {"name": "scared"}],
    }
    (folder / f"{name}.json").write_text(json.dumps(atlas), encoding="utf-8")


def test_a_sheet_says_the_version_of_its_set_it_was_packed_from(tmp_path):
    out = tmp_path / "out"
    _sheet(out, "fox", "../versions/fox/6")
    _sheet(out, "deer", "../../frames/deer")
    _sheet(out, "owl", None)
    # Another set's folder says nothing of this set's versions.
    _sheet(out, "crow", "../versions/crow-nobg/6")
    _sheet(out, "hare", "../../frames/hare-nobg")

    rows = {r["name"]: r for r in sheets.list_sheets(out, ["fox", "deer", "owl", "crow", "hare"])}

    assert rows["fox"]["version"] == 6
    assert rows["deer"]["version"] == 1
    assert rows["owl"]["version"] is None
    assert rows["crow"]["version"] is None and rows["hare"]["version"] is None
    assert rows["fox"]["animation_names"] == ["idle", "scared"]
