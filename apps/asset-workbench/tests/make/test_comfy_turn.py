"""ComfyUI work that is not a render -- a describe, a split -- takes its turn on the render line
(jobs/comfy_turn.py): first come first served behind the renders already waiting, followed by
its id, taken off like a render, its answer kept on the job, and dropped by a restart."""

import base64
import json
import threading
import time

import pytest
from conftest import FakeCompleter, PNG_1x1, get_json, post_json, render

from asset_workbench.features.make.render_queue import RenderQueue
from asset_workbench.jobs.comfy_turn import DESCRIBE, in_turn
from asset_workbench.services.progress import ProgressBoard


class Runner:
    """Records each render run, in order, into ``order``."""

    def __init__(self, order):
        self.order = order

    def validate(self, kind, body):
        pass

    def run(self, entry_id, kind, body, keep):
        self.order.append(("render", entry_id))
        return {"run_image_ids": [], "failed": [], "stopped": False}


class Client:
    def __init__(self):
        self.stopped = threading.Event()

    def stop(self):
        self.stopped.set()


class Comfy:
    def __init__(self):
        self.clients = []

    def stoppable(self):
        client = Client()
        self.clients.append(client)
        return client


class Studio:
    def __init__(self, renders):
        self.renders = renders


def _until(check, timeout=5.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if found := check():
            return found
        time.sleep(0.02)
    raise AssertionError("it never happened")


def _line(tmp_path, order):
    board = ProgressBoard()
    line = RenderQueue(tmp_path)
    line.bind(Runner(order), board)
    return line, board


def _describe_later(line, board, comfy, order, entry_id, run=None, **kwargs):
    """``in_turn`` on a thread; answers the box its answer lands in."""
    box = {}

    def described(client, job):
        order.append(("describe", entry_id))
        return {"items": [{"label": "subject", "text": "a fox"}]}

    def go():
        box["answer"] = in_turn(
            Studio(line),
            comfy,
            board,
            run or described,
            kind=DESCRIBE,
            label="describe · fox.png",
            body={"picture": "fox.png"},
            entry_id=entry_id,
            **kwargs,
        )

    thread = threading.Thread(target=go)
    thread.start()
    box["thread"] = thread
    return box


def test_a_describe_asked_after_a_waiting_render_waits_behind_it_and_answers_after(tmp_path):
    order = []
    line, board = _line(tmp_path, order)
    line.pause()
    line.submit("queue", {}, entry_id="render-1")
    box = _describe_later(line, board, Comfy(), order, "describe-1")
    _until(lambda: line.has("describe-1"))
    line.submit("queue", {}, entry_id="render-2")

    waiting = [e["id"] for e in line.state()["entries"] if e["state"] == "waiting"]
    assert waiting == ["render-1", "describe-1", "render-2"]
    assert line.get("describe-1")["kind"] == "describe"
    assert line.get("describe-1")["label"] == "describe · fox.png"

    line.resume()
    box["thread"].join(5)

    assert box["answer"] == {"items": [{"label": "subject", "text": "a fox"}]}
    _until(lambda: len(order) == 3)
    assert order == [("render", "render-1"), ("describe", "describe-1"), ("render", "render-2")]


def test_a_describe_answer_is_kept_whole_on_its_job(tmp_path):
    order = []
    line, board = _line(tmp_path, order)

    box = _describe_later(line, board, Comfy(), order, "d")
    box["thread"].join(5)

    done = line.get("d")
    assert done["state"] == "done"
    assert done["result"] == {"items": [{"label": "subject", "text": "a fox"}]}


def test_a_waiting_describe_taken_off_the_line_answers_none_and_never_runs(tmp_path):
    order = []
    line, board = _line(tmp_path, order)
    line.pause()
    box = _describe_later(line, board, Comfy(), order, "d")
    _until(lambda: line.has("d"))

    line.remove("d")
    box["thread"].join(5)

    assert box["answer"] is None and order == []


def test_a_waiting_describe_whose_job_is_asked_to_stop_leaves_the_line(tmp_path):
    order = []
    line, board = _line(tmp_path, order)
    line.pause()
    box = _describe_later(line, board, Comfy(), order, "d")
    _until(lambda: line.has("d"))

    board.cancel("d")  # the jobs bar's take it off, as POST /progress/{id}/cancel
    box["thread"].join(5)

    assert box["answer"] is None and line.get("d")["state"] == "stopped"


def test_stopping_a_running_describe_interrupts_comfyui_at_once(tmp_path):
    order = []
    line, board = _line(tmp_path, order)
    comfy = Comfy()
    running = threading.Event()

    def slow(client, job):
        running.set()
        client.stopped.wait(5)
        raise RuntimeError("interrupted")

    box = _describe_later(line, board, comfy, order, "d", run=slow)
    running.wait(5)

    line.stop_entry("d", now=False)  # a describe has no safe point: it stops at once anyway
    box["thread"].join(5)

    assert comfy.clients[0].stopped.is_set()
    assert box["answer"] is None and line.get("d")["state"] == "stopped"


def test_a_describe_that_fails_fails_its_caller(tmp_path):
    order = []
    line, board = _line(tmp_path, order)

    def broken(client, job):
        raise ValueError("no pipeline")

    with pytest.raises(ValueError, match="no pipeline"):
        in_turn(
            Studio(line), Comfy(), board, broken, kind=DESCRIBE, label="d", body={}, entry_id="d"
        )
    assert line.get("d")["state"] == "failed"


def test_a_describe_left_in_line_by_a_restart_is_ended_and_holds_nothing(tmp_path):
    line = RenderQueue(tmp_path)  # no worker: it waits for good
    line.call(DESCRIBE, {"picture": "fox.png"}, lambda _id: {}, "describe · fox.png", "d")

    again = RenderQueue(tmp_path)

    entry = again.get("d")
    assert entry["state"] == "stopped" and entry["error"] == "cut off by a restart"
    assert again.paused is False


def test_with_no_game_open_the_work_runs_at_once(tmp_path):
    answer = in_turn(
        None,
        Comfy(),
        ProgressBoard(),
        lambda client, job: {"layers": []},
        kind="split",
        label="split · fox.png",
        body={},
    )

    assert answer == {"layers": []}


def test_a_describe_is_never_put_in_line_as_a_render(tmp_path):
    line = RenderQueue(tmp_path)

    with pytest.raises(ValueError, match="kind must be one of"):
        line.submit(DESCRIBE, {})


# ---- the routes ------------------------------------------------------------------


def _upload():
    return {"name": "fox.png", "data": base64.b64encode(PNG_1x1).decode()}


def _describe_request(workbench, watch):
    box = {}

    def go():
        box["answer"] = post_json(
            workbench.base,
            "/prompts/describe",
            {"upload": _upload(), "question": "what is it?"},
            headers={"X-Progress-Id": watch},
        )

    thread = threading.Thread(target=go)
    thread.start()
    box["thread"] = thread
    return box


def _prompts(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 2})
    post_json(workbench.base, "/prompts/save", {})


def test_the_describe_route_waits_its_turn_behind_a_waiting_render(workbench):
    _prompts(workbench)
    post_json(workbench.base, "/renders/pause", {})
    status, _ = post_json(
        workbench.base, "/renders", {"kind": "queue", "body": {"workflow": "flux.json"}, "id": "r1"}
    )
    assert status == 200
    box = _describe_request(workbench, "dsc-1")

    line = _until(
        lambda: (
            (l := get_json(workbench.base, "/renders"))
            and any(e["id"] == "dsc-1" for e in l["entries"])
            and l
        )
    )
    assert [(e["id"], e["kind"], e["state"]) for e in line["entries"]] == [
        ("r1", "queue", "waiting"),
        ("dsc-1", "describe", "waiting"),
    ]
    assert line["entries"][1]["label"] == "describe · fox.png"

    post_json(workbench.base, "/renders/resume", {})
    box["thread"].join(15)

    status, data = box["answer"]
    assert status == 200 and len(data["items"]) == 3
    kept = get_json(workbench.base, "/renders/dsc-1")["render"]
    assert kept["state"] == "done" and kept["result"]["items"][0]["label"] == "subject"
    entries = {e["id"]: e for e in get_json(workbench.base, "/renders")["entries"]}
    # Stamped to the second: the render had ended when the describe began.
    assert entries["r1"]["ended_at"] <= entries["dsc-1"]["started_at"]


def test_a_describe_taken_off_the_line_answers_its_page_taken_off(workbench):
    post_json(workbench.base, "/renders/pause", {})
    box = _describe_request(workbench, "dsc-2")
    _until(lambda: any(e["id"] == "dsc-2" for e in get_json(workbench.base, "/renders")["entries"]))

    status, _ = post_json(workbench.base, "/renders/dsc-2", None, method="DELETE")
    box["thread"].join(10)

    assert status == 200
    status, data = box["answer"]
    assert status == 409 and data["code"] == "line.taken_off"


def test_a_describe_cannot_be_asked_through_the_render_route(workbench):
    status, data = post_json(workbench.base, "/renders", {"kind": "describe", "body": {}})

    assert status == 400


class _SaysNoneIsOdd(FakeCompleter):
    def complete(self, messages):
        return json.dumps({"odd": [], "agree": "the same fox"})


def test_tag_suggestions_describe_in_turn_on_the_render_line(workbench):
    ids = [image["id"] for image in render(workbench, count=1)]
    assert post_json(workbench.base, "/settings", {"llm_model": ""})[0] == 200

    status, data = post_json(
        workbench.base, "/tags/suggest", {"render_id": ids[0]}, headers={"X-Progress-Id": "tg-1"}
    )

    assert status == 200, data
    entry = get_json(workbench.base, "/renders/tg-1")["render"]
    assert entry["kind"] == "describe" and entry["state"] == "done"


def test_a_likeness_check_describes_each_render_in_turn_under_its_own_id(workbench):
    ids = [image["id"] for image in render(workbench, count=3)][:3]
    workbench.fakes.llm = _SaysNoneIsOdd

    status, data = post_json(
        workbench.base, "/generate/likeness", {"ids": ids}, headers={"X-Progress-Id": "lk-1"}
    )

    assert status == 200, data
    entry = get_json(workbench.base, "/renders/lk-1")["render"]
    assert entry["kind"] == "describe" and entry["state"] == "done"
    assert entry["label"].startswith("describe · image 3 of 3")


def test_a_likeness_check_whose_describe_is_taken_off_answers_cancelled(workbench):
    ids = [image["id"] for image in render(workbench, count=3)][:3]
    workbench.fakes.llm = _SaysNoneIsOdd
    post_json(workbench.base, "/renders/pause", {})
    box = {}

    def go():
        box["answer"] = post_json(
            workbench.base, "/generate/likeness", {"ids": ids}, headers={"X-Progress-Id": "lk-2"}
        )

    thread = threading.Thread(target=go)
    thread.start()
    _until(lambda: any(e["id"] == "lk-2" for e in get_json(workbench.base, "/renders")["entries"]))

    post_json(workbench.base, "/progress/lk-2/cancel", {})  # the jobs bar's take it off
    thread.join(10)

    assert box["answer"] == (200, {"cancelled": True})
