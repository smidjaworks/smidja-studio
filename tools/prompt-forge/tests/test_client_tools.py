"""complete_tools: the tools sent in OpenAI's shape, the calls the model asks for read back, bad
arguments kept as they were written, and a backend that will not take tools said plainly."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from prompt_forge import Client, ToolsRefused

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "add_note",
            "description": "Add a note.",
            "parameters": {"type": "object", "properties": {"text": {"type": "string"}}},
        },
    }
]


@pytest.fixture
def server():
    """A stub endpoint answering each POST with ``answer`` (status, body); ``sent`` keeps what
    each request carried."""
    started = []

    def start(status: int, body: dict):
        sent = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802 - BaseHTTPRequestHandler's spelling
                sent.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        httpd = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        started.append(httpd)
        return f"http://127.0.0.1:{httpd.server_address[1]}/v1", sent

    yield start
    for httpd in started:
        httpd.shutdown()


def _answer(content, calls):
    message = {"role": "assistant", "content": content}
    if calls:
        message["tool_calls"] = [
            {"id": f"c{i}", "type": "function", "function": {"name": n, "arguments": a}}
            for i, (n, a) in enumerate(calls)
        ]
    return {
        "id": "s",
        "object": "chat.completion",
        "created": 0,
        "model": "stub",
        "choices": [{"index": 0, "message": message, "finish_reason": "tool_calls"}],
        "usage": {"prompt_tokens": 7, "completion_tokens": 9, "total_tokens": 16},
    }


def test_the_calls_the_model_asks_for_are_read_back(server):
    base_url, sent = server(200, _answer("adding it", [("add_note", '{"text": "# Moths"}')]))
    reply = Client(model="stub", base_url=base_url).complete_tools(
        [{"role": "user", "content": "add moths"}], TOOLS
    )
    assert reply.text == "adding it"
    [call] = reply.calls
    assert (call.id, call.name, call.args, call.error) == (
        "c0",
        "add_note",
        {"text": "# Moths"},
        "",
    )
    assert sent[0]["tools"] == TOOLS and sent[0]["tool_choice"] == "auto"


def test_arguments_that_are_not_json_are_kept_as_written_never_guessed(server):
    base_url, _ = server(200, _answer("", [("add_note", "{text: moths"), ("add_note", "[1]")]))
    reply = Client(model="stub", base_url=base_url).complete_tools([], TOOLS)
    broken, listed = reply.calls
    assert broken.args is None and "not JSON" in broken.error and broken.raw == "{text: moths"
    assert listed.args is None and "not an object" in listed.error


def test_a_reply_with_no_calls_is_only_text(server):
    base_url, _ = server(200, _answer("done", []))
    client = Client(model="stub", base_url=base_url, force_json=True)
    reply = client.complete_tools([], TOOLS)
    assert reply.text == "done" and reply.calls == []
    assert client.usage == {"prompt_tokens": 7, "completion_tokens": 9}


def test_json_mode_is_not_asked_for_with_tools(server):
    base_url, sent = server(200, _answer("done", []))
    Client(model="stub", base_url=base_url, force_json=True).complete_tools([], TOOLS)
    assert "response_format" not in sent[0]


def test_a_backend_that_will_not_take_tools_is_said_plainly(server):
    refusal = {"error": {"message": "llama2 does not support tools", "type": "invalid_request"}}
    base_url, _ = server(400, refusal)
    with pytest.raises(ToolsRefused, match="does not support tools"):
        Client(model="stub", base_url=base_url, max_retries=0).complete_tools([], TOOLS)
