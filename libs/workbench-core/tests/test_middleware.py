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


@pytest.fixture
def host(base):
    return urllib.parse.urlsplit(base).netloc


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


def test_a_state_change_from_another_origin_is_refused(base, host):
    status = _request(base, "POST", "/change", {"Host": host, "Origin": "http://evil.example"})
    assert status == 403


def test_a_state_change_from_the_served_page_is_allowed(base, host):
    status = _request(base, "POST", "/change", {"Host": host, "Origin": f"http://{host}"})
    assert status == 200


@pytest.mark.parametrize("path", ["/ping", "//ping"])  # a leading double slash is collapsed to one
def test_a_local_get_is_answered(base, host, path):
    assert _request(base, "GET", path, {"Host": host}) == 200


def test_a_cross_site_get_is_refused(base, host):
    # An <img src> on another site: no Origin, but the browser says cross-site.
    status = _request(base, "GET", "/ping", {"Host": host, "Sec-Fetch-Site": "cross-site"})
    assert status == 403


@pytest.mark.parametrize("site", ["same-origin", "same-site", "none"])
def test_a_get_the_browser_does_not_mark_cross_site_is_answered(base, host, site):
    assert _request(base, "GET", "/ping", {"Host": host, "Sec-Fetch-Site": site}) == 200


def test_a_link_elsewhere_may_still_open_the_page(base, host):
    headers = {"Host": host, "Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate"}
    assert _request(base, "GET", "/", headers) != 403
    assert _request(base, "GET", "/ping", headers) == 403
