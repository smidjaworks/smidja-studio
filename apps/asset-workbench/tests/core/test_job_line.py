"""A line of jobs (jobs/line.py) for any kind of work: one at a time, kept on disk, and a job
that stops for the person parks out of the line until they say go on."""

import threading

import pytest
from conftest import refused, until

from asset_workbench.jobs.line import Line, work_left
from asset_workbench.jobs.lines import Lines
from asset_workbench.services.progress import ProgressBoard


class Chores(Line):
    KINDS = ("chore",)
    STATE_FILE = "queue"
    NOUN = "chore"

    def resume_as(self, entry):
        # What the chore had done, handed back to it.
        entry["body"] = {**entry["body"], "done": entry.get("plan")}
        return None


class Runner:
    """Parks the first time a chore asks to, and answers with what it was given."""

    def __init__(self):
        self.runs = []

    def validate(self, kind, body):
        if body.get("bad"):
            raise ValueError("a bad chore")

    def run(self, entry_id, kind, body, keep):
        self.runs.append(body)
        if body.get("ask") and "given" not in body:
            keep(plan={"step": 1})
            return {"parked": {"why": "pick one"}}
        return {"given": body.get("given"), "done": body.get("done")}


def _line(tmp_path, runner=None):
    line = Chores(tmp_path)
    line.bind(runner or Runner(), ProgressBoard())
    return line


def _state(line, entry_id):
    return line.get(entry_id)["state"]


def test_a_job_that_asks_for_the_person_parks_and_the_next_one_runs_meanwhile(tmp_path):
    line = _line(tmp_path)
    asking = line.submit("chore", {"ask": True})["id"]
    after = line.submit("chore", {})["id"]

    until(lambda: _state(line, after) == "done")

    parked = line.get(asking)
    assert parked["state"] == "parked" and parked["parked"] == {"why": "pick one"}
    assert line.wait(asking) == {"stopped": True}  # nothing to answer while it waits for you


def test_go_on_puts_a_parked_job_first_with_what_was_given_and_what_it_had_done(tmp_path):
    runner = Runner()
    line = _line(tmp_path, runner)
    asking = line.submit("chore", {"ask": True})["id"]
    until(lambda: _state(line, asking) == "parked")

    line.go_on(asking, {"picked": [2]})
    answer = line.wait(asking)

    assert answer == {"given": {"picked": [2]}, "done": {"step": 1}}
    assert runner.runs[-1]["given"] == {"picked": [2]}


def test_only_a_parked_job_can_go_on(tmp_path):
    line = _line(tmp_path)
    done = line.submit("chore", {})["id"]
    until(lambda: _state(line, done) == "done")

    refused("line.not_parked", line.go_on, done)


def test_a_parked_job_stays_parked_after_a_restart_and_does_not_hold_the_line(tmp_path):
    line = _line(tmp_path)
    asking = line.submit("chore", {"ask": True})["id"]
    until(lambda: _state(line, asking) == "parked")
    line.close()

    again = Chores(tmp_path)

    assert again.get(asking)["state"] == "parked" and not again.paused


def test_stopping_the_line_stops_a_parked_job_too(tmp_path):
    line = _line(tmp_path)
    asking = line.submit("chore", {"ask": True})["id"]
    until(lambda: _state(line, asking) == "parked")

    line.stop()

    assert _state(line, asking) == "stopped"


def test_a_job_that_cannot_run_is_refused_when_asked(tmp_path):
    line = _line(tmp_path)

    with pytest.raises(ValueError, match="a bad chore"):
        line.submit("chore", {"bad": True})
    refused("line.kind_unknown", line.submit, "render", {})


def test_the_lines_of_a_project_find_a_job_and_say_which_are_busy(tmp_path):
    gate = threading.Event()

    class Slow(Runner):
        def run(self, entry_id, kind, body, keep):
            gate.wait(5)
            return {}

    line = _line(tmp_path, Slow())
    lines = Lines()
    lines.add("chores", line)
    entry = line.submit("chore", {})["id"]

    assert lines.holding(entry) is line and lines.busy() == ["chores"]
    with pytest.raises(KeyError):
        lines.holding("nope")
    with pytest.raises(ValueError):
        lines.add("chores", line)
    gate.set()
    until(lambda: not lines.busy())


def _ended(started, ended, state="done"):
    return {"state": state, "started_at": started, "ended_at": ended}


def test_the_work_left_is_reckoned_from_the_jobs_that_ended_done():
    entries = [
        _ended("2026-12-19T09:00:00+00:00", "2026-12-19T09:01:00+00:00"),
        _ended("2026-12-19T09:01:00+00:00", "2026-12-19T09:04:00+00:00"),
        _ended("2026-12-19T09:04:00+00:00", "2026-12-19T09:04:05+00:00", state="failed"),
        {"state": "running", "started_at": "2026-12-19T09:05:00+00:00"},
        {"state": "waiting", "started_at": None},
        {"state": "parked", "started_at": None},
    ]

    # Two minutes a job: the running one has run half a minute of its two, one waits.
    left = work_left(entries, "2026-12-19T09:05:30+00:00")

    assert left == {"jobs": 2, "seconds": 90 + 120}


def test_the_work_left_is_not_reckoned_before_a_job_ended_done():
    assert work_left([{"state": "waiting"}], "2026-12-19T09:00:00+00:00") == {
        "jobs": 1,
        "seconds": None,
    }
    assert work_left([], "2026-12-19T09:00:00+00:00") == {"jobs": 0, "seconds": 0}


def test_the_line_says_its_work_left_and_each_jobs_pictures(tmp_path):
    line = _line(tmp_path)
    done = line.submit("chore", {})["id"]
    until(lambda: _state(line, done) == "done")

    state = line.state()

    assert state["left"] == {"jobs": 0, "seconds": 0}
    assert [e["pictures"] for e in state["entries"]] == [[]]
    assert "pictures" not in line.get(done)  # what the page reads, never what the file keeps
