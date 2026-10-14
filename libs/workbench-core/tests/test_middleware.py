import http.client
import threading
import urllib.parse

import pytest
from fastapi import FastAPI

from workbench_core import LocalServer, install_middleware


@pytest.fixture
def base():
    app = FastAPI(redirect_slashes=False)
    install_middleware(app)

    @app.get("/ping")
    def ping():
        return {"ok": True}

    @app.post("/change")
    def change():
        return {"ok": True}

    server = LocalServer(app, 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    thread.join(timeout=5)
    server.server_close()


def _request(base, method, path, headers):
    parts = urllib.parse.urlsplit(base)
    conn = http.client.HTTPConnection(parts.hostname, parts.port, timeout=5)
    try:
        conn.putrequest(method, path, skip_host=True)
        for name, value in headers.items():
            conn.putheader(name, value)
        conn.putheader("Content-Length", "0")
        conn.endheaders()
        return conn.getresponse().status
    finally:
        conn.close()


def test_a_request_under_a_foreign_host_name_is_refused(base):
    # DNS rebinding: the page's own hostname resolves to 127.0.0.1.
    assert _request(base, "GET", "/ping", {"Host": "evil.example:80"}) == 403


def test_a_state_change_from_another_origin_is_refused(base):
    host = urllib.parse.urlsplit(base).netloc
    status = _request(base, "POST", "/change", {"Host": host, "Origin": "http://evil.example"})
    assert status == 403


def test_a_state_change_from_the_served_page_is_allowed(base):
    host = urllib.parse.urlsplit(base).netloc
    status = _request(base, "POST", "/change", {"Host": host, "Origin": f"http://{host}"})
    assert status == 200


def test_a_local_get_is_answered(base):
    host = urllib.parse.urlsplit(base).netloc
    assert _request(base, "GET", "/ping", {"Host": host}) == 200


def test_a_leading_double_slash_is_collapsed_to_one(base):
    host = urllib.parse.urlsplit(base).netloc
    assert _request(base, "GET", "//ping", {"Host": host}) == 200
