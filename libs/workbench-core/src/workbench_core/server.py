"""A localhost uvicorn server, bound on construction and served on request.

Nothing here leaves the machine: the socket binds to 127.0.0.1 only.
"""

from __future__ import annotations

import asyncio
import socket
import sys
import webbrowser
from typing import Any

import uvicorn
from fastapi import FastAPI
from uvicorn.protocols.http.h11_impl import H11Protocol


class LocalServer:
    """uvicorn bound to its port the moment it is built, served on request.

    Binding first means port 0 is answered by ``server_address`` before
    anything is served. ``request_stop`` is what ``POST /quit`` calls;
    ``shutdown`` is the same thing for a caller that holds the server.
    """

    def __init__(self, app: FastAPI, port: int) -> None:
        # Every connection from the moment it is accepted until it is lost; uvicorn's own
        # list only has it once the loop has got round to connection_made.
        self._open: set[H11Protocol] = set()
        opened = self._open

        class TrackedH11Protocol(H11Protocol):
            # uvicorn's own signature, passed through unchanged.
            def __init__(self, *args: Any, **kwargs: Any) -> None:
                super().__init__(*args, **kwargs)
                opened.add(self)

            def connection_lost(self, exc: Exception | None) -> None:
                opened.discard(self)
                super().connection_lost(exc)

        self._uvicorn = _PromptServer(
            uvicorn.Config(
                app,
                host="127.0.0.1",
                port=port,
                log_level="critical",
                access_log=False,
                http=TrackedH11Protocol,
                # /quit and Ctrl+C should not wait on a parked keep-alive.
                timeout_graceful_shutdown=1,
            )
        )
        # IPPROTO_TCP named, not left 0: asyncio turns Nagle off (TCP_NODELAY) only on a socket
        # whose proto says TCP, and an accepted connection takes the listener's. With Nagle on,
        # an answer's body waited out the browser's delayed ACK, some 40 ms a file, and a page
        # load is some 250 files.
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP)
        self._socket.bind(("127.0.0.1", port))
        self._socket.listen(128)

    @property
    def server_address(self) -> tuple[str, int]:
        return self._socket.getsockname()

    def serve_forever(self) -> None:
        asyncio.run(self._serve())

    async def _serve(self) -> None:
        asyncio.get_running_loop().set_exception_handler(close_reset_sockets)
        await self._uvicorn.serve(sockets=[self._socket])
        # A connection accepted as uvicorn stopped is made after uvicorn closed the ones
        # it knew of. Abort each one once it is connected, and let the closes finish
        # before the loop does, or their sockets are left to the collector.
        for _ in range(100):
            if not self._open:
                break
            for protocol in list(self._open):
                if getattr(protocol, "transport", None) is not None:
                    protocol.transport.abort()
            await asyncio.sleep(0.01)

    def request_stop(self) -> None:
        self._uvicorn.should_exit = True
        self._uvicorn.wake()

    def shutdown(self) -> None:
        self.request_stop()

    def server_close(self) -> None:
        self._socket.close()


class _PromptServer(uvicorn.Server):
    """uvicorn that stops when asked, not on its next tick.

    uvicorn looks at ``should_exit`` every tenth of a second and, stopping, waits a further
    tenth for connections it has asked to close, even when there are none. A quit, and every
    test's server, paid both.
    """

    _loop: asyncio.AbstractEventLoop | None = None
    _wakeup: asyncio.Event | None = None

    async def main_loop(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._wakeup = asyncio.Event()
        counter = 0
        while not await self.on_tick(counter):
            counter = (counter + 1) % 864000
            try:
                await asyncio.wait_for(self._wakeup.wait(), 0.1)
            except TimeoutError:
                pass

    def wake(self) -> None:
        """Have the loop look at ``should_exit`` now (from any thread)."""
        if self._loop is not None and self._wakeup is not None:
            try:
                self._loop.call_soon_threadsafe(self._wakeup.set)
            except RuntimeError:  # the loop has already finished
                pass

    async def shutdown(self, sockets: list[socket.socket] | None = None) -> None:
        if self.server_state.connections or self.server_state.tasks:
            await super().shutdown(sockets)
            return
        # Nothing to wait for: what uvicorn's shutdown does once its waits are over.
        for server in self.servers:
            server.close()
        for sock in sockets or []:
            sock.close()
        if not self.force_exit:
            await self.lifespan.shutdown()


def close_reset_sockets(loop: asyncio.AbstractEventLoop, context: dict[str, Any]) -> None:
    """Close the socket of a connection the browser reset, then report as usual.

    On Windows, asyncio's proactor transport shuts its socket down before closing it,
    and on a connection the peer has reset that shutdown raises. The protocol has been
    told the connection is lost, but the close below the shutdown never runs, so the
    socket stays open until the collector finds it. Do what the shutdown skipped.
    """
    callback = getattr(context.get("handle"), "_callback", None)
    transport = getattr(callback, "__self__", None)
    if (
        transport is not None
        and isinstance(context.get("exception"), OSError)
        and getattr(callback, "__name__", "") == "_call_connection_lost"
        and getattr(transport, "_sock", None) is not None
    ):
        transport._sock.close()
        transport._sock = None
        if transport._server is not None:
            transport._server._detach()
            transport._server = None
        transport._called_connection_lost = True
        return
    loop.default_exception_handler(context)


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
