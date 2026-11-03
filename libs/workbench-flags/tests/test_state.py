"""The state: switches over defaults, what is enabled, what is kept, and filtering a list."""

from __future__ import annotations

from dataclasses import dataclass

import pytest
from workbench_flags import Feature, LockedFeature, Registry, UnknownFeature


def place(id: str, **rules) -> Feature:
    return Feature(id, "place", id, "1.0.0", **rules)


REGISTRY = Registry(
    [
        place("board", locked=True),
        place("catalog"),
        place("levels", requires=("catalog",), experimental=True),
        place("story", experimental=True),
        Feature("story.map", "tool", "the map", "1.0.0", parent="story"),
        place("lab", default=False),
    ]
)


def test_defaults_without_overrides():
    state = REGISTRY.state()
    assert state.enabled() == ["board", "catalog", "levels", "story", "story.map"]
    assert not state.is_on("lab") and not state.is_enabled("lab")


def test_an_override_turns_a_switch():
    state = REGISTRY.state({"story": False, "lab": True})
    assert not state.is_on("story") and state.is_on("lab")
    assert state.enabled() == ["board", "catalog", "levels", "lab"]


def test_a_child_is_off_with_its_parent_though_its_own_switch_is_on():
    state = REGISTRY.state({"story": False})
    assert state.is_on("story.map") and not state.is_enabled("story.map")
    assert state.blocked_by("story.map") == ["story"]


def test_a_requirement_off_turns_what_needs_it_off():
    state = REGISTRY.state({"catalog": False})
    assert state.is_on("levels") and not state.is_enabled("levels")
    assert state.blocked_by("levels") == ["catalog"]
    assert state.blocked_by("catalog") == []


def test_junk_in_the_file_is_ignored():
    state = REGISTRY.state({"board": False, "story": "no", "gone": False, "catalog": 1})
    assert state.enabled() == ["board", "catalog", "levels", "story", "story.map"]


def test_asking_for_an_unknown_feature_says_so():
    with pytest.raises(UnknownFeature):
        REGISTRY.state().is_enabled("gone")


def test_overrides_after_keeps_only_what_differs_and_what_it_does_not_know():
    state = REGISTRY.state({"story": False, "gone": True, "catalog": "junk", "board": False})
    assert state.overrides_after({"levels": False}) == {
        "gone": True,
        "levels": False,
        "story": False,
    }
    # Turning back to the default drops the line.
    assert state.overrides_after({"story": True}) == {"gone": True}


def test_overrides_after_checks_the_changes():
    with pytest.raises(LockedFeature):
        REGISTRY.state().overrides_after({"board": False})


def test_describe_says_switch_enabled_and_why_not():
    rows = {row["id"]: row for row in REGISTRY.state({"story": False}).describe()}
    assert list(rows) == REGISTRY.ids()
    assert rows["story"]["on"] is False and rows["story"]["enabled"] is False
    assert rows["story.map"] == {
        **REGISTRY.get("story.map").described(),
        "on": True,
        "enabled": False,
        "blocked_by": ["story"],
    }
    assert rows["board"]["locked"] is True and rows["levels"]["experimental"] is True


@dataclass
class Row:
    name: str
    feature: str | None = None


def test_filter_reads_a_mappings_key_or_an_attribute():
    state = REGISTRY.state({"story": False})
    rows = [Row("keys"), Row("map", "story.map"), Row("cave", "levels")]
    assert [r.name for r in state.filter(rows)] == ["keys", "cave"]
    items = [{"id": "a"}, {"id": "b", "feature": "story"}, {"id": "c", "feature": "catalog"}]
    assert [i["id"] for i in state.filter(items)] == ["a", "c"]


def test_filter_takes_a_key():
    state = REGISTRY.state({"catalog": False})
    scopes = [("level", "levels"), ("shell", None), ("catalog", "catalog")]
    assert state.filter(scopes, key=lambda scope: scope[1]) == [("shell", None)]
