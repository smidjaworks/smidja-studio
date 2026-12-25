"""The recipe engine (recipes/): a plan is checked when it is asked for, then walked step by
step on the recipes line; a stop parks the run for the person, a loop goes round until it
matches or the person says enough, and a resumed run never makes a step's answer twice."""

import threading

import pytest
from conftest import refused, until

from asset_workbench.recipes.plan import check_plan
from asset_workbench.recipes.runs import RecipeLine, RecipeRunner
from asset_workbench.recipes.steps import STEPS, Wait, step
from asset_workbench.services.progress import ProgressBoard
from comfy_batch import Unreachable

CALLS: list[tuple[str, dict]] = []


@step("t.write", gives="prompts")
def _write(ctx, args):
    CALLS.append(("write", args))
    return {"prompts": [args.get("idea", "a fox")]}


@step("t.render", gives="renders", takes={"prompts": ("prompts",)})
def _render(ctx, args):
    CALLS.append(("render", args))
    return {"ids": [f"r{len(CALLS)}"]}


@step("t.improve", gives="prompts", takes={"seen": ("renders",)})
def _improve(ctx, args):
    CALLS.append(("improve", args))
    rounds = sum(1 for name, _ in CALLS if name == "improve")
    return {"prompts": [f"better {rounds}"], "matches": rounds >= args.get("good_at", 99)}


@step("t.keep", gives="kept", stops=True)
def _keep(ctx, args):
    CALLS.append(("keep", ctx.given))
    if ctx.given is None:
        return Wait("keep what fits")
    return {"kept": ctx.given.get("ids", [])}


@step("t.job", gives="renders")
def _job(ctx, args):
    CALLS.append(("job", {"id": ctx.job_for("render")}))
    return {"ids": []}


COMFY = {"down": False}


@step("t.comfy", gives="renders")
def _comfy(ctx, args):
    CALLS.append(("comfy", args))
    if COMFY["down"]:
        raise Unreachable("could not reach ComfyUI at 127.0.0.1:8188: connection refused")
    return {"ids": ["r1"]}


gate = threading.Event()


@step("t.gate", gives="nothing")
def _gate(ctx, args):
    CALLS.append(("gate", args))
    gate.wait(5)
    return {}


# The lines a test opened, closed at its end: a worker left running would call the steps
# (and fill CALLS) while the next test runs.
OPENED: list[RecipeLine] = []


@pytest.fixture(autouse=True)
def _calls():
    CALLS.clear()
    yield
    gate.set()
    for line in OPENED:
        line.stop()
        line.close()
        line.join()
    OPENED.clear()
    COMFY["down"] = False
    CALLS.clear()


class CountingBoard(ProgressBoard):
    """The progress board, counting the times a run asked whether it may go on and was held."""

    def __init__(self) -> None:
        super().__init__()
        self.holds = 0

    def gate(self, id: str, prompt_index: int) -> str:
        answer = super().gate(id, prompt_index)
        if answer == "hold":
            self.holds += 1
        return answer


def _line(tmp_path, board=None):
    board = board or CountingBoard()
    line = RecipeLine(tmp_path)
    OPENED.append(line)
    line.bind(RecipeRunner(app=None, studio=None, board=board), board)
    line.board = board
    return line


def _ask(line, steps, name="a recipe"):
    return line.submit("recipe", {"name": name, "steps": steps})["id"]


WRITE_RENDER = [
    {"id": "s1", "step": "t.write", "args": {"idea": "a deer"}},
    {"id": "s2", "step": "t.render", "args": {"prompts": {"from": "s1"}}},
]


def _reached(line, run_id, *states):
    """The run's entry once it is in one of ``states``."""
    return until(lambda: (entry := line.get(run_id))["state"] in states and entry)


def test_a_run_walks_its_steps_and_each_takes_the_answer_before_it(tmp_path):
    line = _line(tmp_path)
    run = _ask(line, WRITE_RENDER)

    done = _reached(line, run, "done")

    assert CALLS == [
        ("write", {"idea": "a deer"}),
        ("render", {"prompts": {"prompts": ["a deer"]}}),
    ]
    assert done["result"]["answers"]["s2"] == {"ids": ["r2"]}


def test_a_step_that_needs_the_person_parks_the_run_until_go_on(tmp_path):
    line = _line(tmp_path)
    run = _ask(line, [*WRITE_RENDER, {"id": "s3", "step": "t.keep", "args": {}}])

    parked = _reached(line, run, "parked")
    assert parked["parked"] == {"at": "s3", "why": "keep what fits", "code": ""}

    line.go_on(run, {"ids": ["r2"]})
    done = _reached(line, run, "done")

    assert done["result"]["answers"]["s3"] == {"kept": ["r2"]}
    # The steps before the stop answered once; going on did not make them again.
    assert [name for name, _ in CALLS] == ["write", "render", "keep", "keep"]


def test_a_step_marked_stop_parks_after_it_answers_so_its_answer_can_be_looked_at(tmp_path):
    line = _line(tmp_path)
    run = _ask(line, [{**WRITE_RENDER[0], "stop": True}, WRITE_RENDER[1]])

    parked = _reached(line, run, "parked")
    assert parked["parked"]["at"] == "s1:after" and [n for n, _ in CALLS] == ["write"]

    line.go_on(run)
    _reached(line, run, "done")
    assert [n for n, _ in CALLS] == ["write", "render"]


@step(
    "t.sized",
    gives="sheet",
    schema={"properties": {"padding": {"default": 2}, "trim": {"default": True}, "note": {}}},
)
def _sized(ctx, args):
    CALLS.append(("sized", args))
    return {}


@pytest.mark.parametrize(
    ("given", "called"),
    [
        ({}, {"padding": 2, "trim": True}),
        ({"padding": None, "trim": ""}, {"padding": 2, "trim": True}),
        ({"padding": 0, "trim": False}, {"padding": 0, "trim": False}),
    ],
)
def test_an_arg_left_out_or_emptied_stands_at_its_schema_s_default(tmp_path, given, called):
    line = _line(tmp_path)

    _reached(line, _ask(line, [{"id": "s1", "step": "t.sized", "args": given}]), "done")

    assert CALLS[0] == ("sized", called)


LOOP = {
    "id": "l1",
    "loop": {
        "until": "matches",
        "max": 5,
        "steps": [
            {"id": "s2", "step": "t.render", "args": {"prompts": {"from": ["s3", "s1"]}}},
            {"id": "s3", "step": "t.improve", "args": {"seen": {"from": "s2"}, "good_at": 2}},
        ],
    },
}


def test_a_loop_goes_round_with_each_round_s_answer_until_it_matches(tmp_path):
    line = _line(tmp_path)
    run = _ask(line, [WRITE_RENDER[0], LOOP])

    done = _reached(line, run, "done")

    renders = [args["prompts"]["prompts"] for name, args in CALLS if name == "render"]
    assert renders == [["a deer"], ["better 1"]]
    assert len(done["result"]["answers"]["l1"]["rounds"]) == 2


def test_a_loop_until_you_asks_after_each_round_and_ends_when_told(tmp_path):
    line = _line(tmp_path)
    loop = {**LOOP, "loop": {**LOOP["loop"], "until": "you"}}
    run = _ask(
        line, [WRITE_RENDER[0], loop, {"id": "s9", "step": "t.write", "args": {"idea": "after"}}]
    )

    parked = _reached(line, run, "parked")
    assert parked["parked"] == {
        "at": "l1",
        "why": "another round",
        "code": "recipe.wait.round",
        "round": 1,
    }
    line.go_on(run, {"again": True})
    _reached(line, run, "parked")
    line.go_on(run, {"again": False})
    done = _reached(line, run, "done")

    assert len(done["result"]["answers"]["l1"]["rounds"]) == 2
    assert CALLS[-1] == ("write", {"idea": "after"})


def test_each_round_s_work_has_its_own_job_id_after_go_on(tmp_path):
    line = _line(tmp_path)
    step_in = {"id": "s1", "step": "t.job", "args": {}}
    run = _ask(line, [{"id": "l1", "loop": {"until": "you", "max": 3, "steps": [step_in]}}])

    _reached(line, run, "parked")
    line.go_on(run, {"again": True})
    _reached(line, run, "parked")

    ids = [args["id"] for name, args in CALLS if name == "job"]
    assert ids == [f"{run}-s1-r1-render-1", f"{run}-s1-r2-render-1"]


def test_a_run_a_restart_cut_off_resumes_without_making_a_step_twice(tmp_path):
    line = _line(tmp_path)
    run = _ask(line, [*WRITE_RENDER, {"id": "s3", "step": "t.keep", "args": {}}])
    _reached(line, run, "parked")
    line.close()
    # As if the server stopped while it ran: the file says running, with what it had done.
    kept = RecipeLine(tmp_path)
    kept.entries[0]["state"] = "running"
    kept._save()
    CALLS.clear()

    again = _line(tmp_path)
    assert again.get(run)["state"] == "interrupted" and again.paused
    again.resume()
    _reached(again, run, "parked")

    assert [n for n, _ in CALLS] == ["keep"]


def test_stopping_the_run_a_restart_cut_off_frees_the_line_for_the_next(tmp_path):
    line = _line(tmp_path)
    run = _ask(line, [*WRITE_RENDER, {"id": "s3", "step": "t.keep", "args": {}}])
    _reached(line, run, "parked")
    line.close()
    kept = RecipeLine(tmp_path)
    kept.entries[0]["state"] = "running"
    kept._save()
    again = _line(tmp_path)
    assert again.paused and again.reason == "restarted"

    stopped = again.stop_entry(run)

    # The hold was for that run alone: with it off the line, a run asked now takes its turn.
    assert stopped["state"] == "stopped" and not again.paused and again.reason is None
    after = _ask(again, WRITE_RENDER)
    assert _reached(again, after, "done")["state"] == "done"


def test_a_stopped_run_leaves_a_restarted_line_held_while_another_still_waits(tmp_path):
    asked = RecipeLine(tmp_path)
    first, second = _ask(asked, WRITE_RENDER), _ask(asked, WRITE_RENDER)

    again = _line(tmp_path)
    again.stop_entry(first)

    assert again.paused and again.reason == "restarted"
    assert again.get(second)["state"] == "waiting"


def test_a_run_left_waiting_by_a_restart_runs_once_the_line_is_resumed(tmp_path):
    # Asked of a line with no runner, as if the server stopped before its turn came.
    run = _ask(RecipeLine(tmp_path), WRITE_RENDER)

    again = _line(tmp_path)
    # Opened paused: its worker takes nothing while it is.
    assert again.paused and again.reason == "restarted"
    assert again.get(run)["state"] == "waiting" and CALLS == []
    again.resume()

    assert _reached(again, run, "done")["state"] == "done"
    assert [n for n, _ in CALLS] == ["write", "render"]


def test_pausing_the_line_holds_the_running_run_before_its_next_step(tmp_path):
    gate.clear()
    line = _line(tmp_path)
    run = _ask(line, [{"id": "s0", "step": "t.gate", "args": {}}, *WRITE_RENDER])
    _reached(line, run, "running")
    until(lambda: CALLS == [("gate", {})])

    line.pause()
    gate.set()
    until(lambda: line.board.holds)

    # The step it was on ended; the next one waits for the line.
    assert line.get(run)["state"] == "running" and CALLS == [("gate", {})]

    line.resume()

    assert _reached(line, run, "done")["state"] == "done"
    assert [name for name, _ in CALLS] == ["gate", "write", "render"]


def test_a_run_held_by_a_pause_can_still_be_stopped(tmp_path):
    gate.clear()
    line = _line(tmp_path)
    run = _ask(line, [{"id": "s0", "step": "t.gate", "args": {}}, *WRITE_RENDER])
    until(lambda: CALLS == [("gate", {})])
    line.pause()
    gate.set()
    until(lambda: line.board.holds)

    line.stop_entry(run)

    assert _reached(line, run, "stopped")["state"] == "stopped"
    assert CALLS == [("gate", {})]


WRITE_COMFY = [WRITE_RENDER[0], {"id": "s2", "step": "t.comfy", "args": {}}]


def test_a_run_whose_step_finds_comfyui_gone_is_held_and_resumes_at_that_step(
    tmp_path, monkeypatch
):
    monkeypatch.setitem(COMFY, "down", True)
    line = _line(tmp_path)
    run = _ask(line, WRITE_COMFY)
    behind = _ask(line, WRITE_RENDER, "the next")

    held = _reached(line, run, "interrupted", "failed")

    # Not failed: cut off at the step, with why, and the line holds what is behind it.
    assert held["state"] == "interrupted" and "could not reach ComfyUI" in held["error"]
    assert held["plan"]["done"] == ["s1"]
    state = line.state()
    assert state["paused"] and state["reason"] == "comfy"
    assert line.get(behind)["state"] == "waiting"

    monkeypatch.setitem(COMFY, "down", False)
    line.resume()

    done = _reached(line, run, "done", "failed")
    assert done["state"] == "done" and done["error"] is None
    assert done["result"]["answers"]["s2"] == {"ids": ["r1"]}
    # The step that answered before ComfyUI went is not made again; the one it stopped runs again.
    assert [name for name, _ in CALLS if name != "render"] == ["write", "comfy", "comfy", "write"]
    assert _reached(line, behind, "done")["state"] == "done"


def test_stopping_the_run_comfyui_held_frees_the_line(tmp_path, monkeypatch):
    monkeypatch.setitem(COMFY, "down", True)
    line = _line(tmp_path)
    run = _ask(line, WRITE_COMFY)
    _reached(line, run, "interrupted", "failed")

    line.stop_entry(run)

    assert line.get(run)["state"] == "stopped" and not line.state()["paused"]


def test_a_run_something_owns_fails_when_comfyui_is_gone_as_its_owner_expects(
    tmp_path, monkeypatch
):
    monkeypatch.setitem(COMFY, "down", True)
    line = _line(tmp_path)
    steps = [{"id": "s1", "step": "t.comfy", "args": {}}]
    run = line.submit("recipe", {"name": "owned", "owner": "refine", "steps": steps})["id"]

    assert _reached(line, run, "interrupted", "failed")["state"] == "failed"
    assert not line.state()["paused"]


def test_a_stopped_run_ends_stopped_and_takes_no_more_steps(tmp_path):
    line = _line(tmp_path)
    run = _ask(line, [*WRITE_RENDER, {"id": "s3", "step": "t.keep", "args": {}}])
    _reached(line, run, "parked")

    line.stop_entry(run)

    assert line.get(run)["state"] == "stopped"


def test_a_plan_is_refused_with_every_problem_named_before_it_runs(tmp_path):
    problems = refused(
        "recipe.plan_invalid",
        check_plan,
        [
            {"id": "s1", "step": "t.nothing"},
            {"id": "s1", "step": "t.write"},
            {"id": "s2", "step": "t.render", "args": {"prompts": {"from": "s9"}}},
            {"id": "l1", "loop": {"until": "never", "max": 0, "steps": []}},
        ],
    )

    codes = sorted(p["code"] for p in problems.errors)
    assert codes == sorted(
        [
            "recipe.step_unknown",
            "recipe.step_id",
            "recipe.step_id",
            "recipe.from_unknown",
            "recipe.until_unknown",
            "recipe.loop_max",
            "recipe.loop_empty",
        ]
    )
    refused("recipe.plan_empty", _line(tmp_path).submit, "recipe", {"steps": []})


def test_a_step_that_takes_another_kind_than_it_is_given_is_refused():
    problems = refused(
        "recipe.plan_invalid",
        check_plan,
        [
            {"id": "s1", "step": "t.write"},
            {"id": "s2", "step": "t.improve", "args": {"seen": {"from": "s1"}}},
        ],
    )

    assert [p["code"] for p in problems.errors] == ["recipe.from_wrong_kind"]
    assert problems.errors[0]["params"] == {
        "arg": "seen",
        "source": "s1",
        "wanted": "renders",
        "given": "prompts",
    }


def test_the_test_steps_are_registered_beside_the_areas_own():
    assert {"t.write", "t.render", "t.improve", "t.keep", "t.job"} <= set(STEPS)


def test_a_loop_that_holds_no_loop_and_a_step_that_is_not_a_name_are_refused_not_crashed():
    problems = refused(
        "recipe.plan_invalid",
        check_plan,
        [
            {"id": "s1", "step": ["t.write"]},
            {"id": "l1", "loop": None},
        ],
    )

    codes = sorted(p["code"] for p in problems.errors)
    assert codes == ["recipe.loop_empty", "recipe.loop_max", "recipe.step_unknown"]


@step("refine.t-owned", gives="nothing")
def _owned(ctx, args):
    return {}


def test_an_owned_step_checks_only_in_a_run_its_owner_asks_for():
    plan = [{"id": "s1", "step": "refine.t-owned", "args": {}}]

    problems = refused("recipe.plan_invalid", check_plan, plan)
    assert [p["code"] for p in problems.errors] == ["recipe.step_unknown"]
    check_plan(plan, owned=True)
