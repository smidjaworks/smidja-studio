"""A set made the old way folded back into its source as a version (sets and characters canvas
2026-11-22, A1): offered once, its frames the next version there, its links, library sheets and
sheets following, and it removed; or kept, and not offered again."""

from __future__ import annotations

from pathlib import Path

from conftest import get_json, make_set, post_json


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
