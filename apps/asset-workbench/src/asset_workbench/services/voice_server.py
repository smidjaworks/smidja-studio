"""The voice server (smidja-voice, a project of its own: ADR 0014): asked, and started here.

It runs on this computer at ``voice_address``. One that already answers there is used as it is,
whoever started it. *Start it* runs the copy in ``voice_folder`` by the interpreter of its own
environment, and a server started here ends with the workbench. What it printed last is in
``voice-server.log`` in the home, and its last line is what a failed start says.
"""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

from workbench_voice import Health, SmidjaVoice

from sprite_workbench.web.errors import Invalid

from ..platforms import Platform, current
from ..platforms.beside import Beside
from .settings_service import SettingsService

LOG = "voice-server.log"
# The first start reads several GB of libraries from the disk.
STARTS_S = 90.0
LOOK_S = 0.3
HERE = ("127.0.0.1", "localhost")
KEY = "SMIDJA_VOICE_KEY"


class VoiceServer:
    def __init__(self, settings: SettingsService, platform: Platform | None = None) -> None:
        self._settings = settings
        self._platform = platform or current()
        self._log = settings.path.with_name(LOG)
        self._starting = threading.Lock()
        self._started: Beside | None = None

    def service(self) -> SmidjaVoice:
        """The client of the server at the saved address."""
        return SmidjaVoice(str(self._settings.get()["voice_address"]))

    def health(self) -> Health:
        """Whether it answers and can speak; never raises."""
        return self.service().check()

    def start(self) -> Health:
        """Start the saved copy unless a server answers already, and wait until it does."""
        with self._starting:
            health = self.health()
            if health.status != "down":
                return health
            command, folder = self._command()
            self.stop()
            # A key is asked of other callers: this workbench has none to give.
            env = {name: value for name, value in os.environ.items() if name.upper() != KEY}
            self._started = self._platform.processes.run_beside(
                command, cwd=folder, env=env, says=self._log
            )
            return self._answered(self._started)

    def stop(self) -> None:
        """End the server started here, if one runs; another's is left alone."""
        started, self._started = self._started, None
        if started is not None and not started.has_ended():
            started.stop()

    def _command(self) -> tuple[list[str], Path]:
        """How the saved copy is started, or why it cannot be."""
        saved = self._settings.get()
        address = str(saved["voice_address"])
        at = urlsplit(address)
        if at.hostname not in HERE:
            raise Invalid(
                "voice.not_here",
                "{address} is not on this computer, so the voice server there cannot be started",
                address=address,
            )
        if not saved["voice_folder"]:
            raise Invalid("voice.no_folder", "say where smidja-voice is installed first")
        folder = Path(str(saved["voice_folder"]))
        python = self._platform.programs.python_in(folder / ".venv")
        if not python.is_file():
            raise Invalid(
                "voice.not_installed",
                "smidja-voice is not set up in {folder}: run uv sync --extra qwen there",
                folder=str(folder),
            )
        port = str(at.port or 80)
        return [str(python), "-m", "smidja_voice.cli", "serve", "--port", port], folder

    def _answered(self, started: Beside) -> Health:
        ends = time.monotonic() + STARTS_S
        while time.monotonic() < ends:
            health = self.health()
            if health.status != "down":
                return health
            if started.has_ended():
                raise _not_started(self._last_line())
            time.sleep(LOOK_S)
        self.stop()
        raise _not_started(f"no answer within {STARTS_S:.0f} s")

    def _last_line(self) -> str:
        said = self._log.read_text(encoding="utf-8", errors="replace").split("\n")
        return next((line.strip() for line in reversed(said) if line.strip()), "it ended at once")


def _not_started(why: str) -> Invalid:
    return Invalid("voice.not_started", "the voice server did not start: {why}", why=why)
