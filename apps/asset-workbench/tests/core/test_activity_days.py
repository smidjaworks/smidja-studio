import json
from datetime import datetime, timedelta, timezone

from conftest import get_json

from asset_workbench import activity_days
from asset_workbench.events import EventLog
from workbench_events import Kept, Rendered


def _stamp(days_ago=0):
    return (datetime.now(timezone.utc) - timedelta(days=days_ago)).isoformat(timespec="seconds")


def test_an_event_counts_toward_its_day_and_kind(tmp_path):
    folder = tmp_path / "proj"
    folder.mkdir()
    log = EventLog(folder)
    log.record(Rendered(count=4))
    log.record(Rendered(count=4))
    log.record(Kept())

    [day] = activity_days.window([folder], 7)
    assert day["total"] == 3
    assert day["kinds"] == {"rendered": 2, "kept": 1}
    assert day["projects"] == [str(folder)]


def test_older_events_in_the_log_are_counted_once(tmp_path):
    folder = tmp_path / "proj"
    state = folder / ".asset-workbench"
    state.mkdir(parents=True)
    old = [{"kind": "prompts", "at": _stamp(3)}, {"kind": "rendered", "at": _stamp(3)}]
    (state / "events.json").write_text(json.dumps(old), encoding="utf-8")

    EventLog(folder).record(Kept())
    # Asked twice and by the page too: the log's events are not counted again.
    activity_days.window([folder], 30)
    days = activity_days.window([folder], 30)

    assert [d["total"] for d in days] == [2, 1]
    assert days[0]["kinds"] == {"prompts": 1, "rendered": 1}


def test_only_the_asked_for_projects_and_days_are_counted(tmp_path):
    first, second = tmp_path / "a", tmp_path / "b"
    first.mkdir()
    second.mkdir()
    EventLog(first).record(Rendered())
    EventLog(second).record(Rendered())

    [day] = activity_days.window([first], 7)
    assert day["total"] == 1
    assert day["projects"] == [str(first)]


def test_an_event_with_no_readable_time_is_not_counted(tmp_path):
    folder = tmp_path / "proj"
    state = folder / ".asset-workbench"
    state.mkdir(parents=True)
    (state / "events.json").write_text(json.dumps([{"kind": "kept", "at": "yesterday"}]), encoding="utf-8")

    assert activity_days.window([folder], 7) == []


def test_the_activity_route_answers_by_project_id(workbench):
    data = get_json(workbench.base, "/projects/activity.json?days=14")
    assert isinstance(data["days"], list)
    for day in data["days"]:
        assert set(day) == {"date", "total", "kinds", "projects"}
