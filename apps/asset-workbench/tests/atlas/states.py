"""What the atlas holds: each state a place, a route and what to do there before it is frozen.

A state's `id` is its board's file name on the canvas, `page` the canvas page it sits on, `scene`
the game under it (landing: no game open; empty: a new game; filled: tests/atlas/seed.py).
Adding a state is a line here; `act` drives the page with Playwright from the route on.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass

from conftest import SRC
from e2e.conftest import open_activity, open_jobs
from playwright.sync_api import Page


@dataclass(frozen=True)
class State:
    id: str
    page: str
    title: str
    route: str
    scene: str = "filled"
    theme: str = "dusk"
    act: Callable[[Page], None] | None = None


NAV = json.loads((SRC / "ui/static/lib/nav.json").read_text("utf-8"))
PLACES = [(entry["id"], entry["path"]) for entry in NAV]
SETTINGS = [
    "connections", "comfyui", "llm", "model_prompts", "models", "library", "gallery",
    "programs", "appearance", "palettes", "features", "keys", "behaviour", "log", "updates",
]  # fmt: skip


def _places() -> list[State]:
    states = []
    for place, route in PLACES:
        for scene in ("empty", "filled"):
            states.append(State(f"{place}-{scene}", place, f"{place} · {scene}", route, scene))
        for theme in ("light", "dark"):
            title = f"{place} · {theme}"
            states.append(State(f"{place}-{theme}", "themes", title, route, theme=theme))
    return states


def _settings() -> list[State]:
    return [
        State(f"settings-{name}", "settings", f"settings › {name}", f"#/settings/{name}")
        for name in SETTINGS
    ]


DRAWERS = [
    State("drawer-jobs", "drawers", "jobs", "#/projects/generate", act=open_jobs),
    State("drawer-history", "drawers", "history", "#/projects/generate", act=open_activity),
]

STATES: list[State] = [
    State("landing", "landing", "no game open", "#/", scene="landing"),
    *_places(),
    *_settings(),
    *DRAWERS,
]
