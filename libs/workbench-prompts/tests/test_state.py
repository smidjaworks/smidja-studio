"""The state: override layers over the defaults, what is edited, and what a layer keeps."""

from __future__ import annotations

from pathlib import Path

import pytest

from workbench_prompts import LockedPrompt, Registry, UnknownPrompt

REGISTRY = Registry.from_directory(Path(__file__).parent / "prompts")
HELLO = 'Hello $name, here are $count notes. Answer as {"notes": []}; it costs $$0.'


def test_without_layers_every_text_is_its_default():
    state = REGISTRY.state()
    assert state.text("greet.hello") == HELLO
    assert state.text("greet.hello", "terse") == "Hi $name ($count)."
    assert not state.is_edited("greet.hello")


def test_a_later_layer_wins():
    state = REGISTRY.state(
        {"greet.hello": "user $name $count"}, {"greet.hello": "game $name $count"}
    )
    assert state.render("greet.hello", name="Bo", count=1) == "game Bo 1"
    assert state.is_edited("greet.hello")


def test_variant_first_then_the_prompt_each_layers_first():
    user = {"greet.hello": "user $name $count", "greet.hello@loud": "LOUD $name $count"}
    state = REGISTRY.state(user)
    # A variant overridden wins; a variant with a default wins over the overridden prompt.
    assert state.text("greet.hello", "loud") == "LOUD $name $count"
    assert state.text("greet.hello", "terse") == "Hi $name ($count)."
    # A variant with neither falls to the prompt as the layers have it.
    assert state.text("greet.hello", "quiet") == "user $name $count"
    assert state.is_edited("greet.hello", "quiet") and not state.is_edited("greet.hello", "terse")


def test_junk_in_a_layer_is_ignored():
    layer = {
        "contract": "not this",
        "greet.hello": "no variables",
        "greet.tags": 5,
        "greet.hello@terse": "$oops $name $count",
        "gone": "x",
    }
    state = REGISTRY.state({"greet.tags": "kept $tags"}, layer)
    assert state.text("contract") == REGISTRY.get("contract").body
    assert state.text("greet.hello") == HELLO
    assert state.text("greet.hello", "terse") == "Hi $name ($count)."
    assert state.text("greet.tags") == "kept $tags"


def test_an_override_may_drop_an_optional_variable():
    state = REGISTRY.state({"greet.tags": "only $tags"})
    assert state.render("greet.tags", tags=["a"], mood="calm") == "only a"


def test_asking_for_an_unknown_prompt_says_so():
    with pytest.raises(UnknownPrompt):
        REGISTRY.state().text("gone")


def test_overrides_after_keeps_only_what_differs_and_what_it_does_not_know():
    top = {
        "gone": "a newer version's",
        "greet.tags": "x $tags",
        "contract": "junk",
        "greet.hello": 1,
    }
    state = REGISTRY.state(top)
    assert state.overrides_after({"greet.hello": "Hey $name $count"}) == {
        "gone": "a newer version's",
        "greet.tags": "x $tags",
        "greet.hello": "Hey $name $count",
    }
    # None takes a text back, and a text equal to the default is not kept.
    assert state.overrides_after({"greet.tags": None}) == {"gone": "a newer version's"}
    assert state.overrides_after({"greet.tags": REGISTRY.get("greet.tags").body}) == {
        "gone": "a newer version's"
    }


def test_overrides_after_compares_with_the_layers_under_the_top_one():
    state = REGISTRY.state({"greet.tags": "user $tags"}, {})
    assert state.overrides_after({"greet.tags": "user $tags"}) == {}
    assert state.overrides_after({"greet.tags": "game $tags"}) == {"greet.tags": "game $tags"}


def test_overrides_after_checks_the_changes():
    with pytest.raises(LockedPrompt):
        REGISTRY.state().overrides_after({"contract": "x"})


def test_describe_says_text_default_and_edited():
    rows = {
        row["key"]: row for row in REGISTRY.state({"greet.hello": "Yo $name $count"}).describe()
    }
    assert list(rows) == ["contract", "greet.hello", "greet.hello@terse", "greet.tags"]
    assert rows["greet.hello"] == {
        **REGISTRY.get("greet.hello").described(),
        "text": "Yo $name $count",
        "default": HELLO,
        "edited": True,
    }
    assert rows["greet.hello@terse"]["edited"] is False
    assert rows["contract"]["editable"] is False
