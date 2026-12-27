"""Bring the real app up on a picked port with fake LLM and ComfyUI clients,
so the whole stack is exercised over HTTP without any network or real backend."""

import os

# One native thread per worker, set before numpy loads: OpenBLAS and OpenMP otherwise open a
# thread per logical CPU in every xdist worker (and Chrome inherits the same), which spikes the
# whole machine to 100%. AW_TEST_THREADS=4 gives each worker more; a variable already set wins.
for _pool in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
):
    os.environ.setdefault(_pool, os.environ.get("AW_TEST_THREADS", "1"))

import base64
import http.client
import io
import json
import re
import shutil
import threading
import time
import urllib.error
import urllib.request
from contextlib import asynccontextmanager, contextmanager
from functools import cache
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image, ImageDraw
from pydantic_ai.messages import (
    ModelRequest,
    ModelResponse,
    SystemPromptPart,
    TextPart,
    ToolCallPart,
    UserPromptPart,
)
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.usage import RequestUsage

from asset_workbench import forges, model_prompts, platforms, settings
from asset_workbench import server as app_server
from asset_workbench.features.core.editors import EditorService
from asset_workbench.keystore import InMemoryKeyStore
from asset_workbench.server import studio_server
from asset_workbench.services import model_service
from asset_workbench.studio import Studio
from asset_workbench.ui.pagebuild import ensure_built
from asset_workbench.web import app as web_app
from comfy_batch.client import ComfyError
from prompt_forge import Reply
from sprite_workbench.refusals import Refusal
from workbench_llm import StaticModels

# Where the app and the sample files live, so a test's folder depth never matters.
SRC = Path(__file__).resolve().parents[1] / "src" / "asset_workbench"
SAMPLES = Path(__file__).resolve().parents[3] / "samples"


def pytest_collection_modifyitems(items):
    """Everything under tests/e2e/ is an e2e test, so `-m "not e2e"` skips the
    browser without naming the folder. The folder under tests/ (or under
    tests/e2e/) is the test's area and becomes a marker of the same name, so
    `-m frames` runs the unit and the browser tests of one area. tests/atlas/ is no area: it
    captures the design atlas, and only runs with AW_ATLAS_OUT naming where to."""
    no_atlas = pytest.mark.skip(reason="the design atlas runs only with AW_ATLAS_OUT set")
    for item in items:
        parts = item.path.relative_to(Path(__file__).parent).parts
        if parts[0] == "atlas" and not os.environ.get("AW_ATLAS_OUT"):
            item.add_marker(no_atlas)
        if parts[0] == "e2e":
            item.add_marker(pytest.mark.e2e)
            parts = parts[1:]
        if len(parts) > 1:
            item.add_marker(getattr(pytest.mark, parts[0]))


def pytest_configure(config):
    """Compile the page's .ts/.tsx modules once, before any worker starts a server (each would
    otherwise find them stale and compile at once; ui/pagebuild.py).

    Run below normal priority (each xdist worker too, and the Chrome it starts), so a test
    run takes the cores the desktop and other work leave rather than the desktop's.
    AW_TEST_PRIORITY=normal keeps the usual priority."""
    if not hasattr(config, "workerinput"):
        ensure_built()
    if os.environ.get("AW_TEST_PRIORITY", "").lower() == "normal":
        return
    if os.name == "nt":
        import ctypes

        below_normal = 0x4000
        kernel32 = ctypes.windll.kernel32
        kernel32.SetPriorityClass(kernel32.GetCurrentProcess(), below_normal)
    elif not hasattr(config, "workerinput"):  # niceness adds up; the workers inherit it
        os.nice(5)


@pytest.fixture(scope="session")
def _migrated_files(tmp_path_factory):
    """A catalog and an audit file brought to the newest revision once per worker, to copy."""
    from asset_workbench.audit import store
    from asset_workbench.catalog.db import open_engine, upgrade

    folder = tmp_path_factory.mktemp("migrated")
    files = {"catalog": folder / "catalog.sqlite3", "audit": folder / "audit.sqlite3"}
    engines = [open_engine(files["catalog"]), store.open_engine(files["audit"])]
    upgrade(engines[0], files["catalog"])
    store.upgrade(engines[1])
    for engine in engines:
        with engine.begin() as connection:  # into the file itself, out of the -wal beside it
            connection.exec_driver_sql("PRAGMA wal_checkpoint(TRUNCATE)")
        engine.dispose()
    return files


@pytest.fixture(autouse=True)
def _copy_migrated_files(_migrated_files, monkeypatch):
    """A new catalog or audit file starts as a copy of one already migrated: running every
    migration again cost a tenth of a second of CPU in most tests. A file that is already
    there (an old one to bring forward, one newer than the app) still goes through Alembic."""
    from asset_workbench.audit import store
    from asset_workbench.services import catalog_database

    def copying(kind, real):
        def upgrade(engine, *rest):
            target = Path(engine.url.database)
            if target.is_file() and target.stat().st_size:
                return real(engine, *rest)
            shutil.copyfile(_migrated_files[kind], target)

        return upgrade

    monkeypatch.setattr(catalog_database, "upgrade", copying("catalog", catalog_database.upgrade))
    monkeypatch.setattr(store, "upgrade", copying("audit", store.upgrade))


@pytest.fixture(autouse=True)
def _no_real_workbench_home(tmp_path, monkeypatch):
    """Point the workbench's home at the test's own folder, for every test.

    A render or a keep records its history there, and a test that drives a stage
    without a server must not write into the machine's.
    """
    monkeypatch.setenv("ASSET_WORKBENCH_HOME", str(tmp_path / "workbench-home"))
    yield
    # A studio's activity log opens the home's catalog; Windows will not delete it while open.
    from asset_workbench.services.catalog_database import close_shared

    close_shared()


def wav_bytes(seconds=0.1, rate=8000):
    """A real, short mono WAV of silence: a sound the library takes, since its reader reads it."""
    import io
    import wave

    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(bytes(2 * int(seconds * rate)))
    return buffer.getvalue()


PNG_1x1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def png(w=12, h=8, colour=(200, 80, 40), mode="RGB") -> bytes:
    """A solid picture's PNG bytes, `w` by `h`."""
    out = io.BytesIO()
    Image.new(mode, (w, h), colour).save(out, "PNG")
    return out.getvalue()


def upload(name, data) -> dict[str, str]:
    """A file as a body carries it: its name and its bytes in base64."""
    return {"name": name, "data": base64.b64encode(data).decode()}


# ---- waiting -----------------------------------------------------------------------------------


def until(check, seconds=5.0, every=0.05):
    """``check()``'s first truthy answer, asked every ``every`` seconds; fails after ``seconds``
    rather than hang."""
    end = time.monotonic() + seconds
    while True:
        if found := check():
            return found
        if time.monotonic() > end:
            raise AssertionError(f"timed out after {seconds}s waiting for {check}")
        time.sleep(every)


def refused(code, call, *args, **kwargs) -> Refusal:
    """Call ``call``, which must say no with ``code``; the Refusal, for its params and errors."""
    with pytest.raises(Refusal) as caught:
        call(*args, **kwargs)
    assert caught.value.code == code, caught.value.message
    return caught.value


CANNED_VARIATIONS = json.dumps(
    {
        "variations": [
            {"label": f"V{i}", "prompt": f"a sprite variation {i}", "axes": ["size and age"]}
            for i in range(1, 9)
        ]
    }
)

# A minimal API-format txt2img workflow, for the generate stage.
WORKFLOW = {
    "4": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "x.safetensors"}},
    "5": {
        "class_type": "EmptyLatentImage",
        "inputs": {"width": 512, "height": 512, "batch_size": 1},
    },
    "6": {"class_type": "CLIPTextEncode", "inputs": {"text": "placeholder", "clip": ["4", 1]}},
    "7": {"class_type": "CLIPTextEncode", "inputs": {"text": "bad", "clip": ["4", 1]}},
    "3": {
        "class_type": "KSampler",
        "inputs": {
            "seed": 0,
            "steps": 20,
            "cfg": 7.0,
            "sampler_name": "euler",
            "scheduler": "normal",
            "denoise": 1.0,
            "model": ["4", 0],
            "positive": ["6", 0],
            "negative": ["7", 0],
            "latent_image": ["5", 0],
        },
    },
    "8": {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["4", 2]}},
    "9": {"class_type": "SaveImage", "inputs": {"filename_prefix": "ComfyUI", "images": ["8", 0]}},
}


# A test's fakes are asked only what the test asks (a test of the start turns it on again).
web_app.CHECKS_AT_START = False


class FakeCompleter:
    """The writer's model for every call outside the chat, as prompt-forge's client is called
    (``complete(messages)``, ``stream(messages)``, OpenAI's ``{role, content}`` messages); the
    server is handed it as a PydanticAI model by :func:`as_model`."""

    # The tokens each reply says it took; the audit trail counts them.
    usage = {"prompt_tokens": 120, "completion_tokens": 340}

    def complete(self, messages):
        return CANNED_VARIATIONS


def as_model(completer) -> FunctionModel:
    """A fake completer as the PydanticAI model the app's ``Completer`` calls: handed the
    OpenAI-style messages it always was, each reply said to have taken its ``usage``."""
    return _FakeModel(completer)


class _FakeModel(FunctionModel):
    """A FunctionModel whose streamed replies, too, took the fake's ``usage`` (FunctionModel would
    estimate it). A fake that cannot stream answers a stream in one piece; a piece is read off
    the app's loop, so a fake that holds a piece (``on_chunk``) holds only its own request."""

    def __init__(self, completer) -> None:
        self.completer = completer
        super().__init__(self._answer, stream_function=self._stream)

    def _took(self) -> RequestUsage:
        took = getattr(self.completer, "usage", None) or {}
        return RequestUsage(
            input_tokens=took.get("prompt_tokens", 0),
            output_tokens=took.get("completion_tokens", 0),
        )

    def _answer(self, messages, _info: AgentInfo) -> ModelResponse:
        text = self.completer.complete(as_dicts(messages))
        return ModelResponse(parts=[TextPart(text)], usage=self._took())

    async def _stream(self, messages, _info: AgentInfo):
        import asyncio

        if not hasattr(self.completer, "stream"):
            yield await asyncio.to_thread(self.completer.complete, as_dicts(messages))
            return
        pieces = await asyncio.to_thread(self.completer.stream, as_dicts(messages))
        end = object()
        while (piece := await asyncio.to_thread(next, pieces, end)) is not end:
            yield piece

    @asynccontextmanager
    async def request_stream(self, *args, **kwargs):
        async with super().request_stream(*args, **kwargs) as streamed:
            yield streamed
            streamed._usage = self._took()


def awaited(work):
    """A coroutine run to its end from a test, on a thread of its own: Playwright's sync API
    leaves a loop running on the main thread when browser tests share the process."""
    import asyncio
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(1) as pool:
        return pool.submit(asyncio.run, work).result()


def as_dicts(messages) -> list[dict]:
    """PydanticAI's messages back as OpenAI's ``{role, content}``."""
    out = []
    for message in messages:
        for part in message.parts:
            if isinstance(part, SystemPromptPart):
                out.append({"role": "system", "content": part.content})
            elif isinstance(part, UserPromptPart):
                out.append({"role": "user", "content": part.content})
            elif isinstance(part, TextPart):
                out.append({"role": "assistant", "content": part.content})
    return out


def faked(fakes):
    """The server's model builder in the tests: the chat's scripted model for the board chat,
    the fake completer (``fakes.llm``) for every other use."""
    scripted = ("board.chat", "recipes.plan")
    return lambda s: fakes.chat() if s.get("llm_use") in scripted else as_model(fakes.llm())


class ScriptedModel(FunctionModel):
    """The board chat's model (a PydanticAI one): answers each request with the next scripted
    ``prompt_forge.Reply`` (its words and calls; a call whose ``args`` is None sends its ``raw``),
    and keeps what it was sent, offered and told to do."""

    def __init__(self, *replies, on_ask=None):
        super().__init__(self._answer)
        self.replies = list(replies)
        self.on_ask = on_ask
        self.sent: list[list] = []
        self.offered: list[list[str]] = []
        self.instructions: list[str] = []

    def _answer(self, messages, info: AgentInfo) -> ModelResponse:
        self.sent.append(list(messages))
        self.offered.append([tool.name for tool in info.function_tools])
        self.instructions.append(info.instructions or "")
        if self.on_ask:
            self.on_ask(len(self.sent))
        return self.reply(self.replies.pop(0) if self.replies else Reply("done."))

    @staticmethod
    def reply(reply) -> ModelResponse:
        parts: list = [TextPart(reply.text)] if reply.text else []
        for call in reply.calls:
            args = call.raw if call.args is None else call.args
            parts.append(ToolCallPart(call.name, args, call.id))
        return ModelResponse(parts=parts)

    def line(self, asked: int = 0) -> str:
        """The person's side of request ``asked``: its last request's words."""
        last = [m for m in self.sent[asked] if isinstance(m, ModelRequest)][-1]
        return "\n\n".join(
            p.content
            for p in last.parts
            if p.part_kind == "user-prompt" and isinstance(p.content, str)
        )

    def told(self, call_id: str) -> str:
        """What the model was told of a call, in the requests after it."""
        for messages in self.sent:
            for message in messages:
                for part in message.parts:
                    if getattr(part, "tool_call_id", None) != call_id:
                        continue
                    if part.part_kind == "tool-return":
                        return part.model_response_str()
                    if part.part_kind == "retry-prompt":
                        return part.model_response()
        raise AssertionError(f"the model was never told of {call_id}")


class StreamingCompleter(FakeCompleter):
    """Writes the canned reply out in pieces; ``on_chunk`` runs after each."""

    def __init__(self, on_chunk=None, fail_after=None, piece=40):
        self.on_chunk = on_chunk
        self.fail_after = fail_after
        self.piece = piece

    def stream(self, messages):
        text = CANNED_VARIATIONS
        pieces = [text[i : i + self.piece] for i in range(0, len(text), self.piece)]

        def deltas():
            for n, chunk in enumerate(pieces):
                if self.fail_after is not None and n >= self.fail_after:
                    raise ConnectionError("the connection was closed")
                yield chunk
                if self.on_chunk:
                    self.on_chunk(n)

        return deltas()


class FakeComfyClient:
    """Renders one image per queue; ``fail`` lists the queues (1-based) that error,
    and ``on_wait`` runs mid-generation so a test can look at the board then."""

    host = "http://fake:8188"
    # What a Generate Text workflow answers with, as PreviewAny reports it.
    answer = "subject: a fox girl with orange hair\nstyle: 16-bit pixel art\npalette: warm oranges on teal"

    def __init__(self, fail=(), on_wait=None):
        self.fail = set(fail)
        self.on_wait = on_wait
        self.queued = 0
        self.uploads = []
        self.graphs = []
        # The prompt ids ComfyUI was told to interrupt, as ComfyClient.interrupt does it.
        self.interrupted = []

    def interrupt(self, prompt_id):
        self.interrupted.append(prompt_id)
        return "running"

    def upload_image(self, data, filename):
        self.uploads.append((filename, data))
        return filename

    def queue(self, graph):
        self.queued += 1
        self.graphs.append(graph)
        return f"job-{self.queued}"

    def await_prompt(self, prompt_id, on_progress=None, on_node=None, on_reach=None):
        if on_node:
            on_node("3")
        if on_progress:
            on_progress(7, 20)
        if self.on_wait:
            self.on_wait(self.queued)
        if prompt_id in self.interrupted:
            from comfy_batch import Interrupted

            raise Interrupted(f"{prompt_id} was stopped")
        if self.queued in self.fail:
            raise ComfyError("generation failed: CUDA out of memory")
        # A graph that saves pictures answers them, whatever writes its prompt on the way.
        classes = [str(node.get("class_type")) for node in self.graphs[-1].values()]
        if "TextGenerate" in classes and not any(name.startswith("Save") for name in classes):
            return {"outputs": {"7": {"text": [self.answer]}}}
        return {
            "outputs": {
                "9": {"images": [{"filename": "ComfyUI_1.png", "subfolder": "", "type": "output"}]}
            }
        }

    def fetch_image(self, filename, subfolder, type):
        return PNG_1x1

    # True plays a ComfyUI that is not running: the health check fails as the real one would.
    down = False

    def system_stats(self, timeout=None):
        if self.down:
            raise ComfyError(f"could not reach ComfyUI at {self.host}: connection refused")
        return {"system": {"comfyui_version": "0.3.99"}, "devices": []}

    def object_info(self):
        return {
            "KSampler": {
                "input": {
                    "required": {
                        "seed": ["INT", {}],
                        "steps": ["INT", {}],
                        "cfg": ["FLOAT", {}],
                        "sampler_name": [["euler", "dpmpp_2m"], {}],
                        "scheduler": [["normal", "karras"], {}],
                        "denoise": ["FLOAT", {}],
                    }
                }
            }
        }


# ---- clips and tracks ------------------------------------------------------


def write_clip(path, colour=(200, 40, 40), frames=3, size=(64, 48), codec="libx264"):
    """A tiny real video, every frame one colour, encoded on the fly."""
    import av
    from PIL import Image

    with av.open(str(path), "w") as container:
        stream = container.add_stream(codec, rate=8)
        stream.width, stream.height = size
        stream.pix_fmt = "yuv420p"
        for _ in range(frames):
            for packet in stream.encode(av.VideoFrame.from_image(Image.new("RGB", size, colour))):
                container.mux(packet)
        for packet in stream.encode():
            container.mux(packet)
    return Path(path)


@cache
def long_clip(pictures: tuple[Path, ...] = ()) -> bytes:
    """A real video as long as a rendered one, 124 frames at 24 fps, 640x640: a disc crossing a
    white page, or the ``pictures`` files in turn, each held for six frames."""
    import av

    opened = [Image.open(path).convert("RGB").resize((640, 640)) for path in pictures]
    out = io.BytesIO()
    with av.open(out, "w", format="mp4") as container:
        stream = container.add_stream("libx264", rate=24)
        stream.width = stream.height = 640
        stream.pix_fmt = "yuv420p"
        for n in range(124):
            if opened:
                shown = opened[n // 6 % len(opened)]
            else:
                shown = Image.new("RGB", (640, 640), "white")
                ImageDraw.Draw(shown).ellipse((4 * n, 240, 4 * n + 144, 384), fill="#c82828")
            container.mux(stream.encode(av.VideoFrame.from_image(shown)))
        container.mux(stream.encode())
    return out.getvalue()


def write_track(path, seconds=0.5, rate=8000):
    """A tiny real WAV: a tone that swells, so its waveform is not flat."""
    import math
    import struct
    import wave

    count = int(seconds * rate)
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(
            b"".join(
                struct.pack("<h", int(12000 * math.sin(2 * math.pi * 440 * i / rate) * i / count))
                for i in range(count)
            )
        )
    return Path(path)


class MediaComfyClient(FakeComfyClient):
    """Renders a video clip (VHS_VideoCombine, reported under "gifs") or an audio track
    (SaveAudio, under "audio") instead of a picture."""

    media = "video"
    _bytes: dict = {}

    def await_prompt(self, prompt_id, on_progress=None, on_node=None, on_reach=None):
        super().await_prompt(prompt_id, on_progress=on_progress, on_node=on_node)
        if self.media == "video":
            return {
                "outputs": {
                    "12": {
                        "gifs": [{"filename": "wan_00001.mp4", "subfolder": "", "type": "output"}]
                    }
                }
            }
        return {
            "outputs": {
                "14": {
                    "audio": [
                        {"filename": "ComfyUI_00001_.wav", "subfolder": "audio", "type": "output"}
                    ]
                }
            }
        }

    def fetch_image(self, filename, subfolder, type):
        import tempfile

        if self.media not in MediaComfyClient._bytes:
            with tempfile.TemporaryDirectory() as folder:
                made = (
                    write_clip(Path(folder) / "c.mp4")
                    if self.media == "video"
                    else write_track(Path(folder) / "t.wav", seconds=6)
                )
                MediaComfyClient._bytes[self.media] = made.read_bytes()
        return MediaComfyClient._bytes[self.media]


class TrackComfyClient(MediaComfyClient):
    media = "audio"


# ---- HTTP helpers ----------------------------------------------------------


class _ClientClosesConnection(http.client.HTTPConnection):
    """A request without urllib's ``Connection: close``, so the client closes once it has read.

    Asked to close, the server closes the moment it has written. On a machine whose antivirus
    filters HTTP on loopback (Avast's and AVG's web shield, here), a server's close right after
    an answer over 64 KB loses its tail one time in twenty or so: the client reads 65,280 bytes
    of the body and then hangs, or is reset. That was the "connection reset" on the big answers
    (the build stylesheet, openapi.json). A blocking socket server shows it too; asyncio and
    uvicorn have no part in it. A browser keeps the connection and closes it itself, and so do
    the tests now: urllib closes the socket when the response is closed.
    """

    def request(self, method, url, body=None, headers=None, **kwargs):
        headers = {k: v for k, v in (headers or {}).items() if k.lower() != "connection"}
        super().request(method, url, body, headers, **kwargs)


class _ClientClosesHandler(urllib.request.HTTPHandler):
    def http_open(self, req):
        return self.do_open(_ClientClosesConnection, req)


# Every urlopen in the tests, the helpers below and the ones a test makes itself.
urllib.request.install_opener(urllib.request.build_opener(_ClientClosesHandler))


def url_of(base, path):
    """``base + path``, except that an address the server wrote under a game's prefix
    (``/games/<id>/…``, ADR 0009) is asked of the server's root, not under ``base``'s prefix again."""
    if path.startswith("/games/") and "/games/" in base:
        return base[: base.index("/games/")] + path
    return base + path


def open_url(url):
    """``urlopen``, except that an error answer lets go of its connection before it is raised.

    urllib's ``HTTPError`` holds the response, and with it the socket, until it is collected;
    the one raised here carries the body read into memory instead, so ``.read()`` still works.
    """
    try:
        return urllib.request.urlopen(url)
    except urllib.error.HTTPError as error:
        with error:
            body = error.read()
        raise urllib.error.HTTPError(
            error.url, error.code, error.msg, error.headers, io.BytesIO(body)
        ) from None


def get_json(base, path):
    with open_url(url_of(base, path)) as response:
        return json.loads(response.read())


def get_answer(base, path):
    """(status, body) of a GET, a refusal's body too (``get_json`` raises on one)."""
    try:
        return 200, get_json(base, path)
    except urllib.error.HTTPError as refused:
        return refused.code, json.loads(refused.read())


def get_bytes(base, path):
    with open_url(url_of(base, path)) as response:
        return response.read(), response.headers.get("Content-Type")


def post_json(base, path, payload, method="POST", headers=None):
    request = urllib.request.Request(
        url_of(base, path),
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", **(headers or {})},
        method=method,
    )
    try:
        with urllib.request.urlopen(request) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


def features_on(base, *features):
    """Turn ``features`` on (settings › features), as a person would."""
    status, answer = post_json(base, "/features", {"changes": dict.fromkeys(features, True)})
    assert status == 200, answer


def save_animation(base, fps=8, *, name="anim", fmt="gif", headers=None):
    """What animate's two saves make of the open set's saved sheet: an animation called `name`
    stored in its atlas, then a preview file of it (the library's "animation" entry)."""
    status, stored = post_json(
        base, "/build/animate/save", {"name": name, "knobs": {"fps": fps}}, headers=headers
    )
    if status != 200:
        return status, stored
    return post_json(
        base, "/build/animate/export", {"name": name, "knobs": {"format": fmt}}, headers=headers
    )


def put_json(base, path, payload):
    return post_json(base, path, payload, method="PUT")


def seed_prompts(workbench, count: int = 8, anchor: str = "a deer") -> None:
    """Write `count` prompts from `anchor` and save them, ready to render."""
    post_json(workbench.base, "/prompts/generate", {"anchor": anchor, "count": count})
    post_json(workbench.base, "/prompts/save", {})


def render(workbench, count=8, per=1, save=True, **queue_body):
    """Generate `count` prompts, save them, and queue the flux workflow; returns the held images."""
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": count})
    if save:
        post_json(workbench.base, "/prompts/save", {})
    body = {"workflow": "flux.json", "images_per_prompt": per, **queue_body}
    status, rendered = post_json(workbench.base, "/generate/queue", body)
    assert status == 200, rendered
    return rendered["images"]


class Answers(FakeCompleter):
    """A completer that answers with one scripted reply and keeps what it was asked."""

    def __init__(self, reply):
        self.reply = reply
        self.messages = None

    def complete(self, messages):
        self.messages = messages
        return self.reply


def httpx_lib():
    """The HTTP library the installed OpenAI SDK builds its errors from."""
    try:
        import httpx2 as httpx
    except ImportError:
        import httpx
    return httpx


@contextmanager
def rendering(stage, folder: Path):
    """A real render in flight on generate ``stage`` for as long as the block runs: one prompt,
    held at its image by ComfyUI (a fake) until the block ends, then let finish."""
    reached, release = threading.Event(), threading.Event()

    def hold(_n):
        reached.set()
        release.wait(20)

    workflow = folder / "held-workflow.json"
    workflow.write_text(json.dumps(WORKFLOW), encoding="utf-8")
    run = threading.Thread(
        target=stage.queue,
        args=(FakeComfyClient(on_wait=hold),),
        kwargs={
            "workflow_path": workflow,
            "prompts": ["a held fox"],
            "size": None,
            "seed": 0,
            "seed_strategy": "fixed",
            "seed_scope": "batch",
            "images_per_prompt": 1,
            "node_map_overrides": None,
        },
        daemon=True,
    )
    run.start()
    assert reached.wait(10), "the render never reached ComfyUI"
    try:
        yield
    finally:
        release.set()
        run.join(20)
    assert not stage.running


def capture_comfy(workbench, client=FakeComfyClient, **options):
    """Have the server build a fresh `client(**options)` per request; returns the list they pile up in.

    A client built only for the health check is left out, so the list holds the ones that rendered.
    """
    clients = []

    def make():
        made = client(**options)
        clients.append(made)
        ask = made.system_stats

        def health_only(timeout=None):
            clients.remove(made)
            return ask(timeout)

        made.system_stats = health_only
        return made

    workbench.fakes.comfy = make
    return clients


def raw_status(base, path, method="GET", headers=None) -> int:
    """The status of a request sent as-is: no path normalising, and headers (even Host) as given."""
    import http.client
    import urllib.parse

    parts = urllib.parse.urlsplit(base)
    conn = http.client.HTTPConnection(parts.hostname, parts.port, timeout=5)
    try:
        # Under base's game prefix, as every test address is (ADR 0009).
        under = path if path.startswith("/games/") else parts.path + path
        conn.putrequest(method, under, skip_host="Host" in (headers or {}))
        for name, value in (headers or {}).items():
            conn.putheader(name, value)
        conn.putheader("Content-Length", "0")
        conn.endheaders()
        response = conn.getresponse()
        response.read()
        return response.status
    finally:
        conn.close()


def make_folder(folder: Path, names: list[str], size=(8, 8)) -> list[Path]:
    """A folder of small solid PNGs, one per name."""
    from PIL import Image

    folder.mkdir(parents=True, exist_ok=True)
    for name in names:
        Image.new("RGB", size, (200, 10, 10)).save(folder / name)
    return [folder / name for name in names]


def _serve(tmp_path, monkeypatch, open_project: bool):
    """Start the app with fakes and configured settings; yields what the tests reach for."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("ASSET_WORKBENCH_HOME", str(home))
    # The page asks for the latest release as it loads; no test reaches GitHub. A test that wants a
    # release serves its own (tests/core/test_updates.py, Feed).
    monkeypatch.setenv("ASSET_WORKBENCH_RELEASES", "http://127.0.0.1:9/latest")

    workflows_dir = tmp_path / "workflows"
    workflows_dir.mkdir()
    (workflows_dir / "flux.json").write_text(json.dumps(WORKFLOW), encoding="utf-8")

    project = tmp_path / "project"
    project.mkdir()
    library = tmp_path / "library"

    settings.save(
        {
            **settings.DEFAULTS,
            "llm_model": "stub-model",
            # The settings' provider passed its connection test, so the board chat offers it.
            "llm_tested": {
                "local": {
                    "ok": True,
                    "at": "2026-11-07T08:00:00+00:00",
                    "model": "stub-model",
                    "base_url": settings.DEFAULTS["llm_base_url"],
                }
            },
            "workflow_dir": str(workflows_dir),
            "library_path": str(library),
            "comfy_host": "http://fake:8188",
        },
        settings.default_path(),
    )

    key_store = InMemoryKeyStore()
    # Every provider lists these models (none at first), never the network's; a test fills
    # ``listing.listed`` and asks again with ``?refresh=true``.
    listing = StaticModels([])
    monkeypatch.setattr(model_service, "LISTING", listing)
    # A test swaps ``fakes.llm`` / ``fakes.comfy`` to script a slow, streaming or
    # failing backend for one request.
    # ``fakes.chat`` is the board chat's model (a ScriptedModel).
    # ``fakes.comfy_made`` lists the ComfyUI clients made: each with the host it was made for.
    fakes = SimpleNamespace(
        llm=FakeCompleter, chat=ScriptedModel, comfy=FakeComfyClient, comfy_made=[]
    )

    def comfy_client(told):
        client = fakes.comfy()
        fakes.comfy_made.append((told["comfy_host"], client))
        return client

    # Two editors "installed" as empty files, and a launcher that only writes down what it was
    # asked to start, so no test looks at the machine's own programs or starts one.
    programs = tmp_path / "programs"
    programs.mkdir()
    for name in ("Aseprite.exe", "Photoshop.exe"):
        (programs / name).write_bytes(b"")
    editors = SimpleNamespace(
        programs=programs,
        launched=[],
        revealed=[],
        found={"aseprite": programs / "Aseprite.exe", "photoshop": programs / "Photoshop.exe"},
    )
    # `service` is the server's own, so a test can make it look again after changing `found`.
    editors.service = EditorService(
        home / "editors.json",
        finder=lambda: dict(editors.found),
        launcher=editors.launched.append,
        revealer=editors.revealed.append,
        # Windows' programs on every system: its list is the longest.
        platform=platforms.for_name("win32"),
    )
    # The page was compiled before any worker started (pytest_configure); asking again reads and
    # hashes every page source, a quarter of a second of CPU a test for the same answer.
    monkeypatch.setattr(app_server, "ensure_built", lambda: None)
    server = studio_server(
        Studio(project) if open_project else None,
        port=0,
        editor_service=editors.service,
        llm_builder=faked(fakes),
        comfy_factory=comfy_client,
        key_store=key_store,
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    root = f"http://127.0.0.1:{server.server_address[1]}"
    # A request names its game in its address (ADR 0009): the folder opened here is the game "cli",
    # and every route the tests ask for goes under its prefix (the routes of no game answer there
    # too). With no game open, the root: the games page.
    base = f"{root}/games/cli" if open_project else root

    # Wait for the socket to start answering.
    for _ in range(100):
        try:
            get_json(root, "/settings.json")
            break
        except Exception:  # noqa: BLE001 -- not up yet, in any of its ways
            time.sleep(0.02)

    yield SimpleNamespace(
        base=base,
        root=root,
        project=project,
        home=home,
        library=library,
        workflow="flux.json",
        key_store=key_store,
        fakes=fakes,
        editors=editors,
        listing=listing,
    )

    server.request_stop()
    thread.join(timeout=5)
    server.server_close()
    # The app hooked its settings' prompt edits into every render; a later test starts clean.
    model_prompts.use_layer(None)
    # And its forges' folder into the target-model choices.
    forges.use_store(None)


def in_game(wb, game_id: str) -> SimpleNamespace:
    """``wb`` with its base under the game ``game_id``'s prefix, ``/games/<id>`` (ADR 0009): what
    a window on that game asks for. The server keeps no open game, so a test that opens one asks
    under its prefix."""
    return SimpleNamespace(**{**vars(wb), "base": f"{wb.root}/games/{game_id}"})


def open_game(wb, game_id: str) -> tuple[int, dict]:
    """Opens the game ``game_id`` as a window does (``POST /projects/open``), and ``wb.base`` is its
    prefix from then on: what the test asks next is that game's, as the page's next requests are
    (ADR 0009). The answer is the open's."""
    answer = post_json(wb.root, "/projects/open", {"id": game_id})
    wb.base = game_base(wb, game_id)
    return answer


def game_base(wb, game_id: str) -> str:
    """The base of the game ``game_id``'s routes (``in_game``)."""
    return f"{wb.root}/games/{game_id}"


@pytest.fixture
def workbench(tmp_path, monkeypatch):
    """A running server with fakes, an open project, and configured settings."""
    yield from _serve(tmp_path, monkeypatch, open_project=True)


@pytest.fixture
def bare_workbench(tmp_path, monkeypatch):
    """The same, with no project open: the page starts on the landing page.

    ``project`` is an empty folder that is not yet a project, for a test to open.
    """
    yield from _serve(tmp_path, monkeypatch, open_project=False)


def problems_beyond_no_project(page) -> list[str]:
    """`page.problems` less the 409 `/state.json` answers with no project open: that is how
    the page learns it should show the landing page, not something going wrong."""
    return [p for p in page.problems if not (p.startswith("409 ") and p.endswith("/state.json"))]


# Edit's size list. A label's text takes in its options' too, so the name only starts with "size".
SIZE = re.compile(r"^size")


def choose(scope, label, option):
    """Picks `option` from the SelectBox named `label` (a string, exact, or a pattern) in `scope`,
    a page or a locator: the build pages' selects are the shared control, not a native <select>."""
    name = label if isinstance(label, re.Pattern) else re.compile(rf"^{re.escape(label)}$")
    scope.get_by_role("combobox", name=name).click()
    page = getattr(scope, "page", scope)
    page.get_by_role("option", name=re.compile(rf"^{re.escape(option)}( |$)")).first.click()


def chosen(scope, label):
    """The SelectBox named `label` in `scope`, to check its value with `to_have_attribute("data-value", ...)`."""
    name = label if isinstance(label, re.Pattern) else re.compile(rf"^{re.escape(label)}$")
    return scope.get_by_role("combobox", name=name)


def open_section(panel, name):
    """Shows one of edit's panel tabs (ui/panel_tabs.tsx) in its dock: a click on the tab, or on its
    line in the » menu of the strip it waits behind. A dock that has the column to itself (a solo
    tab's) gives it back first when the tab waits in another."""
    panel.locator(".ptabs-strip").first.wait_for()
    tab = panel.get_by_role("tab", name=name, exact=True)
    back = panel.locator(".ptabs-back")
    if not tab.count() and back.count():
        back.click()
    if tab.count():
        tab.click()
        return
    for more in panel.locator(".ptabs-more > button").all():
        more.click()
        item = panel.page.get_by_role("menuitem", name=re.compile(rf"^{re.escape(name)}\b"))
        if item.count():
            item.first.dispatch_event("mousedown")
            return
        more.click()
    raise AssertionError(f"no tab {name!r} in the panel")


def method_tile(panel, name):
    """Edit's background method tile `name` (a Segmented button), to click or to check its aria-pressed."""
    return panel.get_by_role("group", name="method").get_by_role("button", name=name, exact=True)


def save_as_new_set(page, take, name=None):
    """A take saved as a new set (sets and characters canvas 2026-11-22, A1): the take's button
    (`take`) saves the set's next version, and the "…" beside it holds *save as a new set…*,
    which asks a name. Answers the name dialog, `name` typed over the one offered; the caller
    clicks its *make the set*."""
    take.locator("xpath=..").get_by_role("button", name="more save choices").click()
    page.get_by_role("menuitem", name="save as a new set…").click()
    dialog = page.get_by_role("dialog", name="save as a new set")
    if name is not None:
        dialog.get_by_role("textbox").fill(name)
    return dialog


# ---- the browser, for the e2e tests (tests/e2e/, pytest-playwright) ---------
#
# Playwright drives the Chrome or Edge already on the machine rather than
# downloading its own build (`playwright install` fetches from a CDN, which a
# TLS-inspecting proxy gets in the way of). Set CHROME to pick one.


_CANDIDATES = (
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
)


def find_browser() -> str | None:
    if os.environ.get("CHROME"):
        return os.environ["CHROME"]
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome", "msedge"):
        if shutil.which(name):
            return shutil.which(name)
    return next((path for path in _CANDIDATES if Path(path).is_file()), None)


@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args):
    exe = find_browser()
    if exe is None:
        pytest.skip("no Chrome, Edge or Chromium to drive")
    return {**browser_type_launch_args, "executable_path": exe}


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    return {**browser_context_args, "viewport": {"width": 1440, "height": 860}}


@pytest.fixture()
def page(page, request):
    """The Playwright page, plus `page.problems`: console errors, uncaught exceptions
    and any request the server answered with an error (except the missing favicon).
    When the test ends `page.problems` must be empty, unless the test is marked
    `allow_problems` because it provokes errors on purpose (and then checks which).

    A look asked for a set's frames by their revision (`v=`) and answered once the page had moved
    to another set is refused (409, build.md): the page drops it, so it is no problem."""
    left_behind = re.compile(r"/build/[^?]*\?(?:.*&)?v=")

    def is_problem(response) -> bool:
        if response.status == 409 and response.request.method == "GET":
            return not left_behind.search(response.url)
        return response.status >= 400 and not response.url.endswith("/favicon.ico")

    page.problems = []
    page.on("pageerror", lambda error: page.problems.append(str(error)))
    # The browser's own "Failed to load resource" line has no URL; the response below names it.
    page.on(
        "console",
        lambda message: (
            message.type == "error"
            and not message.text.startswith("Failed to load resource")
            and page.problems.append(message.text)
        ),
    )
    page.on(
        "response",
        lambda response: (
            is_problem(response) and page.problems.append(f"{response.status} {response.url}")
        ),
    )
    yield page
    if request.node.get_closest_marker("allow_problems") is None:
        assert page.problems == []


WRITES = {
    # CatalogService
    "restore",
    "reorder_anim_types",
    "apply_template",
    "set_requirement",
    "save_animations",
    "save_anim_type",
    "remove_anim_type",
    "save_template",
    "remove_template",
    "save_character",
    "add_references",
    "update_refs",
    "remove_refs",
    "add_board",
    "remove_board",
    "remove_character",
    "save_animation",
    "remove_animation",
    "save_area",
    "remove_area",
    "save_layer_preset",
    "remove_layer_preset",
    "apply_layer_preset",
    "save_background",
    "remove_background",
    "save_asset_type",
    "remove_asset_type",
    "save_asset",
    "remove_asset",
    "save_item_slot",
    "remove_item_slot",
    "save_character_item",
    "make_variation",
    # PromptLibrary
    "add",
    "tag",
    "remove",
    "set_parent",
    "edit",
    "save_style",
    "remove_style",
    "save_search",
    "remove_search",
}


class PerCall:
    """A service over a catalog file that takes a session for each call, as a request would.

    Every method named in ``WRITES`` runs in a writing session (committed when it returns),
    every other in a reading one (``None`` while there is no file).
    """

    def __init__(self, db, build):
        self._db = db
        self._build = build

    def __getattr__(self, name):
        if name in ("path", "close", "exists"):
            return getattr(self._db, name)

        def call(*args, **kwargs):
            session_for = self._db.writing if name in WRITES else self._db.reading
            with session_for() as session:
                return getattr(self._build(session), name)(*args, **kwargs)

        return call


@pytest.fixture
def per_call():
    return PerCall


# ---- the board and the catalog -----------------------------------------------------------------


def note(item_id, text="", x=0, y=0, group=None, w=220, h=140, **fields):
    """A note on a board, as the page keeps it (inside ``group`` when given)."""
    item = {"id": item_id, "kind": "note", "x": x, "y": y, "w": w, "h": h, "text": text, **fields}
    if group:
        item["group"] = group
    return item


def group(item_id, name, x=0, y=0, w=400, h=300):
    """A group box on a board."""
    return {"id": item_id, "kind": "group", "x": x, "y": y, "w": w, "h": h, "name": name}


def put_op(item):
    """The operation that puts ``item`` on a board, replacing one of its id."""
    return {"op": "put", "coll": "items", "id": item["id"], "entity": item}


def board_change(base, ops, client="test", seq=1, board="1"):
    """Send ``ops`` to a board as the page does (docs/spec/sync.md); (status, answer)."""
    return post_json(
        base,
        f"/board/boards/{board}.json",
        {"v": 1, "client": client, "seq": seq, "ops": ops},
        method="PATCH",
    )


def put_note(base, text, in_group=None):
    """A note on the first board (inside a group named ``in_group`` when given), as the page
    sends it."""
    ops = [put_op(note("n1", text, w=200, h=120, group="g1" if in_group else None))]
    if in_group:
        ops.insert(0, put_op(group("g1", in_group)))
    status, answer = board_change(base, ops)
    assert status == 200, answer


def make_character(base, name, role="npc", **body):
    """A character saved in the catalog (one direction unless ``body`` says); its row."""
    status, made = post_json(
        base, "/catalog/characters/save", {"name": name, "role": role, "directions": 1, **body}
    )
    assert status == 200, made
    return made


# ---- frames ------------------------------------------------------------------------------------


def frames(folder: Path, count: int = 3) -> Path:
    """A folder of ``count`` frames, ``frame_000.png`` on; the folder."""
    make_folder(folder, [f"frame_{i:03d}.png" for i in range(count)])
    return folder


def make_set(project: Path, name: str, count: int = 3) -> None:
    """A frame set ``name`` of ``count`` small renders, built in ``project``."""
    from asset_workbench import frameset

    project.mkdir(parents=True, exist_ok=True)
    renders = []
    for i in range(count):
        file = project / f"{name}-r{i}.png"
        Image.new("RGBA", (8, 8), (i * 40, 0, 0, 255)).save(file)
        renders.append({"file": str(file), "id": f"{name}-{i}"})
    frameset.build_set(project, renders, name)


# ---- recipes -------------------------------------------------------------------------------------


def recipe_run(base, run_id):
    """The run as the recipes line lists it."""
    return next(e for e in get_json(base, "/recipe-runs")["entries"] if e["id"] == run_id)


def wait_run(base, run_id, *states, timeout=40.0):
    """The run once it is in one of ``states`` (parked, done, failed…), or fail rather than hang."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        entry = recipe_run(base, run_id)
        if entry["state"] in states:
            return entry
        time.sleep(0.05)
    raise AssertionError(f"the run never reached {states}: {recipe_run(base, run_id)['state']}")
