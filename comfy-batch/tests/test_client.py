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
