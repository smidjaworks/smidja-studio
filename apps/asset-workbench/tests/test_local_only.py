import http.client
import urllib.parse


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


def test_a_request_under_a_foreign_host_name_is_refused(workbench):
    # DNS rebinding: the page's own hostname resolves to 127.0.0.1.
    status = _request(workbench.base, "GET", "/settings.json", {"Host": "evil.example:80"})
    assert status == 403


def test_a_state_change_from_another_origin_is_refused(workbench):
    host = urllib.parse.urlsplit(workbench.base).netloc
    status = _request(
        workbench.base, "POST", "/quit", {"Host": host, "Origin": "http://evil.example"}
    )
    assert status == 403


def test_the_served_page_can_still_read_its_own_settings(workbench):
    host = urllib.parse.urlsplit(workbench.base).netloc
    status = _request(workbench.base, "GET", "/settings.json", {"Host": host})
    assert status == 200
