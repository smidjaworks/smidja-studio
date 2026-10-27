"""Auto-tag rules: a tag put on a render as it is kept to the library, and run again on request."""

from __future__ import annotations

import pytest
from conftest import get_json, post_json, render

from asset_workbench.catalog import tag_rules


def rule(wb, field, value, tag):
    status, data = post_json(
        wb.base, "/catalog/tag-rules/save", {"field": field, "value": value, "tag": tag}
    )
    assert status == 200, data
    return data


def library(wb):
    return get_json(wb.base, "/library.json")["entries"]


def test_a_rule_is_checked_by_its_field_and_read_back_in_order(workbench):
    first = rule(workbench, "prompt", "  DEER ", "Deer")
    rule(workbench, "size", "1024", "hires")

    assert (
        first["field"] == "prompt"
        and first["op"] == "contains"
        and first["value"] == "deer"
        and first["tag"] == "deer"
    )
    rules = get_json(workbench.base, "/catalog.json")["tag_rules"]
    assert [r["tag"] for r in rules] == ["deer", "hires"] and rules[1]["op"] == "over"
    for body in (
        {"field": "nope", "value": "x", "tag": "t"},
        {"field": "kind", "value": "movie", "tag": "t"},
        {"field": "size", "value": "big", "tag": "t"},
        {"field": "prompt", "value": "", "tag": "t"},
        {"field": "prompt", "value": "x", "tag": ""},
        {"field": "prompt", "value": "x", "tag": "a" * 25},
    ):
        assert post_json(workbench.base, "/catalog/tag-rules/save", body)[0] == 400, body
    assert (
        post_json(
            workbench.base,
            "/catalog/tag-rules/save",
            {"id": "nope0000", "field": "prompt", "value": "x", "tag": "t"},
        )[0]
        == 404
    )


def test_a_kept_render_gets_the_tags_of_the_rules_it_matches(workbench):
    rule(workbench, "prompt", "sprite", "sprite")
    rule(workbench, "prompt", "dragon", "dragon")
    rule(workbench, "kind", "clip", "clip")
    images = render(workbench, count=2)
    post_json(workbench.base, "/gallery/keep", {"id": images[0]["id"]})

    status, _ = post_json(workbench.base, "/gallery/save", {})

    assert status == 200
    kept = library(workbench)
    assert kept and all(e["tags"] == ["sprite"] for e in kept)


def test_applying_the_rules_tags_what_is_already_in_the_library_and_takes_nothing_off(workbench):
    images = render(workbench, count=2)
    post_json(workbench.base, "/gallery/keep", {"id": images[0]["id"]})
    post_json(workbench.base, "/gallery/save", {})
    entry = library(workbench)[0]
    post_json(workbench.base, "/library/mark", {"ids": [entry["id"]], "add_tags": ["mine"]})
    made = rule(workbench, "prompt", "sprite", "sprite")
    assert "sprite" not in library(workbench)[0]["tags"]

    status, answer = post_json(workbench.base, "/catalog/tag-rules/apply", {})

    assert status == 200 and answer["tagged"] == 1
    assert sorted(library(workbench)[0]["tags"]) == ["mine", "sprite"]
    assert post_json(workbench.base, "/catalog/tag-rules/apply", {})[1]["tagged"] == 0
    post_json(workbench.base, "/catalog/tag-rules/remove", {"id": made["id"]})
    assert get_json(workbench.base, "/catalog.json")["tag_rules"] == []
    assert sorted(library(workbench)[0]["tags"]) == ["mine", "sprite"]


@pytest.mark.parametrize(
    "entry, expected",
    [
        ({"prompt": "A Deer", "tags": []}, ["deer"]),
        ({"prompt": "a deer", "tags": ["deer"]}, []),
        ({"kind": "clip"}, ["clip"]),
        ({"params": {"width": 512, "height": 2048}}, ["hires"]),
        ({"params": {"width": 512, "height": 512}}, []),
        ({"params": {}}, []),
    ],
)
def test_what_a_rule_looks_at(entry, expected):
    rules = [
        tag_rules.checked(r)
        for r in (
            {"field": "prompt", "value": "deer", "tag": "deer"},
            {"field": "kind", "value": "clip", "tag": "clip"},
            {"field": "size", "value": "1024", "tag": "hires"},
        )
    ]
    assert tag_rules.tags_for(entry, rules) == expected
