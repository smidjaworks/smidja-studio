import json
from datetime import UTC, datetime
from typing import Literal

import pytest

from workbench_events import (
    Event,
    Picked,
    Prompts,
    Rendered,
    UnknownEvent,
    dump,
    event_kind,
    json_schema,
    kinds,
    parse,
    registry,
    upgrader,
)

# Rows as asset-workbench wrote them before events had a schema: no "v".
LEGACY = [
    {
        "kind": "prompts",
        "at": "2026-10-20T09:00:00+00:00",
        "count": 8,
        "target": None,
        "snippet": "a deer",
    },
    {
        "kind": "rendered",
        "at": "2026-10-20T09:05:00+00:00",
        "count": 8,
        "seed": 5,
        "workflow": "flux.json",
    },
    {
        "kind": "rendered",
        "at": "2026-10-20T09:06:00+00:00",
        "count": 2,
        "seed": 0,
        "workflow": "flux.json",
        "image_ids": ["a", "b"],
    },
    {"kind": "kept", "at": "2026-10-20T09:10:00+00:00", "count": 2},
    {"kind": "built", "at": "2026-10-20T09:20:00+00:00", "set": "idle", "count": 4, "mode": "new"},
    {
        "kind": "likeness",
        "at": "2026-10-20T09:21:00+00:00",
        "scope": "renders",
        "checked": 6,
        "odd": 1,
        "workflow": "qwen.json",
    },
    {"kind": "picked", "at": "2026-10-20T09:30:00+00:00", "set": "idle", "count": 3},
    {"kind": "packed", "at": "2026-10-20T09:31:00+00:00", "set": "idle", "name": "idle.png"},
]


@pytest.fixture()
def scratch_kinds():
    """Registrations made by a test are undone after it."""
    kinds_before, upgraders_before = dict(registry._KINDS), dict(registry._UPGRADERS)
    yield
    registry._KINDS.clear()
    registry._KINDS.update(kinds_before)
    registry._UPGRADERS.clear()
    registry._UPGRADERS.update(upgraders_before)


@pytest.mark.parametrize("row", LEGACY, ids=lambda row: row["kind"])
def test_a_legacy_row_reads_as_its_kind_at_version_1_and_writes_back_unchanged_but_for_v(row):
    event = parse(row)

    assert type(event) is kinds()[row["kind"]]
    assert event.v == 1
    assert dump(event) == {**row, "v": 1}


def test_an_explicit_null_survives_and_an_unset_detail_is_left_out():
    assert dump(parse(LEGACY[0]))["target"] is None
    assert "image_ids" not in dump(Rendered(count=1))


def test_a_new_event_carries_its_kind_a_utc_time_and_its_version():
    row = dump(Picked(count=3, set="idle"))

    assert row["kind"] == "picked"
    assert row["v"] == 1
    assert datetime.fromisoformat(row["at"]).tzinfo == UTC
    assert list(row)[:3] == ["kind", "at", "v"]
    assert row["set"] == "idle" and row["count"] == 3


def test_a_kind_rejects_another_kinds_name():
    with pytest.raises(ValueError):
        Prompts(kind="rendered")


def test_fields_a_model_does_not_declare_are_kept():
    row = {**LEGACY[3], "v": 1, "by": "another tab"}
    assert dump(parse(row)) == row


@pytest.mark.parametrize(
    "row",
    [
        {"kind": "teleported", "at": "2026-10-20T09:00:00+00:00", "where": "moon"},
        {"kind": "kept", "at": "not a time", "count": 2},
        {"kind": "kept", "at": "2026-10-20T09:00:00+00:00", "count": "lots"},
        {"kind": "kept", "at": "2026-10-20T09:00:00+00:00", "v": 9},  # from newer code
        {"at": "2026-10-20T09:00:00+00:00"},
        "not even an object",
    ],
)
def test_a_row_no_kind_can_read_is_kept_exactly_as_it_was(row):
    event = parse(row)

    assert isinstance(event, UnknownEvent)
    assert json.dumps(dump(event)) == json.dumps(row)


def test_upgraders_run_one_version_at_a_time_up_to_the_current_one(scratch_kinds):
    @event_kind
    class Sized(Event):
        kind: Literal["sized"] = "sized"
        v: int = 3
        width: int | None = None
        height: int | None = None

    @upgrader("sized", 1)
    def split(row):
        width, height = row.pop("size").split("x")
        return {**row, "width": int(width), "height": int(height)}

    @upgrader("sized", 2)
    def double(row):
        return {**row, "width": row["width"] * 2, "height": row["height"] * 2}

    old = parse({"kind": "sized", "at": "2026-10-20T09:00:00+00:00", "size": "16x8"})
    middle = parse(
        {"kind": "sized", "at": "2026-10-20T09:00:00+00:00", "v": 2, "width": 1, "height": 1}
    )

    assert (old.v, old.width, old.height) == (3, 32, 16)
    assert "size" not in dump(old)
    assert (middle.width, middle.height) == (2, 2)
    assert Sized().v == 3


def test_a_recipe_run_told_as_waiting_by_version_1_reads_as_parked():
    at = "2026-11-10T09:00:00+00:00"
    old = parse({"kind": "recipe", "at": at, "run": "rr-1", "state": "waiting", "step": "keep"})
    started = parse({"kind": "recipe", "at": at, "v": 1, "run": "rr-1", "state": "started"})

    assert (old.v, old.state, old.step) == (2, "parked", "keep")
    assert dump(old)["state"] == "parked" and dump(old)["v"] == 2
    assert (started.v, started.state) == (2, "started")


def test_a_missing_upgrade_step_leaves_the_row_as_it_was(scratch_kinds):
    @event_kind
    class Moved(Event):
        kind: Literal["moved"] = "moved"
        v: int = 2

    row = {"kind": "moved", "at": "2026-10-20T09:00:00+00:00"}
    assert dump(parse(row)) == row


def test_an_upgrader_that_fails_on_an_odd_row_leaves_it_as_it_was(scratch_kinds):
    @event_kind
    class Sized(Event):
        kind: Literal["sized"] = "sized"
        v: int = 2

    @upgrader("sized", 1)
    def split(row):
        width, height = row.pop("size").split("x")
        return {**row, "width": int(width), "height": int(height)}

    row = {"kind": "sized", "at": "2026-10-20T09:00:00+00:00"}  # no size at all
    event = parse(row)

    assert isinstance(event, UnknownEvent)
    assert dump(event) == row


def test_a_kind_is_registered_once(scratch_kinds):
    with pytest.raises(ValueError):

        @event_kind
        class Again(Event):
            kind: Literal["kept"] = "kept"


def test_the_schema_names_every_kind_once_and_leaves_the_rest_to_the_unknown_event():
    schema = json_schema()
    refs = [option["$ref"] for option in schema["Event"]["oneOf"]]

    assert refs == [f"#/{model.__name__}Event" for model in kinds().values()] + ["#/UnknownEvent"]
    assert schema["UnknownEvent"]["properties"]["kind"]["not"]["enum"] == list(kinds())
    for model in kinds().values():
        own = schema[f"{model.__name__}Event"]
        assert own["properties"]["kind"]["const"] == model.model_fields["kind"].default
        assert own["required"] == ["kind", "at", "v"]
        assert own["additionalProperties"] is True
