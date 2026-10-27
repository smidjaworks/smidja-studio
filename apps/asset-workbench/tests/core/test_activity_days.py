from datetime import UTC, datetime, timedelta

from conftest import get_json

from asset_workbench import activity_days
from asset_workbench.catalog.db import ActivityCount
from asset_workbench.catalog.repository import ActivityRepository
from asset_workbench.events import EventLog
from workbench_events import Kept, Rendered


def _stamp(days_ago=0):
    return (datetime.now(UTC) - timedelta(days=days_ago)).isoformat(timespec="seconds")


def _day(days_ago):
    return (datetime.now().astimezone() - timedelta(days=days_ago)).date().isoformat()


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


def test_days_from_before_the_catalog_are_counted_once(tmp_path):
    folder = tmp_path / "proj"
    # As the old activity-days.json came in: its count of a day, and that day's events
    # marked as already counted.
    with activity_days.default_db().writing() as session:
        session.add(ActivityCount(day=_day(3), project=str(folder), kind="rendered", n=2))
        ActivityRepository(session).add_all(
            str(folder),
            [{"kind": "rendered", "at": _stamp(3)}] * 2,
            counted=False,
        )

    EventLog(folder).record(Kept())
    days = activity_days.window([folder], 30)

    assert [d["total"] for d in days] == [2, 1]
    assert days[0]["kinds"] == {"rendered": 2}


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
    with activity_days.default_db().writing() as session:
        ActivityRepository(session).add(str(folder), {"kind": "kept", "at": "yesterday"})

    assert activity_days.window([folder], 7) == []


def test_the_activity_route_answers_by_project_id(workbench):
    data = get_json(workbench.base, "/projects/activity.json?days=14")
    assert isinstance(data["days"], list)
    for day in data["days"]:
        assert set(day) == {"date", "total", "kinds", "projects"}
