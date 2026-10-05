"""What a watched request reports while it runs: the board itself, then the
prompts and generate routes through the real server."""

import json
import urllib.request

from conftest import FakeComfyClient, StreamingCompleter, get_json, post_json

from asset_workbench.services.progress import ProgressBoard

WATCH = "watch-1"


def _post_watched(base, path, payload, watch=WATCH):
    request = urllib.request.Request(
        base + path,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "X-Progress-Id": watch},
    )
    try:
        with urllib.request.urlopen(request) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


# ---- the board -------------------------------------------------------------


def test_a_job_reports_its_phase_counts_and_items():
    board = ProgressBoard()
    job = board.job("a", "rendering", total=2)

    job.phase("rendering")
    job.set_items([{"index": 0, "status": "queued"}, {"index": 1, "status": "queued"}])
    job.update_item(1, status="running", step=3)
    job.counts(1, 2)

    entry = board.get("a")
    assert entry["label"] == "rendering" and entry["phase"] == "rendering"
    assert (entry["done"], entry["total"]) == (1, 2)
    assert entry["items"][1] == {"index": 1, "status": "running", "step": 3}
    assert entry["elapsed_ms"] >= 0


def test_reading_the_board_hands_out_copies():
    board = ProgressBoard()
    board.job("a", "x").set_items([{"status": "queued"}])

    board.get("a")["items"][0]["status"] = "tampered"

    assert board.get("a")["items"][0]["status"] == "queued"


def test_an_unknown_id_reads_as_empty_and_a_job_with_no_id_records_nothing():
    board = ProgressBoard()
    job = board.job(None, "x")

    job.phase("anything")
    job.update_item(5, status="x")

    assert board.get("nobody")["items"] == [] and board.get("nobody")["label"] is None
    assert job.should_stop() is False


def test_cancelling_flags_the_job_and_an_unknown_id_is_refused():
    board = ProgressBoard()
    job = board.job("a", "x")

    assert job.should_stop() is False
    assert board.cancel("a") is True
    assert job.should_stop() is True
    assert board.cancel("nobody") is False


def test_a_finished_job_disappears():
    board = ProgressBoard()
    job = board.job("a", "x")

    job.done()

    assert board.get("a")["label"] is None


# ---- prompts ---------------------------------------------------------------


def test_prompts_appear_one_by_one_while_the_model_is_still_writing(workbench):
    seen: list[dict] = []

    def look(_chunk):
        seen.append(get_json(workbench.base, f"/progress/{WATCH}"))

    workbench.fakes.llm = lambda: StreamingCompleter(on_chunk=look)

    status, data = _post_watched(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})

    assert status == 200 and data["count"] == 8 and "incomplete" not in data
    done_counts = [sum(i["status"] == "done" for i in s["items"]) for s in seen]
    assert done_counts == sorted(done_counts) and 0 < max(done_counts) <= 8
    assert any(s["items"] and s["items"][-1]["status"] == "writing" for s in seen)
    assert {s["phase"] for s in seen} >= {"writing"}
    assert all(s["total"] == 8 for s in seen)
    assert get_json(workbench.base, f"/progress/{WATCH}")["label"] is None  # cleared at the end


def test_stopping_while_prompts_are_being_written_keeps_the_ones_that_arrived(workbench):
    def stop_after_a_few(chunk):
        if chunk == 8:
            post_json(workbench.base, f"/progress/{WATCH}/cancel", {})

    workbench.fakes.llm = lambda: StreamingCompleter(on_chunk=stop_after_a_few)

    status, data = _post_watched(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})

    assert status == 200
    assert data["incomplete"]["reason"] == "stopped"
    assert 0 < data["count"] < 8
    assert get_json(workbench.base, "/prompts.json")["count"] == data["count"]


def test_a_dropped_connection_keeps_the_prompts_and_names_the_error(workbench):
    workbench.fakes.llm = lambda: StreamingCompleter(fail_after=9)

    status, data = _post_watched(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})

    assert status == 200
    assert data["incomplete"]["reason"] == "error"
    assert "connection was closed" in data["incomplete"]["error"]
    assert data["count"] >= 1


# ---- rendering -------------------------------------------------------------


def _write_prompts(workbench, count=3):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": count})


def test_every_generation_is_queued_up_front_and_moves_through_its_states(workbench):
    _write_prompts(workbench)
    seen: list[dict] = []
    workbench.fakes.comfy = lambda: FakeComfyClient(
        on_wait=lambda n: seen.append(get_json(workbench.base, f"/progress/{WATCH}"))
    )

    status, data = _post_watched(
        workbench.base, "/generate/queue", {"workflow": "flux.json", "images_per_prompt": 2}
    )

    assert status == 200 and data["count"] == 16  # 8 canned prompts x 2
    first = seen[0]
    assert first["total"] == 16 and len(first["items"]) == 16
    assert first["items"][0]["status"] == "running"
    assert first["items"][0]["node"] == "KSampler"
    assert (first["items"][0]["step"], first["items"][0]["steps"]) == (7, 20)
    assert all(i["status"] == "queued" for i in first["items"][1:])
    assert first["items"][2]["prompt_index"] == 1 and first["items"][3]["image_index"] == 1


def test_an_image_can_be_fetched_while_the_rest_are_still_rendering(workbench):
    _write_prompts(workbench)
    fetched: dict = {}

    def look(n):
        if n != 2:
            return
        board = get_json(workbench.base, f"/progress/{WATCH}")
        image_id = board["items"][0]["image_id"]
        body, kind = None, None
        if image_id:
            with urllib.request.urlopen(f"{workbench.base}/generate/thumb/{image_id}") as response:
                body, kind = response.read(), response.headers.get("Content-Type")
        fetched.update(image_id=image_id, kind=kind, status=board["items"][0]["status"])

    workbench.fakes.comfy = lambda: FakeComfyClient(on_wait=look)

    _post_watched(workbench.base, "/generate/queue", {"workflow": "flux.json"})

    assert fetched["status"] == "done" and fetched["image_id"]
    assert fetched["kind"] == "image/jpeg"


def test_a_failed_image_is_reported_and_the_finished_ones_survive(workbench):
    _write_prompts(workbench)
    workbench.fakes.comfy = lambda: FakeComfyClient(fail={3})
    seen: list[dict] = []

    status, data = _post_watched(workbench.base, "/generate/queue", {"workflow": "flux.json"})

    assert status == 200
    assert data["count"] == 7 and len(data["images"]) == 7
    assert [f["prompt_index"] for f in data["failed"]] == [2]
    assert "out of memory" in data["failed"][0]["error"]
    assert get_json(workbench.base, "/generate/images.json")["count"] == 7


def test_a_failure_before_any_image_succeeded_is_an_error_not_eight_red_tiles(workbench):
    _write_prompts(workbench)
    workbench.fakes.comfy = lambda: FakeComfyClient(fail={1})

    status, data = _post_watched(workbench.base, "/generate/queue", {"workflow": "flux.json"})

    assert status >= 400
    assert "out of memory" in data["error"]


def test_stopping_a_render_keeps_what_was_made(workbench):
    _write_prompts(workbench)

    def stop_during_the_second(n):
        if n == 2:
            post_json(workbench.base, f"/progress/{WATCH}/cancel", {})

    workbench.fakes.comfy = lambda: FakeComfyClient(on_wait=stop_during_the_second)

    status, data = _post_watched(workbench.base, "/generate/queue", {"workflow": "flux.json"})

    assert status == 200
    assert data["stopped"] is True
    assert data["count"] == 2  # the second finished; the third never started


def test_a_cleared_or_unknown_job_is_never_reported_as_cancelled():
    board = ProgressBoard()
    job = board.job("a", "rendering")
    board.cancel("a")
    job.done()  # the render finished and cleared its entry

    assert board.is_cancelled("a") is False
    assert board.is_cancelled("never-opened") is False
