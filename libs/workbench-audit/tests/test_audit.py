import logging
import threading

import pytest
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from workbench_audit import (
    AuditEntry,
    AuditHandler,
    AuditMiddleware,
    audited,
    audited_calls,
    audited_class,
    current,
    install,
    record,
    redact,
    scope,
    uninstall,
)


class Kept:
    def __init__(self) -> None:
        self.entries: list[AuditEntry] = []

    def record(self, entry: AuditEntry) -> None:
        self.entries.append(entry)


@pytest.fixture()
def kept():
    sink = Kept()
    install(sink)
    yield sink.entries
    uninstall(sink)


class Stopped(Exception):
    pass


def test_nothing_is_recorded_without_a_sink():
    calls = []

    @audited("job")
    def work():
        calls.append(1)
        return 3

    assert work() == 3 and calls == [1]
    record("job", "loose")  # no sink: no error either


def test_a_call_is_one_entry_with_its_target_outcome_and_duration(kept):
    @audited("comfy", target=lambda name, n: f"{name} x{n}", outcome=lambda r: f"{len(r)} images")
    def render(name, n):
        return ["a"] * n

    assert render("flux.json", 3) == ["a", "a", "a"]
    [entry] = kept
    assert (entry.source, entry.level, entry.target, entry.status) == (
        "comfy",
        "info",
        "flux.json x3",
        "3 images",
    )
    assert entry.action.endswith("render") and entry.duration_ms is not None


def test_an_error_is_recorded_and_raised_on(kept):
    @audited("llm", action="Writer.complete")
    def complete():
        raise RuntimeError("no model")

    with pytest.raises(RuntimeError):
        complete()
    [entry] = kept
    assert (entry.level, entry.status, entry.detail["error"]) == (
        "error",
        "failed",
        "RuntimeError: no model",
    )


def test_a_stop_is_not_an_error(kept):
    @audited("job", stops=(Stopped,))
    def loop():
        raise Stopped()

    with pytest.raises(Stopped):
        loop()
    assert [(e.level, e.status) for e in kept] == [("info", "stopped")]


def test_a_describing_lambda_that_fails_never_fails_the_call(kept):
    @audited("job", target=lambda: 1 / 0)
    def work():
        return 1

    assert work() == 1
    assert kept[0].target is None


def test_a_scope_lambda_naming_an_unknown_field_never_fails_the_call(kept):
    @audited("job", scope=lambda: {"job_id": "j1", "colour": "red"})
    def work():
        return current()

    assert work() == {"job_id": "j1"}
    assert kept[0].job_id == "j1"


def test_an_unknown_source_never_fails_the_call(kept):
    @audited("no-such-source")
    def work():
        return 1

    assert work() == 1
    assert kept == []


def test_scope_files_inner_calls_under_the_job_even_on_a_thread(kept):
    @audited("comfy")
    def queue():
        return "p1"

    @audited("job", scope=lambda entry_id: {"job_id": entry_id, "project": "deer"}, announce=True)
    def run(entry_id):
        return queue()

    with scope(request_id="r1"):
        thread = threading.Thread(target=run, args=("j7",))  # a new thread: an empty context
        thread.start()
        thread.join()
    assert [(e.source, e.status, e.job_id, e.project, e.request_id) for e in kept] == [
        ("job", "started", "j7", "deer", None),
        ("comfy", "ok", "j7", "deer", None),
        ("job", "ok", "j7", "deer", None),
    ]
    assert current() == {}


def test_a_stream_is_recorded_when_used_up(kept):
    @audited("llm", streams=True)
    def stream():
        yield from ("a", "b", "c")

    chunks = stream()
    assert kept == []
    assert "".join(chunks) == "abc"
    assert kept[0].status == "3 chunks"


def test_a_stream_its_reader_lets_go_is_recorded_as_abandoned(kept):
    let_go = []

    def reply():
        try:
            yield from ("a", "b", "c")
        finally:
            let_go.append(True)

    @audited("llm", streams=True)
    def stream():
        return reply()

    chunks = stream()
    assert next(chunks) == "a"
    chunks.close()
    assert [(e.level, e.status, e.detail) for e in kept] == [("info", "abandoned", {"chunks": 1})]
    assert let_go == [True]


def test_a_stream_stopped_as_asked_is_not_an_error(kept):
    @audited("llm", streams=True, stops=(Stopped,))
    def stream():
        yield "a"
        raise Stopped()

    with pytest.raises(Stopped):
        "".join(stream())
    assert [(e.level, e.status) for e in kept] == [("info", "stopped")]


def test_after_adds_what_is_only_known_once_the_call_has_ended(kept):
    counts = {}

    @audited("llm", after=lambda: dict(counts))
    def complete():
        counts["tokens_out"] = 7
        return "hi"

    @audited("llm", streams=True, after=lambda: dict(counts))
    def stream():
        yield "a"
        counts["tokens_out"] = 9

    complete()
    "".join(stream())
    assert [e.detail for e in kept] == [{"tokens_out": 7}, {"tokens_out": 9}]


def test_a_class_mark_covers_its_public_methods(kept):
    @audited_class("job", exclude={"skip"})
    class Line:
        def start(self):
            return 1

        def skip(self):
            return 2

        def _private(self):
            return 3

    line = Line()
    line.start(), line.skip(), line._private()
    assert [e.action for e in kept] == ["Line.start"]


def test_calls_on_a_made_object_are_marked_and_the_rest_passes_through(kept):
    class Client:
        host = "http://127.0.0.1:8188"

        def queue(self, graph):
            return "p1"

        def object_info(self):
            return {}

    client = audited_calls(
        Client(), "comfy", {"queue": {"target": lambda graph: graph["name"]}, "absent": None}
    )
    assert client.queue({"name": "flux"}) == "p1"
    assert client.object_info() == {} and client.host.startswith("http")
    assert [(e.action, e.target) for e in kept] == [("Client.queue", "flux")]


def test_secrets_are_blanked():
    assert redact(
        {"llm_api_key": "sk-1", "nested": [{"token": "t", "name": "n"}], "empty_key": ""}
    ) == {"llm_api_key": "•••", "nested": [{"token": "•••", "name": "n"}], "empty_key": ""}


def _app():
    async def save(request):
        if request.method == "POST":
            await request.json()
        return JSONResponse({"ok": True})

    async def refuse(request):
        return JSONResponse(
            {
                "code": "validation.missing",
                "message": "name is required",
                "params": {},
                "errors": [],
            },
            status_code=400,
        )

    async def crash(request):
        raise RuntimeError("boom")

    async def read(request):
        return JSONResponse({})

    app = Starlette(
        routes=[
            Route("/items/{id}", save, methods=["POST", "GET"]),
            Route("/items/{id}/try", save, methods=["POST"]),
            Route("/refuse", refuse, methods=["POST"]),
            Route("/crash", crash, methods=["POST"]),
            Route("/read", read),
        ]
    )
    app.add_middleware(AuditMiddleware, project=lambda: "deer", skip=("/quit", "/items/{id}/try"))
    return app


def test_only_changing_requests_are_recorded(kept):
    client = TestClient(_app())
    client.get("/read")
    client.get("/items/3")
    client.post("/items/3", json={"name": "a", "api_key": "sk-1"})
    # Skipped as the route spells it: any id.
    client.post("/items/4/try", json={})
    [entry] = kept
    assert (entry.source, entry.action, entry.status, entry.project) == (
        "request",
        "POST /items/{id}",
        "200",
        "deer",
    )
    assert entry.detail["path"] == "/items/3"
    assert "sk-1" not in entry.detail["body"] and '"name": "a"' in entry.detail["body"]
    assert entry.request_id


def test_a_refusal_carries_its_error_and_a_crash_its_traceback(kept):
    client = TestClient(_app(), raise_server_exceptions=False)
    client.post("/refuse", json={})
    client.post("/crash", json={})
    refused, crashed = kept
    assert (refused.level, refused.status, refused.target) == ("warn", "400", "name is required")
    assert (refused.detail["error"], refused.detail["code"]) == (
        "name is required",
        "validation.missing",
    )
    assert (crashed.level, crashed.status) == ("error", "500")
    assert "RuntimeError: boom" in crashed.detail["traceback"]


def test_log_lines_become_server_entries(kept):
    log = logging.getLogger("workbench-audit-test")
    handler = AuditHandler()
    log.addHandler(handler)
    try:
        log.info("quiet")
        log.warning("slow answer from %s", "comfy")
    finally:
        log.removeHandler(handler)
    [entry] = kept
    assert (entry.source, entry.level, entry.target) == ("server", "warn", "slow answer from comfy")
