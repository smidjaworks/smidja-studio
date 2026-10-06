"""The server answers only to loopback hosts and to its own page's origin."""

from __future__ import annotations

import http.client
import threading
import urllib.parse

import pytest

from sprite_workbench.server import workbench_server


@pytest.fixture()
def base(tmp_path):
    server = workbench_server(
        projects_path=tmp_path / "projects.json",
        gallery_path=tmp_path / "library.json",
        settings_path=tmp_path / "settings.json",
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()
    thread.join(timeout=10)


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
    assert _request(base, "GET", "/settings.json", {"Host": "evil.example:80"}) == 403


def test_a_state_change_from_another_origin_is_refused(base):
    host = urllib.parse.urlsplit(base).netloc
    status = _request(base, "POST", "/quit", {"Host": host, "Origin": "http://evil.example"})
    assert status == 403


def test_the_served_page_can_still_read_its_own_settings(base):
    host = urllib.parse.urlsplit(base).netloc
    assert _request(base, "GET", "/settings.json", {"Host": host}) == 200
