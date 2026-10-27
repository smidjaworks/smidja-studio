import urllib.parse

from conftest import raw_status


def test_a_request_under_a_foreign_host_name_is_refused(workbench):
    # DNS rebinding: the page's own hostname resolves to 127.0.0.1.
    assert raw_status(workbench.base, "/settings.json", headers={"Host": "evil.example:80"}) == 403


def test_a_state_change_from_another_origin_is_refused(workbench):
    host = urllib.parse.urlsplit(workbench.base).netloc
    status = raw_status(
        workbench.base, "/quit", "POST", {"Host": host, "Origin": "http://evil.example"}
    )
    assert status == 403


def test_the_served_page_can_still_read_its_own_settings(workbench):
    host = urllib.parse.urlsplit(workbench.base).netloc
    assert raw_status(workbench.base, "/settings.json", headers={"Host": host}) == 200
