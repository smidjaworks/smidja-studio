import socket

import pytest
from conftest import PNG_1x1
from test_workflow import txt2img

from comfy_batch.client import ComfyClient, ComfyError, collect_outputs


def test_queue_returns_a_prompt_id(comfy_server):
    client = ComfyClient(comfy_server(), timeout=15)
    graph = txt2img()
    assert client.queue(graph) == "job-1"


def test_queue_surfaces_node_errors(comfy_server):
    host = comfy_server(node_errors={"3": {"errors": [{"message": "bad"}]}})
    client = ComfyClient(host, timeout=15)
    with pytest.raises(ComfyError, match="node errors"):
        client.queue(txt2img())


def test_await_prompt_falls_back_to_polling_history(comfy_server):
    # The stub speaks no websocket, so await_prompt's ws attempt fails and it polls.
    client = ComfyClient(comfy_server(), timeout=15)
    entry = client.await_prompt("job-1")

    outputs = collect_outputs(entry)
    assert len(outputs) == 1
    assert outputs[0]["filename"] == "ComfyUI_00001_.png"


def test_fetch_image_downloads_the_bytes(comfy_server):
    client = ComfyClient(comfy_server(), timeout=15)
    assert client.fetch_image("ComfyUI_00001_.png", "", "output") == PNG_1x1


def test_upload_image_sends_the_bytes_and_returns_the_name_comfyui_gave(comfy_server):
    client = ComfyClient(comfy_server(), timeout=15)

    name = client.upload_image(PNG_1x1, "source.png")

    assert name == "source.png"
    assert comfy_server.uploads[0]["name"] == "source.png"
    assert comfy_server.uploads[0]["bytes"] == PNG_1x1


def test_system_stats_answers_what_comfyui_reports(comfy_server):
    client = ComfyClient(comfy_server(), timeout=15)
    assert client.system_stats(timeout=2)["system"]["comfyui_version"] == "0.3.99"


def test_no_request_asks_comfyui_to_close_the_connection(comfy_server):
    # Asked to close, ComfyUI closes as soon as it has written, and an antivirus filtering
    # loopback HTTP then loses the tail of a big answer (/object_info): the read was reset and
    # a running ComfyUI read as offline. The client closes the connection itself instead.
    client = ComfyClient(comfy_server(), timeout=5)
    client.object_info()
    client.system_stats()
    client.queue(txt2img())
    client.upload_image(PNG_1x1, "fox.png")
    assert [each["path"] for each in comfy_server.asked] == [
        "/object_info",
        "/system_stats",
        "/prompt",
        "/upload/image",
    ]
    assert [each["connection"] for each in comfy_server.asked] == [None] * 4


def test_system_stats_turns_an_unreachable_host_into_a_comfy_error(monkeypatch):
    import urllib.error

    client = ComfyClient("http://127.0.0.1:1", timeout=300)
    seen = {}

    def refuse(request, timeout):
        seen["timeout"] = timeout
        raise urllib.error.URLError("connection refused")

    monkeypatch.setattr(client._opener, "open", refuse)
    with pytest.raises(
        ComfyError, match=r"could not reach ComfyUI at http://127\.0\.0\.1:1: connection refused"
    ):
        client.system_stats(timeout=2)
    assert seen["timeout"] == 2  # the short check, not the client's 300 s


def test_a_refused_upload_is_a_comfy_error(monkeypatch):
    import io
    import urllib.error

    client = ComfyClient("http://127.0.0.1:1", timeout=1)

    def refuse(*args, **kwargs):
        raise urllib.error.HTTPError("u", 400, "bad", {}, io.BytesIO(b"no such file type"))

    monkeypatch.setattr(client._opener, "open", refuse)
    with pytest.raises(ComfyError, match="rejected the image upload"):
        client.upload_image(b"x", "a.png")


def test_a_job_that_finished_before_the_socket_opened_is_not_waited_for(monkeypatch):
    # The websocket opens after the prompt is queued; a cached job can be done by
    # then, and no "executing: null" message would ever arrive for it.
    import sys
    import types

    from comfy_batch.client import ComfyClient

    class Socket:
        def recv(self):
            raise AssertionError("should have returned without reading")

        def close(self):
            pass

    monkeypatch.setitem(
        sys.modules, "websocket", types.SimpleNamespace(create_connection=lambda *a, **k: Socket())
    )
    client = ComfyClient("http://127.0.0.1:1")
    monkeypatch.setattr(client, "history", lambda pid: {"outputs": {"9": {}}})

    client._await_ws(Socket(), "job-1", client._checker("job-1"), None, None)


def test_the_socket_reports_steps_and_nodes_for_this_job_only(monkeypatch):
    import json as _json
    import sys
    import types

    from comfy_batch.client import ComfyClient

    messages = [
        {"type": "executing", "data": {"node": "3", "prompt_id": "job-1"}},
        {"type": "progress", "data": {"value": 4, "max": 20, "prompt_id": "other"}},
        {"type": "progress", "data": {"value": 5, "max": 20, "prompt_id": "job-1"}},
        {"type": "executing", "data": {"node": None, "prompt_id": "job-1"}},
    ]

    class Socket:
        def recv(self):
            return _json.dumps(messages.pop(0))

        def close(self):
            pass

    monkeypatch.setitem(
        sys.modules, "websocket", types.SimpleNamespace(create_connection=lambda *a, **k: Socket())
    )
    client = ComfyClient("http://127.0.0.1:1")
    monkeypatch.setattr(client, "history", lambda pid: {})
    steps, nodes = [], []

    client._await_ws(
        Socket(), "job-1", client._checker("job-1"), lambda v, m: steps.append((v, m)), nodes.append
    )

    assert steps == [(5, 20)]
    assert nodes == ["3"]


def test_collect_outputs_finds_clips_and_tracks_under_the_keys_comfyui_uses():
    entry = {
        "outputs": {
            "9": {"images": [{"filename": "still.png", "subfolder": "", "type": "output"}]},
            # Video Helper Suite reports its clip under "gifs", whatever the format.
            "12": {
                "gifs": [
                    {
                        "filename": "wan_00001.mp4",
                        "subfolder": "video",
                        "type": "output",
                        "format": "video/h264-mp4",
                    }
                ]
            },
            # ComfyUI's own SaveVideo reports under "images", with the animated flag beside it.
            "13": {
                "images": [{"filename": "core_00001.webm", "subfolder": "", "type": "output"}],
                "animated": [True],
            },
            "14": {
                "audio": [
                    {"filename": "ComfyUI_00001_.flac", "subfolder": "audio", "type": "output"}
                ]
            },
            # A preview node that names the same file twice is listed once.
            "15": {
                "images": [{"filename": "still.png", "subfolder": "", "type": "output"}],
                "gifs": [{"filename": "still.png", "subfolder": "", "type": "output"}],
            },
        }
    }

    found = [(o["node_id"], o["filename"], o["media"]) for o in collect_outputs(entry)]

    assert found == [
        ("9", "still.png", "image"),
        ("12", "wan_00001.mp4", "video"),
        ("13", "core_00001.webm", "video"),
        ("14", "ComfyUI_00001_.flac", "audio"),
    ]


def _scripted_queue(monkeypatch, client, running=(), pending=()):
    """Answer /queue with the given ids and record what gets POSTed."""
    import json

    posted: list[tuple[str, dict]] = []
    queue = {
        "queue_running": [[0, pid, {}] for pid in running],
        "queue_pending": [[1, pid, {}] for pid in pending],
    }
    monkeypatch.setattr(client, "_get", lambda path, query=None: json.dumps(queue).encode())
    monkeypatch.setattr(
        client, "_post_json", lambda path, payload, timeout=None: posted.append((path, payload))
    )
    return posted


def test_interrupting_the_running_prompt_posts_interrupt_with_its_id(monkeypatch):
    client = ComfyClient("http://127.0.0.1:1")
    posted = _scripted_queue(monkeypatch, client, running=["job-1"])

    assert client.interrupt("job-1") == "running"
    assert posted == [("/interrupt", {"prompt_id": "job-1"})]


def test_interrupting_a_pending_prompt_deletes_it_from_the_queue(monkeypatch):
    client = ComfyClient("http://127.0.0.1:1")
    posted = _scripted_queue(monkeypatch, client, running=["other"], pending=["job-1"])

    assert client.interrupt("job-1") == "pending"
    assert posted == [("/queue", {"delete": ["job-1"]})]


def test_a_prompt_that_is_not_in_the_queue_is_left_alone(monkeypatch):
    client = ComfyClient("http://127.0.0.1:1")
    posted = _scripted_queue(monkeypatch, client, running=["someone-elses"])

    assert client.interrupt("job-1") == "gone"
    assert posted == []


def test_freeing_the_memory_unloads_the_models(monkeypatch):
    client = ComfyClient("http://127.0.0.1:1")
    posted = _scripted_queue(monkeypatch, client)

    client.free_memory()
    assert posted == [("/free", {"unload_models": True, "free_memory": True})]


def test_waiting_for_a_prompt_that_was_stopped_raises_interrupted(monkeypatch):
    from comfy_batch import Interrupted

    client = ComfyClient("http://127.0.0.1:1", timeout=5)
    _scripted_queue(monkeypatch, client, pending=["job-1"])
    client.interrupt("job-1")

    def no_socket(*args, **kwargs):
        raise OSError("no websocket")

    monkeypatch.setattr(client, "_open_socket", no_socket)

    with pytest.raises(Interrupted):
        client.await_prompt("job-1")


def _history_failing(monkeypatch, client, failures):
    """Make ``client.history`` raise Unreachable ``failures`` times, then answer."""
    from comfy_batch import Unreachable

    calls = []

    def history(prompt_id):
        calls.append(prompt_id)
        if len(calls) <= failures:
            raise Unreachable("ComfyUI stopped answering")
        return {"outputs": {"9": {}}}

    monkeypatch.setattr(client, "history", history)
    monkeypatch.setattr(client, "_await_once", lambda *args, **kwargs: True)
    monkeypatch.setattr("comfy_batch.client._POLL_INTERVAL_S", 0.01)
    return calls


def test_a_finished_prompt_is_not_lost_to_one_refused_request(monkeypatch):
    client = ComfyClient("http://127.0.0.1:1", timeout=5)
    calls = _history_failing(monkeypatch, client, failures=2)

    assert client.await_prompt("job-1") == {"outputs": {"9": {}}}
    assert len(calls) == 3


def test_a_finished_prompt_gives_up_when_comfyui_stays_silent(monkeypatch):
    from comfy_batch import Unreachable

    client = ComfyClient("http://127.0.0.1:1", timeout=5)
    _history_failing(monkeypatch, client, failures=10**6)
    monkeypatch.setattr("comfy_batch.client._UNREACHABLE_AFTER_S", 0.05)

    with pytest.raises(Unreachable):
        client.await_prompt("job-1")


def test_windows_out_of_sockets_is_said_as_that(monkeypatch):
    import urllib.error

    from comfy_batch import Unreachable

    client = ComfyClient("http://127.0.0.1:1", timeout=5)
    no_buffers = OSError(10055, "No buffer space available")

    def refused(*args, **kwargs):
        raise urllib.error.URLError(no_buffers)

    monkeypatch.setattr(client._opener, "open", refused)

    with pytest.raises(Unreachable, match="run out of sockets"):
        client.history("job-1")
    with pytest.raises(ComfyError, match="run out of sockets"):
        client.system_stats()


@pytest.mark.parametrize(
    ("reason", "words"),
    [
        (ConnectionRefusedError(10061, "No connection could be made"), "nothing answers there"),
        (socket.gaierror(11001, "getaddrinfo failed"), "the host name is not known"),
        (TimeoutError("timed out"), "did not answer in time"),
    ],
)
def test_a_failed_connection_is_said_in_words_not_the_os_error(monkeypatch, reason, words):
    import urllib.error

    client = ComfyClient("http://127.0.0.1:1")

    def fail(request, timeout):
        raise urllib.error.URLError(reason)

    monkeypatch.setattr(client._opener, "open", fail)
    with pytest.raises(ComfyError) as raised:
        client.system_stats(timeout=2)
    assert words in str(raised.value) and "10061" not in str(raised.value)
