"""Talk to a running ComfyUI over its HTTP + websocket API.

The HTTP calls go through :mod:`urllib`; the websocket, used to wait for a job to
finish, through ``websocket-client``. If the socket cannot be reached (a proxy in
the way, a flaky connection), completion falls back to polling ``/history``, which
is also what makes the client testable against a plain HTTP stub.

For a localhost ComfyUI the corporate proxy is bypassed deliberately, so a
TLS-inspecting proxy never sits between the tool and a local server.
"""

from __future__ import annotations

import http.client
import json
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections.abc import Callable

# How long a generation may go without a sign of life (a message about it, or its place
# in ComfyUI's queue) before the wait gives up, and how often to poll.
DEFAULT_TIMEOUT_S = 300.0
_POLL_INTERVAL_S = 0.5
# While waiting: how long one websocket read blocks, how often ComfyUI is asked whether
# the prompt is still queued, how long one such ask may take, and for how long ComfyUI
# may fail to answer before it counts as gone.
_RECV_S = 5.0
_CHECK_EVERY_S = 5.0
_ASK_TIMEOUT_S = 10.0
_UNREACHABLE_AFTER_S = 15.0
_LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
# WSAENOBUFS: Windows has no socket (or no ephemeral port) left to give.
_NO_SOCKETS = 10055

# (done_steps, total_steps) for one generation; total is None while unknown.
ProgressFn = Callable[[int, int | None], None]
# The id of the node ComfyUI has just started running.
NodeFn = Callable[[str], None]


class ComfyError(RuntimeError):
    """A ComfyUI request was rejected or a generation failed."""


class Interrupted(ComfyError):
    """A generation was stopped on purpose (``/interrupt`` or a queue delete), not a failure."""


class Gone(ComfyError):
    """A prompt is in neither ComfyUI's queue nor its history: someone removed it there, or
    ComfyUI restarted and forgot it. It will never finish."""


class Unreachable(ComfyError):
    """ComfyUI stopped answering while a prompt was waiting on it: crashed, closed or hung.
    Every prompt after it would fail the same way."""


def _why(exc: BaseException) -> str:
    """What stopped a request, in words. Windows out of sockets is said as that: its own
    "No buffer space available" names neither the cause nor what to do about it."""
    reason = getattr(exc, "reason", exc)
    if _NO_SOCKETS in (getattr(reason, "winerror", None), getattr(reason, "errno", None)):
        return (
            "this machine has run out of sockets (WinError 10055): something on it opens "
            "connections faster than Windows frees them; stop that, or wait a minute"
        )
    return str(reason)


class ComfyClient:
    """A minimal client for one ComfyUI server."""

    def __init__(
        self,
        host: str = "http://127.0.0.1:8188",
        *,
        client_id: str | None = None,
        timeout: float = DEFAULT_TIMEOUT_S,
    ) -> None:
        self.host = host.rstrip("/")
        self.client_id = client_id or uuid.uuid4().hex
        self.timeout = timeout
        self._opener = _build_opener(self.host)
        # Prompt ids this client stopped itself, so a wait can tell that from a failure.
        self._stopped: set[str] = set()

    # -- HTTP -------------------------------------------------------------

    def _url(self, path: str, query: dict | None = None) -> str:
        url = f"{self.host}{path}"
        if query:
            url += "?" + urllib.parse.urlencode(query)
        return url

    def _get(self, path: str, query: dict | None = None, *, timeout: float | None = None) -> bytes:
        request = urllib.request.Request(self._url(path, query))
        with self._opener.open(request, timeout=timeout or self.timeout) as response:
            return response.read()

    def queue(self, graph: dict) -> str:
        """Submit a graph and return its prompt id."""
        body = json.dumps({"prompt": graph, "client_id": self.client_id}).encode("utf-8")
        request = urllib.request.Request(
            self._url("/prompt"), data=body, headers={"Content-Type": "application/json"}
        )
        try:
            with self._opener.open(request, timeout=self.timeout) as response:
                payload = json.loads(response.read())
        except urllib.error.HTTPError as exc:
            # A validation failure comes back as 400 with node_errors; surface it.
            detail = exc.read().decode("utf-8", "replace")
            raise ComfyError(f"ComfyUI rejected the workflow: {detail}") from None
        except urllib.error.URLError as exc:
            raise Unreachable(f"could not reach ComfyUI at {self.host}: {_why(exc)}") from None
        if payload.get("node_errors"):
            raise ComfyError(f"ComfyUI reported node errors: {payload['node_errors']}")
        return payload["prompt_id"]

    def _post_json(self, path: str, payload: dict) -> None:
        request = urllib.request.Request(
            self._url(path),
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with self._opener.open(request, timeout=self.timeout) as response:
                response.read()
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")
            raise ComfyError(f"ComfyUI refused {path}: {detail}") from None
        except urllib.error.URLError as exc:
            raise Unreachable(f"could not reach ComfyUI at {self.host}: {_why(exc)}") from None

    def interrupt(self, prompt_id: str) -> str:
        """Stop ``prompt_id`` wherever it is, and say where that was.

        Answers ``"running"`` (interrupted), ``"pending"`` (taken off the queue) or
        ``"gone"`` (already finished, or not ours to find). It looks at ``/queue``
        first so that a prompt another client is running is never interrupted by
        mistake: ``/interrupt`` alone stops whatever happens to be running.
        """
        queue = json.loads(self._get("/queue"))
        # Each entry is [number, prompt_id, graph, ...].
        if any(len(row) > 1 and row[1] == prompt_id for row in queue.get("queue_running", [])):
            self._stopped.add(prompt_id)
            self._post_json("/interrupt", {"prompt_id": prompt_id})
            return "running"
        if any(len(row) > 1 and row[1] == prompt_id for row in queue.get("queue_pending", [])):
            self._stopped.add(prompt_id)
            self._post_json("/queue", {"delete": [prompt_id]})
            return "pending"
        return "gone"

    def history(self, prompt_id: str) -> dict:
        """The history entry for a prompt id, or ``{}`` if it isn't there yet.

        ComfyUI not answering is :class:`Unreachable`.
        """
        data = json.loads(self._ask(f"/history/{prompt_id}"))
        return data.get(prompt_id, {})

    def _ask(self, path: str) -> bytes:
        """A GET made while waiting: short, and any failure to answer is :class:`Unreachable`."""
        try:
            return self._get(path, timeout=_ASK_TIMEOUT_S)
        except urllib.error.HTTPError as exc:
            raise ComfyError(f"ComfyUI at {self.host} answered {exc.code} {exc.reason}") from None
        except OSError as exc:  # refused, reset, timed out mid-read
            raise Unreachable(f"ComfyUI at {self.host} stopped answering: {_why(exc)}") from None

    def _where(self, prompt_id: str) -> str:
        """Where ``prompt_id`` stands: ``"done"`` or ``"queued"`` (running or pending).

        Raises :class:`Interrupted` for one that was stopped (by us, or in ComfyUI's own
        UI), :class:`ComfyError` for one that failed, and :class:`Gone` for one ComfyUI
        no longer knows.
        """
        entry = self.history(prompt_id)
        if not entry:
            queue = json.loads(self._ask("/queue"))
            rows = [*queue.get("queue_running", []), *queue.get("queue_pending", [])]
            if any(len(row) > 1 and row[1] == prompt_id for row in rows):
                return "queued"
            # It may have finished between the two asks.
            entry = self.history(prompt_id)
            if not entry:
                if prompt_id in self._stopped:
                    raise Interrupted(f"{prompt_id} was stopped")
                raise Gone(
                    f"{prompt_id} is no longer in ComfyUI's queue: it was removed there, "
                    "or ComfyUI restarted"
                )
        if entry.get("outputs"):
            return "done"
        status = entry.get("status", {})
        if status.get("status_str") == "error":
            told = {m[0] for m in status.get("messages", []) if isinstance(m, list) and m}
            if prompt_id in self._stopped or "execution_interrupted" in told:
                raise Interrupted(f"{prompt_id} was stopped")
            raise ComfyError(f"generation failed for {prompt_id}")
        return "done" if status.get("completed") else "queued"

    def fetch_image(self, filename: str, subfolder: str, type: str) -> bytes:
        """Download one output file: ComfyUI's /view serves images, clips and tracks alike.
        A refusal is a :class:`ComfyError`; ComfyUI gone mid-download is :class:`Unreachable`."""
        try:
            return self._get("/view", {"filename": filename, "subfolder": subfolder, "type": type})
        except urllib.error.HTTPError as exc:
            raise ComfyError(
                f"ComfyUI could not serve {filename}: {exc.code} {exc.reason}"
            ) from None
        except (urllib.error.URLError, OSError) as exc:
            raise Unreachable(f"ComfyUI at {self.host} stopped answering: {_why(exc)}") from None

    def upload_image(self, data: bytes, filename: str, *, overwrite: bool = True) -> str:
        """Put an image in ComfyUI's input folder and return the name to give a
        ``LoadImage`` node (with its subfolder when it landed in one).

        ``overwrite`` replaces a file of the same name, so a re-render with the
        same source does not pile up copies.
        """
        boundary = uuid.uuid4().hex
        crlf = "\r\n"
        head = (
            f'--{boundary}{crlf}Content-Disposition: form-data; name="image"; '
            f'filename="{filename}"{crlf}Content-Type: application/octet-stream{crlf}{crlf}'
        )
        body = head.encode("utf-8") + data
        for name, value in (("type", "input"), ("overwrite", "true" if overwrite else "false")):
            body += (
                f'{crlf}--{boundary}{crlf}Content-Disposition: form-data; name="{name}"'
                f"{crlf}{crlf}{value}"
            ).encode()
        body += f"{crlf}--{boundary}--{crlf}".encode()
        request = urllib.request.Request(
            self._url("/upload/image"),
            data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        )
        try:
            with self._opener.open(request, timeout=self.timeout) as response:
                payload = json.loads(response.read())
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")
            raise ComfyError(f"ComfyUI rejected the image upload: {detail}") from None
        except urllib.error.URLError as exc:
            raise Unreachable(f"could not reach ComfyUI at {self.host}: {_why(exc)}") from None
        name = payload.get("name")
        if not name:
            raise ComfyError(f"ComfyUI answered the upload without a name: {payload}")
        subfolder = payload.get("subfolder") or ""
        return f"{subfolder}/{name}" if subfolder else name

    def object_info(self) -> dict:
        """Node class introspection, for validation and widget names."""
        return json.loads(self._get("/object_info"))

    def system_stats(self, timeout: float | None = None) -> dict:
        """ComfyUI's version and devices: the cheapest way to ask whether it is up.

        ``timeout`` overrides the client's (made for a whole generation), so a
        reachability check answers in seconds. Any failure is a :class:`ComfyError`.
        """
        try:
            return json.loads(self._get("/system_stats", timeout=timeout))
        except urllib.error.HTTPError as exc:
            raise ComfyError(f"ComfyUI at {self.host} answered {exc.code} {exc.reason}") from None
        except urllib.error.URLError as exc:
            raise ComfyError(f"could not reach ComfyUI at {self.host}: {_why(exc)}") from None
        except (OSError, ValueError) as exc:  # a timeout mid-read, or not ComfyUI at all
            raise ComfyError(f"could not reach ComfyUI at {self.host}: {_why(exc)}") from None

    # -- waiting ----------------------------------------------------------

    def await_prompt(
        self,
        prompt_id: str,
        on_progress: ProgressFn | None = None,
        on_node: NodeFn | None = None,
    ) -> dict:
        """Block until ``prompt_id`` finishes, then return its history entry.

        ``on_progress`` hears the sampler's step count and ``on_node`` the node
        that is running; both come from the websocket, so the polling fallback
        reports neither.
        """
        try:
            self._await_ws(prompt_id, on_progress, on_node)
        except (ComfyError, TimeoutError):
            raise  # an answer about the prompt, not trouble with the socket
        except Exception:  # noqa: BLE001 - any ws trouble means fall back to polling
            self._await_poll(prompt_id)
        return self._finished(prompt_id)

    def _finished(self, prompt_id: str) -> dict:
        """The history entry of a prompt that is done, forgiving ComfyUI the same short
        silence the wait does: one refused request must not lose a finished render."""
        since = time.monotonic()
        while True:
            try:
                return self.history(prompt_id)
            except Unreachable:
                if time.monotonic() - since >= _UNREACHABLE_AFTER_S:
                    raise
                time.sleep(_POLL_INTERVAL_S)

    def _checker(self, prompt_id: str) -> Callable[[], str]:
        """:meth:`_where`, forgiving ComfyUI a short silence (a slow answer, a busy moment)
        before giving up on it; answers ``"unknown"`` while it is forgiving."""
        silent_since: list[float] = []

        def check() -> str:
            try:
                where = self._where(prompt_id)
            except Unreachable:
                silent_since[:] = silent_since or [time.monotonic()]
                if time.monotonic() - silent_since[0] >= _UNREACHABLE_AFTER_S:
                    raise
                return "unknown"
            silent_since.clear()
            return where

        return check

    def _await_ws(
        self, prompt_id: str, on_progress: ProgressFn | None, on_node: NodeFn | None = None
    ) -> None:
        import websocket  # imported here so tests need no ws

        read_timeout = getattr(websocket, "WebSocketTimeoutException", TimeoutError)
        scheme = "wss" if self.host.startswith("https") else "ws"
        base = self.host.split("://", 1)[1]
        ws = websocket.create_connection(
            f"{scheme}://{base}/ws?clientId={self.client_id}", timeout=_RECV_S
        )
        check = self._checker(prompt_id)
        # No message names a prompt removed from ComfyUI's queue, and a ComfyUI hung with
        # the socket open says nothing at all; so every few seconds it is asked.
        lively = checked = time.monotonic()
        try:
            # The socket opens after the prompt is queued, so a quick or cached
            # job can finish first and its "done" message never reaches us.
            if check() == "done":
                return
            while True:
                now = time.monotonic()
                if now - checked >= _CHECK_EVERY_S:
                    checked = now
                    where = check()
                    if where == "done":
                        return
                    if where == "queued":
                        lively = now
                if now - lively >= self.timeout:
                    raise TimeoutError(f"no sign of {prompt_id} for {self.timeout:.0f} s")
                try:
                    message = ws.recv()
                except read_timeout:
                    continue
                if isinstance(message, bytes):
                    continue  # binary preview frame
                event = json.loads(message)
                kind, data = event.get("type"), event.get("data", {})
                # Progress for other clients' jobs shares this socket's feed.
                mine = data.get("prompt_id") in (None, prompt_id)
                if data.get("prompt_id") == prompt_id:
                    lively = time.monotonic()
                if kind == "progress" and on_progress is not None and mine:
                    on_progress(data.get("value", 0), data.get("max"))
                elif (
                    kind == "executing"
                    and on_node is not None
                    and data.get("node") is not None
                    and mine
                ):
                    on_node(str(data["node"]))
                elif kind == "execution_interrupted" and data.get("prompt_id") == prompt_id:
                    raise Interrupted(f"{prompt_id} was stopped")
                elif kind == "execution_error" and data.get("prompt_id") == prompt_id:
                    raise ComfyError(f"generation failed: {data.get('exception_message')}")
                elif (
                    kind == "executing"
                    and data.get("node") is None
                    and data.get("prompt_id") == prompt_id
                ):
                    return
        finally:
            ws.close()

    def _await_poll(self, prompt_id: str) -> None:
        check = self._checker(prompt_id)
        lively = time.monotonic()
        while time.monotonic() - lively < self.timeout:
            # A prompt taken off the queue never reaches /history, and an interrupted one
            # is reported there as an error; either way it was us who stopped it.
            if prompt_id in self._stopped:
                raise Interrupted(f"{prompt_id} was stopped")
            where = check()
            if where == "done":
                return
            if where == "queued":
                lively = time.monotonic()
            time.sleep(_POLL_INTERVAL_S)
        raise TimeoutError(f"no sign of {prompt_id} for {self.timeout:.0f} s")


class _ClientClosesConnection(http.client.HTTPConnection):
    """A request without urllib's ``Connection: close``, so this side closes once it has read.

    Asked to close, ComfyUI closes the moment it has written. Where an antivirus filters HTTP
    on loopback (Avast's and AVG's web shield), a close right after a big answer loses its
    tail: the read stalls and is then reset. ``/object_info`` is some 2 MB on a full install
    and failed that way most times it was asked, so a running ComfyUI read as one that could
    not be asked. A browser keeps the connection and closes it itself; so does this client:
    urllib closes the socket when the response is closed.
    """

    def request(self, method, url, body=None, headers=None, **kwargs) -> None:
        kept = {k: v for k, v in (headers or {}).items() if k.lower() != "connection"}
        super().request(method, url, body, kept, **kwargs)


class _ClientClosesHandler(urllib.request.HTTPHandler):
    def http_open(self, req: urllib.request.Request) -> http.client.HTTPResponse:
        return self.do_open(_ClientClosesConnection, req)


def _build_opener(host: str) -> urllib.request.OpenerDirector:
    """An opener that bypasses the proxy for a local host, and leaves closing a connection
    to this side (:class:`_ClientClosesConnection`)."""
    hostname = urllib.parse.urlparse(host).hostname or ""
    if hostname in _LOCAL_HOSTS:
        # Empty ProxyHandler => no proxy, so a TLS-inspecting proxy can't intercept
        # traffic to a local ComfyUI.
        return urllib.request.build_opener(urllib.request.ProxyHandler({}), _ClientClosesHandler)
    # A remote host keeps the environment's proxy settings and system trust store.
    return urllib.request.build_opener(_ClientClosesHandler)


# Where a node reports the files it saved. SaveImage and ComfyUI's own SaveVideo use
# "images" (a video there has an .mp4 name and an "animated" flag), Video Helper Suite's
# VHS_VideoCombine uses "gifs" whatever the format, SaveAudio uses "audio", and some
# custom nodes use "video" or "videos".
OUTPUT_KEYS = ("images", "gifs", "video", "videos", "audio")


def collect_outputs(history_entry: dict) -> list[dict]:
    """The files named in a history entry, as ``{node_id, filename, subfolder, type, media}``.

    ``media`` is ``image``, ``video`` or ``audio``, from the file's extension (a file
    reported under ``audio`` is audio whatever its name). A file reported under two
    keys is listed once.
    """
    from .images import media_of

    found: list[dict] = []
    seen: set[tuple[str, str, str]] = set()
    for node_id, output in history_entry.get("outputs", {}).items():
        for key in OUTPUT_KEYS:
            entries = output.get(key, [])
            for item in entries if isinstance(entries, list) else []:
                if not isinstance(item, dict) or not item.get("filename"):
                    continue
                where = (item["filename"], item.get("subfolder", ""), item.get("type", "output"))
                if where in seen:
                    continue
                seen.add(where)
                found.append(
                    {
                        "node_id": node_id,
                        "filename": where[0],
                        "subfolder": where[1],
                        "type": where[2],
                        "media": "audio" if key == "audio" else media_of(where[0]),
                    }
                )
    return found


def collect_text(history_entry: dict) -> list[str]:
    """The text a workflow produced (``PreviewAny`` and friends), in node order.

    ComfyUI reports it as ``outputs[node]["text"]``, a list of strings.
    """
    texts: list[str] = []
    for output in history_entry.get("outputs", {}).values():
        value = output.get("text", [])
        for item in [value] if isinstance(value, str) else value:
            if isinstance(item, str) and item.strip():
                texts.append(item)
    return texts
