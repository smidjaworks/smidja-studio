"""The window's pages through WebKit's inspector (WEBKIT_INSPECTOR_HTTP_SERVER): which there are,
and a script run in one. Standard library only: a WebSocket client of the few lines this needs."""

from __future__ import annotations

import base64
import json
import os
import re
import socket
import struct
import urllib.request
from dataclasses import dataclass

ADDRESS = ("127.0.0.1", 9333)
ROW = re.compile(
    r'<div class="targetname">(.*?)</div><div class="targeturl">(.*?)</div>.*?(/socket/\d+/\d+/WebPage)'
)


@dataclass(frozen=True)
class Page:
    title: str
    url: str
    path: str

    def run(self, script: str) -> object:
        """The value of `script`, run in the page; a promise's once it settles."""
        wire = _wires.get(self.path) or Socket(self.path)
        _wires[self.path] = wire
        asked = {"expression": script, "returnByValue": True, "awaitPromise": True}
        try:
            said = wire.ask("Runtime.evaluate", asked)
        except OSError:
            del _wires[self.path]
            raise
        result = said.get("result", {})
        if "error" in said or result.get("wasThrown"):
            raise RuntimeError(f"the page answered {said}")
        return result["result"].get("value")


# A page's connection is kept: WebKit stalls when one opens right after another closed.
_wires: dict[str, Socket] = {}


def pages() -> list[Page]:
    host, port = ADDRESS
    with urllib.request.urlopen(f"http://{host}:{port}/", timeout=2) as answer:
        listed = answer.read().decode()
    return [Page(*row) for row in ROW.findall(listed)]


class Socket:
    """One page's inspector connection."""

    def __init__(self, path: str) -> None:
        self.sock = socket.create_connection(ADDRESS, timeout=5)
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall(
            f"GET {path} HTTP/1.1\r\nHost: {ADDRESS[0]}:{ADDRESS[1]}\r\nUpgrade: websocket\r\n"
            f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode()
        )
        self.held = b""
        while b"\r\n\r\n" not in self.held:
            self.held += self.sock.recv(4096)
        self.held = self.held.split(b"\r\n\r\n", 1)[1]
        self.page = ""
        self.asked = 0

    def heard(self) -> dict:
        """The next message; a page that loads another process's page becomes a new target."""
        said = self.read()
        if said.get("method") == "Target.targetCreated":
            self.page = said["params"]["targetInfo"]["targetId"]
        elif said.get("method") == "Target.didCommitProvisionalTarget":
            self.page = said["params"]["newTargetId"]
        return said

    def ask(self, method: str, params: dict) -> dict:
        while not self.page:
            self.heard()
        self.asked += 1
        number = self.asked
        inner = json.dumps({"id": number, "method": method, "params": params})
        asked = {"targetId": self.page, "message": inner}
        self.write({"id": number, "method": "Target.sendMessageToTarget", "params": asked})
        while True:
            said = self.heard()
            if said.get("id") == number and "error" in said:
                return said
            if said.get("method") == "Target.dispatchMessageFromTarget":
                answer = json.loads(said["params"]["message"])
                if answer.get("id") == number:
                    return answer

    def take(self, count: int) -> bytes:
        while len(self.held) < count:
            got = self.sock.recv(65536)
            if not got:
                raise ConnectionError("the inspector closed")
            self.held += got
        taken, self.held = self.held[:count], self.held[count:]
        return taken

    def read(self) -> dict:
        whole = b""
        while True:
            first, second = self.take(2)
            count = second & 127
            if count == 126:
                count = struct.unpack(">H", self.take(2))[0]
            elif count == 127:
                count = struct.unpack(">Q", self.take(8))[0]
            whole += self.take(count)
            if first & 128:
                return json.loads(whole)

    def write(self, message: dict) -> None:
        data, mask = json.dumps(message).encode(), os.urandom(4)
        # The shortest form that holds the length, or the inspector hangs up.
        if len(data) < 126:
            size = bytes([128 | len(data)])
        elif len(data) < 65536:
            size = bytes([128 | 126]) + struct.pack(">H", len(data))
        else:
            size = bytes([128 | 127]) + struct.pack(">Q", len(data))
        masked = bytes(byte ^ mask[i % 4] for i, byte in enumerate(data))
        self.sock.sendall(b"\x81" + size + mask + masked)
