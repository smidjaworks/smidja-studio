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
    """The window's server, serving in its thread."""
    app = desktop.Desktop(key_store=InMemoryKeyStore())
    app.start()
    yield app
    app.stop()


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


def test_busy_says_nothing_runs_while_nothing_does(running):
    with urllib.request.urlopen(running.url + "busy", timeout=5) as answer:
        assert json.load(answer) == {"busy": None}


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def serve_for_the_window(home, monkeypatch, port: int) -> tuple[threading.Thread, list[int]]:
    """``main`` as the window starts it, in a thread; its exit code lands in the list."""
    monkeypatch.setenv("ASSET_WORKBENCH_HOME", str(home))
    monkeypatch.setenv("ASSET_WORKBENCH_RELEASES", "http://127.0.0.1:9/latest")
    exit_code: list[int] = []
    serving = threading.Thread(
        target=lambda: exit_code.append(desktop.main(["--shell", "--port", str(port)]))
    )
    serving.start()
    return serving, exit_code


def quit_server(url: str) -> None:
    urllib.request.urlopen(
        urllib.request.Request(url + "quit", data=b"", method="POST"), timeout=5
    ).close()


def lock_names(lock, port: int) -> bool:
    try:
        return lock.read_text(encoding="utf-8") == str(port)
    except OSError:
        return False


def test_it_serves_on_the_port_asked_names_it_in_the_lock_until_quit(tmp_path, monkeypatch):
    port = free_port()
    serving, exit_code = serve_for_the_window(tmp_path, monkeypatch, port)
    lock = tmp_path / desktop.LOCK_FILENAME

    until(lambda: lock_names(lock, port), seconds=20)
    url = f"http://127.0.0.1:{port}/"
    with urllib.request.urlopen(url + "health", timeout=5) as answer:  # bound before the lock
        assert answer.status == 200
    quit_server(url)
    serving.join(10)

    assert exit_code == [0]
    assert not lock.exists()


@pytest.mark.parametrize("named", [True, False])
def test_it_exits_with_the_update_code_when_a_setup_waits_for_the_window(
    tmp_path, monkeypatch, named
):
    port = free_port()
    serving, exit_code = serve_for_the_window(tmp_path, monkeypatch, port)
    until(lambda: lock_names(tmp_path / desktop.LOCK_FILENAME, port), seconds=20)
    if named:  # what POST /updates/install leaves behind when the page asks for the update
        (tmp_path / "updates").mkdir(exist_ok=True)
        (tmp_path / "updates" / "pending.txt").write_text("SmidjaStudio-Setup-9.0.0.exe")

    quit_server(f"http://127.0.0.1:{port}/")
    serving.join(10)

    assert exit_code == [updates.EXIT_UPDATE if named else 0]
