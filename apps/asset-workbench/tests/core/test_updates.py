"""The update check (settings › updates): the release feed asked, a newer version told, skipped,
downloaded against its checksum and installed. A local server stands in for GitHub."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from conftest import get_json, post_json, until

from asset_workbench.services import updates

SETUP = b"MZ pretend setup" * 1000


class Feed:
    """GitHub's latest release and its assets, served from a dict of path -> bytes."""

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        # Set to an event to hold a setup's download halfway until it is set.
        self.held: threading.Event | None = None
        feed = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802 -- http.server's name
                body = feed.files.get(self.path)
                self.send_response(404 if body is None else 200)
                self.end_headers()
                if body is not None and feed.held is not None and self.path.endswith(".exe"):
                    half = len(body) // 2
                    self.wfile.write(body[:half])
                    self.wfile.flush()
                    feed.held.wait(10)
                    body = body[half:]
                self.wfile.write(body or b"{}")

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def release(self, version: str, *, checksum: bytes | None = None, setup: bool = True) -> None:
        name = f"SmidjaStudio-Setup-{version}.exe"
        assets = []
        if setup:
            self.files[f"/{name}"] = SETUP
            digest = checksum or hashlib.sha256(SETUP).hexdigest().encode()
            self.files[f"/{name}.sha256"] = digest + b"  " + name.encode()
            assets = [
                {"name": name, "size": len(SETUP), "browser_download_url": f"{self.base}/{name}"},
                {"name": f"{name}.sha256", "browser_download_url": f"{self.base}/{name}.sha256"},
            ]
        self.files["/latest"] = json.dumps(
            {
                "tag_name": f"asset-workbench-v{version}",
                "name": f"Smidja Studio {version}",
                "body": "- the sentence writer reads the board",
                "html_url": f"{self.base}/release",
                "assets": assets,
            }
        ).encode()


@pytest.fixture
def feed(monkeypatch):
    found = Feed()
    monkeypatch.setenv(updates.FEED_ENV, f"{found.base}/latest")
    yield found
    found.server.shutdown()


@pytest.fixture
def installed(monkeypatch):
    """This copy as the Windows setup installed it, started by its launcher; a stop is written down."""
    stopped = []
    monkeypatch.setattr(updates, "install_kind", lambda: "setup")
    monkeypatch.setenv(updates.LAUNCHER_ENV, "1")
    monkeypatch.setattr(updates, "stop_server", lambda app: stopped.append(True))
    monkeypatch.setattr(updates, "other_copies", lambda folder: [])
    return stopped


def _version(workbench) -> str:
    return get_json(workbench.base, "/updates")["version"]


def _wait_download(workbench, state="ready"):
    return until(
        lambda: (
            (answer := get_json(workbench.base, "/updates"))["download"]["state"] == state
            and answer
        )
    )


@pytest.mark.parametrize(
    ("older", "newer"),
    [("1.0.0", "1.0.1"), ("1.9.0", "1.10.0"), ("1.1.0.dev0", "1.1.0"), ("1.1.0rc1", "1.1.0")],
)
def test_versions_compare_by_number_and_a_suffix_comes_before_its_release(older, newer):
    assert updates.version_key(older) < updates.version_key(newer)


def test_a_newer_release_is_out_with_its_notes_and_setup(workbench, feed):
    feed.release("9.0.0")
    answer = post_json(workbench.base, "/updates/check", {})[1]
    assert answer["state"] == "out"
    assert answer["latest"]["version"] == "9.0.0"
    assert answer["latest"]["notes"] == "- the sentence writer reads the board"
    assert answer["latest"]["setup"]["name"] == "SmidjaStudio-Setup-9.0.0.exe"
    assert answer["checked_at"]


def test_the_same_version_is_up_to_date_and_an_older_one_is_behind_this(workbench, feed):
    feed.release(_version(workbench))
    assert post_json(workbench.base, "/updates/check", {})[1]["state"] == "up_to_date"
    feed.release("0.0.1")
    assert post_json(workbench.base, "/updates/check", {})[1]["state"] == "ahead"


def test_no_release_yet_is_said_plainly(workbench, feed):
    answer = post_json(workbench.base, "/updates/check", {})[1]
    assert answer["state"] == "no_releases" and answer["error"] is None


def test_an_unreachable_feed_is_offline_with_the_reason(workbench, monkeypatch):
    monkeypatch.setenv(updates.FEED_ENV, "http://127.0.0.1:9/latest")
    answer = post_json(workbench.base, "/updates/check", {})[1]
    assert answer["state"] == "offline"
    assert answer["error"].startswith("could not reach 127.0.0.1:9")


def test_a_skipped_version_is_quiet_until_a_newer_one(workbench, feed):
    feed.release("9.0.0")
    post_json(workbench.base, "/updates/check", {})
    assert post_json(workbench.base, "/updates/skip", {"version": "9.0.0"})[1]["state"] == "skipped"
    feed.release("9.0.1")
    assert post_json(workbench.base, "/updates/check", {})[1]["state"] == "out"
    post_json(workbench.base, "/updates/skip", {"version": "9.0.1"})
    assert post_json(workbench.base, "/updates/unskip", {})[1]["state"] == "out"


def test_the_automatic_check_asks_once_a_day_and_never_when_turned_off(workbench, feed):
    feed.release("9.0.0")
    assert get_json(workbench.base, "/updates?auto=true")["state"] == "out"
    feed.release("9.0.1")
    # Asked a moment ago: not again until a day has gone by.
    assert get_json(workbench.base, "/updates?auto=true")["latest"]["version"] == "9.0.0"
    assert post_json(workbench.base, "/settings", {"update_check": "never"})[0] == 200
    assert get_json(workbench.base, "/updates?auto=true")["latest"]["version"] == "9.0.0"
    assert post_json(workbench.base, "/updates/check", {})[1]["latest"]["version"] == "9.0.1"


def test_an_unknown_check_setting_is_refused(workbench):
    status, answer = post_json(workbench.base, "/settings", {"update_check": "hourly"})
    assert status == 400 and answer["code"] == "settings.update_check_unknown"


def test_a_source_checkout_is_not_offered_the_setup(workbench, feed, monkeypatch):
    monkeypatch.setattr(updates, "install_kind", lambda: "source")
    feed.release("9.0.0")
    post_json(workbench.base, "/updates/check", {})
    status, answer = post_json(workbench.base, "/updates/download", {})
    assert status == 409 and answer["code"] == "update.not_installed"


def test_the_setup_is_downloaded_checked_and_named_for_the_launcher_and_the_server_stops(
    workbench, feed, installed
):
    feed.release("9.0.0")
    post_json(workbench.base, "/updates/check", {})
    assert post_json(workbench.base, "/updates/download", {})[0] == 200
    answer = _wait_download(workbench)
    assert answer["download"]["done"] == len(SETUP)
    setup = workbench.home / "updates" / "SmidjaStudio-Setup-9.0.0.exe"
    assert setup.read_bytes() == SETUP

    status, answer = post_json(workbench.base, "/updates/install", {})
    assert status == 200, answer
    assert installed == [True]
    assert (setup.parent / "pending.txt").read_text(encoding="ascii") == setup.name
    assert updates.pending(workbench.home)
    kept = json.loads((workbench.home / "updates.json").read_text(encoding="utf-8"))
    assert kept["installing"]["to"] == "9.0.0"


def test_a_copy_its_launcher_did_not_start_is_told_to_run_the_setup_itself(
    workbench, feed, installed, monkeypatch
):
    monkeypatch.delenv(updates.LAUNCHER_ENV)
    feed.release("9.0.0")
    post_json(workbench.base, "/updates/check", {})
    post_json(workbench.base, "/updates/download", {})
    _wait_download(workbench)
    status, answer = post_json(workbench.base, "/updates/install", {})
    assert status == 409 and answer["code"] == "update.cannot_start"
    assert answer["params"]["name"] == "SmidjaStudio-Setup-9.0.0.exe"
    assert not updates.pending(workbench.home) and installed == []


def test_a_download_that_does_not_match_its_checksum_is_thrown_away(workbench, feed, installed):
    feed.release("9.0.0", checksum=b"0" * 64)
    post_json(workbench.base, "/updates/check", {})
    post_json(workbench.base, "/updates/download", {})
    answer = _wait_download(workbench, "failed")
    assert "does not match its checksum" in answer["download"]["error"]
    assert not list((workbench.home / "updates").glob("*.exe*"))
    status, answer = post_json(workbench.base, "/updates/install", {})
    assert status == 409 and answer["code"] == "update.not_downloaded"


def test_a_download_asked_again_after_a_cancel_is_the_only_one_written(workbench, feed, installed):
    feed.release("9.0.0")
    feed.held = threading.Event()
    post_json(workbench.base, "/updates/check", {})
    post_json(workbench.base, "/updates/download", {})

    assert post_json(workbench.base, "/updates/cancel", {})[1]["download"]["state"] == "idle"
    assert post_json(workbench.base, "/updates/download", {})[0] == 200
    feed.held.set()

    answer = _wait_download(workbench)
    assert answer["download"]["done"] == len(SETUP)
    folder = workbench.home / "updates"
    assert (folder / "SmidjaStudio-Setup-9.0.0.exe").read_bytes() == SETUP
    for _ in range(200):  # the cancelled worker throws its own part away
        if not list(folder.glob("*.part")):
            break
        time.sleep(0.02)
    assert list(folder.glob("*.part")) == []


def test_a_release_without_a_setup_cannot_be_downloaded(workbench, feed, installed):
    feed.release("9.0.0", setup=False)
    post_json(workbench.base, "/updates/check", {})
    status, answer = post_json(workbench.base, "/updates/download", {})
    assert status == 409 and answer["code"] == "update.no_setup"


def test_installing_backs_the_home_databases_up_first(workbench, feed, installed):
    with sqlite3.connect(workbench.home / "audit.sqlite3") as db:
        db.execute("create table if not exists kept (n)")
        db.execute("insert into kept values (7)")
    feed.release("9.0.0")
    post_json(workbench.base, "/updates/check", {})
    post_json(workbench.base, "/updates/download", {})
    _wait_download(workbench)
    post_json(workbench.base, "/updates/install", {})
    (folder,) = (workbench.home / "backups").iterdir()
    assert folder.name.endswith("-before-9.0.0")
    with sqlite3.connect(folder / "audit.sqlite3") as db:
        assert db.execute("select n from kept").fetchall() == [(7,)]


def test_a_backup_holds_each_listed_game_s_own_catalog(tmp_path):
    from asset_workbench import projects
    from asset_workbench.services.settings_service import SettingsService

    game = tmp_path / "game"
    (game / ".asset-workbench").mkdir(parents=True)
    with sqlite3.connect(game / ".asset-workbench" / "catalog.sqlite3") as db:
        db.execute("create table kept (n)")
        db.execute("insert into kept values (3)")
    home = tmp_path / "home"
    home.mkdir()
    entry = projects.make_entry(game)
    gone = projects.make_entry(tmp_path / "gone")
    projects.save([entry, gone], home / "projects.json")

    folder = updates.Updates(home, SettingsService(home / "settings.json")).back_up("9.0.0")

    with sqlite3.connect(folder / "games" / entry["id"] / "catalog.sqlite3") as db:
        assert db.execute("select n from kept").fetchall() == [(3,)]
    assert not (folder / "games" / gone["id"]).exists()


def test_a_setup_named_and_never_started_is_forgotten_at_the_next_start(tmp_path):
    from asset_workbench.services.settings_service import SettingsService

    (tmp_path / "updates").mkdir()
    (tmp_path / "updates" / "pending.txt").write_text(
        "SmidjaStudio-Setup-9.0.0.exe", encoding="ascii"
    )
    updates.Updates(tmp_path, SettingsService(tmp_path / "settings.json"))
    assert not updates.pending(tmp_path)


def test_the_next_start_says_it_was_updated_or_that_it_was_not(tmp_path):
    from asset_workbench.services.settings_service import SettingsService

    settings = SettingsService(tmp_path / "settings.json")
    (tmp_path / "updates.json").write_text(
        json.dumps({"installing": {"from": "1.0.0", "to": "1.1.0"}}), encoding="utf-8"
    )
    told = updates.Updates(tmp_path, settings, version="1.1.0").status()
    assert told["updated"] == {"from": "1.0.0", "to": "1.1.0"}

    (tmp_path / "updates.json").write_text(
        json.dumps({"installing": {"from": "1.0.0", "to": "1.1.0"}}), encoding="utf-8"
    )
    failed = updates.Updates(tmp_path, settings, version="1.0.0").status()
    assert failed["updated"] is None
    assert failed["install_error"] == "the setup for 1.1.0 did not finish; this is still 1.0.0"
    assert failed["install_failed"] == {"to": "1.1.0"}


def test_the_updated_note_once_read_is_not_shown_again(tmp_path, workbench):
    from asset_workbench.services.settings_service import SettingsService

    settings = SettingsService(tmp_path / "settings.json")
    (tmp_path / "updates.json").write_text(
        json.dumps({"installing": {"from": "1.0.0", "to": "1.1.0"}}), encoding="utf-8"
    )
    told = updates.Updates(tmp_path, settings, version="1.1.0")
    assert told.status()["updated"] == {"from": "1.0.0", "to": "1.1.0"}

    read = told.forget_updated()

    assert read["updated"] is None and read["install_error"] is None
    assert read["install_failed"] is None
    assert updates.Updates(tmp_path, settings, version="1.1.0").status()["updated"] is None
    # Over HTTP, as the page says it was read.
    status, answer = post_json(workbench.base, "/updates/seen-updated", {})
    assert status == 200 and answer["updated"] is None


def test_installing_waits_for_what_is_running(workbench, feed, installed, monkeypatch):
    from asset_workbench.services.registry import Registry

    feed.release("9.0.0")
    post_json(workbench.base, "/updates/check", {})
    post_json(workbench.base, "/updates/download", {})
    _wait_download(workbench)
    monkeypatch.setattr(Registry, "busy", lambda self: "a render is running")
    status, answer = post_json(workbench.base, "/updates/install", {})
    assert status == 409 and answer["code"] == "update.busy"
    assert answer["message"] == "a render is running; install once it is done"
    assert installed == [] and not updates.pending(workbench.home)


def test_installing_waits_for_another_copy_running_from_the_same_folder(
    workbench, feed, installed, monkeypatch
):
    feed.release("9.0.0")
    post_json(workbench.base, "/updates/check", {})
    post_json(workbench.base, "/updates/download", {})
    _wait_download(workbench)
    monkeypatch.setattr(updates, "other_copies", lambda folder: [4242])
    status, answer = post_json(workbench.base, "/updates/install", {})
    assert status == 409 and answer["code"] == "update.other_copy"
    assert answer["params"]["folder"] == str(updates.install_folder())
    assert installed == [] and not updates.pending(workbench.home)


@pytest.mark.windows
@pytest.mark.skipif(sys.platform != "win32", reason="the setup's processes are Windows ones")
def test_another_process_running_an_exe_from_the_folder_is_found(tmp_path):
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        folder = Path(sys.executable).resolve().parent
        for _ in range(50):
            if child.pid in updates.other_copies(folder):
                break
            time.sleep(0.05)
        assert child.pid in updates.other_copies(folder)
        assert child.pid not in updates.other_copies(tmp_path)
    finally:
        child.kill()
        child.wait()


def test_an_updates_file_held_for_now_is_not_written_back_empty(tmp_path, monkeypatch):
    from asset_workbench.services.settings_service import SettingsService

    file = tmp_path / "updates.json"
    file.write_text(json.dumps({"skipped": "9.0.0", "checked_at": 5}), encoding="utf-8")
    told = updates.Updates(tmp_path, SettingsService(tmp_path / "settings.json"))
    before = file.read_bytes()

    def refuse(path):
        raise PermissionError(13, "held", str(path))

    monkeypatch.setattr("workbench_fs.jsonfile.read_text_shared", refuse)
    with pytest.raises(PermissionError):
        told.unskip()
    assert file.read_bytes() == before
