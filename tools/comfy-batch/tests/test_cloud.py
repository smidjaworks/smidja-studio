"""Comfy Cloud, against a stand-in that speaks its dialect (``comfy_batch.cloud``): routes under
/api, a key in X-API-Key, a job's record in place of /history, and /view answered with a
redirect to a file store. Nothing here leaves this machine."""

import json
import re
import sys
import threading
import types
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

import pytest
from conftest import DEFAULT_OUTPUTS, PNG_1x1, write_inputs
from test_cli import TWO_FOXES, run_cli
from test_workflow import txt2img

from comfy_batch import ComfyClient, ComfyError, Interrupted, Refused, cloud, run_batch
from comfy_batch.client import Gone, collect_outputs

KEY = "the-stand-in-s-key"
JOB = "0b0e7f8c-5a55-4f0b-9c2f-3f1f0e5f6a11"


class Cloud:
    """What the stand-in was asked, and what it answers next."""

    def __init__(self) -> None:
        self.asked: list[dict] = []  # each request: method, path, key, body
        self.store_asked: list[dict] = []  # each request the file store got: path, headers
        # A job's status word on each ask of its record, the last one repeated.
        self.statuses = ["pending", "in_progress", "completed"]
        self.job: dict = {"outputs": DEFAULT_OUTPUTS}
        self.queue: dict = {"queue_running": [], "queue_pending": []}
        self.refuse_prompt: int | None = None  # a status POST /api/prompt answers instead
        self.known = True  # False: the job's record is a 404
        self.host = ""
        self.store = ""

    def paths(self) -> list[str]:
        return [f"{each['method']} {each['path']}" for each in self.asked]


def _answer(state: Cloud, method: str, path: str, raw: bytes) -> tuple[int, dict]:
    """What the stand-in answers a keyed request with: a status and a JSON body."""
    if (method, path) == ("POST", "/api/prompt"):
        if state.refuse_prompt:
            return state.refuse_prompt, {"error": "refused"}
        return 200, {"prompt_id": JOB, "number": 1, "node_errors": {}}
    if (method, path) == ("POST", "/api/upload/image"):
        name = re.search(rb'filename="([^"]+)"', raw).group(1).decode()
        return 200, {"name": name, "subfolder": "", "type": "input"}
    if (method, path) == ("GET", f"/api/jobs/{JOB}") and state.known:
        status = state.statuses.pop(0) if len(state.statuses) > 1 else state.statuses[0]
        return 200, {"id": JOB, "status": status, **state.job}
    fixed = {
        ("POST", "/api/interrupt"): {},
        ("POST", "/api/queue"): {},
        ("GET", "/api/queue"): state.queue,
        ("GET", "/api/user"): {"id": "someone"},
        ("GET", "/api/system_stats"): {"system": {"comfyui_version": "0.9.1"}, "devices": []},
        ("GET", "/api/object_info"): {"KSampler": {}},
    }
    if (method, path) in fixed:
        return 200, fixed[method, path]
    # /history and anything else only a ComfyUI of one's own has.
    return 404, {"code": "not_found", "message": path}


def _handler(state: Cloud):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, code: int, body: dict, location: str | None = None) -> None:
            raw = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            if location:
                self.send_header("Location", location)
            self.end_headers()
            self.wfile.write(raw)

        def _serve(self) -> None:
            raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            path = urlparse(self.path).path
            key = self.headers.get("X-API-Key")
            state.asked.append(
                {
                    "method": self.command,
                    "path": path,
                    "query": parse_qs(urlparse(self.path).query),
                    "key": key,
                    "body": raw,
                }
            )
            if path != "/api/system_stats" and key != KEY:
                self._send(401, {"code": "unauthorized", "message": "invalid or missing API key"})
            elif path == "/api/view":
                self._send(302, {}, location=f"{state.store}/signed/fox.png?sig=1")
            else:
                self._send(*_answer(state, self.command, path, raw))

        do_GET = _serve
        do_POST = _serve

        def log_message(self, *args):
            pass

    return Handler


def _store_handler(state: Cloud):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            state.store_asked.append({"path": self.path, "headers": dict(self.headers.items())})
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(PNG_1x1)))
            self.end_headers()
            self.wfile.write(PNG_1x1)

        def log_message(self, *args):
            pass

    return Handler


@pytest.fixture
def cloud_server():
    state = Cloud()
    servers = [
        HTTPServer(("127.0.0.1", 0), _handler(state)),
        HTTPServer(("127.0.0.1", 0), _store_handler(state)),
    ]
    for server in servers:
        threading.Thread(target=server.serve_forever, daemon=True).start()
    state.host, state.store = (f"http://127.0.0.1:{server.server_address[1]}" for server in servers)
    yield state
    for server in servers:
        server.shutdown()


def _client(state: Cloud, key: str | None = KEY) -> ComfyClient:
    client = ComfyClient(state.host, timeout=15, api_key=key, cloud=True)
    client._poll_every = 0.05  # the cloud is asked every 2 s; the stand-in does not mind
    return client


def test_comfy_cloud_is_told_by_its_address():
    assert ComfyClient("https://cloud.comfy.org").cloud
    assert ComfyClient("https://cloud.comfy.org/").cloud
    assert not ComfyClient("http://127.0.0.1:8188").cloud
    assert not ComfyClient("https://comfy.example.org", api_key=KEY).cloud
    assert ComfyClient("https://cloud.comfy.org")._poll_every == 2.0  # asked gently
    assert ComfyClient("http://127.0.0.1:8188")._poll_every == 0.5  # as before


def test_every_request_carries_the_key_and_sits_under_api(cloud_server):
    client = _client(cloud_server)

    client.system_stats(timeout=5)
    client.object_info()
    client.upload_image(PNG_1x1, "fox.png")
    prompt_id = client.queue(txt2img())
    client.await_prompt(prompt_id)
    client.fetch_image("fox.png", "", "output")

    # All but the socket, which the stand-in does not speak (the wait polls instead).
    assert {each["path"] for each in cloud_server.asked if each["path"][:5] != "/api/"} == {"/ws"}
    assert {each["key"] for each in cloud_server.asked} == {KEY}


def test_a_workflow_is_submitted_with_the_key_where_partner_nodes_read_it(cloud_server):
    graph = txt2img()

    assert _client(cloud_server).queue(graph) == JOB

    sent = json.loads(next(e["body"] for e in cloud_server.asked if e["path"] == "/api/prompt"))
    assert sent == {"prompt": graph, "extra_data": {"api_key_comfy_org": KEY}}


def test_a_wait_reads_the_job_s_record_not_a_history(cloud_server):
    client = _client(cloud_server)

    entry = client.await_prompt(JOB)  # the stand-in speaks no websocket: the wait polls

    assert [out["filename"] for out in collect_outputs(entry)] == ["ComfyUI_00001_.png"]
    assert f"GET /api/jobs/{JOB}" in cloud_server.paths()
    assert not any("history" in path for path in cloud_server.paths())


def test_an_output_is_fetched_from_the_file_store_without_the_key(cloud_server):
    data = _client(cloud_server).fetch_image("fox.png", "tests", "output")

    assert data == PNG_1x1
    asked = next(each for each in cloud_server.asked if each["path"] == "/api/view")
    assert asked["query"] == {"filename": ["fox.png"], "subfolder": ["tests"], "type": ["output"]}
    (stored,) = cloud_server.store_asked
    assert stored["path"] == "/signed/fox.png?sig=1"
    assert KEY not in json.dumps(stored)


def test_a_refused_key_is_said_as_that(cloud_server):
    client = _client(cloud_server, key="wrong")

    for ask in (
        lambda: client.system_stats(timeout=5),
        lambda: client.queue(txt2img()),
        lambda: client.upload_image(PNG_1x1, "fox.png"),
        lambda: client.fetch_image("fox.png", "", "output"),
        lambda: client.await_prompt(JOB),
        client.object_info,
    ):
        with pytest.raises(Refused, match=r"^Comfy Cloud refused the API key$") as refused:
            ask()
        assert refused.value.keyed


def test_no_key_where_one_is_asked_for_is_said_as_that(cloud_server):
    with pytest.raises(Refused, match=r"^Comfy Cloud asks for an API key$") as refused:
        _client(cloud_server, key=None).system_stats(timeout=5)
    assert not refused.value.keyed


def test_the_health_check_tries_the_key_since_the_stats_answer_anybody(cloud_server):
    stats = _client(cloud_server).system_stats(timeout=5)

    assert stats["system"]["comfyui_version"] == "0.9.1"
    assert cloud_server.paths() == ["GET /api/user", "GET /api/system_stats"]


@pytest.mark.parametrize(
    ("status", "said"),
    [(402, "no credits left"), (429, "no active subscription")],
)
def test_its_own_refusals_are_said_in_words(cloud_server, status, said):
    cloud_server.refuse_prompt = status
    with pytest.raises(ComfyError, match=f"Comfy Cloud .*{said}") as refused:
        _client(cloud_server).queue(txt2img())
    assert not isinstance(refused.value, Refused)


def test_a_failed_job_says_why(cloud_server):
    cloud_server.statuses = ["failed"]
    cloud_server.job = {"execution_error": {"exception_message": "Out of memory\n"}}
    with pytest.raises(ComfyError, match=f"generation failed for {JOB}: Out of memory$"):
        _client(cloud_server).await_prompt(JOB)


def test_a_cancelled_job_is_stopped_not_failed(cloud_server):
    cloud_server.statuses = ["cancelled"]
    with pytest.raises(Interrupted):
        _client(cloud_server).await_prompt(JOB)


def test_a_job_the_cloud_does_not_know_is_gone(cloud_server):
    cloud_server.known = False
    with pytest.raises(Gone):
        _client(cloud_server).await_prompt(JOB)


def test_a_job_being_prepared_is_waited_for_though_no_queue_lists_it(cloud_server):
    cloud_server.statuses = ["waiting_to_dispatch", "preparing", "executing", "success"]

    entry = _client(cloud_server).await_prompt(JOB)

    assert collect_outputs(entry)
    assert "GET /api/queue" not in cloud_server.paths()


def test_stopping_a_running_job_posts_interrupt_with_no_body(cloud_server):
    cloud_server.queue = {"queue_running": [[1, JOB, {}, [], {}]], "queue_pending": []}

    assert _client(cloud_server).interrupt(JOB) == "running"

    asked = next(each for each in cloud_server.asked if each["path"] == "/api/interrupt")
    assert asked["method"] == "POST"
    assert asked["body"] == b""


def test_stopping_a_pending_job_deletes_it_from_the_queue(cloud_server):
    cloud_server.queue = {"queue_running": [], "queue_pending": [[1, JOB, {}, [], {}]]}

    assert _client(cloud_server).interrupt(JOB) == "pending"

    asked = next(each for each in cloud_server.asked if each["method"] == "POST")
    assert (asked["path"], json.loads(asked["body"])) == ("/api/queue", {"delete": [JOB]})


class _Socket:
    def __init__(self, messages: list[dict]) -> None:
        self._messages = [json.dumps(message) for message in messages]

    def recv(self) -> str:
        return self._messages.pop(0)

    def close(self) -> None:
        pass


def _sockets(monkeypatch, messages: list[dict]) -> list[tuple]:
    """Stand in for websocket-client; answers the calls that opened a socket."""
    opened: list[tuple] = []

    def create_connection(url, **options):
        opened.append((url, options))
        return _Socket(messages)

    monkeypatch.setitem(
        sys.modules, "websocket", types.SimpleNamespace(create_connection=create_connection)
    )
    return opened


def test_the_socket_takes_the_key_in_its_address_and_ends_on_execution_success(
    cloud_server, monkeypatch
):
    steps: list[tuple] = []
    opened = _sockets(
        monkeypatch,
        [
            {"type": "progress", "data": {"prompt_id": JOB, "value": 2, "max": 4}},
            {"type": "execution_success", "data": {"prompt_id": "somebody-else"}},
            {"type": "execution_success", "data": {"prompt_id": JOB}},
        ],
    )
    client = _client(cloud_server)

    entry = client.await_prompt(JOB, on_progress=lambda done, total: steps.append((done, total)))

    ((url, _),) = opened
    assert url.startswith(f"ws://{cloud_server.host.split('://')[1]}/ws?clientId=")
    assert url.endswith(f"&token={KEY}")
    assert steps == [(2, 4)]
    # The record said "pending" when the socket opened and after the message: asked until done.
    assert collect_outputs(entry)


def test_a_host_of_one_s_own_with_a_key_gets_the_header_and_nothing_else_changes(
    comfy_server, monkeypatch
):
    opened = _sockets(
        monkeypatch, [{"type": "executing", "data": {"node": None, "prompt_id": "job-1"}}]
    )
    client = ComfyClient(comfy_server(), timeout=15, api_key=KEY)

    client.system_stats(timeout=5)
    client.queue(txt2img())
    client.await_prompt("job-1")
    client.fetch_image("ComfyUI_00001_.png", "", "output")

    assert {each["key"] for each in comfy_server.asked} == {KEY}
    assert not any(each["path"].startswith("/api") for each in comfy_server.asked)
    ((url, options),) = opened
    assert "token" not in url
    assert options["header"] == [f"X-API-Key: {KEY}"]


def test_without_a_key_nothing_is_sent_that_was_not_sent_before(comfy_server, monkeypatch):
    opened = _sockets(
        monkeypatch, [{"type": "executing", "data": {"node": None, "prompt_id": "job-1"}}]
    )
    client = ComfyClient(comfy_server(), timeout=15)

    client.queue(txt2img())
    client.await_prompt("job-1")

    assert {each["key"] for each in comfy_server.asked} == {None}
    ((_, options),) = opened
    assert "header" not in options


def test_the_key_is_in_no_manifest_and_no_message(cloud_server, tmp_path):
    client = _client(cloud_server)

    manifest = run_batch(
        graph=txt2img(), prompts=["a red fox"], client=client, output_dir=tmp_path / "renders"
    )

    assert manifest["count"] == 1
    written = (tmp_path / "renders" / "manifest.json").read_text(encoding="utf-8")
    assert KEY not in written
    assert KEY not in json.dumps(manifest)
    assert KEY not in repr(client)
    assert KEY not in repr(vars(client).keys())


def test_a_job_s_record_reads_as_a_history_entry():
    assert cloud.history_entry({}) == {}
    assert cloud.history_entry(None) == {}
    flying = cloud.history_entry({"id": JOB, "status": "in_progress"})
    assert flying["outputs"] == {}
    assert not flying["status"]["completed"]
    done = cloud.history_entry({"status": "completed", "outputs": DEFAULT_OUTPUTS})
    assert done["outputs"] == DEFAULT_OUTPUTS
    assert done["status"]["completed"]
    assert cloud.history_entry({"status": "error", "error_message": "no GPU"})["status"] == {
        "status_str": "error",
        "completed": False,
        "reason": "no GPU",
    }


@pytest.mark.parametrize("how", ["flag", "environment"])
def test_cli_sends_the_key_and_never_says_it(comfy_server, tmp_path, monkeypatch, how):
    workflow, prompts = write_inputs(tmp_path, txt2img(), TWO_FOXES)
    out = tmp_path / "renders"
    args = [prompts, "--workflow", workflow, "--host", comfy_server(), "-o", out]
    if how == "flag":
        monkeypatch.delenv("COMFY_API_KEY", raising=False)
        args += ["--api-key", KEY]
    else:
        monkeypatch.setenv("COMFY_API_KEY", KEY)

    result = run_cli(*args)

    assert result.returncode == 0, result.stderr
    assert {each["key"] for each in comfy_server.asked} == {KEY}
    assert KEY not in result.stdout + result.stderr
    assert KEY not in (out / "manifest.json").read_text(encoding="utf-8")


def test_cli_says_a_refused_key_and_exits_1(tmp_path, monkeypatch, capsys):
    from comfy_batch import cli

    workflow, prompts = write_inputs(tmp_path, txt2img(), TWO_FOXES)

    def refuse(**_):
        raise Refused("Comfy Cloud refused the API key", keyed=True)

    monkeypatch.setattr(cli, "run_batch", refuse)
    code = cli.main(
        [str(prompts), "--workflow", str(workflow), "--api-key", KEY, "-o", str(tmp_path / "out")]
    )

    assert code == 1
    assert capsys.readouterr().err.strip() == "error: Comfy Cloud refused the API key"
