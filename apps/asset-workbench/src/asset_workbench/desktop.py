"""The server for the installed app's window: served in a thread until ``POST /quit``.

The window (``apps/desktop-shell``) starts it as ``pythonw -m asset_workbench.desktop --shell
--port N``, with no console: the window owns the tray, the one running copy and the browser.
``desktop.lock`` in the home holds the port it serves on (the installer's smoke test finds it
there). Output that would go to a console goes to ``logs/desktop.log``. From a checkout,
``task run`` shows ``asset-workbench`` in the window instead (``scripts/run-window.py``).
"""

from __future__ import annotations

import argparse
import sys
import threading
from pathlib import Path

from . import settings
from .server import studio_server
from .services import updates
from .studio import Studio

LOCK_FILENAME = "desktop.lock"
LOG_FILENAME = "desktop.log"
# A log past this is started afresh at the next start, rather than rotated.
LOG_LIMIT = 1_000_000


def lock_path() -> Path:
    return settings.home() / LOCK_FILENAME


def claim(lock: Path, port: int) -> None:
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text(str(port), encoding="utf-8")


def release(lock: Path, port: int) -> None:
    """Remove the lock, unless another start has taken it over since."""
    try:
        if lock.read_text(encoding="utf-8").strip() == str(port):
            lock.unlink()
    except OSError:
        pass


def log_to_file(folder: Path) -> None:
    """Under pythonw there is no stdout or stderr; write both to a log in ``folder``."""
    if sys.stdout is not None and sys.stderr is not None:
        return
    folder.mkdir(parents=True, exist_ok=True)
    log = folder / LOG_FILENAME
    mode = "w" if log.exists() and log.stat().st_size > LOG_LIMIT else "a"
    stream = open(log, mode, encoding="utf-8", buffering=1)  # noqa: SIM115 -- open for the process
    sys.stdout = sys.stdout or stream
    sys.stderr = sys.stderr or stream


class Desktop:
    """The server serving in a thread, until ``stop`` or the page's own quit."""

    def __init__(self, studio: Studio | None = None, *, port: int = 0, **server_options) -> None:
        self.server = studio_server(studio, port=port, **server_options)
        self.port = self.server.server_address[1]
        self.url = f"http://127.0.0.1:{self.port}/"
        self._thread = threading.Thread(target=self._serve, name="workbench-server", daemon=True)
        self.stopped = threading.Event()

    def _serve(self) -> None:
        try:
            self.server.serve_forever()
        finally:
            self.server.server_close()
            self.stopped.set()

    def start(self) -> None:
        self._thread.start()

    def stop(self, timeout: float = 5) -> None:
        self.server.request_stop()
        self._thread.join(timeout)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m asset_workbench.desktop",
        description="Serve the workbench for the desktop window, until POST /quit.",
    )
    parser.add_argument(
        "input",
        type=Path,
        nargs="?",
        help="a workspace folder to open as a project",
    )
    parser.add_argument(
        "--shell", action="store_true", help="what the window passes; the only way this serves"
    )
    parser.add_argument(
        "--port", type=int, default=0, help="the port to serve on (default: a free one)"
    )
    return parser


def opened_studio(folder: Path | None) -> Studio | None:
    """The workspace ``folder`` opened as a project, or None when there is none or it fails."""
    if folder is None or not folder.is_dir():
        return None
    try:
        return Studio.opened_on(folder.resolve())
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        print(f"error: could not open {folder}: {exc}", file=sys.stderr)
        return None


def main(argv: list[str] | None = None) -> int:
    home = settings.home()
    log_to_file(home / "logs")
    args = build_parser().parse_args(argv)

    lock = lock_path()
    desktop = Desktop(opened_studio(args.input), port=args.port)
    claim(lock, desktop.port)
    try:
        desktop.start()
        print(f"serving at {desktop.url}", file=sys.stderr)
        desktop.stopped.wait()
    finally:
        desktop.stop()
        release(lock, desktop.port)
    # Settings › updates asked to install: the window starts the setup once this has exited.
    return updates.EXIT_UPDATE if updates.pending(home) else 0


if __name__ == "__main__":
    raise SystemExit(main())
