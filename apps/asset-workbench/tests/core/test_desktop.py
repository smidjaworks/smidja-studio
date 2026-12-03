import json
import socket
import sys
import threading
import urllib.request

import pytest
from conftest import until

from asset_workbench import desktop
from asset_workbench.keystore import InMemoryKeyStore
from asset_workbench.services import updates


@pytest.fixture
def running(tmp_path):
    """The desktop program's server, serving in its thread, without the tray."""
    app = desktop.Desktop(key_store=InMemoryKeyStore())
    app.start()
    yield app
    app.stop()


def test_a_lock_naming_a_running_workbench_gives_its_address(running, tmp_path):
    lock = tmp_path / desktop.LOCK_FILENAME
    desktop.claim(lock, running.port)

    assert desktop.running_url(lock) == running.url


@pytest.mark.parametrize("content", [None, "", "not a port", "1"])
def test_a_missing_garbled_or_stale_lock_names_nothing(tmp_path, content):
    lock = tmp_path / desktop.LOCK_FILENAME
    if content is not None:
        lock.write_text(content, encoding="utf-8")

    assert desktop.running_url(lock) is None


def test_release_leaves_a_lock_another_start_has_taken(tmp_path):
    lock = tmp_path / desktop.LOCK_FILENAME
    desktop.claim(lock, 1000)
    desktop.claim(lock, 2000)

    desktop.release(lock, 1000)
    assert lock.read_text(encoding="utf-8") == "2000"
    desktop.release(lock, 2000)
    assert not lock.exists()


def test_stop_ends_the_server_and_its_thread(running):
    with urllib.request.urlopen(running.url + "settings.json", timeout=5) as answer:
        assert answer.status == 200

    running.stop()

    assert running.stopped.is_set()
    with pytest.raises(OSError):
        urllib.request.urlopen(running.url, timeout=1)


def test_the_pages_own_quit_ends_the_server_too(running):
    request = urllib.request.Request(running.url + "quit", data=b"", method="POST")
    urllib.request.urlopen(request, timeout=5).close()

    assert running.stopped.wait(5)


def test_without_a_console_output_goes_to_the_log(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", None)

    desktop.log_to_file(tmp_path / "logs")
    print("hello", file=sys.stderr)
    sys.stderr.close()

    assert (tmp_path / "logs" / desktop.LOG_FILENAME).read_text(encoding="utf-8") == "hello\n"


def test_the_logo_is_drawn_from_the_pages_svg():
    picture = desktop.logo(128)

    assert picture.size == (128, 128)
    assert picture.getpixel((0, 0))[3] == 0  # transparent around the anvil
    assert picture.getpixel((60, 60)) == (0xE2, 0x79, 0x3F, 255)  # the anvil's orange


@pytest.mark.parametrize("named", [True, False])
def test_main_exits_with_the_update_code_when_a_setup_waits_for_the_launcher(
    tmp_path, monkeypatch, named
):
    monkeypatch.setenv("ASSET_WORKBENCH_HOME", str(tmp_path))
    monkeypatch.setenv("ASSET_WORKBENCH_RELEASES", "http://127.0.0.1:9/latest")

    def tray(running, home):
        # What POST /updates/install leaves behind when the page asks for the update.
        if named:
            (home / "updates").mkdir(exist_ok=True)
            (home / "updates" / "pending.txt").write_text("SmidjaStudio-Setup-9.0.0.exe")

    monkeypatch.setattr(desktop, "tray", tray)
    assert desktop.main(["--no-browser"]) == (updates.EXIT_UPDATE if named else 0)


def test_busy_says_nothing_runs_while_nothing_does(running):
    with urllib.request.urlopen(running.url + "busy", timeout=5) as answer:
        assert json.load(answer) == {"busy": None}


def test_for_the_window_it_serves_on_the_port_asked_with_no_tray_until_quit(tmp_path, monkeypatch):
    monkeypatch.setenv("ASSET_WORKBENCH_HOME", str(tmp_path))
    monkeypatch.setenv("ASSET_WORKBENCH_RELEASES", "http://127.0.0.1:9/latest")
    monkeypatch.setattr(
        desktop, "tray", lambda running, home: pytest.fail("the window owns the tray")
    )
    monkeypatch.setattr(
        desktop.webbrowser, "open", lambda url: pytest.fail("the window shows the page")
    )
    port = free_port()
    exit_code: list[int] = []
    serving = threading.Thread(
        target=lambda: exit_code.append(desktop.main(["--shell", "--port", str(port)]))
    )
    serving.start()

    url = f"http://127.0.0.1:{port}/"
    until(lambda: desktop.running_url(tmp_path / desktop.LOCK_FILENAME) == url, seconds=20)
    urllib.request.urlopen(
        urllib.request.Request(url + "quit", data=b"", method="POST"), timeout=5
    ).close()
    serving.join(10)

    assert exit_code == [0]
    assert not (tmp_path / desktop.LOCK_FILENAME).exists()


def test_for_the_window_a_running_copy_is_not_handed_the_start(running, tmp_path, monkeypatch):
    # The window keeps one copy itself; a lock another start left never turns this into a no-op.
    monkeypatch.setenv("ASSET_WORKBENCH_HOME", str(tmp_path))
    monkeypatch.setenv("ASSET_WORKBENCH_RELEASES", "http://127.0.0.1:9/latest")
    lock = tmp_path / desktop.LOCK_FILENAME
    desktop.claim(lock, running.port)
    monkeypatch.setattr(
        desktop.webbrowser, "open", lambda url: pytest.fail("handed to the running copy")
    )
    port = free_port()
    serving = threading.Thread(target=desktop.main, args=(["--shell", "--port", str(port)],))
    serving.start()

    url = until(
        lambda: (
            desktop.running_url(lock) if lock.read_text(encoding="utf-8") == str(port) else None
        ),
        seconds=20,
    )
    urllib.request.urlopen(
        urllib.request.Request(url + "quit", data=b"", method="POST"), timeout=5
    ).close()
    serving.join(10)
    assert not serving.is_alive()


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]
