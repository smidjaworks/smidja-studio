import re
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
import yaml
from conftest import get_json, make_set, post_json, render

from asset_workbench import frameset, settings
from asset_workbench.catalog.repository import ActivityRepository
from asset_workbench.events import EventLog
from asset_workbench.services.catalog_database import FILENAME, CatalogDatabase
from asset_workbench.studio import Studio
from workbench_events import Prompts, Rendered, json_schema, kinds

APP = Path(__file__).resolve().parents[2]
RAIL = APP / "src" / "asset_workbench" / "ui" / "static" / "panels" / "activity" / "shapes.ts"
API_EVENTS = (
    APP.parents[1]
    / "schemas"
    / "workbench-api"
    / "schema"
    / "components"
    / "schemas"
    / "events.yaml"
)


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
    assert not (tmp_path / ".asset-workbench").exists()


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


def test_rows_from_before_the_schema_are_read_in_their_current_shape(tmp_path):
    # Rows as they were written before events had versions, and one from a kind this
    # code does not know (written by a newer workbench, say).
    legacy = [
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
        {"kind": "picked", "at": "2026-10-20T09:30:00+00:00", "set": "idle", "count": 3},
        {"kind": "teleported", "at": "2026-10-20T09:40:00+00:00", "where": "moon"},
    ]
    log = EventLog(tmp_path)
    with log.db.writing() as session:
        ActivityRepository(session).add_all(log.project, legacy)

    upgraded = [{**row, "v": 1} for row in legacy[:3]] + [legacy[3]]
    assert log.recent() == list(reversed(upgraded))

    log.record(Rendered(count=1))

    assert [e["kind"] for e in log.recent()] == [
        "rendered",
        "teleported",
        "picked",
        "rendered",
        "prompts",
    ]


@pytest.mark.page
def test_every_kind_has_a_shape_on_the_activity_rail():
    source = RAIL.read_text(encoding="utf-8")
    start = source.index("= {", source.index("const SHAPES"))
    block = source[start : source.index("\n};", start)]
    drawn = set(re.findall(r"^  (\w+): \(e\) =>", block, re.MULTILINE))

    assert set(kinds()) == drawn


@pytest.mark.skipif(not API_EVENTS.is_file(), reason="schemas/workbench-api not in this checkout")
def test_the_api_schema_of_events_is_the_one_workbench_events_generates():
    # Regenerate with: cd libs/workbench-events; uv run python -m workbench_events.schema > <that file>
    assert yaml.safe_load(API_EVENTS.read_text(encoding="utf-8")) == json_schema()


def test_a_project_with_no_events_reads_as_empty(tmp_path):
    assert EventLog(tmp_path).recent() == []


def test_the_activity_log_starts_empty(workbench):
    assert get_json(workbench.base, "/events.json")["events"] == []


def test_saving_prompts_rendering_and_keeping_each_record_an_event(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/prompts/save", {})
    _, rendered = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    ids = [image["id"] for image in rendered["images"][:2]]
    post_json(workbench.base, "/assets/state", {"ids": ids, "state": "kept"})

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

    post_json(workbench.base, "/assets/state", {"ids": ids, "state": "kept"})
    post_json(workbench.base, "/assets/state", {"ids": ids[:3], "state": "to_review"})

    # A reloaded page learns what was kept from the same call that lists the images.
    assert get_json(workbench.base, "/generate/images.json")["kept"] == [ids[3]]


@pytest.mark.parametrize("whose", ["game", "home"])
def test_a_set_made_stands_when_a_newer_apps_catalog_takes_no_record_of_it(tmp_path, whose):
    folder = tmp_path / "game"
    make_set(folder, "walk")
    path = (folder / ".asset-workbench" if whose == "game" else settings.home()) / FILENAME
    db = CatalogDatabase(path)
    with db.writing():
        pass
    db.close()
    with closing(sqlite3.connect(path)) as raw, raw:
        raw.execute("update alembic_version set version_num = '9999'")

    built = Studio(folder).mirror("walk-left", source="walk")

    assert built["name"] == "walk-left"
    assert frameset.read_set(folder, "walk-left")["name"] == "walk-left"
