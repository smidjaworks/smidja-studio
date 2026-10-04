"""Bring the real app up on a picked port with fake LLM and ComfyUI clients,
so the whole stack is exercised over HTTP without any network or real backend."""

import base64
import json
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from types import SimpleNamespace

import pytest

from asset_workbench import settings
from asset_workbench.keystore import InMemoryKeyStore
from asset_workbench.server import studio_server
from asset_workbench.studio import Studio

PNG_1x1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)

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
    "5": {"class_type": "EmptyLatentImage", "inputs": {"width": 512, "height": 512, "batch_size": 1}},
    "6": {"class_type": "CLIPTextEncode", "inputs": {"text": "placeholder", "clip": ["4", 1]}},
    "7": {"class_type": "CLIPTextEncode", "inputs": {"text": "bad", "clip": ["4", 1]}},
    "3": {
        "class_type": "KSampler",
        "inputs": {
            "seed": 0, "steps": 20, "cfg": 7.0, "sampler_name": "euler",
            "scheduler": "normal", "denoise": 1.0,
            "model": ["4", 0], "positive": ["6", 0], "negative": ["7", 0], "latent_image": ["5", 0],
        },
    },
    "8": {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["4", 2]}},
    "9": {"class_type": "SaveImage", "inputs": {"filename_prefix": "ComfyUI", "images": ["8", 0]}},
}


class FakeCompleter:
    def complete(self, messages):
        return CANNED_VARIATIONS


class FakeComfyClient:
    host = "http://fake:8188"

    def queue(self, graph):
        return "job-1"

    def await_prompt(self, prompt_id, on_progress=None):
        return {
            "outputs": {"9": {"images": [{"filename": "ComfyUI_1.png", "subfolder": "", "type": "output"}]}}
        }

    def fetch_image(self, filename, subfolder, type):
        return PNG_1x1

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


# ---- HTTP helpers ----------------------------------------------------------


def get_json(base, path):
    with urllib.request.urlopen(base + path) as response:
        return json.loads(response.read())


def get_bytes(base, path):
    with urllib.request.urlopen(base + path) as response:
        return response.read(), response.headers.get("Content-Type")


def post_json(base, path, payload):
    request = urllib.request.Request(
        base + path,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


@pytest.fixture
def workbench(tmp_path, monkeypatch):
    """A running server with fakes, an open project, and configured settings."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("ASSET_WORKBENCH_HOME", str(home))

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
            "workflow_dir": str(workflows_dir),
            "library_path": str(library),
            "comfy_host": "http://fake:8188",
        },
        settings.default_path(),
    )

    key_store = InMemoryKeyStore()
    server = studio_server(
        Studio(project),
        port=0,
        llm_factory=lambda s: FakeCompleter(),
        comfy_factory=lambda s: FakeComfyClient(),
        key_store=key_store,
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_address[1]}"

    # Wait for the socket to start answering.
    for _ in range(100):
        try:
            get_json(base, "/settings.json")
            break
        except Exception:
            time.sleep(0.02)

    yield SimpleNamespace(
        base=base, project=project, home=home, library=library,
        workflow="flux.json", key_store=key_store,
    )

    server.request_stop()
    thread.join(timeout=5)
    server.server_close()
