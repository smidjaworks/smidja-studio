"""The voices place over HTTP: voices made and chosen, lines written and recorded, takes picked,
and what goes stale when a line or a voice changes. The voice server is a stand-in."""

from __future__ import annotations

import threading
from dataclasses import replace
from types import SimpleNamespace

import pytest
from conftest import get_bytes, get_json, make_character, post_json, until
from stand_in_voice import StandInVoice, speaking
from workbench_voice import Health, VoiceFailed

from asset_workbench.catalog.repository.library_uses import catalog_links
from asset_workbench.features.catalog.dialog_script import format_line, parse
from asset_workbench.features.catalog.voice_files import unnamed_recordings
from asset_workbench.features.catalog.voice_jobs import VoiceJobs
from asset_workbench.features.make.render_queue import RenderQueue
from asset_workbench.jobs.voice_turn import take_left
from asset_workbench.services.catalog_database import for_project
from asset_workbench.services.progress import ProgressBoard


@pytest.fixture
def voice(monkeypatch) -> StandInVoice:
    return speaking(monkeypatch)


def _ok(wb, path: str, body: dict) -> dict:
    status, answer = post_json(wb.base, path, body)
    assert status == 200, answer
    return answer


def _refused(wb, path: str, body: dict) -> dict:
    status, answer = post_json(wb.base, path, body)
    assert status >= 400, answer
    return answer


def _place(wb) -> dict:
    return get_json(wb.base, "/voices.json")


def _entry(wb, job: str) -> dict:
    return next(e for e in get_json(wb.base, "/renders")["entries"] if e["id"] == job)


def _ended(wb, job: str) -> dict:
    return until(
        lambda: (
            entry if (entry := _entry(wb, job))["state"] in ("done", "failed", "stopped") else None
        )
    )


def _cast(wb, character: str, **body) -> list[str]:
    asked = {"character_id": character, "description": "a warm alto", **body}
    ended = _ended(wb, _ok(wb, "/voices/cast", asked)["render"]["id"])
    assert ended["state"] == "done", ended
    return ended["result"]["takes"]


def _voiced(wb, name: str = "Ember") -> str:
    """A character that speaks with the first voice made for it."""
    character = make_character(wb.base, name)["id"]
    _ok(wb, "/voices/choose", {"character_id": character, "take": _cast(wb, character)[0]})
    return character


def _line(wb, character: str, name: str = "hurt", words: str = "Ow! Watch it.", **said) -> str:
    line = {"character_id": character, "name": name, "words": words, **said}
    return _ok(wb, "/voices/lines", {"lines": [line]})["lines"][0]


def _record(wb, **body) -> dict:
    return _ended(wb, _ok(wb, "/voices/record", body)["render"]["id"])


def _state(wb, line: str) -> tuple[str, list[str]]:
    row = next(row for row in _place(wb)["lines"] if row["id"] == line)
    return row["state"], row["why"]


def _takes(wb, line: str) -> list[dict]:
    return next(row for row in _place(wb)["lines"] if row["id"] == line)["takes"]


def _script(wb, text: str, speaker: str) -> None:
    """A dialog of one line, said by ``speaker``."""
    quest = _ok(wb, "/story/quests/save", {"name": "the miller's key"})
    step = _ok(wb, "/story/steps/save", {"quest_id": quest["id"], "goal": "talk"})
    dialog = _ok(wb, "/story/dialogs/save", {"step_id": step["id"]})
    _ok(wb, "/story/lines/save", {"dialog_id": dialog["id"], "text": f"{speaker} {text}"})


# ---- casting ---------------------------------------------------------------------


def test_a_place_with_no_catalog_is_empty_and_says_what_a_voice_can_be_made_of(workbench):
    place = _place(workbench)
    assert (place["cast"], place["lines"], place["voices"]) == ([], [], [])
    assert place["languages"] == ["english", "japanese", "chinese"]
    assert "serena" in [speaker["id"] for speaker in place["speakers"]]


def test_a_described_voice_is_made_several_times_and_one_is_chosen(workbench, voice):
    ember = make_character(workbench.base, "Ember")["id"]
    takes = _cast(workbench, ember, count=2, seed=11)

    (asked,) = voice.asked
    assert (asked.description, asked.count, asked.seed) == ("a warm alto", 2, 11)
    assert asked.words and asked.words.startswith("I have walked these roads")
    made = _place(workbench)["voices"]
    assert [take["id"] for take in made] == takes
    assert made[0]["checks"]["heard"] == "as asked" and made[0]["seconds"] == 1.5
    assert get_bytes(workbench.base, f"/voices/takes/{takes[1]}.wav")[0][:4] == b"RIFF"
    assert (workbench.project / made[0]["file"]).is_file()

    chosen = _ok(workbench, "/voices/choose", {"character_id": ember, "take": takes[1]})
    assert chosen["voice"]["samples"] == {"english": takes[1]} and chosen["stale"] == 0
    (row,) = _place(workbench)["cast"]
    assert row["voice"]["description"] == "a warm alto" and row["before"] is None


def test_a_built_in_speaker_needs_no_take(workbench, voice):
    ember = make_character(workbench.base, "Ember")["id"]
    chosen = _ok(workbench, "/voices/choose", {"character_id": ember, "speaker": "ryan"})
    assert chosen["voice"]["speaker"] == "ryan"
    line = _line(workbench, ember)
    assert _record(workbench, lines=[line], takes=1)["state"] == "done"
    assert voice.asked[-1].voice.speaker == "ryan"


def test_a_variation_speaks_as_its_base_until_it_has_a_voice_of_its_own(workbench, voice):
    ember = _voiced(workbench)
    winter = _ok(workbench, "/catalog/characters/variation", {"base_id": ember, "name": "winter"})[
        "id"
    ]
    cast = {row["character_id"]: row for row in _place(workbench)["cast"]}
    assert cast[winter]["follows"] == ember
    assert cast[winter]["voice"]["id"] == cast[ember]["voice"]["id"]

    _ok(workbench, "/voices/choose", {"character_id": winter, "speaker": "serena"})
    cast = {row["character_id"]: row for row in _place(workbench)["cast"]}
    assert cast[winter]["follows"] is None and cast[winter]["voice"]["speaker"] == "serena"


def test_a_second_language_gets_a_sample_in_the_same_voice(workbench, voice):
    ember = _voiced(workbench)
    line = _line(workbench, ember, "greet", "こんにちは、旅の人。")
    assert _state(workbench, line) == ("none", ["no_sample"])

    (heard,) = _cast(workbench, ember, description="", language="japanese", count=1)
    assert voice.asked[-1].voice.sample is not None
    _ok(workbench, "/voices/choose", {"character_id": ember, "take": heard})
    (row,) = _place(workbench)["cast"]
    assert set(row["voice"]["samples"]) == {"english", "japanese"} and row["before"] is None
    assert _state(workbench, line) == ("to_record", [])


# ---- lines -----------------------------------------------------------------------


def test_lines_are_written_all_or_none_and_each_refusal_says_which(workbench, voice):
    ember = _voiced(workbench)
    good = {"character_id": ember, "name": "hurt", "words": "Ow!"}
    refused = _refused(
        workbench,
        "/voices/lines",
        {"lines": [good, {"character_id": ember, "name": "greet"}, {**good, "name": "HURT"}]},
    )
    assert refused["code"] == "voice.lines_refused"
    assert [(e["field"], e["code"]) for e in refused["errors"]] == [
        ("lines.1", "voice.line_incomplete"),
        ("lines.2", "voice.line_exists"),
    ]
    assert _place(workbench)["lines"] == []


def test_a_script_line_keeps_its_words_and_takes_a_direction(workbench, voice):
    ember = _voiced(workbench)
    _script(workbench, "(furious, wants him gone): Get out.", "Ember")
    (line,) = _place(workbench)["lines"]
    assert (line["emotion"], line["intent"]) == ("furious", "wants him gone")
    assert line["dialog"] and line["character_id"] == ember

    refused = _refused(
        workbench, "/voices/lines", {"lines": [{"id": line["id"], "words": "Stay."}]}
    )
    assert refused["errors"][0]["code"] == "voice.words_are_the_storys"
    _ok(workbench, "/voices/lines", {"lines": [{"id": line["id"], "emotion": "tired"}]})
    (line,) = _place(workbench)["lines"]
    assert (line["words"], line["emotion"], line["intent"]) == (
        "Get out.",
        "tired",
        "wants him gone",
    )


def test_a_line_is_recorded_picked_and_goes_stale_when_it_changes(workbench, voice):
    ember = _voiced(workbench)
    line = _line(workbench, ember, emotion="angry", intent="wants him gone")
    assert _state(workbench, line) == ("to_record", [])

    ended = _record(workbench, lines=[line], takes=2)
    assert ended["state"] == "done" and len(ended["result"]["takes"]) == 2
    said = voice.asked[-1].lines[0]
    assert (said.words, said.direction) == (
        "Ow! Watch it.",
        "Angry. The speaker's intent: Wants him gone.",
    )
    assert _state(workbench, line) == ("to_pick", [])

    first, second = (take["id"] for take in _takes(workbench, line))
    (picked,) = _ok(workbench, "/voices/mark", {"pick": [first]})["takes"]
    assert picked["picked"] and picked["library_id"]
    assert _state(workbench, line) == ("ready", [])
    # A named line may have several: the game varies between them.
    _ok(workbench, "/voices/mark", {"pick": [second]})
    assert [take["picked"] for take in _takes(workbench, line)] == [True, True]

    _ok(workbench, "/voices/lines", {"lines": [{"id": line, "words": "Ow!"}]})
    assert _state(workbench, line) == ("stale", ["words"])
    _ok(workbench, "/voices/lines", {"lines": [{"id": line, "words": "Ow! Watch it."}]})
    assert _state(workbench, line) == ("ready", [])


def test_a_picked_take_is_a_track_among_the_assets_under_the_lines_name(workbench, voice):
    line = _line(workbench, _voiced(workbench))
    (take,) = _record(workbench, lines=[line], takes=1)["result"]["takes"]
    (picked,) = _ok(workbench, "/voices/mark", {"pick": [take]})["takes"]
    entries = get_json(workbench.base, "/library.json")["entries"]
    kept = next(entry for entry in entries if entry["id"] == picked["library_id"])
    assert (kept["label"], kept["kind"]) == ("Ember · hurt", "track")


def test_a_script_line_has_one_picked_take(workbench, voice):
    _voiced(workbench)
    _script(workbench, ": Get out.", "Ember")
    (line,) = _place(workbench)["lines"]
    first, second = _record(workbench, lines=[line["id"]], takes=2)["result"]["takes"]
    _ok(workbench, "/voices/mark", {"pick": [first]})
    _ok(workbench, "/voices/mark", {"pick": [second]})
    assert [t["picked"] for t in _takes(workbench, line["id"])] == [False, True]


def test_a_new_voice_makes_the_lines_stale_until_it_is_taken_back(workbench, voice):
    ember = _voiced(workbench)
    line = _line(workbench, ember)
    (take,) = _record(workbench, lines=[line], takes=1)["result"]["takes"]
    _ok(workbench, "/voices/mark", {"pick": [take]})

    chosen = _ok(workbench, "/voices/choose", {"character_id": ember, "speaker": "ryan"})
    assert (chosen["stale"], chosen["to_record"]) == (1, 1)
    assert _state(workbench, line) == ("stale", ["voice"])
    back = _ok(workbench, "/voices/take-back", {"character_id": ember})
    assert back["voice"]["speaker"] is None and back["to_record"] == 0
    assert _state(workbench, line) == ("ready", [])


# ---- recording --------------------------------------------------------------------


def test_the_voice_it_has_chosen_again_changes_nothing(workbench, voice):
    ember = _voiced(workbench)
    first = _place(workbench)["cast"][0]["voice"]
    second = _cast(workbench, ember)[0]
    for _ in range(2):
        chosen = _ok(workbench, "/voices/choose", {"character_id": ember, "take": second})
    row = _place(workbench)["cast"][0]
    assert (row["voice"]["id"], row["before"]) == (chosen["voice"]["id"], first)
    for _ in range(2):
        _ok(workbench, "/voices/choose", {"character_id": ember, "speaker": "Uncle Fu"})
    row = _place(workbench)["cast"][0]
    assert row["voice"]["speaker"] == "uncle_fu"
    assert row["before"]["id"] == chosen["voice"]["id"]


def test_every_voice_made_in_another_language_can_be_chosen(workbench, voice):
    ember = _voiced(workbench)
    asked = {"description": "", "language": "japanese"}
    _ok(
        workbench,
        "/voices/choose",
        {"character_id": ember, "take": _cast(workbench, ember, **asked)[0]},
    )
    first, second, _ = _cast(workbench, ember, **asked)
    for take in (first, second):
        chosen = _ok(workbench, "/voices/choose", {"character_id": ember, "take": take})
        assert chosen["voice"]["samples"]["japanese"] == take


def test_a_variation_is_heard_in_its_bases_voice_and_goes_back_to_it(workbench, voice):
    ember = _voiced(workbench)
    burnt = make_character(workbench.base, "burnt", variant_of=ember)["id"]
    take = _cast(workbench, burnt, description="", language="japanese")[0]
    chosen = _ok(workbench, "/voices/choose", {"character_id": burnt, "take": take})
    assert chosen["voice"]["samples"]["japanese"] == take
    rows = {row["character_id"]: row for row in _place(workbench)["cast"]}
    assert rows[burnt]["follows"] == ember and rows[ember]["voice"] == rows[burnt]["voice"]

    _ok(workbench, "/voices/choose", {"character_id": burnt, "speaker": "ryan"})
    _ok(workbench, "/voices/take-back", {"character_id": burnt})
    rows = {row["character_id"]: row for row in _place(workbench)["cast"]}
    assert rows[burnt]["follows"] == ember and rows[burnt]["before"]["speaker"] == "ryan"


def test_a_voice_is_chosen_only_from_what_the_server_can_speak_from(workbench, voice):
    ember = make_character(workbench.base, "Ember")["id"]
    refused = _refused(workbench, "/voices/choose", {"character_id": ember, "speaker": "Morgan"})
    assert refused["code"] == "voice.speaker_unknown"
    voice.new = replace(voice.new, seconds=0.6)
    take = _cast(workbench, ember)[0]
    refused = _refused(workbench, "/voices/choose", {"character_id": ember, "take": take})
    assert refused["code"] == "voice.sample_length" and refused["params"]["seconds"] == 0.6


def test_a_take_that_fits_lets_go_of_those_that_no_longer_do(workbench, voice):
    line = _line(workbench, _voiced(workbench))
    old = _record(workbench, lines=[line], takes=1)["result"]["takes"]
    _ok(workbench, "/voices/mark", {"pick": old})
    _ok(workbench, "/voices/lines", {"lines": [{"id": line, "words": "Not the ribs again."}]})
    assert _state(workbench, line) == ("stale", ["words"])
    new = _record(workbench, lines=[line], takes=2)["result"]["takes"]
    # Recorded again it waits to be heard, though the older take is still in use.
    assert _state(workbench, line) == ("to_pick", [])
    _ok(workbench, "/voices/mark", {"pick": new})
    assert _state(workbench, line) == ("ready", [])
    assert [take["picked"] for take in _takes(workbench, line)] == [False, True, True]


def test_a_direction_reads_back_from_the_script_as_it_was_given(workbench, voice):
    _voiced(workbench)
    _script(workbench, ": Get out.", "Ember")
    line = _place(workbench)["lines"][0]
    for emotion, intent in (("furious, cold", ""), ("sad (quiet)", ""), ("", "wants (him) gone")):
        sent = {"id": line["id"], "emotion": emotion, "intent": intent}
        refused = _refused(workbench, "/voices/lines", {"lines": [sent]})
        assert refused["errors"][0]["code"] == "voice.direction_marks"
    sent = {"id": line["id"], "emotion": "furious", "intent": "wants: him gone, now"}
    _ok(workbench, "/voices/lines", {"lines": [sent]})
    text = "Ember (furious, wants: him gone, now): Get out."
    assert format_line(parse(text)) == text
    assert parse(text)["intent"] == "wants: him gone, now"


def test_a_renamed_line_that_is_refused_says_which_beside_others(workbench, voice):
    ember = _voiced(workbench)
    _line(workbench, ember, "hurt")
    greet = _line(workbench, ember, "greet", "Hello.")
    lines = [{"id": greet, "name": "hurt"}, {"character_id": ember, "name": "bye", "words": "Bye."}]
    refused = _refused(workbench, "/voices/lines", {"lines": lines, "remove": []})
    assert [(e["field"], e["code"]) for e in refused["errors"]] == [
        ("lines.0", "voice.line_exists")
    ]


def test_a_picked_take_counts_as_used_and_comes_back_when_its_track_was_removed(workbench, voice):
    line = _line(workbench, _voiced(workbench))
    take = _record(workbench, lines=[line], takes=1)["result"]["takes"][0]
    refused = _refused(workbench, "/voices/mark", {"pick": [take], "drop": ["nothing"]})
    assert refused["code"] == "catalog.missing"
    assert _takes(workbench, line)[0]["library_id"] is None
    _ok(workbench, "/voices/mark", {"pick": [take]})
    track = _takes(workbench, line)[0]["library_id"]
    with for_project(workbench.project).reading() as session:
        assert track in catalog_links(session)


def test_removing_a_character_counts_its_lines_and_recordings(workbench, voice):
    ember = _voiced(workbench)
    make_character(workbench.base, "burnt", variant_of=ember)
    _record(workbench, lines=[_line(workbench, ember)], takes=2)
    found = get_json(workbench.base, f"/catalog/removal?kind=character&id={ember}")
    goes = {row["what"]: row["count"] for row in found["goes"]}
    assert (goes["voice_lines"], goes["recordings"]) == (1, 5)
    assert {row["what"]: row["count"] for row in found["loses"]}["borrowed_voices"] == 1
    assert unnamed_recordings(workbench.project) == []
    _ok(workbench, "/catalog/characters/remove", {"id": ember})
    assert len(unnamed_recordings(workbench.project)) == 5


def test_a_line_nobody_can_say_is_left_out_with_why(workbench, voice):
    ember, bram = _voiced(workbench), make_character(workbench.base, "Bram")["id"]
    said, unsaid = _line(workbench, ember), _line(workbench, bram)
    answer = _ok(workbench, "/voices/record", {"lines": [said, unsaid], "takes": 1})
    assert answer["left_out"] == [{"line": unsaid, "character": "Bram", "why": "no_voice"}]
    assert len(_ended(workbench, answer["render"]["id"])["result"]["takes"]) == 1

    assert _refused(workbench, "/voices/record", {"lines": [unsaid]})["code"] == "voice.none"
    assert _refused(workbench, "/voices/record", {})["code"] == "voice.nothing_named"


def test_a_characters_lines_are_recorded_by_their_state(workbench, voice):
    ember = _voiced(workbench)
    first = _line(workbench, ember)
    _record(workbench, lines=[first], takes=1)
    second = _line(workbench, ember, "greet", "Hello there.")
    _record(workbench, character_id=ember, takes=1)
    assert [line.words for line in voice.asked[-1].lines] == ["Hello there."]
    assert _state(workbench, second) == ("to_pick", [])


def test_a_server_that_is_down_is_said_before_the_job_waits_in_line(workbench, voice):
    line = _line(workbench, _voiced(workbench))
    voice.health = Health("down", "not running at http://127.0.0.1:8645")
    assert _refused(workbench, "/voices/record", {"lines": [line]})["code"] == "voice.server_down"
    voice.health = Health("degraded", "not downloaded yet", missing=("base",))
    refused = _refused(workbench, "/voices/record", {"lines": [line]})
    assert refused["code"] == "voice.model_missing"


def test_a_job_that_fails_keeps_what_it_made_and_leaves_the_line_open(workbench, voice):
    line = _line(workbench, _voiced(workbench))
    voice.fails_after = 1
    ended = _record(workbench, lines=[line], takes=3)
    assert (ended["state"], ended["failure"]["code"]) == ("failed", "voice.gpu_full")
    assert len(_takes(workbench, line)) == 1
    assert get_json(workbench.base, "/renders")["paused"] is False


def test_a_server_lost_part_way_says_so(workbench, voice):
    line = _line(workbench, _voiced(workbench))
    voice.fails_after, voice.fails = 0, VoiceFailed("unreachable", "it is not running")
    ended = _record(workbench, lines=[line], takes=1)
    assert ended["failure"]["code"] == "voice.server_down"


def test_a_stopped_job_keeps_what_it_made(workbench, voice):
    line = _line(workbench, _voiced(workbench))
    voice.holds_after = 1
    job = _ok(workbench, "/voices/record", {"lines": [line], "takes": 3})["render"]["id"]
    until(lambda: len(_takes(workbench, line)) == 1)
    _ok(workbench, "/renders/stop", {})
    ended = _ended(workbench, job)
    assert ended["state"] == "stopped" and len(ended["result"]["takes"]) == 1


def test_a_job_that_fails_here_stops_the_servers_too(workbench, voice, monkeypatch):
    line = _line(workbench, _voiced(workbench))

    def full(*_):
        raise OSError("no space left on the disk")

    monkeypatch.setattr("asset_workbench.features.catalog.server_jobs.write_atomic_bytes", full)
    assert _record(workbench, lines=[line], takes=3)["state"] == "failed"
    assert voice.stopped == [f"job-{len(voice.asked)}"]


def test_a_line_taken_out_while_it_is_recorded_is_passed_over(workbench, voice):
    ember = _voiced(workbench)
    first, second = _line(workbench, ember), _line(workbench, ember, "greet", "Hello there.")
    before = set((workbench.project / "voices").iterdir())
    voice.holds_after = 1
    job = _ok(workbench, "/voices/record", {"lines": [first, second], "takes": 1})["render"]["id"]
    until(lambda: _takes(workbench, first))
    _ok(workbench, "/voices/lines", {"remove": [second]})
    voice.go_on.set()
    ended = _ended(workbench, job)
    assert (ended["state"], len(ended["result"]["takes"])) == ("done", 1)
    assert [item["status"] for item in ended["items"]] == ["done", "skipped"]
    assert len(set((workbench.project / "voices").iterdir()) - before) == 1


def test_a_paused_recording_gives_the_card_back_and_goes_on_with_the_rest(workbench, voice):
    line = _line(workbench, _voiced(workbench))
    voice.holds_after = 1
    job = _ok(workbench, "/voices/record", {"lines": [line], "takes": 3})["render"]["id"]
    until(lambda: len(_takes(workbench, line)) == 1)
    _ok(workbench, "/renders/pause", {})
    until(lambda: voice.stopped)
    voice.go_on.set()
    _ok(workbench, "/renders/resume", {})
    ended = _ended(workbench, job)
    assert (ended["state"], len(ended["result"]["takes"])) == ("done", 3)
    assert voice.asked[-1].takes == 2


def test_a_job_that_loses_its_server_as_the_workbench_closes_is_cut_off(tmp_path):
    leaves = threading.Event()

    class Recorder:
        def validate(self, kind, body):
            pass

        def run(self, entry_id, kind, body, keep):
            leaves.wait(5)
            raise OSError("the voice server is gone")

    line = RenderQueue(tmp_path)
    line.bind(Recorder(), ProgressBoard())
    job = line.submit("record", {"lines": ["a"], "takes": 1})["id"]
    until(lambda: line.get(job)["state"] == "running")
    line.close()
    leaves.set()
    until(lambda: line.get(job)["state"] != "running")
    assert RenderQueue(tmp_path).get(job)["state"] == "interrupted"


def test_a_job_cut_off_by_a_restart_goes_on_with_the_takes_it_had_not_made(workbench, voice):
    ember = _voiced(workbench)
    first, second = _line(workbench, ember), _line(workbench, ember, "greet", "Hello there.")
    body: dict[str, object] = {"lines": [first, second], "takes": 2}
    made = _record(workbench, lines=[first], takes=2)["result"]["takes"]
    entry: dict[str, object] = {
        "kind": "record",
        "body": body,
        "plan": {"left_job": "job-of-before"},
        "items": [
            {"line": first, "take": made[0]},
            {"line": first, "take": made[1]},
            {"line": second, "take": None},
            {"line": second, "take": None},
        ],
    }

    assert take_left(entry) is None
    app = SimpleNamespace(
        comfy=SimpleNamespace(let_go_of_memory=lambda: None),
        progress=ProgressBoard(),
        voice_server=SimpleNamespace(service=lambda: voice),
        catalog_db=SimpleNamespace(for_folder=for_project),
    )
    jobs = VoiceJobs(app, SimpleNamespace(folder=workbench.project))
    answer = jobs.run("cut-off", "record", entry["body"], lambda **_: None)
    assert voice.stopped == ["job-of-before"]
    assert [line.words for line in voice.asked[-1].lines] == ["Hello there."]
    assert len(answer["takes"]) == 4 and answer["takes"][:2] == made


def test_the_line_keeps_which_takes_a_job_made_across_a_restart(tmp_path):
    asked: list[dict] = []
    cut_off = threading.Event()

    class Recorder:
        def validate(self, kind, body):
            pass

        def run(self, entry_id, kind, body, keep):
            asked.append(body)
            line = {"line": "a", "who": "Ember", "words": "Ow!", "status": "queued", "take": None}
            keep(items=[dict(line), dict(line)])
            keep(items=[{**line, "status": "done", "take": "t1"}, dict(line)])
            cut_off.wait(5)
            return {"takes": ["t1", "t2"]}

    before = RenderQueue(tmp_path)
    before.bind(Recorder(), ProgressBoard())
    job = before.submit("record", {"lines": ["a"], "takes": 2})["id"]
    until(lambda: any(item["take"] for item in before.get(job)["items"]))

    after = RenderQueue(tmp_path)  # the server stopped there: the file is all that is left
    cut_off.set()
    assert after.get(job)["state"] == "interrupted"
    after.bind(Recorder(), ProgressBoard())
    after.resume()
    until(lambda: after.get(job)["state"] == "done")
    assert asked[-1]["made_takes"] == [{"line": "a", "take": "t1"}]
    before.close()
    after.close()


def test_a_job_cut_off_after_its_last_take_is_done():
    items = [{"line": "a", "take": "t1"}]
    assert take_left({"kind": "record", "body": {}, "items": items}) == {"takes": ["t1"]}
