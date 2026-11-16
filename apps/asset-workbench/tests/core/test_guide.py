"""The guide in the app (canvas 2026-11-16, TC): the project site's docs pages are served under
/guide/ with the site's own layout, read-only, without their web fonts; nothing else of site/ is."""

from __future__ import annotations

import pytest
from conftest import get_bytes, raw_status


def test_a_docs_page_is_served_with_what_it_links_to(workbench):
    page, content_type = get_bytes(workbench.base, "/guide/docs/app-generate.html")
    assert content_type.startswith("text/html")
    assert b'id="send-it-as-a-picture"' in page
    # A page's ../style.css and ../assets/ resolve as on the site.
    assert b'href="../style.css"' in page
    _, sheet = get_bytes(workbench.base, "/guide/style.css")
    assert sheet.startswith("text/css")
    _, logo = get_bytes(workbench.base, "/guide/assets/logo.svg")
    assert logo == "image/svg+xml"


def test_a_page_goes_out_without_the_web_fonts(workbench):
    page, _ = get_bytes(workbench.base, "/guide/docs/index.html")
    assert b"fonts.googleapis.com" not in page
    assert b"fonts.gstatic.com" not in page
    assert b"<title>" in page


@pytest.mark.parametrize(
    "path",
    [
        "/guide/docs/no-such-page.html",
        "/guide/build-docs.py",
        "/guide/docs-src/app-generate.md",
        "/guide/README.md",
        "/guide/docs/../build-docs.py",
        "/guide/%2e%2e/%2e%2e/pyproject.toml",
    ],
)
def test_a_missing_page_or_the_site_s_sources_are_not_found(workbench, path):
    assert raw_status(workbench.base, path) == 404
