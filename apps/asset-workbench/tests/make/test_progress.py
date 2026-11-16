"""What a watched request reports while it runs: the board itself, then the
prompts and generate routes through the real server."""

import base64
import http.client
import json
import socket
import struct
import threading
import time
import urllib.parse
import urllib.request

from conftest import FakeComfyClient, PNG_1x1, StreamingCompleter, get_json, post_json

from asset_workbench.services.progress import ProgressBoard

WATCH = "watch-1"


def _post_watched(base, path, payload, watch=WATCH):
    return post_json(base, path, payload, headers={"X-Progress-Id": watch})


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

    status, data = _post_watched(
        workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8}
    )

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

    status, data = _post_watched(
        workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8}
    )

    assert status == 200
    assert data["incomplete"]["reason"] == "stopped"
    assert 0 < data["count"] < 8
    assert get_json(workbench.base, "/prompts.json")["count"] == data["count"]


def test_a_dropped_connection_keeps_the_prompts_and_names_the_error(workbench):
    workbench.fakes.llm = lambda: StreamingCompleter(fail_after=9)

    status, data = _post_watched(
        workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8}
    )

    assert status == 200
    assert data["incomplete"]["reason"] == "error"
    assert "connection was closed" in data["incomplete"]["error"]["message"]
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
        kind = None
        if image_id:
            with urllib.request.urlopen(f"{workbench.base}/generate/thumb/{image_id}") as response:
                response.read()
                kind = response.headers.get("Content-Type")
        fetched.update(image_id=image_id, kind=kind, status=board["items"][0]["status"])

    workbench.fakes.comfy = lambda: FakeComfyClient(on_wait=look)

    _post_watched(workbench.base, "/generate/queue", {"workflow": "flux.json"})

    assert fetched["status"] == "done" and fetched["image_id"]
    assert fetched["kind"] == "image/jpeg"


def test_a_failed_image_is_reported_and_the_finished_ones_survive(workbench):
    _write_prompts(workbench)
    workbench.fakes.comfy = lambda: FakeComfyClient(fail={3})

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
    assert "out of memory" in data["message"]


def test_retrying_a_failed_image_renders_it_again_with_its_seed_under_its_own_prompt(workbench):
    _write_prompts(workbench)
    workbench.fakes.comfy = lambda: FakeComfyClient(fail={3})
    _, first = _post_watched(
        workbench.base, "/generate/queue", {"workflow": "flux.json", "seed": 40}
    )
    lost = first["failed"][0]
    workbench.fakes.comfy = lambda: FakeComfyClient()

    status, data = _post_watched(
        workbench.base,
        "/generate/retry",
        {
            "workflow": "flux.json",
            "items": [
                {
                    "prompt_index": lost["prompt_index"],
                    "image_index": lost["image_index"],
                    "seed": lost["seed"],
                }
            ],
        },
    )

    assert status == 200 and data["count"] == 8
    [outcome] = data["retried"]
    assert outcome["image_id"] and outcome["error"] is None
    made = next(i for i in data["images"] if i["id"] == outcome["image_id"])
    assert made["prompt_index"] == lost["prompt_index"] and made["seed"] == lost["seed"]
    assert data["run_image_ids"] == [outcome["image_id"]]


def test_a_retry_that_fails_again_reports_the_new_error_and_holds_nothing(workbench):
    _write_prompts(workbench)
    workbench.fakes.comfy = lambda: FakeComfyClient(fail={3})
    _post_watched(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    workbench.fakes.comfy = lambda: FakeComfyClient(fail={1})

    status, data = _post_watched(
        workbench.base,
        "/generate/retry",
        {"workflow": "flux.json", "items": [{"prompt_index": 2, "seed": 2}]},
    )

    assert status == 200 and data["count"] == 7
    assert data["retried"][0]["image_id"] is None
    assert "out of memory" in data["retried"][0]["error"]


def test_a_retry_renders_the_prompt_that_failed_even_after_the_list_was_edited(workbench):
    _write_prompts(workbench)
    workbench.fakes.comfy = lambda: FakeComfyClient(fail={3})
    _, first = _post_watched(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    lost = first["failed"][0]
    failed_text = lost["prompt"]
    post_json(
        workbench.base,
        "/prompts/edit",
        {"prompts": [{"label": "new", "prompt": "something else entirely", "axes": []}]},
    )
    seen = []

    class Recording(FakeComfyClient):
        def queue(self, graph):
            seen.append(json.dumps(graph))
            return super().queue(graph)

    workbench.fakes.comfy = lambda: Recording()

    status, data = _post_watched(
        workbench.base,
        "/generate/retry",
        {
            "workflow": "flux.json",
            "items": [
                {
                    "prompt_index": lost["prompt_index"],
                    "image_index": lost["image_index"],
                    "seed": lost["seed"],
                }
            ],
        },
    )

    assert status == 200 and data["retried"][0]["image_id"]
    assert failed_text in seen[0] and "something else entirely" not in seen[0]
    made = next(i for i in data["images"] if i["id"] == data["retried"][0]["image_id"])
    assert made["prompt"] == failed_text


def test_only_a_retry_that_made_an_image_reaches_the_activity_log(workbench):
    _write_prompts(workbench)
    workbench.fakes.comfy = lambda: FakeComfyClient(fail={3})
    _post_watched(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    rendered = lambda: [
        e for e in get_json(workbench.base, "/events.json")["events"] if e["kind"] == "rendered"
    ]
    assert len(rendered()) == 1
    item = {"prompt_index": 2, "seed": 2}

    workbench.fakes.comfy = lambda: FakeComfyClient(fail={1})
    _post_watched(workbench.base, "/generate/retry", {"workflow": "flux.json", "items": [item]})
    assert len(rendered()) == 1  # it failed again: nothing to log

    workbench.fakes.comfy = lambda: FakeComfyClient()
    _post_watched(workbench.base, "/generate/retry", {"workflow": "flux.json", "items": [item]})
    assert len(rendered()) == 2


def test_a_stop_during_the_last_retried_image_is_reported_as_a_stop(workbench):
    _write_prompts(workbench)
    workbench.fakes.comfy = lambda: FakeComfyClient(fail={2, 4, 6})
    _, first = _post_watched(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    items = [
        {"prompt_index": f["prompt_index"], "image_index": f["image_index"], "seed": f["seed"]}
        for f in first["failed"]
    ]
    assert len(items) == 3

    def stop_on_the_third(n):
        if n == 3:
            post_json(workbench.base, f"/progress/{WATCH}/cancel", {})

    workbench.fakes.comfy = lambda: FakeComfyClient(on_wait=stop_on_the_third)
    status, data = _post_watched(
        workbench.base, "/generate/retry", {"workflow": "flux.json", "items": items}
    )

    assert status == 200 and data["stopped"] is True


def test_a_retry_for_a_prompt_that_is_gone_is_refused(workbench):
    _write_prompts(workbench)

    status, data = _post_watched(
        workbench.base,
        "/generate/retry",
        {"workflow": "flux.json", "items": [{"prompt_index": 99, "seed": 1}]},
    )

    assert status >= 400 and "no longer" in data["message"]


def test_the_newest_run_is_kept_for_the_page_and_a_retry_folds_into_it(workbench):
    _write_prompts(workbench)
    assert get_json(workbench.base, "/generate/images.json")["last_run"] is None
    workbench.fakes.comfy = lambda: FakeComfyClient(fail={3})
    _post_watched(workbench.base, "/generate/queue", {"workflow": "flux.json"})

    last = get_json(workbench.base, "/generate/images.json")["last_run"]
    assert len(last["image_ids"]) == 7 and [f["prompt_index"] for f in last["failed"]] == [2]

    workbench.fakes.comfy = lambda: FakeComfyClient()
    _post_watched(
        workbench.base,
        "/generate/retry",
        {
            "workflow": "flux.json",
            "items": [{"prompt_index": 2, "seed": last["failed"][0]["seed"]}],
        },
    )

    after = get_json(workbench.base, "/generate/images.json")["last_run"]
    assert len(after["image_ids"]) == 8 and after["failed"] == []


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


def test_a_job_asked_to_stop_is_still_known_as_stopped_after_it_ended():
    board = ProgressBoard()
    job = board.job("a", "rendering")
    board.job("b", "rendering").done()

    board.cancel("a")
    job.done()

    assert board.was_cancelled("a") and not board.was_cancelled("b")


def test_every_part_of_a_render_says_what_the_pipeline_makes_before_any_is_made(workbench):
    _write_prompts(workbench)
    seen: list[dict] = []
    workbench.fakes.comfy = lambda: FakeComfyClient(
        on_wait=lambda n: seen.append(get_json(workbench.base, f"/progress/{WATCH}"))
    )

    _post_watched(workbench.base, "/generate/queue", {"workflow": "flux.json"})

    # A picture pipeline here; a clip or a track pipeline says video or audio the same way, so
    # the page can count "clip 1 / 3" while the first is still being made.
    assert {item["media"] for item in seen[0]["items"]} == {"image"}


def test_the_kind_of_a_pipeline_says_what_its_renders_are(tmp_path):
    from asset_workbench.services.comfy_service import ComfyService

    def workflow(name: str, class_type: str):
        path = tmp_path / name
        path.write_text(json.dumps({"1": {"class_type": class_type, "inputs": {}}}), "utf-8")
        return path

    assert ComfyService.media_of(workflow("still.json", "SaveImage")) == "image"
    assert ComfyService.media_of(workflow("clip.json", "SaveVideo")) == "video"
    assert ComfyService.media_of(workflow("song.json", "SaveAudio")) == "audio"
    # A pipeline that only answers in words renders nothing; its parts are counted as images.
    assert ComfyService.media_of(workflow("words.json", "TextGenerate")) == "image"


def test_a_describe_asked_while_a_render_is_on_comfyui_says_it_waits_behind_it(workbench):
    """Describe is not on the render line: ComfyUI takes it after the image it is on, and until
    then the job says so instead of "uploading"."""
    _write_prompts(workbench)
    phases: list[str] = []
    picture = {"name": "fox.png", "data": base64.b64encode(PNG_1x1).decode()}

    class Looking(FakeComfyClient):
        def queue(self, graph):
            phases.append(get_json(workbench.base, "/progress/describing")["phase"])
            return super().queue(graph)

    def describe() -> None:
        workbench.fakes.comfy = Looking
        status, said = post_json(
            workbench.base,
            "/prompts/describe",
            {"upload": picture, "question": "what is it?"},
            headers={"X-Progress-Id": "describing"},
        )
        assert status == 200, said

    def describe_meanwhile(n: int) -> None:
        if n == 1:
            describe()

    workbench.fakes.comfy = lambda: FakeComfyClient(on_wait=describe_meanwhile)
    status, _ = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    assert status == 200
    describe()

    assert phases == ["waiting behind a render", "uploading"]


def test_a_page_that_leaves_stops_the_writer(workbench):
    """The page's request is gone (a reload): the writer is stopped as a stop does it, instead of
    writing the whole batch for nobody."""
    reached, release = threading.Event(), threading.Event()

    def hold(n: int) -> None:
        if n == 0:
            reached.set()
            release.wait(10)

    workbench.fakes.llm = lambda: StreamingCompleter(on_chunk=hold, piece=10)
    where = urllib.parse.urlsplit(workbench.base)
    page = http.client.HTTPConnection(where.hostname, where.port)
    page.request(
        "POST",
        "/prompts/generate",
        body=json.dumps({"anchor": "a deer", "count": 3}),
        headers={"Content-Type": "application/json", "X-Progress-Id": WATCH},
    )
    assert reached.wait(10)

    # Reset, as a browser drops a request it gives up: a plain close only says no more is sent.
    page.sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
    page.sock.close()
    time.sleep(1.5)  # the server looks every half second whether its page is still there
    release.set()

    # Let go, it took no more of the reply than it had: none of the three prompts was finished.
    for _ in range(40):
        if get_json(workbench.base, f"/progress/{WATCH}").get("label") is None:
            break
        time.sleep(0.05)
    assert get_json(workbench.base, "/prompts.json")["prompts"] == []
