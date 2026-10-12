import pytest
from conftest import PNG_1x1

from comfy_batch.client import ComfyClient, ComfyError, collect_outputs
from comfy_batch.workflow import auto_map
from test_workflow import txt2img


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
    import sys, types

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

    client._await_ws("job-1", None, None)


def test_the_socket_reports_steps_and_nodes_for_this_job_only(monkeypatch):
    import json as _json
    import sys, types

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

    client._await_ws("job-1", lambda v, m: steps.append((v, m)), nodes.append)

    assert steps == [(5, 20)]
    assert nodes == ["3"]


def test_collect_outputs_finds_clips_and_tracks_under_the_keys_comfyui_uses():
    entry = {"outputs": {
        "9": {"images": [{"filename": "still.png", "subfolder": "", "type": "output"}]},
        # Video Helper Suite reports its clip under "gifs", whatever the format.
        "12": {"gifs": [{"filename": "wan_00001.mp4", "subfolder": "video", "type": "output", "format": "video/h264-mp4"}]},
        # ComfyUI's own SaveVideo reports under "images", with the animated flag beside it.
        "13": {"images": [{"filename": "core_00001.webm", "subfolder": "", "type": "output"}], "animated": [True]},
        "14": {"audio": [{"filename": "ComfyUI_00001_.flac", "subfolder": "audio", "type": "output"}]},
        # A preview node that names the same file twice is listed once.
        "15": {"images": [{"filename": "still.png", "subfolder": "", "type": "output"}],
               "gifs": [{"filename": "still.png", "subfolder": "", "type": "output"}]},
    }}

    found = [(o["node_id"], o["filename"], o["media"]) for o in collect_outputs(entry)]

    assert found == [
        ("9", "still.png", "image"),
        ("12", "wan_00001.mp4", "video"),
        ("13", "core_00001.webm", "video"),
        ("14", "ComfyUI_00001_.flac", "audio"),
    ]
