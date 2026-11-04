"""The registry: what it accepts as a list, how it renders, and the changes it lets through."""

from __future__ import annotations

from pathlib import Path

import pytest

from workbench_prompts import (
    BadRegistry,
    BadTemplate,
    BadValue,
    LockedPrompt,
    MissingVariable,
    PromptError,
    PromptSpec,
    Registry,
    UnknownPrompt,
    UnknownVariable,
    Var,
)

REGISTRY = Registry.from_directory(Path(__file__).parent / "prompts")
NAME = Var("name", "str", "Ana")


def spec(key: str = "a", body: str = "Hi $name.", **rules) -> PromptSpec:
    prompt_id, _, variant = key.partition("@")
    rules = {"kind": "system", "target": "writer", "vars": (NAME,), **rules}
    return PromptSpec(prompt_id, title=key, body=body, variant=variant or None, **rules)


def test_keeps_the_order_and_lists_variants_apart():
    assert REGISTRY.ids() == ["contract", "greet.hello", "greet.tags"]
    assert REGISTRY.variants("greet.hello") == ["terse"] and REGISTRY.variants("contract") == []
    assert len(REGISTRY) == 4 and "greet.hello@terse" in REGISTRY and "greet.x" not in REGISTRY


def test_render_puts_the_values_in_and_leaves_braces_and_dollars_alone():
    text = REGISTRY.render("greet.hello", name="Bo", count=2)
    assert text == 'Hello Bo, here are 2 notes. Answer as {"notes": []}; it costs $0.'


def test_a_variant_wins_over_its_prompt_and_an_unknown_one_falls_back():
    assert REGISTRY.render("greet.hello", "terse", name="Bo", count=2) == "Hi Bo (2)."
    assert REGISTRY.render("greet.hello", variant="loud", name="Bo", count=2).startswith("Hello")


def test_a_list_is_joined_and_an_optional_variable_may_be_left_out():
    assert REGISTRY.render("greet.tags", tags=["red", "small"]) == "tags: red, small\n"
    assert REGISTRY.render("greet.tags", tags=("a",), mood=" calm") == "tags: a calm\n"


@pytest.mark.parametrize(
    ("values", "refusal", "variable"),
    [
        ({"count": 1}, MissingVariable, "name"),
        ({"name": "a", "count": 1, "colour": "red"}, UnknownVariable, "colour"),
        ({"name": 1, "count": 1}, BadValue, "name"),
        ({"name": "a", "count": True}, BadValue, "count"),
        ({"name": "a", "count": "3"}, BadValue, "count"),
    ],
)
def test_render_says_what_is_wrong_with_the_values(values, refusal, variable):
    with pytest.raises(refusal) as caught:
        REGISTRY.render("greet.hello", **values)
    assert caught.value.prompt == "greet.hello" and caught.value.variable == variable


def test_a_list_takes_only_texts():
    with pytest.raises(BadValue):
        REGISTRY.render("greet.tags", tags=["a", 1])


def test_get_names_an_unknown_prompt_or_variant():
    with pytest.raises(UnknownPrompt) as caught:
        REGISTRY.get("greet.hello", "loud")
    assert (
        caught.value.prompt == "greet.hello@loud"
        and str(caught.value) == "no prompt 'greet.hello@loud'"
    )
    assert isinstance(caught.value, KeyError) and isinstance(caught.value, PromptError)
    with pytest.raises(UnknownPrompt):
        REGISTRY.render("nowhere")


@pytest.mark.parametrize(
    ("specs", "says"),
    [
        ([spec(), spec()], "a is listed twice"),
        ([spec("a@x")], "a@x is a variant of a, which is not listed"),
        ([spec(), spec("a@x", kind="contract")], "same kind"),
        ([spec(), spec("a@x", editable=False)], "as editable"),
        ([spec(), spec("a@x", body="Hi.", vars=())], "takes the variables"),
        ([spec(body="Hi.")], "needs \\$name"),
        ([spec(body="Hi $name $who.")], "no variable \\$who"),
        ([spec(body="costs $5")], "neither"),
        ([spec(vars=(Var("name", "int", "Ana"),))], "must be a whole number"),
    ],
)
def test_a_list_that_does_not_hold_together_is_refused(specs, says):
    with pytest.raises(BadRegistry, match=says):
        Registry(specs)


def test_an_optional_variable_must_still_be_in_the_default():
    with pytest.raises(BadRegistry, match="needs \\$name"):
        Registry([spec(body="Hi.", vars=(Var("name", "str", "", required=False),))])


def test_check_lets_texts_through_and_none_back():
    changes = {
        "greet.hello": "Hey $name, $count.",
        "greet.hello@loud": "HI $name $count",
        "greet.tags": None,
    }
    assert REGISTRY.check(changes) == changes
    # An optional variable may go; a changed text may also drop to a subset of the optional ones.
    assert REGISTRY.check({"greet.tags": "just $tags"}) == {"greet.tags": "just $tags"}


@pytest.mark.parametrize(
    ("changes", "refusal", "prompt"),
    [
        ({"nowhere": "x"}, UnknownPrompt, "nowhere"),
        ({"nowhere@qwen": "x"}, UnknownPrompt, "nowhere"),
        ({"contract": "x"}, LockedPrompt, "contract"),
        ({"greet.hello": "Hey $count"}, MissingVariable, "greet.hello"),
        ({"greet.hello@terse": "$name $count $who"}, UnknownVariable, "greet.hello@terse"),
        ({"greet.hello": "$name $count $"}, BadTemplate, "greet.hello"),
        ({"greet.hello": 3}, BadTemplate, "greet.hello"),
    ],
)
def test_check_says_what_is_wrong(changes, refusal, prompt):
    with pytest.raises(refusal) as caught:
        REGISTRY.check(changes)
    assert caught.value.prompt == prompt


def test_described_carries_every_rule():
    assert REGISTRY.get("greet.tags").described() == {
        "id": "greet.tags",
        "variant": None,
        "key": "greet.tags",
        "kind": "fragment",
        "target": "image",
        "title": "the tags",
        "hint": "",
        "editable": True,
        "vars": [
            {
                "name": "tags",
                "type": "list",
                "sample": ["red", "small"],
                "required": True,
                "separator": ", ",
            },
            {"name": "mood", "type": "str", "sample": "calm", "required": False, "separator": ""},
        ],
    }
