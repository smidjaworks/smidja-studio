"""Whether ComfyUI answers: the page polls for it, and a render or a describe is refused at
once while it does not, instead of being put in line to fail."""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

from conftest import FakeComfyClient, get_json, post_json

from asset_workbench.services import comfy_service
from comfy_batch.client import ComfyClient


class Down(FakeComfyClient):
    down = True


def _prompts(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 2})
    post_json(workbench.base, "/prompts/save", {})


def test_health_says_comfyui_answers_with_its_host_and_version(workbench):
    health = get_json(workbench.base, "/comfy/health")

    assert health["ok"] is True and health["version"] == "0.3.99"
    assert health["host"].startswith("http") and isinstance(health["ms"], int)


def test_health_says_why_comfyui_does_not_answer(workbench):
    workbench.fakes.comfy = Down

    health = get_json(workbench.base, "/comfy/health")

    assert health["ok"] is False and "could not reach ComfyUI" in health["error"]["message"]


def test_an_answer_is_reused_for_a_few_seconds_unless_asked_again(workbench):
    asked = []

    class Counted(FakeComfyClient):
        def system_stats(self, timeout=None):
            asked.append(timeout)
            return super().system_stats(timeout)

    workbench.fakes.comfy = Counted
    get_json(workbench.base, "/comfy/health")
    get_json(workbench.base, "/comfy/health")
    assert len(asked) == 1 and asked[0] <= 5  # one short check, shared

    get_json(workbench.base, "/comfy/health?force=true")
    assert len(asked) == 2


def test_a_render_is_refused_at_once_and_nothing_is_put_in_line_while_comfyui_is_down(workbench):
    _prompts(workbench)
    workbench.fakes.comfy = Down

    status, data = post_json(
        workbench.base, "/renders", {"kind": "queue", "body": {"workflow": "flux.json"}}
    )
    assert status == 502 and "could not reach ComfyUI" in data["message"]

    status, data = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    assert status == 502 and "could not reach ComfyUI" in data["message"]

    assert get_json(workbench.base, "/renders")["entries"] == []


def test_offline_the_panels_still_open_without_asking_for_node_info(workbench):
    class DownHangs(Down):
        def object_info(self):
            raise AssertionError("node info was asked of a ComfyUI that is down")

    workbench.fakes.comfy = DownHangs
    listed = get_json(workbench.base, "/generate/workflows")["workflows"]

    assert get_json(workbench.base, "/generate/compat") == {
        "live": False,
        "missing": {},
        "values": {},
        "unset": {},
        "unchecked": [w["ref"] for w in listed],
    }
    assert get_json(workbench.base, "/generate/params?workflow=flux.json")["live"] is False


class SlowNodeInfo(BaseHTTPRequestHandler):
    """A ComfyUI that answers one request at a time and takes a while over /object_info, as the
    real one does: it builds the node info on its one event loop, seconds on a big install."""

    info_seconds = 1.0
    started = None  # a threading.Event, set as /object_info starts
    asked: list[str] = []

    def do_GET(self):
        self.asked.append(self.path)
        if self.path == "/object_info":
            self.started.set()
            time.sleep(self.info_seconds)
            body = FakeComfyClient().object_info()
        else:
            body = {"system": {"comfyui_version": "0.3.99"}, "devices": []}
        data = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


def test_comfyui_busy_sending_its_node_info_is_not_called_offline(workbench, monkeypatch):
    # The check waits less than the node info takes, as a real check does on a big install.
    monkeypatch.setattr(comfy_service, "HEALTH_TIMEOUT_S", 0.3)
    SlowNodeInfo.started = threading.Event()
    SlowNodeInfo.asked = []
    comfy = HTTPServer(("127.0.0.1", 0), SlowNodeInfo)  # one request at a time
    serving = threading.Thread(target=comfy.serve_forever, daemon=True)
    serving.start()
    try:
        workbench.fakes.comfy = lambda: ComfyClient(f"http://127.0.0.1:{comfy.server_port}")
        answers = {}

        def ask(path):
            answers[path] = get_json(workbench.base, path)

        params, knobs = "/generate/params?workflow=flux.json", "/generate/knobs?workflow=flux.json"
        opening = [threading.Thread(target=ask, args=(p,)) for p in (params, knobs)]
        opening[0].start()
        assert SlowNodeInfo.started.wait(5)
        opening[1].start()

        # The page's poll, asked again while ComfyUI is busy with the node info.
        assert get_json(workbench.base, "/comfy/health?force=true")["ok"] is True
        for thread in opening:
            thread.join(10)

        # Both panels got ComfyUI's real choices, from one ask.
        assert answers[params]["live"] is True
        assert answers[knobs]["live"] is True
        assert SlowNodeInfo.asked.count("/object_info") == 1
    finally:
        comfy.shutdown()
        comfy.server_close()
