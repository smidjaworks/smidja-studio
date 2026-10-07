"""A very small Chrome driver, over the DevTools protocol, for page tests.

Just enough to open a URL, click, type and read the page back, so a test can do
what a person does. `websocket-client` is already here (comfy-batch needs it);
Chrome, Edge or Chromium must be installed, and `find_browser` says which.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path

import websocket

CANDIDATES = (
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
)


def find_browser() -> str | None:
    if os.environ.get("CHROME"):
        return os.environ["CHROME"]
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome", "msedge"):
        if shutil.which(name):
            return shutil.which(name)
    return next((path for path in CANDIDATES if Path(path).is_file()), None)


class Page:
    """One headless browser tab, closed with the `with` block."""

    def __init__(self, profile: Path, width: int = 1440, height: int = 860) -> None:
        self.profile = profile
        self.size = (width, height)
        self._next_id = 0
        self.console: list[str] = []

    def __enter__(self) -> "Page":
        self.process = subprocess.Popen(
            [
                find_browser(), "--headless=new", "--disable-gpu", "--no-sandbox",
                f"--user-data-dir={self.profile}", "--remote-debugging-port=0",
                f"--window-size={self.size[0]},{self.size[1]}", "about:blank",
            ],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        port_file = self.profile / "DevToolsActivePort"
        for _ in range(100):
            if port_file.is_file() and port_file.read_text().strip():
                break
            time.sleep(0.1)
        port = int(port_file.read_text().split()[0])
        targets = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/json").read())
        page = next(t for t in targets if t["type"] == "page")
        # No Origin header, so Chrome does not need --remote-allow-origins.
        self.socket = websocket.create_connection(
            page["webSocketDebuggerUrl"], timeout=30, suppress_origin=True
        )
        self.send("Runtime.enable")
        self.send("Page.enable")
        return self

    def __exit__(self, *_) -> None:
        try:
            self.socket.close()
        finally:
            self.process.terminate()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()

    def send(self, method: str, **params) -> dict:
        self._next_id += 1
        mine = self._next_id
        self.socket.send(json.dumps({"id": mine, "method": method, "params": params}))
        while True:
            message = json.loads(self.socket.recv())
            if message.get("method") == "Runtime.consoleAPICalled":
                if message["params"]["type"] in ("error", "assert"):
                    self.console.append(
                        " ".join(str(a.get("value", a.get("description", ""))) for a in message["params"]["args"])
                    )
            elif message.get("method") == "Runtime.exceptionThrown":
                detail = message["params"]["exceptionDetails"]
                self.console.append(detail.get("exception", {}).get("description") or detail["text"])
            if message.get("id") == mine:
                if "error" in message:
                    raise RuntimeError(message["error"])
                return message.get("result", {})

    def goto(self, url: str) -> None:
        self.send("Page.navigate", url=url)

    def eval(self, expression: str):
        result = self.send(
            "Runtime.evaluate", expression=expression, returnByValue=True, awaitPromise=True
        )
        if "exceptionDetails" in result:
            raise RuntimeError(result["exceptionDetails"].get("exception", {}).get("description", "script failed"))
        return result["result"].get("value")

    def wait_for(self, expression: str, timeout: float = 15.0, what: str = ""):
        """Poll `expression` until it is truthy, and return its value."""
        end = time.time() + timeout
        value = None
        while time.time() < end:
            try:
                value = self.eval(expression)
            except RuntimeError:
                value = None
            if value:
                return value
            time.sleep(0.1)
        raise AssertionError(f"timed out waiting for {what or expression}; console: {self.console}")

    def click(self, selector: str, index: int = 0) -> None:
        self.wait_for(f"document.querySelectorAll({json.dumps(selector)}).length > {index}", what=selector)
        self.eval(f"document.querySelectorAll({json.dumps(selector)})[{index}].click(); true")

    def type_into(self, selector: str, text: str) -> None:
        self.wait_for(f"!!document.querySelector({json.dumps(selector)})", what=selector)
        self.eval(
            f"(() => {{ const el = document.querySelector({json.dumps(selector)});"
            f" el.focus(); el.value = {json.dumps(text)};"
            " el.dispatchEvent(new Event('input', {bubbles: true})); return true; })()"
        )

    def text(self) -> str:
        return self.eval("document.body.innerText") or ""
