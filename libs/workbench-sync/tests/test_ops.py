"""The operations' rules, on the cases the page's copy answers too (fixtures/ops.json)."""

from __future__ import annotations

import json
import random
from pathlib import Path

import pytest

from workbench_sync import MAX_OPS, OpError, Shape, apply, diff, touched, validate

FIXTURES = json.loads((Path(__file__).parent / "fixtures" / "ops.json").read_text(encoding="utf-8"))
SHAPE = Shape(tuple(FIXTURES["collections"]))


@pytest.mark.parametrize("case", FIXTURES["cases"], ids=lambda c: c["name"])
def test_each_case_lands_as_written(case):
    ops = validate(case["ops"], SHAPE)
    after, ignored = apply(case["before"], ops, SHAPE)
    assert after == case["after"]
    assert len(ignored) == case["ignored"]


@pytest.mark.parametrize("case", FIXTURES["diffs"], ids=lambda c: c["name"])
def test_a_diff_applied_gives_the_after(case):
    ops = diff(case["before"], case["after"], SHAPE)
    assert apply(case["before"], validate(ops, SHAPE), SHAPE)[0] == case["after"]


def test_nothing_changed_is_no_operation():
    doc = FIXTURES["diffs"][1]["before"]
    assert diff(doc, doc, SHAPE) == []


def test_apply_leaves_the_document_given_as_it_was():
    before = {"items": [{"id": "a", "x": 1}], "edges": []}
    apply(
        before,
        validate([{"op": "set", "coll": "items", "id": "a", "fields": {"x": 2}}], SHAPE),
        SHAPE,
    )
    assert before == {"items": [{"id": "a", "x": 1}], "edges": []}


def _random_doc(rng: random.Random) -> dict:
    ids = rng.sample("abcdefghij", rng.randint(0, 8))
    items = [
        {
            "id": i,
            **{
                k: rng.choice([1, 2, "x", None, [1, 2], {"n": 1}])
                for k in rng.sample("pqrst", rng.randint(0, 4))
            },
        }
        for i in ids
    ]
    edges = [
        {"id": f"e{n}", "from": rng.choice(ids or ["a"]), "label": rng.choice(["", "rides"])}
        for n in range(rng.randint(0, 3))
    ]
    return {
        "items": items,
        "edges": edges,
        **({"title": rng.choice(["a", "b"])} if rng.random() < 0.5 else {}),
    }


def test_a_diff_always_round_trips():
    rng = random.Random(7)
    for _ in range(500):
        before, after = _random_doc(rng), _random_doc(rng)
        assert apply(before, validate(diff(before, after, SHAPE), SHAPE), SHAPE)[0] == after


def test_two_writers_on_different_things_merge():
    base = {"items": [{"id": "a", "x": 0}, {"id": "b", "x": 0}, {"id": "c", "x": 0}], "edges": []}
    mine = {"items": [{"id": "a", "x": 5}, {"id": "b", "x": 0}, {"id": "c", "x": 0}], "edges": []}
    theirs = {
        "items": [{"id": "a", "x": 0}, {"id": "c", "x": 0, "name": "c!"}, {"id": "d"}],
        "edges": [],
    }
    merged, _ = apply(theirs, validate(diff(base, mine, SHAPE), SHAPE), SHAPE)
    assert merged == {
        "items": [{"id": "a", "x": 5}, {"id": "c", "x": 0, "name": "c!"}, {"id": "d"}],
        "edges": [],
    }


def test_touched_names_each_collections_ids():
    ops = [
        {"op": "set", "coll": "items", "id": "a"},
        {"op": "drop", "coll": "edges", "id": "e"},
        {"op": "order", "coll": "items", "ids": ["z"]},
        {"op": "set", "fields": {}},
    ]
    assert touched(ops) == {"items": {"a"}, "edges": {"e"}}


@pytest.mark.parametrize(
    ("ops", "code"),
    [
        ("nope", "sync.bad_op"),
        ([{"op": "explode"}], "sync.bad_op"),
        ([{"op": "put", "coll": "nope", "id": "a", "entity": {}}], "sync.bad_op"),
        ([{"op": "put", "coll": "items", "id": "", "entity": {}}], "sync.bad_op"),
        ([{"op": "put", "coll": "items", "id": "a", "entity": []}], "sync.bad_op"),
        ([{"op": "set", "coll": "items", "id": "a", "fields": {"id": "b"}}], "sync.bad_op"),
        ([{"op": "set", "fields": {"items": []}}], "sync.bad_op"),
        ([{"op": "order", "coll": "items", "ids": "a"}], "sync.bad_op"),
        ([{"op": "drop", "coll": "items", "id": "a"}] * (MAX_OPS + 1), "sync.batch_too_large"),
    ],
)
def test_what_is_no_operation_is_refused(ops, code):
    with pytest.raises(OpError) as refused:
        validate(ops, SHAPE)
    assert refused.value.code == code


def test_another_version_is_refused():
    with pytest.raises(OpError) as refused:
        validate([], SHAPE, version=2)
    assert refused.value.code == "sync.bad_version"


def test_a_put_takes_its_id_from_the_operation():
    ops = validate(
        [{"op": "put", "coll": "items", "id": "a", "entity": {"id": "b", "x": 1}}], SHAPE
    )
    assert ops[0]["entity"] == {"id": "a", "x": 1}
