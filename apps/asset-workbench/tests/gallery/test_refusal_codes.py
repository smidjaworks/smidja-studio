"""One refusal code per meaning: every place that is asked for a library entry that is not there,
or a render the game no longer holds, says it with the same code (review 2026-11-19, batch 2)."""

from __future__ import annotations

import json
import urllib.error
import urllib.request

import pytest
from conftest import post_json

from asset_workbench.features.gallery import looks
from asset_workbench.services import tag_service
from sprite_workbench.web.errors import Invalid


def _get(base: str, path: str) -> tuple[int, dict]:
    try:
        with urllib.request.urlopen(base + path) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


def _asked(workbench, method: str, path: str, body: dict | None) -> tuple[int, dict]:
    if method == "GET":
        return _get(workbench.base, path)
    return post_json(workbench.base, path, body or {})


NO_ENTRY = [
    ("GET", "/library/image/nope", None),
    ("GET", "/catalog/sheet-animations?entry_id=nope", None),
    ("GET", "/catalog/played?entry_id=nope", None),
    ("GET", "/generate/own-prompt?library=nope", None),
    ("GET", "/recolour/picture/plan.json?library_id=nope", None),
    ("POST", "/generate/sources/keep", {"library_id": "nope"}),
    ("POST", "/tags/suggest", {"library_id": "nope"}),
    ("POST", "/assets/state", {"ids": ["nope"], "state": "kept"}),
    ("POST", "/assets/picture/turn", {"library_id": "nope", "steps": [{"op": "left"}]}),
    ("POST", "/board/picture", {"library_id": "nope"}),
    ("POST", "/catalog/assets/from-images", {"name": "Block", "library_ids": ["nope"]}),
]


@pytest.mark.parametrize(("method", "path", "body"), NO_ENTRY)
def test_a_library_entry_that_is_not_there_is_library_missing_everywhere(
    workbench, method, path, body
):
    status, refused = _asked(workbench, method, path, body)

    assert (status, refused["code"]) == (404, "library.missing"), refused
    assert refused["params"] == {"id": "nope"}


NO_RENDER = [
    ("POST", "/library/keep", {"render_ids": ["nope"]}),
    ("POST", "/board/picture", {"render_id": "nope"}),
    ("POST", "/tags/suggest", {"render_id": "nope"}),
    ("POST", "/agent/tools/add_picture", {"render_id": "nope"}),
]


@pytest.mark.parametrize(("method", "path", "body"), NO_RENDER)
def test_a_render_not_held_is_the_stages_render_missing_everywhere(workbench, method, path, body):
    status, refused = _asked(workbench, method, path, body)

    assert (status, refused["code"]) == (404, "render.missing"), refused
    assert refused["params"] == {"id": "nope"}


@pytest.mark.parametrize("blank", ["", "   "])
def test_a_blank_tag_is_tags_blank_in_the_tags_tab_and_on_a_look(blank):
    looks_held = {"groups": [{"summary": "a", "ids": ["r1"], "tag": "look-a"}]}

    with pytest.raises(Invalid) as on_a_look:
        looks.renamed(looks_held, 0, blank)
    with pytest.raises(Invalid) as in_the_tab:
        tag_service.one_required(blank)

    assert on_a_look.value.code == in_the_tab.value.code == "tags.blank"
