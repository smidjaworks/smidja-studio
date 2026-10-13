import asset_workbench.events as events_mod
from asset_workbench.events import EventLog, load
from conftest import get_json, post_json


def test_recording_an_event_appends_it_to_the_log(tmp_path):
    log = EventLog(tmp_path)
    log.record("rendered", count=8, seed=5)

    stored = load(tmp_path / ".asset-workbench" / "events.json")
    assert len(stored) == 1
    assert stored[0]["kind"] == "rendered"
    assert stored[0]["count"] == 8
    assert stored[0]["seed"] == 5
    assert "at" in stored[0]


def test_recent_returns_events_newest_first(tmp_path):
    log = EventLog(tmp_path)
    log.record("prompts", count=8)
    log.record("rendered", count=8)

    assert [event["kind"] for event in log.recent()] == ["rendered", "prompts"]


def test_the_log_is_capped_to_the_most_recent_events(tmp_path, monkeypatch):
    monkeypatch.setattr(events_mod, "MAX_EVENTS", 3)
    log = EventLog(tmp_path)
    for i in range(5):
        log.record("rendered", count=i)

    recent = log.recent()
    assert len(recent) == 3
    assert [event["count"] for event in recent] == [4, 3, 2]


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
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/prompts/save", {})
    _, rendered = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    ids = [image["id"] for image in rendered["images"][:4]]

    post_json(workbench.base, "/gallery/keep-all", {"ids": ids})
    post_json(workbench.base, "/gallery/keep-all", {"ids": ids[:3], "keep": False})

    # A reloaded page learns what was kept from the same call that lists the images.
    assert get_json(workbench.base, "/generate/images.json")["kept"] == [ids[3]]
