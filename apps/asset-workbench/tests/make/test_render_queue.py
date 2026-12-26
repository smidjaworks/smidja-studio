"""The project's render line: renders wait their turn on the server, and can be paused,
resumed and stopped, the whole line or one prompt of the running render; a render a
restart interrupted resumes with only the images it had left."""

import json
import threading
import time

import pytest
from conftest import FakeComfyClient, capture_comfy, get_json, post_json, until

from asset_workbench.features.make.render_queue import RenderQueue
from asset_workbench.projectdir import state_file
from asset_workbench.services.progress import ProgressBoard


def _prompts(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/prompts/save", {})


def _ask(workbench, per=1, id=None, **extra):
    body = {"workflow": "flux.json", "images_per_prompt": per, **extra}
    status, data = post_json(workbench.base, "/renders", {"kind": "queue", "body": body, "id": id})
    assert status == 200, data
    return data["render"]["id"]


def _entry(workbench, id):
    return get_json(workbench.base, f"/renders/{id}")["render"]


def _ended(workbench, id):
    return until(
        lambda: (e := _entry(workbench, id))["state"] in ("done", "stopped", "failed") and e,
        10.0,
    )


# ---- the line ----------------------------------------------------------------


def test_a_render_asked_for_while_another_runs_waits_its_turn_instead_of_being_refused(workbench):
    _prompts(workbench)
    first, second = _ask(workbench), _ask(workbench)

    assert _ended(workbench, first)["state"] == "done"
    done = _ended(workbench, second)
    assert done["state"] == "done" and len(done["result"]["run_image_ids"]) == 8
    entries = get_json(workbench.base, "/renders")["entries"]
    assert [e["id"] for e in entries] == [first, second]


def test_the_line_lists_each_renders_pictures_so_far_and_the_work_left(workbench):
    _prompts(workbench)
    done = _ended(workbench, _ask(workbench))

    line = get_json(workbench.base, "/renders")

    [entry] = line["entries"]
    assert entry["pictures"] == done["result"]["run_image_ids"] and len(entry["pictures"]) == 8
    assert line["left"] == {"jobs": 0, "seconds": 0}


def test_a_plan_the_job_goes_on_changing_is_kept_as_it_was_handed_over(tmp_path):
    plan = {"answers": {"start": 1}}
    line = RenderQueue(tmp_path)

    class Runner:
        def validate(self, kind, body):
            pass

        def run(self, entry_id, kind, body, keep):
            keep(plan=plan)
            plan["answers"]["render"] = 2  # its next part, not handed over yet
            return {"run_image_ids": []}

    line.bind(Runner(), ProgressBoard())
    entry = line.submit("queue", {"workflow": "flux.json"})
    line.wait(entry["id"])

    assert line.get(entry["id"])["plan"] == {"answers": {"start": 1}}
    line.close()


def test_the_render_route_still_answers_with_what_it_made(workbench):
    _prompts(workbench)

    status, data = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})

    assert status == 200 and len(data["run_image_ids"]) == 8 and len(data["images"]) == 8


def test_a_render_that_cannot_run_is_refused_when_it_is_asked_for(workbench):
    status, data = post_json(
        workbench.base, "/renders", {"kind": "queue", "body": {"workflow": "flux.json"}}
    )

    assert status == 400 and "no prompts to render" in json.dumps(data)
    assert get_json(workbench.base, "/renders")["entries"] == []


def test_a_waiting_render_can_be_taken_off_the_line(workbench):
    _prompts(workbench)
    post_json(workbench.base, "/renders/pause", {})
    id = _ask(workbench)

    status, line = post_json(workbench.base, f"/renders/{id}", None, method="DELETE")

    assert status == 200 and line["entries"] == []
    assert post_json(workbench.base, "/renders/missing", None, method="DELETE")[0] == 404


# ---- pause and resume ----------------------------------------------------------


def test_pausing_holds_the_render_after_the_image_it_is_on_and_resuming_finishes_it(workbench):
    _prompts(workbench)
    clients = capture_comfy(
        workbench, on_wait=lambda n: n == 1 and post_json(workbench.base, "/renders/pause", {})
    )
    id = _ask(workbench)

    until(
        lambda: (
            (l := get_json(workbench.base, "/renders"))["progress"]
            and l["progress"]["paused"]
            and sum(i["status"] == "done" for i in l["progress"]["items"]) == 1
            and l
        )
    )
    time.sleep(0.6)
    held = get_json(workbench.base, "/renders")
    assert held["paused"] is True and held["running"] == id
    assert clients[0].queued == 1  # nothing more was sent while paused
    clock = held["progress"]["elapsed_ms"]
    time.sleep(0.3)
    assert (
        get_json(workbench.base, "/renders")["progress"]["elapsed_ms"] == clock
    )  # the clock stood still

    post_json(workbench.base, "/renders/resume", {})

    done = _ended(workbench, id)
    assert done["state"] == "done" and len(done["result"]["run_image_ids"]) == 8


def test_a_render_asked_for_while_the_line_is_paused_waits_for_resume(workbench):
    _prompts(workbench)
    post_json(workbench.base, "/renders/pause", {})
    id = _ask(workbench)

    time.sleep(0.4)
    assert _entry(workbench, id)["state"] == "waiting"

    post_json(workbench.base, "/renders/resume", {})
    assert _ended(workbench, id)["state"] == "done"


class _StillMaking(FakeComfyClient):
    """ComfyUI that went quiet with prompt ``job-2`` on it and finished it meanwhile."""

    def has_prompt(self, prompt_id):
        if prompt_id != "job-2":
            return False
        self.graphs.append({})  # what it was queued with, as the fake reads it on the wait
        return True


def cut_off_at(workbench, number: int) -> None:
    """ComfyUI stops answering, once, while it makes the ``number``-th image it is asked for: the
    render is held with the images before it made."""
    from comfy_batch import Unreachable

    died = []

    def die_once(n):
        if n == number and not died:
            died.append(n)
            raise Unreachable("ComfyUI at http://fake:8188 stopped answering")

    capture_comfy(workbench, on_wait=die_once)


def test_comfyui_stopping_answering_holds_the_render_and_resume_picks_up_the_image_it_was_on(
    workbench,
):
    from comfy_batch import Unreachable

    _prompts(workbench)
    died = []

    def die_once(n):
        if n == 2 and not died:
            died.append(n)
            raise Unreachable("ComfyUI at http://fake:8188 stopped answering")

    clients = capture_comfy(workbench, client=_StillMaking, on_wait=die_once)
    # Both in line before the first runs, so one is waiting when ComfyUI goes.
    post_json(workbench.base, "/renders/pause", {})
    first, second = _ask(workbench), _ask(workbench)
    post_json(workbench.base, "/renders/resume", {})

    held = until(lambda: (e := _entry(workbench, first))["state"] == "interrupted" and e)
    assert "stopped answering" in held["error"]
    on_it = [i for i in held["items"] if i["status"] == "running"]
    assert [i["prompt_id"] for i in on_it] == ["job-2"]  # not failed: still to pick up
    assert clients[0].queued == 2  # the images after it were not each sent to fail
    line = get_json(workbench.base, "/renders")
    assert line["paused"] is True and line["reason"] == "comfy"
    time.sleep(0.4)
    assert _entry(workbench, second)["state"] == "waiting"

    post_json(workbench.base, "/renders/resume", {})

    done = _ended(workbench, first)
    assert done["state"] == "done" and len(done["result"]["run_image_ids"]) == 8
    assert clients[1].queued == 6  # job-2 was waited on again, not rendered a second time
    assert _ended(workbench, second)["state"] == "done"


def test_only_a_render_is_held_for_comfyui_not_answering_a_describe_fails(tmp_path):
    from comfy_batch import Unreachable

    line = RenderQueue(tmp_path)

    assert line.keeps_job({"kind": "describe", "body": {}}, Unreachable("x")) is None
    assert line.keeps_job({"kind": "queue", "body": {}}, Unreachable("x")) == "comfy"
    assert line.keeps_job({"kind": "queue", "body": {}}, RuntimeError("x")) is None


# ---- stopping -------------------------------------------------------------------


def test_stopping_now_interrupts_the_image_comfyui_is_on_and_clears_the_line(workbench):
    _prompts(workbench)
    clients = capture_comfy(
        workbench,
        on_wait=lambda n: (
            n == 2 and post_json(workbench.base, "/renders/stop", {"now": True, "clear": True})
        ),
    )
    first, second = _ask(workbench), _ask(workbench)

    stopped = _ended(workbench, first)

    assert stopped["state"] == "stopped"
    assert stopped["result"]["aborted"] == 1 and len(stopped["result"]["run_image_ids"]) == 1
    assert clients[0].interrupted == ["job-2"]
    assert _entry(workbench, second)["state"] == "stopped"
    assert len(clients) == 1  # the waiting render never started


def test_stopping_after_this_image_lets_it_finish_and_interrupts_nothing(workbench):
    _prompts(workbench)
    clients = capture_comfy(
        workbench,
        on_wait=lambda n: (
            n == 1 and post_json(workbench.base, "/renders/stop", {"now": False, "clear": False})
        ),
    )
    id = _ask(workbench)

    stopped = _ended(workbench, id)

    assert stopped["state"] == "stopped" and len(stopped["result"]["run_image_ids"]) == 1
    assert clients[0].interrupted == []


def test_stopping_a_paused_render_leaves_nothing_holding_the_next_one(workbench):
    _prompts(workbench)
    asked = []

    def pause_on_the_first_image(n):
        if n == 1 and not asked:
            asked.append(n)
            post_json(workbench.base, "/renders/pause", {})

    capture_comfy(workbench, on_wait=pause_on_the_first_image)
    first = _ask(workbench)
    until(lambda: (l := get_json(workbench.base, "/renders"))["paused"] and l["running"] == first)

    post_json(workbench.base, f"/renders/{first}/stop", {"now": True})
    assert _ended(workbench, first)["state"] == "stopped"

    assert until(lambda: get_json(workbench.base, "/renders")["paused"] is False)
    second = _ask(workbench)
    assert _ended(workbench, second)["state"] in ("done", "stopped")


# ---- one prompt ------------------------------------------------------------------


def test_a_held_prompt_is_passed_over_and_rendered_once_it_is_let_go(workbench):
    _prompts(workbench)
    id = "rq-held"

    def on_wait(n):
        if n == 1:
            post_json(workbench.base, f"/renders/{id}/prompts/1/hold", {})
        if n == 2:
            post_json(workbench.base, f"/renders/{id}/prompts/1/release", {})

    clients = capture_comfy(workbench, on_wait=on_wait)
    _ask(workbench, id=id)

    assert _ended(workbench, id)["state"] == "done"
    order = [g["6"]["inputs"]["text"] for g in clients[0].graphs]
    prompts = [p["prompt"] for p in get_json(workbench.base, "/prompts.json")["prompts"]]
    assert order[:3] == [prompts[0], prompts[2], prompts[1]]


def test_stopping_a_prompt_interrupts_its_image_and_skips_the_rest_of_it(workbench):
    _prompts(workbench)
    id = "rq-one"
    clients = capture_comfy(
        workbench,
        on_wait=lambda n: n == 1 and post_json(workbench.base, f"/renders/{id}/prompts/0/stop", {}),
    )
    _ask(workbench, per=2, id=id)

    done = _ended(workbench, id)

    assert clients[0].interrupted == ["job-1"]
    # Prompt 0's first image interrupted, its second never sent; prompt 1's two made.
    assert done["result"]["aborted"] == 1 and done["result"]["not_rendered"] == 1
    assert len(done["result"]["run_image_ids"]) == 14
    assert done["state"] == "done"


def test_prompt_controls_are_refused_for_a_render_that_is_not_running(workbench):
    _prompts(workbench)
    post_json(workbench.base, "/renders/pause", {})
    id = _ask(workbench)

    status, data = post_json(workbench.base, f"/renders/{id}/prompts/0/hold", {})

    assert status == 409 and "not running" in json.dumps(data)


# ---- the line on its own, with a fake runner ---------------------------------------


class Runner:
    """Records each run and makes every image it is given."""

    def __init__(self, gate=None):
        self.runs = []
        self.gate = gate

    def validate(self, kind, body):
        pass

    def run(self, entry_id, kind, body, keep):
        self.runs.append((kind, body))
        if self.gate:
            self.gate.wait(5)
        return {"run_image_ids": [f"img-{len(self.runs)}"], "failed": [], "stopped": False}


def _queue(tmp_path, runner=None):
    queue = RenderQueue(tmp_path)
    queue.bind(runner or Runner(), ProgressBoard())
    return queue


def test_a_render_running_when_the_server_stopped_resumes_with_only_the_images_it_had_left(
    tmp_path,
):
    interrupted = {
        "id": "rq-a",
        "kind": "queue",
        "body": {"workflow": "flux.json"},
        "label": "rendering",
        "state": "running",
        "asked_at": None,
        "started_at": "x",
        "ended_at": None,
        "result": None,
        "error": None,
        "resumed": False,
        "plan": {
            "workflow": "flux.json",
            "size": "64x64",
            "node_map": None,
            "overrides": None,
            "sources": None,
        },
        "items": [
            {
                "prompt_index": 0,
                "image_index": 0,
                "seed": 7,
                "prompt": "a fox",
                "status": "done",
                "image_id": "i1",
            },
            {
                "prompt_index": 1,
                "image_index": 0,
                "seed": 8,
                "prompt": "a hare",
                "status": "running",
                "image_id": None,
            },
            {
                "prompt_index": 2,
                "image_index": 0,
                "seed": 9,
                "prompt": "an owl",
                "status": "queued",
                "image_id": None,
            },
        ],
    }
    waiting = {
        **interrupted,
        "id": "rq-b",
        "state": "waiting",
        "plan": None,
        "items": [],
        "started_at": None,
    }
    state_file(tmp_path, "render_queue.json").parent.mkdir(parents=True, exist_ok=True)
    state_file(tmp_path, "render_queue.json").write_text(
        json.dumps([interrupted, waiting]), encoding="utf-8"
    )
    runner = Runner()

    queue = _queue(tmp_path, runner)

    line = queue.state()
    assert line["paused"] is True and line["reason"] == "restarted"
    assert [e["state"] for e in line["entries"]] == ["interrupted", "waiting"]
    time.sleep(0.3)
    assert runner.runs == []  # nothing starts by itself after a restart

    queue.resume()
    queue.wait("rq-b")

    kind, body = runner.runs[0]
    assert kind == "items" and body["size"] == "64x64"
    assert [(i["prompt"], i["seed"]) for i in body["items"]] == [("a hare", 8), ("an owl", 9)]
    # What it made before the restart goes with it, so its answer can still name every image.
    assert body["made"] == ["i1"]
    assert runner.runs[1][0] == "queue"


def test_a_caller_that_gives_up_on_a_waiting_render_takes_it_off_the_line(tmp_path):
    release = threading.Event()
    runner = Runner(gate=release)
    queue = _queue(tmp_path, runner)
    queue.submit("queue", {"n": 1}, entry_id="first")
    queue.submit("queue", {"n": 2}, entry_id="second")

    answer = queue.wait("second", gave_up=lambda: True)
    release.set()
    queue.wait("first")

    assert answer["stopped"] is True
    assert queue.get("second")["state"] == "stopped"
    assert len(runner.runs) == 1


def test_an_id_used_again_after_its_render_ended_is_a_new_render(tmp_path):
    runner = Runner()
    queue = _queue(tmp_path, runner)

    queue.wait(queue.submit("queue", {"n": 1}, entry_id="same")["id"])
    queue.wait(queue.submit("queue", {"n": 2}, entry_id="same")["id"])

    assert [body["n"] for _, body in runner.runs] == [1, 2]


@pytest.mark.parametrize(
    "kind, body, message",
    [
        ("describe", {}, "kind must be one of"),
        ("queue", [], "must be an object"),
    ],
)
def test_a_bad_render_is_refused_by_name(tmp_path, kind, body, message):
    with pytest.raises(ValueError, match=message):
        _queue(tmp_path).submit(kind, body)


# ---- the board -----------------------------------------------------------------------


def test_the_gate_holds_a_paused_job_skips_a_stopped_prompt_and_stops_a_cancelled_one():
    board = ProgressBoard()
    job = board.job("a", "rendering")

    assert job.gate(0) == "go"
    board.hold_prompt("a", 1)
    assert (job.gate(0), job.gate(1)) == ("go", "hold")
    board.pause("a")
    assert job.gate(0) == "hold"
    board.resume("a")
    board.stop_prompt("a", 1)
    assert job.gate(1) == "skip"
    board.cancel("a")
    assert job.gate(0) == "stop"


def test_an_abort_interrupts_the_prompt_comfyui_is_on_and_a_prompt_stop_only_its_own():
    board = ProgressBoard()
    job = board.job("a", "rendering")
    interrupted = []
    job.attach(interrupted.append)
    job.submitted("job-7", 2)

    board.stop_prompt("a", 1)
    assert interrupted == []
    board.stop_prompt("a", 2)
    assert interrupted == ["job-7"]
    board.abort("a")
    assert interrupted == ["job-7", "job-7"] and board.get("a")["aborted"] is True


@pytest.mark.parametrize(
    ("stop", "interrupted"),
    [
        (lambda board: board.abort("a"), ["job-8"]),
        (lambda board: board.stop_prompt("a", 2), ["job-8"]),
        (lambda board: board.stop_prompt("a", 1), []),
        (lambda board: board.cancel("a"), []),  # after this image: the image goes on
    ],
)
def test_a_stop_asked_while_comfyui_takes_a_prompt_interrupts_it_once_it_has_an_id(
    stop, interrupted
):
    board = ProgressBoard()
    job = board.job("a", "rendering")
    asked = []
    job.attach(asked.append)

    stop(board)
    job.submitted("job-8", 2)

    assert asked == interrupted


def test_a_pause_asked_before_the_job_opens_holds_it_from_the_start():
    board = ProgressBoard()
    board.pause_when_opened("a")

    job = board.job("a", "rendering")

    assert job.gate(0) == "hold" and board.get("a")["paused"] is True


def _cut_off_edit(tmp_path, **body) -> dict:
    """An edit of two pictures at two seeds as a stopped server leaves it: the first picture's
    two made, the second's first being made, its last not started."""
    states = [("done", "e1"), ("done", "e2"), ("running", None), ("queued", None)]
    entry = {
        "id": "rq-edit",
        "kind": "edit",
        "body": {"workflow": "edit.json", "images": ["a", "b"], "instruction": "x", "seeds": 2}
        | body,
        "label": "editing",
        "state": "running",
        "asked_at": None,
        "started_at": "x",
        "ended_at": None,
        "result": None,
        "error": None,
        "resumed": False,
        "plan": None,
        "items": [
            {
                "prompt_index": None,
                "image_index": at,
                "seed": 40 + at % 2,
                "prompt": "x",
                "status": status,
                "image_id": image_id,
            }
            for at, (status, image_id) in enumerate(states)
        ],
    }
    state_file(tmp_path, "render_queue.json").parent.mkdir(parents=True, exist_ok=True)
    state_file(tmp_path, "render_queue.json").write_text(json.dumps([entry]), encoding="utf-8")
    return entry


def test_an_edit_cut_off_by_a_restart_resumes_as_the_same_edit_without_what_it_had_made(tmp_path):
    _cut_off_edit(tmp_path)
    runner = Runner()
    queue = _queue(tmp_path, runner)

    queue.resume()
    queue.wait("rq-edit")

    ((kind, body),) = runner.runs
    assert kind == "edit" and body["images"] == ["a", "b"]
    # The seed it drew, so the rest are the images it was going to make; the two made are left out.
    assert body["seed"] == 40 and body["skip"] == [0, 1] and body["made"] == ["e1", "e2"]


def test_a_render_cut_off_with_nothing_left_ends_with_what_it_made(tmp_path):
    entry = _cut_off_edit(tmp_path)
    for item, image_id in zip(entry["items"][2:], ("e3", "e4"), strict=True):
        item.update(status="done", image_id=image_id)
    state_file(tmp_path, "render_queue.json").write_text(json.dumps([entry]), encoding="utf-8")
    runner = Runner()
    queue = _queue(tmp_path, runner)

    queue.resume()

    done = queue.get("rq-edit")
    assert done["state"] == "done" and done["result"]["run_image_ids"] == ["e1", "e2", "e3", "e4"]
    assert runner.runs == []


def test_clearing_the_line_keeps_what_a_cut_off_render_had_made(tmp_path):
    _cut_off_edit(tmp_path)
    queue = _queue(tmp_path)

    queue.stop(now=False, clear=True)

    stopped = queue.get("rq-edit")
    assert stopped["state"] == "stopped"
    assert stopped["result"]["run_image_ids"] == ["e1", "e2"] and stopped["result"]["stopped"]
    assert queue.state()["paused"] is False


def test_a_render_stopped_before_it_made_anything_leaves_no_row_in_the_activity_log(workbench):
    _prompts(workbench)
    capture_comfy(
        workbench,
        on_wait=lambda n: (
            n == 1 and post_json(workbench.base, "/renders/stop", {"now": True, "clear": True})
        ),
    )

    stopped = _ended(workbench, _ask(workbench))

    assert stopped["state"] == "stopped" and stopped["result"]["run_image_ids"] == []
    events = get_json(workbench.base, "/events.json")["events"]
    assert [e for e in events if e["kind"] == "rendered"] == []
