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
    client.script = script  # what is left of it: the last answer stays
    return client


def no_socket(monkeypatch):
    """ComfyUI's websocket cannot be opened (a proxy lets none through): a wait polls."""

    def refused(*args, **kwargs):
        raise OSError("no websocket here")

    monkeypatch.setitem(sys.modules, "websocket", types.SimpleNamespace(create_connection=refused))


def _poll(monkeypatch, client):
    """The public wait, polling; every scripted answer but the last is asked for on the way."""
    no_socket(monkeypatch)
    try:
        return client.await_prompt("job-1")
    finally:
        assert len(client.script) == 1, client.script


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
        _poll(monkeypatch, client)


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
        _poll(monkeypatch, client)


def test_a_prompt_that_failed_in_comfyui_is_a_failure(monkeypatch):
    failed = {"history": {"status": {"status_str": "error", "messages": [["execution_error", {}]]}}}
    client = _comfy(monkeypatch, failed)

    with pytest.raises(ComfyError, match="generation failed") as raised:
        _poll(monkeypatch, client)
    assert not isinstance(raised.value, (Interrupted, Gone, Unreachable))


def test_a_comfyui_that_stopped_answering_is_unreachable(monkeypatch):
    client = _comfy(monkeypatch, QUEUED, DOWN)

    with pytest.raises(Unreachable, match="stopped answering"):
        _poll(monkeypatch, client)


def test_a_moment_of_silence_is_forgiven(monkeypatch):
    monkeypatch.setattr(client_module, "_UNREACHABLE_AFTER_S", 60.0)
    client = _comfy(monkeypatch, DOWN, DOWN, DONE)

    assert _poll(monkeypatch, client) == DONE["history"]


def test_a_long_job_still_in_the_queue_is_not_timed_out(monkeypatch):
    # The client's timeout counts time without a sign of the prompt, not the whole job:
    # ten asks 0.05 s apart outlast a 0.2 s timeout.
    monkeypatch.setattr(client_module, "_POLL_INTERVAL_S", 0.05)
    client = _comfy(monkeypatch, *([QUEUED, QUEUED] * 10), DONE, timeout=0.2)

    assert _poll(monkeypatch, client) == DONE["history"]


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


class _Closed(Exception):
    pass


def _sockets(monkeypatch, *scripts):
    """One websocket per script, handed out as the client opens them: a script is the messages
    it hands out, then ``"drop"`` (the connection is lost) or nothing (it only times out)."""
    opened: list[int] = []
    left = [list(script) for script in scripts]

    class ReadTimeout(Exception):
        pass

    class Socket:
        def __init__(self, script):
            self.script = script

        def recv(self):
            if not self.script:
                raise ReadTimeout()
            message = self.script.pop(0)
            if message == "drop":
                raise _Closed("Connection to remote host was lost.")
            return json.dumps(message)

        def close(self):
            pass

    def create_connection(*_args, **_kwargs):
        opened.append(1)
        return Socket(left.pop(0) if left else [])

    monkeypatch.setitem(
        sys.modules,
        "websocket",
        types.SimpleNamespace(
            create_connection=create_connection, WebSocketTimeoutException=ReadTimeout
        ),
    )
    monkeypatch.setattr(client_module, "_CHECK_EVERY_S", 60.0)
    monkeypatch.setattr(client_module, "_UNREACHABLE_AFTER_S", 60.0)
    return opened


FINISHED = {"type": "executing", "data": {"node": None, "prompt_id": "job-1"}}


def test_a_dropped_connection_is_waited_out_and_a_prompt_that_finished_meanwhile_picked_up(
    monkeypatch,
):
    _sockets(monkeypatch, ["drop"])
    # Queued as the socket opens; then ComfyUI is gone for a while, and back with it done.
    client = _comfy(monkeypatch, QUEUED, QUEUED, DOWN, DOWN, DONE)
    heard: list[bool] = []

    entry = client.await_prompt("job-1", on_reach=heard.append)

    assert entry["outputs"] == {"9": {}}
    assert heard == [False, True]


def test_the_socket_is_opened_again_when_comfyui_answers_again(monkeypatch):
    opened = _sockets(monkeypatch, ["drop"], [FINISHED])
    client = _comfy(monkeypatch, QUEUED, QUEUED, DOWN, QUEUED, QUEUED, QUEUED, QUEUED, DONE)
    entry = client.await_prompt("job-1")

    assert entry["outputs"] == {"9": {}}
    assert len(opened) == 2


def test_a_prompt_comfyui_forgot_while_it_was_away_is_gone(monkeypatch):
    _sockets(monkeypatch, ["drop"])
    # Back after a restart: in neither its history nor its queue.
    client = _comfy(monkeypatch, QUEUED, QUEUED, DOWN, NOWHERE)
    heard: list[bool] = []

    with pytest.raises(Gone, match="ComfyUI restarted"):
        client.await_prompt("job-1", on_reach=heard.append)
    assert heard == [False, True]


def test_a_comfyui_that_does_not_come_back_ends_the_wait_unreachable(monkeypatch):
    _sockets(monkeypatch, ["drop"])
    monkeypatch.setattr(client_module, "_UNREACHABLE_AFTER_S", 0.0)
    client = _comfy(monkeypatch, QUEUED, QUEUED, DOWN)
    heard: list[bool] = []

    with pytest.raises(Unreachable):
        client.await_prompt("job-1", on_reach=heard.append)
    assert heard == [False]


@pytest.mark.parametrize(
    ("answers", "has"),
    [((QUEUED,), True), ((DONE,), True), ((NOWHERE,), False)],
    ids=["queued", "done", "forgotten"],
)
def test_has_prompt_says_whether_a_prompt_can_be_waited_on_again(monkeypatch, answers, has):
    client = _comfy(monkeypatch, *answers)

    assert client.has_prompt("job-1") is has


def test_a_prompt_stopped_while_comfyui_is_away_ends_stopped(monkeypatch):
    _sockets(monkeypatch, ["drop"])
    client = _comfy(monkeypatch, QUEUED, QUEUED, DOWN)

    def stop_while_away(reachable: bool) -> None:
        if not reachable:
            with pytest.raises(Unreachable):
                client.interrupt("job-1")

    with pytest.raises(Interrupted):
        client.await_prompt("job-1", on_reach=stop_while_away)
