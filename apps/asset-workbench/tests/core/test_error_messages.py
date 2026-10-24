"""A 404 a route raised keeps its words; only a path nothing answers reads "no such endpoint"."""

from __future__ import annotations

from conftest import post_json

from asset_workbench.web.errors import _missing


def test_a_routes_own_404_reaches_the_page_in_its_words(workbench):
    status, body = post_json(workbench.base, "/describe/presets", {"id": "nobody", "name": "x", "text": "y"})
    assert (status, body) == (404, {"error": "no such preset"})


def test_a_path_nothing_answers_is_still_no_such_endpoint(workbench):
    assert post_json(workbench.base, "/no/such/thing", {}) == (404, {"error": "no such endpoint"})


def test_a_key_error_says_its_sentence_and_a_bare_key_says_no_such_item():
    assert _missing(KeyError("no game abc")) == "no game abc"
    assert _missing(KeyError("render 3 is no longer held")) == "render 3 is no longer held"
    assert _missing(KeyError("3f2a9c")) == "no such item"
    assert _missing(KeyError("walk cycle")) == "no such item"
    assert _missing(KeyError(7)) == "no such item"
    assert _missing(KeyError()) == "no such item"
