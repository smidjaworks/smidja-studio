"""What the browser may keep of a library entry's file: a picture for an hour, a track only as long as
it is still the file its entry shows, since a sound effect processed anew keeps its address."""

from __future__ import annotations

import urllib.error
import urllib.request
from email.message import Message

import pytest
from conftest import get_json, open_url, post_json, render, until
from stand_in_voice import speaking


def _file(wb, entry_id: str, **headers: str) -> tuple[int, bytes, Message]:
    url = f"{wb.base}/library/image/{entry_id}"
    named = {name.replace("_", "-"): value for name, value in headers.items()}
    try:
        with open_url(urllib.request.Request(url, headers=named)) as answer:
            return answer.status, answer.read(), answer.headers
    except urllib.error.HTTPError as answer:
        return answer.code, answer.read(), answer.headers


def _ok(wb, path: str, body: dict) -> dict:
    status, answer = post_json(wb.base, path, body)
    assert status == 200, answer
    return answer


@pytest.fixture
def used(workbench, monkeypatch) -> tuple[str, str]:
    """A sound effect with a take in use: the sound, and the take's track in the library."""
    speaking(monkeypatch)
    door = {"name": "door", "description": "a door creaks open"}
    (sound,) = _ok(workbench, "/sound-effects/write", {"sounds": [door]})["sounds"]
    _ok(workbench, "/sound-effects/make", {"sounds": [sound], "takes": 1})
    heard = until(lambda: get_json(workbench.base, "/sound-effects.json")["sounds"][0]["takes"])
    marked = _ok(workbench, "/sound-effects/mark", {"use": [{"take": heard[0]["id"]}]})
    return sound, marked["takes"][0]["library_id"]


def test_a_track_is_asked_about_each_time_and_sent_only_when_it_is_another(workbench, used):
    sound, track = used
    status, before, headers = _file(workbench, track)
    assert (status, headers["cache-control"]) == (200, "no-cache")

    held = {"If_None_Match": headers["etag"]}
    status, body, again = _file(workbench, track, **held)
    assert (status, body) == (304, b"")
    assert (again["etag"], again["cache-control"]) == (headers["etag"], "no-cache")

    louder = {"sounds": [{"id": sound, "processing": {"level": -20}}]}
    assert len(_ok(workbench, "/sound-effects/write", louder)["processed"]) == 1
    status, after, _ = _file(workbench, track, **held)
    assert status == 200 and after != before

    # A player asks for a part of it, and is still told whose part that is.
    status, part, ranged = _file(workbench, track, Range="bytes=0-3")
    assert (status, part, ranged["cache-control"]) == (206, after[:4], "no-cache")


def test_a_picture_is_kept_for_an_hour_as_before(workbench):
    picture = render(workbench, count=1)[0]
    (kept,) = _ok(workbench, "/library/keep", {"render_ids": [picture["id"]]})["ids"]
    status, _, headers = _file(workbench, kept)
    assert (status, headers["cache-control"]) == (200, "max-age=3600")
