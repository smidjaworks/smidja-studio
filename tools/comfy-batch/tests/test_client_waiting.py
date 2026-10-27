"""Waiting on a prompt when ComfyUI does not finish it: removed from its queue (or forgotten by
a restart), cancelled in ComfyUI's own UI, failed, or ComfyUI itself gone quiet. Each ends the
wait with its own error within seconds instead of a long timeout."""

import json
import sys
import types
import urllib.error

import pytest

import comfy_batch.client as client_module
from comfy_batch import ComfyClient, ComfyError, Gone, Interrupted, Unreachable


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    """Ask ComfyUI on every turn and give up on its silence at once, so no test waits."""
    monkeypatch.setattr(client_module, "_POLL_INTERVAL_S", 0.0)
    monkeypatch.setattr(client_module, "_CHECK_EVERY_S", 0.0)
    monkeypatch.setattr(client_module, "_UNREACHABLE_AFTER_S", 0.0)


def _comfy(monkeypatch, *answers, timeout=5.0):
    """A client whose GETs are answered in turn by ``answers``: {"history": entry, "queue":
    {"running": [...], "pending": [...]}} or an exception to raise. The last answer stays."""
    client = ComfyClient("http://127.0.0.1:1", timeout=timeout)
    script = list(answers)

    def get(path, query=None, *, timeout=None):
        answer = script[0] if len(script) == 1 else script.pop(0)
        if isinstance(answer, BaseException):
            raise answer
        if path.startswith("/history/"):
            entry = answer.get("history", {})
            return json.dumps({"job-1": entry} if entry else {}).encode()
        queue = answer.get("queue", {})
        return json.dumps(
            {
                "queue_running": [[0, pid, {}] for pid in queue.get("running", [])],
                "queue_pending": [[1, pid, {}] for pid in queue.get("pending", [])],
            }
        ).encode()

    monkeypatch.setattr(client, "_get", get)
    return client


def _poll(client):
    client._await_poll("job-1")


def _socket(monkeypatch, messages):
    """A websocket that hands out ``messages`` and then only ever times out on a read."""

    class ReadTimeout(Exception):
        pass

    class Socket:
        def recv(self):
            if messages:
                return json.dumps(messages.pop(0))
            raise ReadTimeout()

        def close(self):
            pass

    monkeypatch.setitem(
        sys.modules,
        "websocket",
        types.SimpleNamespace(
            create_connection=lambda *a, **k: Socket(), WebSocketTimeoutException=ReadTimeout
        ),
    )


QUEUED = {"history": {}, "queue": {"pending": ["job-1"]}}
NOWHERE = {"history": {}, "queue": {"running": ["someone-elses"]}}
DONE = {"history": {"outputs": {"9": {}}, "status": {"status_str": "success", "completed": True}}}
DOWN = urllib.error.URLError(ConnectionRefusedError(10061, "refused"))


def test_a_prompt_removed_from_comfyuis_queue_is_gone(monkeypatch):
    # The history, then the queue, then the history again (it may have just finished).
    client = _comfy(monkeypatch, QUEUED, QUEUED, NOWHERE)

    with pytest.raises(Gone, match="no longer in ComfyUI's queue"):
        _poll(client)


def test_a_prompt_cancelled_in_comfyuis_own_ui_is_interrupted_not_failed(monkeypatch):
    cancelled = {
        "history": {
            "status": {
                "status_str": "error",
                "completed": False,
                "messages": [
                    ["execution_start", {}],
                    ["execution_interrupted", {"prompt_id": "job-1"}],
                ],
            }
        }
    }
    client = _comfy(monkeypatch, cancelled)

    with pytest.raises(Interrupted):
        _poll(client)


def test_a_prompt_that_failed_in_comfyui_is_a_failure(monkeypatch):
    failed = {"history": {"status": {"status_str": "error", "messages": [["execution_error", {}]]}}}
    client = _comfy(monkeypatch, failed)

    with pytest.raises(ComfyError, match="generation failed") as raised:
        _poll(client)
    assert not isinstance(raised.value, (Interrupted, Gone, Unreachable))


def test_a_comfyui_that_stopped_answering_is_unreachable(monkeypatch):
    client = _comfy(monkeypatch, QUEUED, DOWN)

    with pytest.raises(Unreachable, match="stopped answering"):
        _poll(client)


def test_a_moment_of_silence_is_forgiven(monkeypatch):
    monkeypatch.setattr(client_module, "_UNREACHABLE_AFTER_S", 60.0)
    client = _comfy(monkeypatch, DOWN, DOWN, DONE)

    _poll(client)


def test_a_long_job_still_in_the_queue_is_not_timed_out(monkeypatch):
    # The client's timeout counts time without a sign of the prompt, not the whole job:
    # ten asks 0.05 s apart outlast a 0.2 s timeout.
    monkeypatch.setattr(client_module, "_POLL_INTERVAL_S", 0.05)
    client = _comfy(monkeypatch, *([QUEUED, QUEUED] * 10), DONE, timeout=0.2)

    _poll(client)


def test_a_silent_socket_still_finds_a_removed_prompt(monkeypatch):
    _socket(monkeypatch, [])
    client = _comfy(monkeypatch, QUEUED, QUEUED, NOWHERE)

    with pytest.raises(Gone):
        client.await_prompt("job-1")


def test_an_error_on_the_socket_is_the_answer_not_a_reason_to_poll(monkeypatch):
    _socket(
        monkeypatch,
        [{"type": "execution_error", "data": {"prompt_id": "job-1", "exception_message": "OOM"}}],
    )
    client = _comfy(monkeypatch, QUEUED)
    monkeypatch.setattr(client_module, "_CHECK_EVERY_S", 60.0)
    monkeypatch.setattr(client, "_await_poll", lambda pid: pytest.fail("fell back to polling"))

    with pytest.raises(ComfyError, match="OOM"):
        client.await_prompt("job-1")


def test_a_socket_that_closes_falls_back_to_polling_and_finds_comfyui_gone(monkeypatch):
    class Closed(Exception):
        pass

    class Socket:
        def recv(self):
            raise Closed("Connection to remote host was lost.")

        def close(self):
            pass

    monkeypatch.setitem(
        sys.modules,
        "websocket",
        types.SimpleNamespace(
            create_connection=lambda *a, **k: Socket(), WebSocketTimeoutException=TimeoutError
        ),
    )
    monkeypatch.setattr(client_module, "_CHECK_EVERY_S", 60.0)
    client = _comfy(monkeypatch, QUEUED, QUEUED, DOWN)

    with pytest.raises(Unreachable):
        client.await_prompt("job-1")
