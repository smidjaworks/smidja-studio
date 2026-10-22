import json
from datetime import datetime, timedelta, timezone

from conftest import get_json

from asset_workbench import activity_days, settings
from asset_workbench.catalog.repository import ActivityRepository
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


def _old_home(home, days, seeded):
    home.mkdir(parents=True, exist_ok=True)
    (home / "activity-days.json").write_text(json.dumps({"seeded": seeded, "days": days}), encoding="utf-8")


def _old_log(folder, rows):
    state = folder / ".asset-workbench"
    state.mkdir(parents=True, exist_ok=True)
    (state / "events.json").write_text(json.dumps(rows), encoding="utf-8")


def _day(days_ago):
    return (datetime.now().astimezone() - timedelta(days=days_ago)).date().isoformat()


def test_the_old_counts_and_logs_are_brought_in_without_counting_a_day_twice(tmp_path):
    counted, unseen = tmp_path / "counted", tmp_path / "unseen"
    # The home had counted "counted"'s log, and a day older than any log still holds.
    _old_log(counted, [{"kind": "rendered", "at": _stamp(2)}])
    _old_log(unseen, [{"kind": "kept", "at": _stamp(1)}])
    _old_home(settings.home(), {
        _day(40): {str(counted): {"prompts": 3}},
        _day(2): {str(counted): {"rendered": 1}},
    }, seeded=[str(counted)])
    before = {_day(40): 3, _day(2): 1, _day(1): 1}

    db = activity_days.default_db()
    activity_days.import_all(db, [counted, unseen])
    days = activity_days.window([counted, unseen], 60)

    assert {d["date"]: d["total"] for d in days} == before
    # The events themselves are in each project's log.
    assert [e["kind"] for e in EventLog(counted).recent()] == ["rendered"]
    assert [e["kind"] for e in EventLog(unseen).recent()] == ["kept"]


def test_bringing_the_old_files_in_again_does_nothing(tmp_path):
    folder = tmp_path / "proj"
    _old_log(folder, [{"kind": "rendered", "at": _stamp(1)}])
    _old_home(settings.home(), {_day(1): {str(folder): {"rendered": 1}}}, seeded=[str(folder)])
    db = activity_days.default_db()

    activity_days.import_all(db, [folder])
    activity_days.import_all(db, [folder])
    EventLog(folder).record(Kept())

    days = activity_days.window([folder], 7)
    assert [(d["date"], d["kinds"]) for d in days] == [(_day(1), {"rendered": 1}), (_day(0), {"kept": 1})]
    assert len(EventLog(folder).recent()) == 2
    marker = json.loads((settings.home() / activity_days.MARKER).read_text(encoding="utf-8"))
    assert marker["home"] and marker["projects"] == [str(folder)]
    # The old files are left where they were.
    assert (settings.home() / "activity-days.json").is_file()


def test_nothing_to_bring_in_makes_no_catalog(tmp_path):
    activity_days.import_all(activity_days.default_db(), [])

    assert not (settings.home() / "catalog.sqlite3").exists()


def test_a_server_brings_the_old_activity_in_at_startup(tmp_path):
    from asset_workbench import projects as projects_mod
    from asset_workbench.server import studio_server
    from asset_workbench.services.editors import EditorService

    folder = tmp_path / "proj"
    _old_log(folder, [{"kind": "rendered", "at": _stamp(1)}])
    entry = projects_mod.make_entry(folder)
    projects_mod.save([entry], projects_mod.default_path())

    server = studio_server(
        port=0, editor_service=EditorService(tmp_path / "editors.json", finder=dict, launcher=lambda argv: None),
    )
    try:
        with activity_days.default_db().reading() as session:
            assert ActivityRepository(session).count(entry["path"]) == 1
    finally:
        server.server_close()
