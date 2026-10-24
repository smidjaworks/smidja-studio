"""The ctrl+K palette's search: one question asked of projects, the catalog, every project's
frame sets, the library and the saved prompts, answered a few of each kind, best match first."""

from __future__ import annotations

import urllib.parse

from asset_workbench.web.routes.search import rank
from conftest import get_json, post_json, render
from frames.test_framesets_place import two_projects


def search(base, q, **params):
    return get_json(base, "/search.json?" + urllib.parse.urlencode({"q": q, **params}))["hits"]


def test_names_rank_whole_then_start_then_word_then_anywhere():
    assert rank("walk", "walk") == 0
    assert rank("walk-cycle", "walk") == 1
    assert rank("fox-walk", "walk") == 2
    assert rank("sidewalk", "walk") == 3
    assert rank("run", "walk") is None


def test_an_empty_question_has_no_hits(bare_workbench):
    assert search(bare_workbench.base, "  ") == []


def test_frame_sets_of_every_project_are_found_open_or_not(bare_workbench, tmp_path):
    paths = two_projects(bare_workbench, tmp_path)

    hits = search(bare_workbench.base, "walk")

    sets = [h for h in hits if h["kind"] == "frameset"]
    assert {(h["id"], h["project"]) for h in sets} == {
        ("forest-walk", paths["forest"]), ("meadow-walk", paths["meadow"]),
    }
    assert all("3 frames" in h["detail"] for h in sets)


def test_projects_and_their_sets_come_in_that_order(bare_workbench, tmp_path):
    two_projects(bare_workbench, tmp_path)

    hits = search(bare_workbench.base, "meadow")

    assert [(h["kind"], h["label"]) for h in hits] == [("project", "meadow"), ("frameset", "meadow-walk")]


def test_catalog_characters_are_found_by_name(workbench):
    _, made = post_json(workbench.base, "/catalog/characters/save", {"name": "Fox Girl", "role": "player"})

    hits = search(workbench.base, "fox")

    (character,) = [h for h in hits if h["kind"] == "character"]
    assert character["id"] == made["id"] and character["label"] == "Fox Girl"
    assert character["detail"] == "character · player"


def test_saved_prompts_and_library_entries_are_asked_in_their_own_query(workbench):
    post_json(workbench.base, "/prompt-library/add", {"prompts": [{"prompt": "a red fox in the snow", "label": "snow fox"}]})
    images = render(workbench, count=2)  # the fake writer answers "a sprite variation N"
    post_json(workbench.base, "/gallery/keep-all", {"ids": [i["id"] for i in images]})
    post_json(workbench.base, "/gallery/save", {})

    prompts = [h for h in search(workbench.base, "snow") if h["kind"] == "prompt"]
    kept = [h for h in search(workbench.base, "sprite") if h["kind"] == "library"]

    assert [(h["label"], h["text"]) for h in prompts] == [("snow fox", "a red fox in the snow")]
    # Five of each kind at most, newest first, labelled by their prompt when they have no label.
    assert len(kept) == 5 and all(h["label"].startswith("a sprite variation") for h in kept)
    assert all(h["detail"] == "still · library" for h in kept)


def test_each_kind_is_held_to_the_limit(bare_workbench, tmp_path):
    two_projects(bare_workbench, tmp_path)

    hits = search(bare_workbench.base, "walk", limit=1)

    assert [h["kind"] for h in hits] == ["frameset"]
