import json
import re
from pathlib import Path

import pytest
import yaml

from workbench_events import Prompts, Rendered, json_schema, kinds

from asset_workbench import settings
from asset_workbench.events import EventLog
from conftest import get_json, post_json, render

APP = Path(__file__).resolve().parents[2]
RAIL = APP / "src" / "asset_workbench" / "ui" / "static" / "panels" / "activity.js"
API_EVENTS = APP.parent / "asset-workbench-api" / "schema" / "components" / "schemas" / "events.yaml"


def test_recording_an_event_appends_it_to_the_log(tmp_path):
    log = EventLog(tmp_path)
    log.record(Rendered(count=8, seed=5))

    [stored] = log.recent()
    assert stored["kind"] == "rendered"
    assert stored["v"] == 1
    assert stored["count"] == 8
    assert stored["seed"] == 5
    assert "at" in stored
    # In the home's catalog, not in a file of the project's.
    assert (settings.home() / "catalog.sqlite3").is_file()
    assert not (tmp_path / ".asset-workbench" / "events.json").exists()


def test_recent_returns_events_newest_first(tmp_path):
    log = EventLog(tmp_path)
    log.record(Prompts(count=8))
    log.record(Rendered(count=8))

    assert [event["kind"] for event in log.recent()] == ["rendered", "prompts"]


def test_the_log_keeps_every_event_and_answers_the_recent_end(tmp_path):
    log = EventLog(tmp_path)
    for i in range(5):
        log.record(Rendered(count=i))

    assert [event["count"] for event in log.recent(limit=3)] == [4, 3, 2]
    assert len(log.recent(limit=10)) == 5


def test_each_project_has_its_own_log(tmp_path):
    first, second = EventLog(tmp_path / "a"), EventLog(tmp_path / "b")
    first.record(Rendered(count=1))
    second.record(Prompts(count=2))

    assert [e["kind"] for e in first.recent()] == ["rendered"]
    assert [e["kind"] for e in second.recent()] == ["prompts"]


def test_a_log_from_before_the_schema_is_brought_in_and_read_in_its_current_shape(tmp_path):
    # Rows as they were written before events had versions, and one from a kind this
    # code does not know (written by a newer workbench, say).
    legacy = [
        {"kind": "prompts", "at": "2026-10-20T09:00:00+00:00", "count": 8, "target": None, "snippet": "a deer"},
        {"kind": "rendered", "at": "2026-10-20T09:05:00+00:00", "count": 8, "seed": 5, "workflow": "flux.json"},
        {"kind": "picked", "at": "2026-10-20T09:30:00+00:00", "set": "idle", "count": 3},
        {"kind": "teleported", "at": "2026-10-20T09:40:00+00:00", "where": "moon"},
    ]
    state = tmp_path / ".asset-workbench"
    state.mkdir()
    (state / "events.json").write_text(json.dumps(legacy), encoding="utf-8")
    log = EventLog(tmp_path)

    upgraded = [{**row, "v": 1} for row in legacy[:3]] + [legacy[3]]
    assert log.recent() == list(reversed(upgraded))

    log.record(Rendered(count=1))

    assert [e["kind"] for e in log.recent()] == ["rendered", "teleported", "picked", "rendered", "prompts"]
    # The old file is left as it was; a second log of the project brings nothing in again.
    assert json.loads((state / "events.json").read_text(encoding="utf-8")) == legacy
    assert len(EventLog(tmp_path).recent()) == 5


def test_every_kind_has_a_shape_on_the_activity_rail():
    source = RAIL.read_text(encoding="utf-8")
    start = source.index("const SHAPES = {")
    block = source[start:source.index("\n};", start)]
    drawn = set(re.findall(r"^  (\w+): \(e\) =>", block, re.MULTILINE))

    assert set(kinds()) == drawn


@pytest.mark.skipif(not API_EVENTS.is_file(), reason="asset-workbench-api not beside this project")
def test_the_api_schema_of_events_is_the_one_workbench_events_generates():
    # Regenerate with: cd libs/workbench-events; uv run python -m workbench_events.schema > <that file>
    assert yaml.safe_load(API_EVENTS.read_text(encoding="utf-8")) == json_schema()


def test_a_missing_or_unreadable_log_reads_as_empty(tmp_path):
    log = EventLog(tmp_path)
    assert log.recent() == []

    (tmp_path / ".asset-workbench").mkdir()
    (tmp_path / ".asset-workbench" / "events.json").write_text("not json", encoding="utf-8")
    assert log.recent() == []


def test_the_activity_log_starts_empty(workbench):
    assert get_json(workbench.base, "/events.json")["events"] == []


def test_saving_prompts_rendering_and_keeping_each_record_an_event(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/prompts/save", {})
    _, rendered = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    ids = [image["id"] for image in rendered["images"][:2]]
    post_json(workbench.base, "/gallery/keep-all", {"ids": ids})
    post_json(workbench.base, "/gallery/save", {})

    events = get_json(workbench.base, "/events.json")["events"]
    # Newest first: the kept save, the render, the prompts save.
    assert [event["kind"] for event in events] == ["kept", "rendered", "prompts"]
    kept, render, prompts = events
    assert kept["count"] == 2
    assert render["count"] == 8
    assert render["image_ids"] == [image["id"] for image in rendered["images"]]
    assert prompts["count"] == 8


def test_the_prompts_event_carries_the_first_prompt_for_the_activity_rail(workbench):
    _, generated = post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 3})
    post_json(workbench.base, "/prompts/save", {})

    event = get_json(workbench.base, "/events.json")["events"][0]

    assert event["snippet"] == generated["prompts"][0]["prompt"][:160]


def test_discarding_many_at_once_and_the_kept_ids_coming_back_with_the_images(workbench):
    held = render(workbench)
    ids = [image["id"] for image in held[:4]]

    post_json(workbench.base, "/gallery/keep-all", {"ids": ids})
    post_json(workbench.base, "/gallery/keep-all", {"ids": ids[:3], "keep": False})

    # A reloaded page learns what was kept from the same call that lists the images.
    assert get_json(workbench.base, "/generate/images.json")["kept"] == [ids[3]]
