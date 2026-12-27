"""The voice server (ADR 0014): one that answers is used as it is, the saved copy is started and
ends with the workbench, and why it was not says so. The copy here is a small server that answers
a health as smidja-voice does, run as a program of its own."""

from __future__ import annotations

import socket
import sys
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest
from conftest import features_on, get_json, post_json

from asset_workbench import platforms
from asset_workbench.services import voice_server
from asset_workbench.services.settings_service import SettingsService
from asset_workbench.services.voice_server import LOG, VoiceServer
from sprite_workbench.web.errors import Invalid

COPY = """
import http.server, json, os, sys

print("said on the way", flush=True)
if os.path.exists("broken"):
    sys.exit("the graphics card is gone")
HEALTH = {
    "status": "ok", "version": "0.1.0", "api": "v1", "engine": "a stand-in", "missing": [],
    "key": "SMIDJA_VOICE_KEY" in os.environ, "loaded": None,
    "waiting": 0, "languages": ["english"], "speakers": ["serena"],
}


class Answers(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(HEALTH).encode())


assert sys.argv[1:3] == ["serve", "--port"]
http.server.HTTPServer(("127.0.0.1", int(sys.argv[3])), Answers).serve_forever()
"""


@pytest.fixture
def address() -> str:
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        return f"http://127.0.0.1:{free.getsockname()[1]}"


@pytest.fixture
def copy(tmp_path: Path) -> Path:
    folder = tmp_path / "smidja-voice"
    (folder / "smidja_voice").mkdir(parents=True)
    (folder / "smidja_voice" / "cli.py").write_text(COPY, encoding="utf-8")
    return folder


@pytest.fixture
def settings(tmp_path: Path, workbench, address: str, copy: Path) -> SettingsService:
    made = SettingsService(tmp_path / "settings.json", workbench.key_store)
    made.update({"voice_address": address, "voice_folder": str(copy)})
    return made


@pytest.fixture
def server(settings: SettingsService) -> Iterator[VoiceServer]:
    """The server of a home of its own; its copy runs on the interpreter of these tests."""
    here = platforms.current()

    class Programs(type(here.programs)):
        def python_in(self, environment: Path) -> Path:
            return Path(sys.executable)

    made = VoiceServer(settings, replace(here, programs=Programs()))
    yield made
    made.stop()


def test_the_saved_copy_is_started_and_stopped(server, monkeypatch):
    # A key set for another use of smidja-voice is not this server's.
    monkeypatch.setenv("SMIDJA_VOICE_KEY", "somebody else's")
    assert server.health().status == "down"
    assert server.start().status == "ok"
    server.stop()
    assert server.health().status == "down"


def test_one_that_answers_is_left_to_whoever_started_it(server, settings):
    server.start()
    other = VoiceServer(settings)
    assert other.start().status == "ok"
    other.stop()
    assert server.health().status == "ok"


def test_a_copy_that_ends_at_once_says_its_last_line(server, settings, copy):
    (copy / "broken").touch()
    with pytest.raises(Invalid, match="the graphics card is gone"):
        server.start()
    said = settings.path.with_name(LOG).read_text(encoding="utf-8")
    assert "said on the way" in said


def test_a_copy_that_does_not_answer_in_time_is_stopped(server, monkeypatch):
    monkeypatch.setattr(voice_server, "STARTS_S", 0.0)
    with pytest.raises(Invalid, match="no answer within"):
        server.start()
    assert server.health().status == "down"


def test_what_cannot_be_started_says_why(workbench, address, tmp_path):
    def start(**changes: str) -> str:
        post_json(workbench.base, "/settings", {"voice_address": address, **changes})
        status, said = post_json(workbench.base, "/voice-server/start", {})
        assert status == 400
        return said["code"]

    assert start() == "voice.no_folder"
    assert start(voice_folder=str(tmp_path)) == "voice.not_installed"
    assert start(voice_address="http://192.0.2.7:8645") == "voice.not_here"


def test_its_check_is_there_while_voices_are_on_and_says_why_it_is_down(workbench, address):
    def checks() -> dict[str, dict[str, object]]:
        return {each["id"]: each for each in get_json(workbench.base, "/checks")["checks"]}

    assert "voice_server" not in checks()
    features_on(workbench.base, "voices")
    post_json(workbench.base, "/settings", {"voice_address": address})
    assert checks()["voice_server"]["every"] == 5
    _, answered = post_json(workbench.base, "/checks/voice_server/run", {})
    assert answered["last"]["error"]["code"] == "voice.server_down"
    assert "not running at" in answered["last"]["message"]
