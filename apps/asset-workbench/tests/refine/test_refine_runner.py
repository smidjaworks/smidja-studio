"""The refine loops run on the server: a round goes render, describe, improve on a thread of its
own, each step is written to refine.json, and a round a stopped server cut off resumes from the
step it reached without rendering again."""

from __future__ import annotations

import json
import threading

import pytest
from conftest import until

from asset_workbench.features.refine import refine_runner
from asset_workbench.features.refine.refine_runner import (
    RefineLoops,
    RenderBusy,
    worth_another_round,
)
from sprite_workbench.web.errors import Conflict


class Steps:
    """Fake render, describe and improve steps; each records its calls."""

    def __init__(self, proposals=("a better fox",), hold=None, fail=None, busy=0):
        self.calls = []
        self.proposals = list(proposals)
        self.hold = hold or {}  # step -> Event to wait on before answering
        self.fail = fail
        self.busy = busy  # how many renders find the render lock taken
        self.stopped = set()

    def cancelled(self, job_id):
        return job_id in self.stopped

    def question(self, studio):
        return "describe it"

    def _step(self, name, **kw):
        self.calls.append((name, kw))
        if name in self.hold:
            self.hold[name].wait(5)
        if self.fail == name:
            raise ValueError(f"{name} went wrong")

    def render(self, job_id, **kw):
        if self.busy:
            self.busy -= 1
            raise RenderBusy()
        self._step("render", **kw)
        return ["r1", "r2"]

    def describe(self, job_id, **kw):
        self._step("describe", **kw)
        return {
            "items": [{"label": "subject", "text": f"seen {kw['picture']['id']}"}],
            "reference": None,
        }

    def improve(self, job_id, **kw):
        self._step("improve", **kw)
        proposal = self.proposals.pop(0) if self.proposals else kw["prompt"]
        return {
            "prompt": proposal,
            "reason": "the cloak was blue",
            "unchanged": proposal == kw["prompt"],
            "lines": [{"label": "subject", "verdict": "differs"}],
            "note": "",
        }


FORM = {
    "target": "a red cloak",
    "keep": [],
    "per": 2,
    "same_seed": True,
    "seed": 7,
    "workflow": "",
    "picture": None,
}


def _settings(prompt="a fox"):
    return {
        "prompt": prompt,
        "target": "a red cloak",
        "keep": [],
        "per": 2,
        "seed": 7,
        "workflow": None,
        "rules": "",
        "picture": None,
    }


def _run(loops, steps, rounds=1, prompt="a fox", *, studio=None, label="V1"):
    s = loops.run(
        steps,
        studio,
        label=label,
        slot=0,
        record=None,
        form=FORM,
        settings=_settings(prompt),
        rounds=rounds,
    )
    return s["id"]


def test_a_round_renders_describes_each_render_and_ends_awaiting_with_the_writer_s_proposal(
    tmp_path,
):
    loops, steps = RefineLoops(tmp_path), Steps()

    sid = _run(loops, steps)
    loops.join()

    s = loops.get(sid)
    assert s["step"] == "awaiting" and s["pending"] is None
    assert [r["proposal"] for r in s["rounds"]] == ["a better fox"]
    assert s["rounds"][0]["ids"] == ["r1", "r2"]
    assert [c[0] for c in steps.calls] == ["render", "describe", "describe", "improve"]
    assert steps.calls[0][1]["text"] == "a fox" and steps.calls[0][1]["count"] == 2


def test_the_loop_is_kept_in_refine_json_and_read_back(tmp_path):
    loops = RefineLoops(tmp_path)
    sid = _run(loops, Steps())
    loops.join()

    kept = json.loads((tmp_path / ".asset-workbench" / "refine.json").read_text(encoding="utf-8"))
    assert kept[0]["id"] == sid
    assert RefineLoops(tmp_path).get(sid)["rounds"][0]["proposal"] == "a better fox"


def test_auto_run_goes_round_again_with_the_proposal_while_it_is_worth_it(tmp_path):
    loops, steps = RefineLoops(tmp_path), Steps(proposals=("fox two", "fox three", "fox two"))

    sid = _run(loops, steps, rounds=5)
    loops.join()

    rounds = loops.get(sid)["rounds"]
    # The third proposal was tried before, so it does not go round a fourth time.
    assert [r["prompt"] for r in rounds] == ["a fox", "fox two", "fox three"]
    assert loops.get(sid)["auto"] is None


def test_auto_run_is_never_read_as_awaiting_between_two_rounds(tmp_path):
    # The page stops watching a loop it reads as awaiting, so the round after never showed.
    loops, steps = RefineLoops(tmp_path), Steps(proposals=("fox two", "fox three"))
    kept, save = [], loops._save

    def spied():
        save()
        kept.append(json.loads(loops.path.read_text(encoding="utf-8"))[0])

    loops._save = spied
    _run(loops, steps, rounds=3)
    loops.join()

    between = [s for s in kept if 0 < len(s["rounds"]) < 3]
    assert between and all(s["step"] in ("render", "describe", "improve") for s in between)
    # A server stopped right there still knows the round it was going into, and the rounds left.
    cut = next(s for s in between if len(s["rounds"]) == 1)
    assert cut["pending"]["settings"]["prompt"] == "fox two" and cut["auto_left"] == 2


def test_a_stop_while_describing_ends_the_round_without_adding_one(tmp_path):
    release = threading.Event()
    loops, steps = RefineLoops(tmp_path), Steps(hold={"describe": release})
    sid = _run(loops, steps)
    until(lambda: any(c[0] == "describe" for c in steps.calls))

    loops.stop(sid)
    release.set()
    loops.join()

    s = loops.get(sid)
    assert s["step"] == "idle" and s["rounds"] == [] and s["failure"] is None
    assert "improve" not in [c[0] for c in steps.calls]


def test_a_step_stopped_from_the_activity_bar_stops_the_loop(tmp_path):
    loops, steps = RefineLoops(tmp_path), Steps()
    steps.cancelled = lambda job_id: True

    sid = _run(loops, steps)
    loops.join()

    assert [c[0] for c in steps.calls] == ["render"] and loops.get(sid)["step"] == "idle"


def test_a_failed_step_says_which_and_why(tmp_path):
    loops = RefineLoops(tmp_path)

    sid = _run(loops, Steps(fail="improve"))
    loops.join()

    assert loops.get(sid)["failure"] == {
        "step": "improve",
        "code": "refine.step_failed",
        "message": "improve went wrong",
        "params": {},
        "errors": [],
    }
    assert loops.get(sid)["step"] == "failed"


def test_a_render_waits_for_the_render_lock_and_then_runs(tmp_path, monkeypatch):
    monkeypatch.setattr(refine_runner, "WAIT_S", 0.01)
    loops, steps = RefineLoops(tmp_path), Steps(busy=2)

    sid = _run(loops, steps)
    loops.join()

    assert loops.get(sid)["step"] == "awaiting"


def test_a_round_cut_off_by_a_stopped_server_opens_interrupted_and_resumes_without_rendering_again(
    tmp_path,
):
    release = threading.Event()
    first, steps = RefineLoops(tmp_path), Steps(hold={"describe": release})
    sid = _run(first, steps)
    until(lambda: any(c[0] == "describe" for c in steps.calls))

    # A second server reads the file while the first is still mid-describe, as after a crash.
    reopened = RefineLoops(tmp_path)
    release.set()
    first.join()
    s = reopened.get(sid)
    assert s["step"] == "interrupted" and s["pending"]["ids"] == ["r1", "r2"]

    again = Steps()
    reopened.resume(again, None, sid)
    reopened.join()

    assert [c[0] for c in again.calls] == ["describe", "describe", "improve"]
    assert reopened.get(sid)["step"] == "awaiting" and len(reopened.get(sid)["rounds"]) == 1


def test_an_interrupted_round_can_be_discarded_and_only_an_interrupted_one_resumed(tmp_path):
    loops = RefineLoops(tmp_path)
    sid = _run(loops, Steps())
    loops.join()

    with pytest.raises(ValueError, match="no interrupted round"):
        loops.resume(Steps(), None, sid)
    assert loops.discard(sid)["step"] == "awaiting"


def test_a_loop_that_is_running_cannot_be_run_again(tmp_path):
    release = threading.Event()
    loops = RefineLoops(tmp_path)
    _run(loops, Steps(hold={"render": release}))

    with pytest.raises(Conflict, match="already being refined") as refused:
        _run(loops, Steps())
    assert refused.value.status == 409
    release.set()
    loops.join()


def test_asking_again_replaces_that_round_s_proposal(tmp_path):
    loops = RefineLoops(tmp_path)
    sid = _run(loops, Steps())
    loops.join()

    loops.improve_again(
        Steps(proposals=("a scarlet fox",)), sid, n=1, target="scarlet", keep=["fox"], rules=""
    )
    loops.join()

    assert loops.get(sid)["rounds"][0]["proposal"] == "a scarlet fox"


def test_asking_again_on_one_loop_leaves_another_loop_s_studio_alone(tmp_path):
    # Loop A is between rounds when B's proposal is asked again (with no studio): A's next
    # render still has the studio it was started with.
    studio = object()
    loops = RefineLoops(tmp_path)
    other = _run(loops, Steps(), studio=studio, label="V2")
    loops.join()
    release = threading.Event()
    steps = Steps(proposals=("fox two", "fox three"), hold={"improve": release})
    _run(loops, steps, rounds=2, studio=studio)
    until(lambda: any(name == "improve" for name, _ in steps.calls))

    loops.improve_again(steps, other, n=1, target="scarlet", keep=[], rules="")
    release.set()
    loops.join()

    renders = [kw for name, kw in steps.calls if name == "render"]
    assert len(renders) == 2 and all(kw["studio"] is studio for kw in renders)


def test_a_loop_starts_from_the_rounds_its_row_kept(tmp_path):
    record = {
        "target": "red",
        "keep": [],
        "per": 2,
        "seed": 3,
        "rounds": [
            {
                "prompt": "a fox",
                "ids": ["x"],
                "seen": [[{"label": "subject", "text": "fox"}]],
                "proposal": "a red fox",
                "reason": "",
                "lines": [],
                "unchanged": False,
                "note": "",
            }
        ],
    }

    s = RefineLoops(tmp_path).ensure("V1", 0, record)

    assert s["step"] == "awaiting" and s["rounds"][0]["n"] == 1 and s["made"] == 1


def test_another_round_is_worth_it_only_for_a_new_proposal_with_something_still_differing():
    round_ = {"prompt": "a", "proposal": "b", "unchanged": False, "lines": [{"verdict": "differs"}]}

    assert worth_another_round(round_, [])
    assert not worth_another_round({**round_, "lines": [{"verdict": "matches"}]}, [])
    assert not worth_another_round(round_, [{"prompt": "B "}])


def test_a_loop_runs_as_a_recipe_on_the_game_s_recipes_line(tmp_path):
    loops = RefineLoops(tmp_path)

    sid = _run(loops, Steps(), rounds=2)
    loops.join()

    run = loops.line.get(loops.get(sid)["run"])
    assert run["kind"] == "recipe" and run["body"]["owner"] == "refine"
    assert run["state"] == "done"
    rounds = run["result"]["answers"]["rounds"]["rounds"]
    assert [sorted(r) for r in rounds] == [["describe", "improve", "render"]] * 2


def test_a_restart_leaves_a_cut_off_loop_to_its_session_and_the_recipes_line_free(tmp_path):
    release = threading.Event()
    first, steps = RefineLoops(tmp_path), Steps(hold={"describe": release})
    sid = _run(first, steps)
    until(lambda: any(c[0] == "describe" for c in steps.calls))

    reopened = RefineLoops(tmp_path)
    release.set()
    first.join()

    run = reopened.line.get(reopened.get(sid)["run"])
    assert run["state"] == "stopped" and not reopened.line.paused
    assert reopened.get(sid)["step"] == "interrupted"
