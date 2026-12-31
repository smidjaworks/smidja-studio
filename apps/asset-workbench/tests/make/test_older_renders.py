"""Renders past the newest ``MAX_IMAGES`` that images.json holds: each is still the game's, read
from its assets row (features/make/filed_renders.py), by id and a page at a time."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import get_bytes, get_json, post_json, render

HELD = 3


@pytest.fixture
def older(workbench, monkeypatch):
    """Eight renders of a game whose images.json holds the newest three, oldest first."""
    monkeypatch.setattr("asset_workbench.features.make.generate_stage.MAX_IMAGES", HELD)
    render(workbench, count=8)
    entries = get_json(workbench.base, "/assets.json?rows=full&sort=oldest")["entries"]
    assert len(entries) == 8
    return sorted(entries, key=lambda entry: entry["prompt_index"])


def _pages(base, limit, total=8):
    """Every page of the renders, as the page reads them: older ones before the newer."""
    images, offset, sizes = [], 0, []
    while offset is not None:
        page = get_json(base, f"/generate/images.json?limit={limit}&offset={offset}")
        assert page["total"] == total
        images, offset = page["images"] + images, page["next"]
        sizes.append(page["count"])
    return images, sizes


def _ids(rows):
    return [row["render_id"] for row in rows]


def _index(workbench):
    return {i["id"] for i in get_json(workbench.base, "/generate/images.json?limit=3")["images"]}


@pytest.mark.parametrize("limit", [1, 2, 3, 5, 8, 100])
def test_the_pages_hold_every_render_once_in_the_order_made(workbench, older, limit):
    images, sizes = _pages(workbench.base, limit)

    assert [i["id"] for i in images] == _ids(older)
    assert max(sizes) <= limit


def test_renders_are_asked_for_by_id_however_old_and_an_unknown_one_is_left_out(workbench, older):
    old, new = older[0]["render_id"], older[-1]["render_id"]

    answer = get_json(workbench.base, f"/generate/images.json?ids={new},nope,{old}")

    assert [i["id"] for i in answer["images"]] == [new, old]
    assert answer["next"] is None and answer["count"] == 2
    assert get_json(workbench.base, "/generate/images.json?ids=")["images"] == []


@pytest.mark.parametrize("kept", [False, True])
def test_an_older_render_serves_its_picture_and_thumbnail_kept_or_not(workbench, older, kept):
    row = older[0]
    if kept:
        post_json(workbench.base, "/assets/state", {"ids": [row["id"]], "state": "kept"})
    assert row["render_id"] not in _index(workbench)

    for kind in ("image", "thumb"):
        body, _ = get_bytes(workbench.base, f"/generate/{kind}/{row['render_id']}")
        assert body


def test_an_older_render_says_how_it_was_made_as_a_newer_one_does(workbench, older):
    old, new = older[0]["render_id"], older[-1]["render_id"]

    images = get_json(workbench.base, f"/generate/images.json?ids={old},{new}")["images"]

    assert set(images[0]) == set(images[1])
    assert images[0]["params"]["workflow"] == "flux.json" and images[0]["media"] == "image"


def test_an_older_render_is_starred_and_tagged(workbench, older):
    old = older[0]["render_id"]

    status, marked = post_json(
        workbench.base, "/generate/mark", {"ids": [old], "starred": True, "add_tags": ["frost"]}
    )

    assert status == 200, marked
    [image] = get_json(workbench.base, f"/generate/images.json?ids={old}")["images"]
    assert image["starred"] is True and image["tags"] == ["frost"]
    [entry] = get_json(workbench.base, "/assets.json?rows=full&q=tag:frost")["entries"]
    assert entry["render_id"] == old and entry["starred"] is True


def test_an_older_render_is_deleted_with_its_file_and_its_row(workbench, older):
    row = older[0]

    status, answer = post_json(workbench.base, "/generate/delete", {"ids": [row["render_id"]]})

    assert status == 200 and answer["deleted"] == 1, answer
    assert not Path(row["file"]).exists()
    assert get_json(workbench.base, "/assets.json")["total"] == 7
    status, refused = post_json(workbench.base, "/generate/delete", {"ids": [row["render_id"]]})
    assert (status, refused["code"]) == (404, "render.missing")


def test_deleting_an_older_kept_render_leaves_the_librarys_file(workbench, older):
    row = older[0]
    post_json(workbench.base, "/assets/state", {"ids": [row["id"]], "state": "kept"})
    [kept] = get_json(workbench.base, "/assets.json?rows=full&q=state:kept")["entries"]

    status, _ = post_json(workbench.base, "/generate/delete", {"ids": [row["render_id"]]})

    assert status == 200 and Path(kept["file"]).is_file()
    images, _ = _pages(workbench.base, 5, total=7)
    assert row["render_id"] not in [image["id"] for image in images]
    assert get_bytes(workbench.base, f"/library/image/{kept['id']}")[0]
    assert get_json(workbench.base, "/assets.json?rows=full&q=state:kept")["total"] == 1


def test_removing_older_assets_deletes_a_renders_file_but_never_a_kept_one(workbench, older):
    waiting, kept = older[0], older[1]
    post_json(workbench.base, "/assets/state", {"ids": [kept["id"]], "state": "kept"})
    [entry] = get_json(workbench.base, "/assets.json?rows=full&q=state:kept")["entries"]

    status, answer = post_json(
        workbench.base, "/assets/remove", {"ids": [waiting["id"], kept["id"]]}
    )

    assert status == 200 and answer["left"] == []
    assert not Path(waiting["file"]).exists() and Path(entry["file"]).is_file()
    assert get_json(workbench.base, "/assets.json")["total"] == 6


def test_an_older_render_can_still_be_opened_from_the_history(workbench, older):
    row = older[0]
    post_json(workbench.base, "/assets/state", {"ids": [row["id"]], "state": "kept"})
    [kept] = get_json(workbench.base, "/assets.json?rows=full&q=state:kept")["entries"]

    item = get_json(workbench.base, f"/lineage.json?kind=library&id={kept['id']}")["item"]

    [parent] = item["parents"]
    assert (parent["node"]["id"], parent["node"]["state"]) == (row["render_id"], "held")
