"""ComfyUI going quiet at the edges of a wait: while a prompt is queued, while a finished prompt's
file is downloaded, and with a server error or an answer cut off mid-way while it is asked about.
None of these is a verdict on the prompt; each is ComfyUI not answering, forgiven as a wait is."""

import json
import urllib.error

import pytest
from test_client_waiting import no_socket
from test_workflow import txt2img

import comfy_batch.client as client_module
from comfy_batch import ComfyClient, ComfyError, Unreachable, run_batch

DOWN = urllib.error.URLError(ConnectionRefusedError(10061, "refused"))
PNG = b"\x89PNG\r\n\x1a\n"


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(client_module, "_POLL_INTERVAL_S", 0.0)
    monkeypatch.setattr(client_module, "_CHECK_EVERY_S", 0.0)


def _scripted(monkeypatch, *answers):
    """A client whose GETs are answered in turn by ``answers`` (bytes, or an exception to raise);
    the last answer stays."""
    client = ComfyClient("http://127.0.0.1:1")
    script = list(answers)
    client.script = script  # what is left of it: the last answer stays

    def get(path, query=None, *, timeout=None):
        answer = script[0] if len(script) == 1 else script.pop(0)
        if isinstance(answer, BaseException):
            raise answer
        return answer

    monkeypatch.setattr(client, "_get", get)
    return client


def _http_error(code):
    return urllib.error.HTTPError("http://127.0.0.1:1/x", code, "no", {}, None)  # type: ignore[arg-type]


# ---- downloading what a finished prompt made -----------------------------------------


def test_a_download_that_comfyui_drops_is_asked_again_and_the_file_kept(monkeypatch):
    monkeypatch.setattr(client_module, "_UNREACHABLE_AFTER_S", 60.0)
    client = _scripted(monkeypatch, DOWN, TimeoutError("read timed out"), PNG)

    assert client.fetch_image("out.png", "", "output") == PNG


def test_a_download_comfyui_never_comes_back_for_is_unreachable(monkeypatch):
    monkeypatch.setattr(client_module, "_UNREACHABLE_AFTER_S", 0.0)
    client = _scripted(monkeypatch, DOWN)

    with pytest.raises(Unreachable, match="stopped answering"):
        client.fetch_image("out.png", "", "output")


def test_a_download_comfyui_refuses_is_a_refusal_not_asked_again(monkeypatch):
    monkeypatch.setattr(client_module, "_UNREACHABLE_AFTER_S", 60.0)
    client = _scripted(monkeypatch, _http_error(404))

    with pytest.raises(ComfyError, match="could not serve") as raised:
        client.fetch_image("out.png", "", "output")
    assert not isinstance(raised.value, Unreachable)


# ---- asking about a prompt -----------------------------------------------------------


def test_a_server_error_while_asked_is_comfyui_not_answering(monkeypatch):
    monkeypatch.setattr(client_module, "_UNREACHABLE_AFTER_S", 0.0)
    client = _scripted(monkeypatch, _http_error(502))

    with pytest.raises(Unreachable, match="502"):
        client.history("job-1")


def test_an_answer_cut_off_mid_way_is_comfyui_not_answering(monkeypatch):
    client = _scripted(monkeypatch, b'{"job-1": {"outp')

    with pytest.raises(Unreachable, match="in part"):
        client.history("job-1")


def test_a_wait_rides_out_a_server_error_and_a_cut_off_answer(monkeypatch):
    monkeypatch.setattr(client_module, "_UNREACHABLE_AFTER_S", 60.0)
    done = json.dumps({"job-1": {"outputs": {"9": {}}, "status": {"completed": True}}}).encode()
    client = _scripted(monkeypatch, _http_error(500), b"{trunc", done)
    no_socket(monkeypatch)

    entry = client.await_prompt("job-1")

    assert entry == {"outputs": {"9": {}}, "status": {"completed": True}}
    assert client.script == [done]


# ---- queueing ------------------------------------------------------------------------


class _Opener:
    def __init__(self, error: BaseException) -> None:
        self.error = error

    def open(self, request, timeout=None):
        raise self.error


@pytest.mark.parametrize(
    "error",
    [TimeoutError("timed out"), ConnectionResetError(10054, "reset")],
    ids=["timeout", "reset"],
)
def test_queueing_that_comfyui_never_answers_is_unreachable_not_a_raw_error(error):
    client = ComfyClient("http://127.0.0.1:1")
    client._opener = _Opener(error)  # type: ignore[assignment]

    with pytest.raises(Unreachable, match="stopped answering"):
        client.queue({})


# ---- a batch's failures --------------------------------------------------------------


class _MadeButNotFetched:
    """ComfyUI that renders every prompt and then refuses the second one's file."""

    host = "http://fake"

    def __init__(self) -> None:
        self.n = 0

    def queue(self, graph):
        self.n += 1
        return f"job-{self.n}"

    def await_prompt(self, prompt_id, **_):
        return {"outputs": {"9": {"images": [{"filename": f"{prompt_id}.png", "type": "output"}]}}}

    def fetch_image(self, filename, subfolder, type):
        if filename == "job-2.png":
            raise ComfyError("ComfyUI could not serve job-2.png: 500 no")
        return PNG


def test_a_failure_after_comfyui_took_the_prompt_keeps_its_prompt_id(tmp_path):
    manifest = run_batch(
        graph=txt2img(),
        client=_MadeButNotFetched(),  # type: ignore[arg-type]
        prompts=["a", "b"],
        output_dir=tmp_path,
        continue_on_error=True,
    )

    assert [f["prompt_id"] for f in manifest["failures"]] == ["job-2"]
