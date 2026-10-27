import json

from prompt_forge.client import Client


def test_the_client_talks_to_an_openai_compatible_endpoint(chat_server):
    base_url = chat_server('{"variations": [{"prompt": "a deer"}]}')
    client = Client(model="stub", base_url=base_url)

    reply = client.complete(
        [{"role": "user", "content": "hi"}],
    )

    assert json.loads(reply) == {"variations": [{"prompt": "a deer"}]}
    assert client.usage == {"prompt_tokens": 12, "completion_tokens": 34}


def test_a_timeout_and_retry_limit_reach_the_sdk_client():
    client = Client(model="stub", timeout=7, max_retries=0)

    assert client._client.timeout == 7
    assert client._client.max_retries == 0


def test_the_sdk_defaults_stand_when_no_timeout_or_retries_are_given():
    client = Client(model="stub")

    assert client._client.max_retries == 2


def test_stream_yields_the_reply_in_pieces_as_the_server_sends_it():
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    pieces = ['{"variations": ', '[{"prompt": ', '"a deer"}]}']

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for text in pieces:
                chunk = {
                    "id": "s",
                    "object": "chat.completion.chunk",
                    "created": 0,
                    "model": "stub",
                    "choices": [{"index": 0, "delta": {"content": text}, "finish_reason": None}],
                }
                self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
            # A trailing usage chunk has no choices; the client must skip it but keep its counts.
            usage = {
                "id": "s",
                "object": "chat.completion.chunk",
                "created": 0,
                "model": "stub",
                "choices": [],
                "usage": {"prompt_tokens": 5, "completion_tokens": 3, "total_tokens": 8},
            }
            self.wfile.write(f"data: {json.dumps(usage)}\n\ndata: [DONE]\n\n".encode())

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        client = Client(model="stub", base_url=f"http://127.0.0.1:{server.server_address[1]}/v1")
        chunks = client.stream([{"role": "user", "content": "hi"}])
        assert client.usage is None
        assert list(chunks) == pieces
        assert client.usage == {"prompt_tokens": 5, "completion_tokens": 3}
    finally:
        server.shutdown()
