"""The registry: what it accepts as a list, and the changes it lets through."""

from __future__ import annotations

import pytest
from workbench_flags import (
    BadRegistry,
    Feature,
    FeatureError,
    LockedFeature,
    NotAFlag,
    Registry,
    UnknownFeature,
)


def place(id: str, **rules) -> Feature:
    return Feature(id, "place", id, "1.0.0", **rules)


def test_keeps_the_order_it_was_given():
    registry = Registry([place("board"), place("catalog"), place("levels")])
    assert registry.ids() == ["board", "catalog", "levels"]
    assert [f.id for f in registry] == registry.ids()
    assert "catalog" in registry and "story" not in registry and len(registry) == 3


def test_a_repeated_id_is_refused():
    with pytest.raises(BadRegistry, match="board is listed twice"):
        Registry([place("board"), place("board")])


@pytest.mark.parametrize("rules", [{"parent": "nowhere"}, {"requires": ("nowhere",)}])
def test_a_need_that_is_not_listed_is_refused(rules):
    with pytest.raises(BadRegistry, match="needs nowhere"):
        Registry([place("tool", **rules)])


def test_a_loop_is_refused():
    with pytest.raises(BadRegistry, match="needs itself"):
        Registry([place("a", parent="b"), place("b", requires=("c",)), place("c", parent="a")])


def test_get_names_an_unknown_id():
    registry = Registry([place("board")])
    with pytest.raises(UnknownFeature) as caught:
        registry.get("story")
    assert caught.value.feature == "story" and str(caught.value) == "no feature 'story'"
    assert isinstance(caught.value, KeyError) and isinstance(caught.value, FeatureError)


def test_check_lets_bools_for_switchable_features_through():
    registry = Registry([place("catalog"), place("story")])
    assert registry.check({"story": False, "catalog": True}) == {"story": False, "catalog": True}
    assert registry.check({}) == {}


@pytest.mark.parametrize(
    ("changes", "refusal", "feature"),
    [
        ({"nowhere": False}, UnknownFeature, "nowhere"),
        ({"board": False}, LockedFeature, "board"),
        ({"story": "no"}, NotAFlag, "story"),
        ({"story": 0}, NotAFlag, "story"),
        ({"story": None}, NotAFlag, "story"),
    ],
)
def test_check_says_what_is_wrong(changes, refusal, feature):
    registry = Registry([place("board", locked=True), place("story")])
    with pytest.raises(refusal) as caught:
        registry.check(changes)
    assert caught.value.feature == feature


def test_described_carries_every_rule():
    feature = place("story", hint="acts and quests", experimental=True, requires=("catalog",))
    assert feature.described() == {
        "id": "story",
        "kind": "place",
        "label": "story",
        "hint": "acts and quests",
        "added_in": "1.0.0",
        "parent": None,
        "requires": ["catalog"],
        "experimental": True,
        "default": True,
        "locked": False,
    }
