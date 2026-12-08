"""Filming the desktop window (record_demo.py --window): Smidja Studio's own window, not a browser.

The window ("Smidja Studio.exe", apps/desktop-shell) is started with `--attach` on the server
record_demo started, so it shows that server's page in its WebView2. SMIDJA_DEVTOOLS_PORT has the
window open WebView2's DevTools port (main.go's devtools), and Playwright drives the page over it
(connect_over_cdp). Playwright cannot film a page it did not open, so ffmpeg films the screen
where the window is (gdigrab), without the real pointer: the page draws its own (the overlay), as
it does in a browser. Not the window by its title: WebView2 draws through DirectComposition, so
a copy of the window's own surface is only its background colour.

The window has to stay in front and uncovered while it is filmed: what covers it is filmed too.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

TITLE = "Smidja Studio"
REPO = Path(__file__).resolve().parents[4]
BUILT = REPO / "apps" / "desktop-shell" / "Smidja Studio.exe"


class WindowError(Exception):
    """The window could not be started or filmed; the message says why."""


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def find_exe(given: str | None) -> Path:
    """The window's exe: the one given, else the one `task shell:build` writes."""
    exe = Path(given) if given else BUILT
    if not exe.is_file():
        raise WindowError(
            f"no window at {exe}: run `task shell:build` first, or pass --window <exe>"
        )
    return exe


def already_running() -> bool:
    """Whether a Smidja Studio window runs: a second start would only bring that one forward."""
    if os.name != "nt":
        return False
    found = subprocess.run(
        ["tasklist", "/FI", f"IMAGENAME eq {TITLE}.exe", "/NH"], capture_output=True, text=True
    )
    return f"{TITLE}.exe".lower() in found.stdout.lower()


def screen_scale() -> float:
    """The primary screen's scale (1.5 at 150 %), as a DPI-aware program sees it; 1 off Windows."""
    if os.name != "nt":
        return 1.0
    import ctypes

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # per monitor; refused once set, harmless
    except OSError:
        pass
    return ctypes.windll.user32.GetDpiForSystem() / 96


def place(home: Path, width: int, height: int) -> None:
    """Have the window open with a page of width x height CSS pixels, at the primary screen's top
    left (internal/placement's window-place.json, in physical pixels, read as the window starts)."""
    scale = screen_scale()
    right, bottom = 40 + round(width * scale), 40 + round(height * scale)
    normal = {"left": 40, "top": 40, "right": right, "bottom": bottom}
    (home / "window-place.json").write_text(
        json.dumps({"normal": normal, "maximised": False}), encoding="utf-8"
    )


def open_window(exe: Path, base: str, home: Path, run: Path) -> tuple[subprocess.Popen, str]:
    """Start the window on the server at base; answers it and its DevTools address."""
    if already_running():
        raise WindowError(
            f"{TITLE} is running: quit it from its tray first (it would take this start)"
        )
    port = free_port()
    env = {
        **os.environ,
        "ASSET_WORKBENCH_HOME": str(home),
        "SMIDJA_DEVTOOLS_PORT": str(port),
    }
    log = (run / "window.log").open("w", encoding="utf-8")
    window = subprocess.Popen([str(exe), "--attach", base], env=env, stdout=log, stderr=log)
    cdp = f"http://127.0.0.1:{port}"
    for _ in range(300):
        if window.poll() is not None:
            raise WindowError(
                f"the window exited with {window.returncode}; see {run / 'window.log'}"
            )
        try:
            urllib.request.urlopen(cdp + "/json/version", timeout=1).read()
            return window, cdp
        except (urllib.error.URLError, OSError):
            time.sleep(0.1)
    window.kill()
    raise WindowError(f"the window's WebView2 opened no DevTools port ({cdp})")


def wait_for_page(cdp: str, base: str, timeout: float = 60.0) -> None:
    """Wait, over DevTools' own list, until the window shows the server's page: Playwright
    attached while the splash shows keeps calling that page about:blank."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            targets = json.loads(urllib.request.urlopen(cdp + "/json/list", timeout=2).read())
        except (urllib.error.URLError, OSError, ValueError):
            targets = []
        if any(str(target.get("url", "")).startswith(base) for target in targets):
            return
        time.sleep(0.2)
    raise WindowError(f"the window never showed {base}")


def server_page(browser, base: str, timeout: float = 30.0):
    """The window's page once it shows the server's (before that it shows the splash)."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        for context in browser.contexts:
            for page in context.pages:
                if page.url.startswith(base):
                    return context, page
        time.sleep(0.2)
    seen = [page.url for context in browser.contexts for page in context.pages]
    raise WindowError(f"the window never showed {base} (it shows {seen})")


def main_window(pid: int) -> int:
    """The process's largest visible top-level window: the app's (its tray keeps hidden ones
    under the same title)."""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    found: list[tuple[int, int]] = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(hwnd, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and user32.IsWindowVisible(hwnd):
            rect = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            found.append(((rect.right - rect.left) * (rect.bottom - rect.top), hwnd))
        return True

    user32.EnumWindows(each, 0)
    if not found:
        raise WindowError(f"{TITLE} shows no window to film")
    return max(found)[1]


def window_box(pid: int) -> tuple[int, int, int, int]:
    """The window's visible rectangle on the screen, in physical pixels: left, top, width, height
    (DWM's extended frame bounds, without the invisible resize border)."""
    import ctypes
    from ctypes import wintypes

    screen_scale()  # DPI-aware first, so the numbers are physical
    hwnd = main_window(pid)
    ctypes.windll.user32.SetForegroundWindow(hwnd)
    rect = wintypes.RECT()
    extended_frame_bounds = 9
    ctypes.windll.dwmapi.DwmGetWindowAttribute(
        hwnd, extended_frame_bounds, ctypes.byref(rect), ctypes.sizeof(rect)
    )
    width, height = rect.right - rect.left, rect.bottom - rect.top
    return rect.left, rect.top, width - width % 2, height - height % 2


class Film:
    """ffmpeg filming the screen where the window is, from start() until stop()."""

    def __init__(self, path: Path, log: Path, pid: int) -> None:
        self.pid = pid
        self.path = path
        self.log = log
        self.process: subprocess.Popen | None = None

    def start(self) -> float:
        """Start filming; answers the monotonic time of the first frame written (about)."""
        left, top, width, height = window_box(self.pid)
        command = [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "gdigrab", "-framerate", "30", "-draw_mouse", "0",
            "-offset_x", str(left), "-offset_y", str(top), "-video_size", f"{width}x{height}",
            "-i", "desktop",
            # zerolatency: each frame written as it is taken, so the file's first bytes mark the
            # start the scenes are timed from (a lookahead would put them seconds late).
            "-c:v", "libx264", "-preset", "ultrafast", "-tune", "zerolatency", "-crf", "16",
            "-pix_fmt", "yuv420p", "-flush_packets", "1",
            str(self.path),
        ]  # fmt: skip
        self.process = subprocess.Popen(
            command, stdin=subprocess.PIPE, stderr=self.log.open("w", encoding="utf-8")
        )
        for _ in range(100):
            if self.process.poll() is not None:
                raise WindowError(f"ffmpeg could not film the window; see {self.log}")
            if self.path.is_file() and self.path.stat().st_size > 0:
                return time.monotonic()
            time.sleep(0.05)
        return time.monotonic()

    def stop(self) -> Path:
        """Stop filming and answer the file (ffmpeg's q, so the file is closed properly)."""
        if self.process and self.process.poll() is None:
            assert self.process.stdin is not None
            self.process.stdin.write(b"q")
            self.process.stdin.close()
            try:
                self.process.wait(timeout=30)
            except subprocess.TimeoutExpired:
                self.process.kill()
        return self.path
