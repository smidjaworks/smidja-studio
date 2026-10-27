"""Every failure is one shape, {code, message, params, errors}: a route's own 404 keeps its words,
only a path nothing answers reads "no such endpoint", a refused body lists every bad field, and a
Refusal keeps its code, status and params."""

from __future__ import annotations

from conftest import post_json
from fastapi import FastAPI
from fastapi.testclient import TestClient

from asset_workbench.web.errors import _missing, install_handlers
from sprite_workbench.web.errors import Refusal


def test_a_routes_own_404_reaches_the_page_in_its_words(workbench):
    status, body = post_json(
        workbench.base, "/describe/presets", {"id": "nobody", "name": "x", "text": "y"}
    )
    assert (status, body) == (
        404,
        {
            "code": "describe.preset_missing",
            "message": "no such preset",
            "params": {},
            "errors": [],
        },
    )


def test_a_path_nothing_answers_is_still_no_such_endpoint(workbench):
    status, body = post_json(workbench.base, "/no/such/thing", {})
    assert (status, body) == (
        404,
        {
            "code": "no_route",
            "message": "no such endpoint",
            "params": {"path": "/no/such/thing"},
            "errors": [],
        },
    )


def test_a_body_with_two_bad_fields_lists_both_and_leads_with_the_first(workbench):
    status, body = post_json(
        workbench.base, "/catalog/apply-template", {"character_id": 5, "clear_overrides": "nope"}
    )

    assert status == 400
    assert [(e["code"], e["field"]) for e in body["errors"]] == [
        ("validation.invalid", "character_id"),
        ("validation.invalid", "clear_overrides"),
    ]
    assert (body["code"], body["message"]) == (
        body["errors"][0]["code"],
        body["errors"][0]["message"],
    )


def _app() -> FastAPI:
    app = FastAPI()
    install_handlers(app)

    @app.post("/full")
    def full():
        raise Refusal(
            "board.limit_reached",
            "a game holds at most {max} boards; remove one first",
            status=409,
            max=8,
        )

    @app.post("/bad")
    def bad():
        raise ValueError("width must be positive")

    @app.post("/bug")
    def bug():
        raise RuntimeError("boom")

    return app


def test_a_refusal_keeps_its_code_its_status_and_the_values_its_sentence_is_built_from():
    answer = TestClient(_app()).post("/full")
    assert (answer.status_code, answer.json()) == (
        409,
        {
            "code": "board.limit_reached",
            "message": "a game holds at most 8 boards; remove one first",
            "params": {"max": 8},
            "errors": [],
        },
    )


def test_an_exception_without_a_code_gets_its_handlers_fallback():
    client = TestClient(_app(), raise_server_exceptions=False)
    bad = client.post("/bad")
    assert (bad.status_code, bad.json()["code"], bad.json()["message"]) == (
        400,
        "bad_request",
        "width must be positive",
    )
    bug = client.post("/bug")
    assert (bug.status_code, bug.json()["code"], bug.json()["params"]) == (
        500,
        "internal",
        {"type": "RuntimeError"},
    )


def test_a_key_error_says_its_sentence_and_a_bare_key_says_no_such_item():
    assert _missing(KeyError("no game abc")) == "no game abc"
    assert _missing(KeyError("render 3 is no longer held")) == "render 3 is no longer held"
    assert _missing(KeyError("3f2a9c")) == "no such item"
    assert _missing(KeyError("walk cycle")) == "no such item"
    assert _missing(KeyError(7)) == "no such item"
    assert _missing(KeyError()) == "no such item"
