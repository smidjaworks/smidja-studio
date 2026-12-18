"""Whether a newer Smidja Studio is out, and installing it (update check canvas 2026-10-28, A + B2 + C1).

The repository's latest release on GitHub is the feed (``ASSET_WORKBENCH_RELEASES`` points it
elsewhere, which is how the tests and a trial upgrade serve their own). Its tag names the version
and its assets carry the setup exe and a ``<setup>.sha256`` beside it. What was learned is kept in
``updates.json`` in the home, so a restart neither asks again at once nor forgets a skipped version.

Installing is for a copy the Windows setup installed. The setup is downloaded into
``updates/`` in the home and checked against its checksum, the home's databases are copied
aside, the setup's name is written to ``updates/pending.txt`` and the server stops; the desktop
program then exits with ``EXIT_UPDATE`` and its window (``Smidja Studio.exe``) starts the setup,
quiet and told to start the app again. The window does it, not the server: a child of the
server dies with it, inside the window's job or any job above it. A source checkout is told
what to type instead.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import re
import sqlite3
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from sprite_workbench.web.errors import Conflict, Invalid
from workbench_core.jsonstore import JsonFile

from .. import projects
from ..projectdir import DIRNAME
from ..settings_registry import UPDATE_CHECKS
from .settings_service import SettingsService

FEED = "https://api.github.com/repos/smidjaworks/smidja-studio/releases/latest"
FEED_ENV = "ASSET_WORKBENCH_RELEASES"
RELEASES_PAGE = "https://github.com/smidjaworks/smidja-studio/releases"
FILENAME = "updates.json"
# How often "once a day" means, and how long a check may take before it is called offline.
DAY = 24 * 60 * 60
TIMEOUT = 8
SETUP = re.compile(r"^SmidjaStudio-Setup-[\w.+-]+\.exe$")
VERSION = re.compile(r"(\d+)\.(\d+)\.(\d+)(.*)")
# The exit code that asks the window to start the pending setup (apps/desktop-shell,
# internal/update), the file naming it, and how the window says it started the server.
EXIT_UPDATE = 75
PENDING = "pending.txt"
LAUNCHER_ENV = "SMIDJA_LAUNCHER"


def current_version() -> str:
    try:
        return importlib.metadata.version("asset-workbench")
    except importlib.metadata.PackageNotFoundError:
        return "0.0.0"


def version_key(version: str) -> tuple:
    """``1.10.0`` after ``1.9.0``; a suffix (``1.1.0.dev``, ``1.1.0rc1``) before its release."""
    found = VERSION.search(version or "")
    if not found:
        return (0, 0, 0, 0, "")
    major, minor, patch, rest = found.groups()
    return (int(major), int(minor), int(patch), 0 if rest else 1, rest)


def install_kind() -> str:
    """``setup`` (the Windows setup's bundled Python), ``source`` (a git checkout) or ``package``."""
    if any(Path(sys.executable).parent.glob("python*._pth")):
        return "setup"
    if checkout() is not None:
        return "source"
    return "package"


def install_folder() -> Path:
    """The folder the setup installed into: ``runtime\\pythonw.exe``'s parent's parent."""
    return Path(sys.executable).resolve().parent.parent


def other_copies(folder: Path) -> list[int]:
    """The processes running an exe from ``folder`` but this one and its launcher: another
    copy's server or launcher. The setup cannot close them (they have no window) and gives up."""
    if sys.platform != "win32":
        return []
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    pids = (wintypes.DWORD * 4096)()
    got = wintypes.DWORD()
    if not kernel32.K32EnumProcesses(pids, ctypes.sizeof(pids), ctypes.byref(got)):
        return []
    inside = str(folder.resolve()).lower().rstrip("\\") + "\\"
    mine = {os.getpid(), os.getppid()}
    found = []
    for pid in pids[: got.value // ctypes.sizeof(wintypes.DWORD)]:
        if not pid or pid in mine:
            continue
        handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            continue
        try:
            name = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(len(name))
            asked = kernel32.QueryFullProcessImageNameW(handle, 0, name, ctypes.byref(size))
            if asked and name.value.lower().startswith(inside):
                found.append(pid)
        finally:
            kernel32.CloseHandle(handle)
    return found


def checkout() -> Path | None:
    """The git checkout this code runs from, or None."""
    for folder in Path(__file__).resolve().parents:
        if (folder / ".git").exists():
            return folder
    return None


def fetch(url: str, timeout: float = TIMEOUT) -> bytes:
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "smidja-studio"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as answer:
        return answer.read()


def pending(home: Path) -> bool:
    """Whether a setup waits for the launcher to start it."""
    return (home / "updates" / PENDING).is_file()


def stop_server(app) -> None:
    server = getattr(app.state, "server", None)
    if server is not None:
        threading.Timer(0.3, server.request_stop).start()


# No download: what the state starts as, and goes back to on a cancel.
_IDLE = {"state": "idle", "done": 0, "total": 0, "error": None, "file": None}


class Updates:
    """The update check and the download, for the whole app; ``status()`` is what the page sees."""

    def __init__(
        self, home: Path, settings: SettingsService, *, version: str | None = None
    ) -> None:
        self.home = home
        self.settings = settings
        self.version = version or current_version()
        self.file = JsonFile(home / FILENAME, dict, sort_keys=True)
        self._lock = threading.Lock()
        self._checking = False
        self._checked_this_run = False
        self._download = dict(_IDLE)
        # Which download is the current one: each has its own number, and a worker whose number
        # is no longer it (cancelled, or another download started since) stops and changes nothing.
        self._generation = 0
        # A setup named and never started (the launcher was not there to start it).
        (home / "updates" / PENDING).unlink(missing_ok=True)
        self._after_install()

    # ---- what is known ----

    def _read(self) -> dict:
        try:
            return self.file.read()
        except (OSError, ValueError):
            return {}

    def _change(self, **fields) -> dict:
        with self._lock:
            data = self._read()
            data.update(fields)
            self.file.write(data)
            return data

    def _after_install(self) -> None:
        """An install this app started: say it worked, or that it did not."""
        data = self._read()
        installing = data.pop("installing", None)
        if not installing:
            return
        if version_key(self.version) >= version_key(installing["to"]):
            data["updated"] = {"from": installing["from"], "to": self.version}
            data.pop("install_error", None)
            data.pop("install_failed", None)
        else:
            data["install_error"] = (
                f"the setup for {installing['to']} did not finish; this is still {self.version}"
            )
            # What the page says it from, in its own language.
            data["install_failed"] = {"to": installing["to"]}
        self.file.write(data)

    def check_setting(self) -> str:
        value = self.settings.get().get("update_check", "day")
        return value if value in UPDATE_CHECKS else "day"

    def status(self) -> dict:
        data = self._read()
        latest = data.get("latest")
        kind = install_kind()
        state = self._state(data, latest)
        where = checkout() if kind == "source" else None
        return {
            "version": self.version,
            "install": kind,
            "checkout": str(where) if where else None,
            "check": self.check_setting(),
            "state": state,
            "checked_at": data.get("checked_at"),
            "latest": latest,
            "skipped": data.get("skipped"),
            "error": data.get("error"),
            "download": dict(self._download, file=None),
            "updated": data.get("updated"),
            "install_error": data.get("install_error"),
            "install_failed": data.get("install_failed"),
            "releases": RELEASES_PAGE,
        }

    def _state(self, data: dict, latest: dict | None) -> str:
        if self._checking:
            return "checking"
        if data.get("error"):
            return "offline"
        if data.get("none"):
            return "no_releases"
        if not latest:
            return "off" if self.check_setting() == "never" else "unchecked"
        mine, theirs = version_key(self.version), version_key(latest["version"])
        if theirs > mine:
            return "skipped" if data.get("skipped") == latest["version"] else "out"
        return "ahead" if mine > theirs else "up_to_date"

    # ---- asking ----

    def due(self) -> bool:
        how = self.check_setting()
        if how == "never":
            return False
        if how == "start":
            return not self._checked_this_run
        last = self._read().get("checked_at") or 0
        return time.time() - last > DAY

    def check(self, *, force: bool = False) -> dict:
        """Ask the feed now (``force``), or only when the check setting says it is time."""
        if not force and not self.due():
            return self.status()
        with self._lock:
            if self._checking:
                busy = True
            else:
                busy, self._checking = False, True
        if busy:
            return self.status()
        try:
            found = self._ask()
        finally:
            self._checking = False
            self._checked_this_run = True
        self._change(checked_at=time.time(), **found)
        return self.status()

    def _ask(self) -> dict:
        feed = os.environ.get(FEED_ENV) or FEED
        host = urllib.parse.urlparse(feed).netloc or feed
        try:
            release = json.loads(fetch(feed))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return {"latest": None, "none": True, "error": None}
            return {"error": f"{host} answered {e.code} {e.reason}"}
        except (OSError, ValueError) as e:
            reason = getattr(e, "reason", None) or e
            return {"error": f"could not reach {host}: {reason}"}
        return {"latest": _release(release), "none": False, "error": None}

    def skip(self, version: str) -> dict:
        self._change(skipped=version)
        return self.status()

    def unskip(self) -> dict:
        self._change(skipped=None)
        return self.status()

    def forget_updated(self) -> dict:
        self._change(updated=None, install_error=None, install_failed=None)
        return self.status()

    # ---- getting it ----

    def download(self) -> dict:
        latest = self._read().get("latest")
        if install_kind() != "setup":
            raise Conflict(
                "update.not_installed",
                "this copy was not installed with the setup; update it where it runs from",
            )
        if not latest or version_key(latest["version"]) <= version_key(self.version):
            raise Conflict("update.none", "there is no newer version to download")
        if not latest.get("setup") or not latest.get("checksum"):
            raise Conflict(
                "update.no_setup",
                "release {version} has no setup and checksum to download",
                version=latest["version"],
            )
        with self._lock:
            if self._download["state"] == "downloading":
                return self.status()
            self._generation += 1
            generation = self._generation
            self._download = {
                "state": "downloading",
                "done": 0,
                "total": latest["setup"]["size"],
                "error": None,
                "file": None,
                "version": latest["version"],
            }
        threading.Thread(
            target=self._fetch_setup,
            args=(latest, generation),
            name="update-download",
            daemon=True,
        ).start()
        return self.status()

    def cancel(self) -> dict:
        """Stop the download under way (its worker stops at its next chunk and throws its part
        away) or forget a finished one; a download asked for next starts afresh."""
        with self._lock:
            self._generation += 1
            self._download = dict(_IDLE)
        return self.status()

    def _current(self, generation: int) -> bool:
        return self._generation == generation

    def _settle(self, generation: int, **change) -> None:
        """Change the download's state, when ``generation`` is still the current download."""
        with self._lock:
            if self._current(generation):
                self._download.update(change)

    def _fetch_setup(self, latest: dict, generation: int) -> None:
        folder = self.home / "updates"
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / latest["setup"]["name"]
        # A part file of its own: a worker still finishing a chunk never writes into the next's.
        part = target.with_name(f"{target.name}.{generation}.part")
        try:
            want = fetch(latest["checksum"]).decode("utf-8", "replace").split()[0].lower()
            digest = hashlib.sha256()
            request = urllib.request.Request(
                latest["setup"]["url"], headers={"User-Agent": "smidja-studio"}
            )
            with (
                urllib.request.urlopen(request, timeout=TIMEOUT * 4) as answer,
                open(part, "wb") as out,
            ):
                while chunk := answer.read(1 << 16):
                    if not self._current(generation):
                        raise InterruptedError
                    out.write(chunk)
                    digest.update(chunk)
                    with self._lock:
                        if self._current(generation):
                            self._download["done"] += len(chunk)
            if digest.hexdigest() != want:
                raise Invalid(
                    "update.checksum",
                    "the download of {name} does not match its checksum",
                    name=target.name,
                )
            with self._lock:
                if not self._current(generation):
                    raise InterruptedError
                part.replace(target)
                self._download.update(state="ready", file=str(target))
        except InterruptedError:
            part.unlink(missing_ok=True)
        except (OSError, ValueError, IndexError) as e:
            part.unlink(missing_ok=True)
            self._settle(generation, state="failed", error=str(getattr(e, "reason", None) or e))

    def install(self, busy: str | None) -> Path:
        """Copy the databases aside and name the setup for the launcher; the caller stops the server."""
        if self._download["state"] != "ready" or not self._download.get("file"):
            raise Conflict("update.not_downloaded", "download the new version first")
        if busy:
            raise Conflict("update.busy", "{what}; install once it is done", what=busy)
        setup = Path(self._download["file"])
        if not setup.is_file():
            raise Invalid(
                "update.setup_gone", "the downloaded setup is gone: {name}", name=setup.name
            )
        if not os.environ.get(LAUNCHER_ENV):
            raise Conflict(
                "update.cannot_start",
                "this copy was not started by Smidja Studio.exe; run {name} from {folder} yourself",
                name=setup.name,
                folder=str(setup.parent),
            )
        others = other_copies(install_folder())
        if others:
            raise Conflict(
                "update.other_copy",
                "another Smidja Studio runs from {folder}; close it (in the tray) and install again",
                folder=str(install_folder()),
            )
        self.back_up(self._download["version"])
        self._change(installing={"from": self.version, "to": self._download["version"]})
        (setup.parent / PENDING).write_text(setup.name, encoding="ascii")
        return setup

    def back_up(self, to: str) -> Path:
        """Each database the new version migrates, copied whole (SQLite's own backup):
        ``backups/<from>-before-<to>/`` holds the home's, and ``games/<id>/`` under it each
        listed game's own ``catalog.sqlite3``."""
        folder = self.home / "backups" / f"{self.version}-before-{to}"
        _copy_databases(self.home, folder)
        for game in _listed_games(self.home):
            _copy_databases(projects.work_root(game) / DIRNAME, folder / "games" / game["id"])
        return folder


def _listed_games(home: Path) -> list[dict]:
    try:
        return projects.load(home / "projects.json")
    except (OSError, ValueError):
        return []


def _copy_databases(source_folder: Path, folder: Path) -> None:
    """Every ``*.sqlite3`` in ``source_folder`` into ``folder``; a game gone from disk is skipped."""
    databases = sorted(source_folder.glob("*.sqlite3")) if source_folder.is_dir() else []
    if databases:
        folder.mkdir(parents=True, exist_ok=True)
    for db in databases:
        source = sqlite3.connect(db)
        target = sqlite3.connect(folder / db.name)
        try:
            source.backup(target)
        finally:
            target.close()
            source.close()


def _release(release: dict) -> dict:
    """What a GitHub release says that the page needs: version, notes, where, the setup."""
    tag = release.get("tag_name") or ""
    found = VERSION.search(tag)
    version = found.group(0) if found else tag
    assets = {a.get("name"): a for a in release.get("assets") or []}
    setup = next((a for name, a in assets.items() if name and SETUP.match(name)), None)
    checksum = assets.get(f"{setup['name']}.sha256") if setup else None
    return {
        "version": version,
        "tag": tag,
        "name": release.get("name") or tag,
        "notes": release.get("body") or "",
        "url": release.get("html_url") or RELEASES_PAGE,
        "published_at": release.get("published_at"),
        "setup": {
            "name": setup["name"],
            "url": setup.get("browser_download_url"),
            "size": setup.get("size") or 0,
        }
        if setup
        else None,
        "checksum": checksum.get("browser_download_url") if checksum else None,
    }
