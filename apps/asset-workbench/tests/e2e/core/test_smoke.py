"""The smoke set: the few browser tests that run for every change, whatever its area.

A change runs its areas' regular tests and, of the browser tests, only these and the files it
edits (scripts/affected-tests.py; `--full` runs the areas' browser tests too). A change
usually breaks it where it loads: a place that answers an error, a module that
throws. So: every place on the rail, opened on a game with renders and a frame set in it, with
nothing failing on the way (the `page` fixture checks), and the two journeys in test_journey.py.
"""

from __future__ import annotations

import json

import pytest
from conftest import SRC
from playwright.sync_api import expect

from e2e.core.test_features import turn

PLACES = [entry["id"] for entry in json.loads((SRC / "ui/static/lib/nav.json").read_text("utf-8"))]

# Counts the page's requests still out, so a place counts as drawn once what it asked for is in.
COUNT_FETCHES = """
window.__inFlight = 0;
const fetchOnce = window.fetch;
window.fetch = (...args) => {
  window.__inFlight += 1;
  return fetchOnce(...args).finally(() => { window.__inFlight -= 1; });
};
"""


@pytest.mark.smoke
def test_every_place_on_the_rail_opens_on_a_game_with_work_in_it_without_an_error(built, page):
    page.add_init_script(COUNT_FETCHES)
    turn(
        built, recipes=True, voices=True
    )  # off until turned on; the rail walks every place there is
    page.goto(built.base + "/")
    for place in PLACES:
        page.locator(f".place-{place}").click()
        expect(page.locator(f".place-{place}")).to_have_attribute("aria-current", "page")
        page.wait_for_function("window.__inFlight === 0")
        assert page.problems == [], place
