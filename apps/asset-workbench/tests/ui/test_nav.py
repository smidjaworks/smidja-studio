"""lib/nav.json declares the places rail's items; ui/nav_rail.tsx draws them and lib/route.js reads their paths."""

from __future__ import annotations

import json
import re

from asset_workbench.feature_registry import FEATURES
from asset_workbench.features.core.routes.static import STATIC

FIELDS = {
    "id",
    "label",
    "icon",
    "path",
    "title",
    "group",
    "heading",
    "half",
    "aliases",
    "feature",
    "guide",
}


def items() -> list[dict]:
    return json.loads((STATIC / "lib/nav.json").read_text(encoding="utf-8"))


def test_every_item_has_the_fields_the_rail_draws():
    for item in items():
        assert set(item) <= FIELDS, item["id"]
        assert {"id", "label", "icon", "path"} <= set(item), item
        assert re.fullmatch(r"[a-z]+", item.get("group", "foot")), item[
            "id"
        ]  # a class on the button


def test_headings_name_runs_in_the_rails_order():
    # Places rail canvas 2026-10-26, C: what the flow makes, what it keeps, what the game plans.
    order = [item["id"] for item in items()]
    assert order == [
        "board",
        "recipes",
        "generate",
        "edit",
        "sheet",
        "layers",
        "assets",
        "prompts",
        "catalog",
        "levels",
        "story",
        "sound",
        "game",
        "guide",
    ]
    assert {item["id"]: item["heading"] for item in items() if "heading" in item} == {
        "board": "make",
        "assets": "kept",
        "catalog": "plan",
    }


def test_ids_and_paths_are_unique():
    ids = [item["id"] for item in items()]
    paths = [item["path"] for item in items()] + [
        alias for item in items() for alias in item.get("aliases", [])
    ]
    assert len(ids) == len(set(ids)) and len(paths) == len(set(paths))
    assert "projects" not in ids  # the App's name for "the open project's steps"


def test_paths_are_hashes_of_one_part_or_a_project_view():
    for item in items():
        for path in [item["path"], *item.get("aliases", [])]:
            pattern = r"#/projects/[a-z]+" if item.get("half") else r"#/[a-z]+"
            assert re.fullmatch(pattern, path), (item["id"], path)


def test_each_half_of_the_chain_has_one_place():
    assert sorted(item["half"] for item in items() if "half" in item) == [
        "edit",
        "layers",
        "make",
        "sheet",
    ]


def test_every_icon_is_one_icons_js_has():
    icons = set(
        re.findall(
            r"^export function Icon(\w+)\(",
            (STATIC / "ui/icons.tsx").read_text(encoding="utf-8"),
            re.M,
        )
    )
    named = {
        item["id"]: "".join(word.capitalize() for word in item["icon"].split("-"))
        for item in items()
    }
    assert {id: name for id, name in named.items() if name not in icons} == {}


def test_every_place_is_a_feature_of_its_own_name():
    # Settings › features: the registry lists the rail's places, and each item names its own.
    places = [id for id in FEATURES.ids() if FEATURES.get(id).kind == "place"]
    # The sound place is the feature it came in as, so a switch turned on before it was renamed holds.
    renamed = {"sound": "voices"}
    assert [item["feature"] for item in items()] == places
    for item in items():
        assert item["feature"] == renamed.get(item["id"], item["id"])
        feature = FEATURES.get(item["feature"])
        assert (feature.kind, feature.label) == ("place", item["label"]), item["id"]
