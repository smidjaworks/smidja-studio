"""A stub ComfyUI HTTP server, so the client, batch, and CLI run end to end
without a real ComfyUI or any network access. The stub speaks HTTP only; the
client's websocket attempt fails against it and falls back to polling /history,
which is exactly the path these tests exercise."""

import base64
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse

import pytest

# A valid 1x1 PNG, returned by /view so saved bytes are a real image.
PNG_1x1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)

# One SaveImage node ("9") with one output image.
DEFAULT_OUTPUTS = {
    "9": {"images": [{"filename": "ComfyUI_00001_.png", "subfolder": "", "type": "output"}]}
}


def _make_handler(outputs: dict, node_errors: dict | None, uploads: list, asked: list):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, code: int, body: bytes, content_type: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):  # noqa: N802
            asked.append(
                {
                    "path": self.path,
                    "connection": self.headers.get("Connection"),
                    "key": self.headers.get("X-API-Key"),
                }
            )
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length)
            if urlparse(self.path).path == "/upload/image":
                # Echo the name the multipart part carried, as ComfyUI does.
                name = re.search(rb'filename="([^"]+)"', raw).group(1).decode()
                uploads.append({"name": name, "bytes": PNG_1x1 if PNG_1x1 in raw else raw})
                self._send(
                    200,
                    json.dumps({"name": name, "subfolder": "", "type": "input"}).encode(),
                    "application/json",
                )
                return
            if node_errors:
                self._send(
                    200,
                    json.dumps({"prompt_id": "job-1", "node_errors": node_errors}).encode(),
                    "application/json",
                )
                return
            self._send(
                200,
                json.dumps({"prompt_id": "job-1", "number": 1, "node_errors": {}}).encode(),
                "application/json",
            )

        def do_GET(self):  # noqa: N802
            asked.append(
                {
                    "path": self.path,
                    "connection": self.headers.get("Connection"),
                    "key": self.headers.get("X-API-Key"),
                }
            )
            path = urlparse(self.path).path
            if path.startswith("/history/"):
                prompt_id = path.rsplit("/", 1)[-1]
                body = json.dumps(
                    {prompt_id: {"outputs": outputs, "status": {"status_str": "success"}}}
                ).encode()
                self._send(200, body, "application/json")
            elif path == "/view":
                self._send(200, PNG_1x1, "image/png")
            elif path == "/object_info":
                self._send(200, b"{}", "application/json")
            elif path == "/system_stats":
                body = {"system": {"comfyui_version": "0.3.99"}, "devices": []}
                self._send(200, json.dumps(body).encode(), "application/json")
            else:
                self._send(404, b"{}", "application/json")

        def log_message(self, *args):
            pass

    return Handler


@pytest.fixture
def comfy_server():
    """Return a starter: ``comfy_server(outputs=..., node_errors=...)`` -> host url."""
    servers: list[HTTPServer] = []

    def start(outputs: dict | None = None, node_errors: dict | None = None) -> str:
        handler = _make_handler(
            outputs if outputs is not None else DEFAULT_OUTPUTS,
            node_errors,
            start.uploads,
            start.asked,
        )
        server = HTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        host, port = server.server_address
        return f"http://{host}:{port}"

    start.uploads = []  # what /upload/image received, for a test to look at
    start.asked = []  # every request's path, its Connection header and the key it carried
    yield start
    for server in servers:
        server.shutdown()


def write_json(path, data):
    """Write ``data`` as JSON at ``path`` and hand the path back."""
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def write_inputs(tmp_path, graph, prompts, workflow_name="workflow.json"):
    """A workflow file and a prompts file side by side; returns both paths."""
    return (
        write_json(tmp_path / workflow_name, graph),
        write_json(tmp_path / "prompts.json", prompts),
    )
