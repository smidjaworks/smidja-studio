"""A route that works on a game takes the one its request named: another window on another game
must not pair one game's catalog with another's files."""

from __future__ import annotations

import typing
from types import SimpleNamespace

import pytest
from fastapi.routing import APIRoute
from starlette.requests import Request

from asset_workbench.features.catalog.routes import levels
from asset_workbench.features.gallery.routes import assets
from asset_workbench.studio import Studio
from asset_workbench.web import deps


def _studio_params(route: APIRoute) -> list[str]:
    hints = typing.get_type_hints(route.endpoint)
    return [name for name, hint in hints.items() if name != "return" and Studio in _parts(hint)]


def _parts(hint: object) -> tuple[object, ...]:
    return typing.get_args(hint) or (hint,)


def _pinned_request(pinned: object, other: object) -> Request:
    """A request whose address named ``pinned`` (web/game_scope.py), on a server that also serves
    ``other``."""
    app = SimpleNamespace(state=SimpleNamespace(registry=SimpleNamespace(current=lambda: other)))
    request = Request({"type": "http", "app": app, "headers": []})
    request.state.studio = request.state.named_studio = pinned
    return request


def _game_routes(router) -> list[APIRoute]:
    return [r for r in router.routes if isinstance(r, APIRoute) and _studio_params(r)]


@pytest.mark.parametrize(
    "route",
    [*_game_routes(assets.router), *_game_routes(levels.router)],
    ids=lambda r: f"{sorted(r.methods)[0]} {r.path}",
)
def test_a_routes_game_is_the_one_its_request_pinned(route, monkeypatch):
    monkeypatch.setattr(deps, "bind_lines", lambda state, studio: None)  # no lines to start here
    forest, meadow = object(), object()
    request = _pinned_request(forest, meadow)
    names = set(_studio_params(route))
    resolvers = [d.call for d in route.dependant.dependencies if d.name in names]

    assert resolvers
    assert all(call(request) is forest for call in resolvers)  # type: ignore[misc]


def test_a_level_split_reads_no_game_but_the_requests():
    """The split and the picture once looked a render up in whichever game was open then."""
    for route in levels.router.routes:
        if isinstance(route, APIRoute) and route.path in ("/split", "/picture"):
            assert "registry" not in typing.get_type_hints(route.endpoint)
