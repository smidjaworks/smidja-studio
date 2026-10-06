"""A localhost uvicorn server, bound on construction and served on request.

Nothing here leaves the machine: the socket binds to 127.0.0.1 only.
"""

from __future__ import annotations

import asyncio
import socket
import sys
import webbrowser

import uvicorn
from fastapi import FastAPI


class LocalServer:
    """uvicorn bound to its port the moment it is built, served on request.

    Binding first means port 0 is answered by ``server_address`` before
    anything is served. ``request_stop`` is what ``POST /quit`` calls;
    ``shutdown`` is the same thing for a caller that holds the server.
    """

    def __init__(self, app: FastAPI, port: int) -> None:
        self._uvicorn = uvicorn.Server(
            uvicorn.Config(
                app,
                host="127.0.0.1",
                port=port,
                log_level="critical",
                access_log=False,
                # /quit and Ctrl+C should not wait on a parked keep-alive.
                timeout_graceful_shutdown=1,
            )
        )
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._socket.bind(("127.0.0.1", port))
        self._socket.listen(128)

    @property
    def server_address(self) -> tuple[str, int]:
        return self._socket.getsockname()

    def serve_forever(self) -> None:
        asyncio.run(self._uvicorn.serve(sockets=[self._socket]))

    def request_stop(self) -> None:
        self._uvicorn.should_exit = True

    def shutdown(self) -> None:
        self.request_stop()

    def server_close(self) -> None:
        self._socket.close()


def serve(server: LocalServer, message: str, url: str, *, open_browser: bool = True) -> None:
    """Announce ``message``, open ``url``, and serve until Ctrl+C or a quit."""
    print(f"\r{message} (Ctrl+C to stop)", file=sys.stderr, flush=True)
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
