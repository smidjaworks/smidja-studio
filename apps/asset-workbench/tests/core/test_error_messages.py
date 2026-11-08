"""Every failure is one shape, {code, message, params, errors}: a route's own 404 keeps its words,
only a path nothing answers reads "no such endpoint", a refused body lists every bad field, and a
Refusal keeps its code, status and params."""

from __future__ import annotations

import logging

import pytest
from conftest import post_json
from fastapi import FastAPI
from fastapi.testclient import TestClient

from asset_workbench.web.errors import install_handlers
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

    @app.get("/gone")
    def gone():
        raise KeyError("3f2a9c")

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


@pytest.mark.parametrize("path", ["/bad", "/gone", "/bug"])
def test_a_builtin_nobody_turned_into_a_refusal_is_a_logged_500(path, caplog):
    client = TestClient(_app(), raise_server_exceptions=False)
    method = client.get if path == "/gone" else client.post
    with caplog.at_level(logging.ERROR, logger="asset_workbench.web.errors"):
        answer = method(path)
    kind = {"/bad": "ValueError", "/gone": "KeyError", "/bug": "RuntimeError"}[path]
    assert (answer.status_code, answer.json()["code"], answer.json()["params"]) == (
        500,
        "internal",
        {"type": kind},
    )
    assert [r.exc_info is not None for r in caplog.records] == [True]


def test_a_refusal_is_logged_at_info_and_never_as_an_error(caplog):
    with caplog.at_level(logging.INFO, logger="asset_workbench.web.errors"):
        TestClient(_app()).post("/full")
    assert [(r.levelname, "board.limit_reached" in r.getMessage()) for r in caplog.records] == [
        ("INFO", True)
    ]
