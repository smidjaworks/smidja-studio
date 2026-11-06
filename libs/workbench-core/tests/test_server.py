import asyncio
import gc
import socket
import threading

import pytest
from fastapi import FastAPI

from workbench_core.server import LocalServer, close_reset_sockets


@pytest.mark.filterwarnings(
    "error::ResourceWarning", "error::pytest.PytestUnraisableExceptionWarning"
)
def test_a_connection_still_open_when_the_server_stops_is_closed_not_left_to_the_collector():
    # A request still running when the grace period runs out, on a connection the client
    # keeps open: the page's long request, or a keep-alive the browser holds.
    started = threading.Event()
    app = FastAPI()

    @app.get("/slow")
    async def slow():
        started.set()
        await asyncio.sleep(10)

    server = LocalServer(app, 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    client = socket.create_connection(server.server_address)
    try:
        client.sendall(b"GET /slow HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n")
        assert started.wait(5)

        server.request_stop()
        thread.join(timeout=5)
        server.server_close()

        assert not thread.is_alive()
        # The server's end of the connection is closed by now; were it not, collecting it
        # warns, and the filter on this test fails it.
        gc.collect()
    finally:
        client.close()


def test_a_connection_the_browser_reset_has_its_socket_closed_though_the_shutdown_failed():
    # asyncio's proactor transport shuts its socket down before closing it; on a reset
    # connection the shutdown raises and the close is skipped. The handler closes it.
    class Transport:
        def __init__(self):
            self._sock = socket.socket()
            self._server = None
            self._called_connection_lost = False

        def _call_connection_lost(self, exc):
            raise ConnectionResetError(10054, "reset by the peer")

    transport = Transport()
    sock = transport._sock
    loop = asyncio.new_event_loop()
    try:
        handle = asyncio.Handle(transport._call_connection_lost, (None,), loop)
        close_reset_sockets(loop, {"exception": ConnectionResetError(), "handle": handle})
    finally:
        loop.close()

    assert sock.fileno() == -1
    assert transport._sock is None and transport._called_connection_lost


def test_an_accepted_connection_sends_without_waiting_on_nagle():
    """TCP_NODELAY on the server's end: with Nagle on, each answer's body waited out the
    client's delayed ACK (some 40 ms), and a page load is some 250 answers."""
    app = FastAPI()

    @app.get("/")
    async def index():
        return {"ok": True}

    server = LocalServer(app, 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    client = socket.create_connection(server.server_address)
    try:
        client.sendall(b"GET / HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n")
        assert client.recv(4096).startswith(b"HTTP/1.1 200")
        (protocol,) = server._open
        accepted = protocol.transport.get_extra_info("socket")
        assert accepted.getsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY)
    finally:
        client.close()
        server.request_stop()
        thread.join(timeout=5)
        server.server_close()
