"""A stub OpenAI-compatible chat server, so the client and CLI are exercised
end to end without a real model or any network access."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

# Eight well-formed variations in the JSON shape the system prompt asks for.
CANNED = json.dumps(
    {
        "variations": [
            {
                "label": f"Variation {i} — change {i}",
                "prompt": (
                    f"A 2D pixel art game sprite of creature variation {i}, full "
                    "body, centered on a flat white background."
                ),
                "axes": ["size and age"],
            }
            for i in range(1, 9)
        ]
    }
)


def _make_handler(reply_content: str):
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802 - BaseHTTPRequestHandler's spelling
            length = int(self.headers.get("Content-Length", 0))
            self.rfile.read(length)
            body = json.dumps(
                {
                    "id": "stub",
                    "object": "chat.completion",
                    "created": 0,
                    "model": "stub",
                    "choices": [
                        {
                            "index": 0,
                            "message": {"role": "assistant", "content": reply_content},
                            "finish_reason": "stop",
                        }
                    ],
                    "usage": {
                        "prompt_tokens": 12,
                        "completion_tokens": 34,
                        "total_tokens": 46,
                    },
                }
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):  # keep the test output clean
            pass

    return Handler


@pytest.fixture
def chat_server():
    """Return a starter: ``chat_server(reply=CANNED)`` -> a base_url string."""
    servers: list[HTTPServer] = []

    def start(reply: str = CANNED) -> str:
        server = HTTPServer(("127.0.0.1", 0), _make_handler(reply))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        host, port = server.server_address
        return f"http://{host}:{port}/v1"

    yield start
    for server in servers:
        server.shutdown()
