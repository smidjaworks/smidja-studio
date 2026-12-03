"""The workbench as a desktop program: the server in a thread, a tray icon to open and quit it.

What the installed app's window (``apps/desktop-shell``) starts as ``pythonw -m
asset_workbench.desktop --shell --port N``, with no console: the window owns the tray, the one
running copy and the browser then, and this only serves until ``POST /quit``. Started without
``--shell`` (a checkout's ``asset-workbench-desktop``) it shows its own tray and opens the browser;
one runs at a time: ``desktop.lock`` in the home holds the running one's port, and a second start
only opens the browser on it. Output that would go to a console goes to ``logs/desktop.log``.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import threading
import urllib.request
import webbrowser
from pathlib import Path

from PIL import Image

from . import settings
from .server import studio_server
from .services import updates
from .studio import Studio

LOCK_FILENAME = "desktop.lock"
LOG_FILENAME = "desktop.log"
# A log past this is started afresh at the next start, rather than rotated.
LOG_LIMIT = 1_000_000
LOGO = Path(__file__).resolve().parent / "ui" / "static" / "logo.svg"


def lock_path() -> Path:
    return settings.home() / LOCK_FILENAME


def running_url(lock: Path) -> str | None:
    """The address of the workbench the lock names, if it still answers; else None."""
    try:
        port = int(lock.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None
    url = f"http://127.0.0.1:{port}/"
    try:
        with urllib.request.urlopen(url + "settings.json", timeout=1) as answer:
            return url if answer.status == 200 else None
    except (OSError, ValueError):
        return None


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


def logo(size: int = 64) -> Image.Image:
    """The page's logo (``logo.svg``, squares on a 64 grid) drawn at ``size`` pixels."""
    picture = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    squares = re.findall(
        r'<rect x="(\d+)" y="(\d+)" width="(\d+)" height="(\d+)" fill="#([0-9a-f]{6})"',
        LOGO.read_text(encoding="utf-8"),
    )
    for x, y, w, h, colour in squares:
        x, y, w, h = int(x), int(y), int(w), int(h)
        picture.paste(
            (*tuple(int(colour[i : i + 2], 16) for i in (0, 2, 4)), 255), (x, y, x + w, y + h)
        )
    return picture.resize((size, size), Image.Resampling.NEAREST)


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
        prog="asset-workbench-desktop",
        description="Start the workbench with a tray icon and open it in the browser.",
    )
    parser.add_argument(
        "input",
        type=Path,
        nargs="?",
        help="a workspace folder to open as a project (ignored when the workbench already runs)",
    )
    parser.add_argument("--no-browser", action="store_true", help="do not open a browser at start")
    parser.add_argument(
        "--shell",
        action="store_true",
        help="serve for the desktop window, which owns the tray and the browser: no tray, no browser",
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
    if not args.shell and (url := running_url(lock)) is not None:
        webbrowser.open(url)
        return 0

    desktop = Desktop(opened_studio(args.input), port=args.port)
    claim(lock, desktop.port)
    try:
        desktop.start()
        print(f"serving at {desktop.url}", file=sys.stderr)
        if args.shell:
            desktop.stopped.wait()
        else:
            if not args.no_browser and settings.load(settings.default_path())["open_browser"]:
                webbrowser.open(desktop.url)
            tray(desktop, home)
    finally:
        desktop.stop()
        release(lock, desktop.port)
    # Settings › updates asked to install: the window starts the setup once this has exited.
    return updates.EXIT_UPDATE if updates.pending(home) else 0


def tray(desktop: Desktop, home: Path) -> None:
    """Show the tray icon until Quit, or until the server stops by itself (the page's quit)."""
    import pystray  # only the desktop program needs it, and it reaches for the OS's tray at import

    def open_page(icon=None, item=None) -> None:
        webbrowser.open(desktop.url)

    def open_home(icon=None, item=None) -> None:
        if hasattr(os, "startfile"):  # Windows
            os.startfile(home)
        else:
            webbrowser.open(home.as_uri())

    icon = pystray.Icon(
        "asset-workbench",
        logo(64),
        "Smidja Studio",
        menu=pystray.Menu(
            pystray.MenuItem("Open Smidja Studio", open_page, default=True),
            pystray.MenuItem("Open data folder", open_home),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit", lambda icon, item: icon.stop()),
        ),
    )

    def watch() -> None:
        desktop.stopped.wait()
        icon.stop()

    threading.Thread(target=watch, name="workbench-watch", daemon=True).start()
    icon.run()


if __name__ == "__main__":
    raise SystemExit(main())
