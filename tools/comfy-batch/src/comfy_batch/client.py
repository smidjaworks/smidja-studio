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
# the prompt is still queued, and how long one such ask may take.
_RECV_S = 5.0
_CHECK_EVERY_S = 5.0
_ASK_TIMEOUT_S = 10.0
# For how long ComfyUI may fail to answer a wait before it counts as gone: long enough to ride
# out a dropped network or a ComfyUI being restarted, short enough that a wait never hangs on a
# ComfyUI that does not come back. Meanwhile the wait keeps asking (and says so, ``on_reach``);
# once ComfyUI answers again the prompt is found by its id.
_UNREACHABLE_AFTER_S = 600.0
_LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
# WSAENOBUFS: Windows has no socket (or no ephemeral port) left to give.
_NO_SOCKETS = 10055

# (done_steps, total_steps) for one generation; total is None while unknown.
ProgressFn = Callable[[int, int | None], None]
# The id of the node ComfyUI has just started running.
NodeFn = Callable[[str], None]
# False when ComfyUI stops answering a wait, True when it answers again.
ReachFn = Callable[[bool], None]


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
        except (OSError, ValueError) as exc:
            # Timed out or cut off mid-answer: ComfyUI may well have taken the prompt, but no id
            # came back to wait on. Said as ComfyUI not answering, never as a raw socket error.
            raise Unreachable(f"ComfyUI at {self.host} stopped answering: {_why(exc)}") from None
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
        try:
            queue = json.loads(self._get("/queue"))
        except OSError as exc:
            # Nothing to ask: a wait on it ends as stopped instead of waiting ComfyUI out.
            self._stopped.add(prompt_id)
            raise Unreachable(f"ComfyUI at {self.host} stopped answering: {_why(exc)}") from None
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
        data = self._ask(f"/history/{prompt_id}")
        entry = data.get(prompt_id, {}) if isinstance(data, dict) else {}
        return entry if isinstance(entry, dict) else {}

    def has_prompt(self, prompt_id: str) -> bool:
        """Whether ``prompt_id`` can still be waited on: queued, running, or finished with what
        it made in ComfyUI's history. A caller that queued it before a restart of its own waits
        on it again instead of queueing it twice; one that failed, was stopped or was forgotten
        is not. ComfyUI not answering is :class:`Unreachable`."""
        try:
            return self._where(prompt_id) in ("done", "queued")
        except Unreachable:
            raise
        except ComfyError:
            return False

    def _ask(self, path: str) -> object:
        """A GET made while waiting, read as JSON: short, and any failure to answer is
        :class:`Unreachable`. A server error (5xx) and an answer cut off mid-way (an antivirus on
        loopback does that, see :class:`_ClientClosesConnection`) are ComfyUI not answering
        properly, not a verdict on the prompt; a 4xx is a refusal (:class:`ComfyError`)."""
        try:
            return json.loads(self._get(path, timeout=_ASK_TIMEOUT_S))
        except urllib.error.HTTPError as exc:
            said = f"ComfyUI at {self.host} answered {exc.code} {exc.reason}"
            if exc.code >= 500:
                raise Unreachable(said) from None
            raise ComfyError(said) from None
        except OSError as exc:  # refused, reset, timed out mid-read
            raise Unreachable(f"ComfyUI at {self.host} stopped answering: {_why(exc)}") from None
        except ValueError as exc:  # not JSON: the answer was cut off
            raise Unreachable(f"ComfyUI at {self.host} answered in part: {exc}") from None

    def _where(self, prompt_id: str) -> str:
        """Where ``prompt_id`` stands: ``"done"`` or ``"queued"`` (running or pending).

        Raises :class:`Interrupted` for one that was stopped (by us, or in ComfyUI's own
        UI), :class:`ComfyError` for one that failed, and :class:`Gone` for one ComfyUI
        no longer knows.
        """
        entry = self.history(prompt_id)
        if not entry:
            queue = self._ask("/queue")
            if not isinstance(queue, dict):
                raise Unreachable(f"ComfyUI at {self.host} answered /queue with no queue")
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
        A refusal is a :class:`ComfyError`. ComfyUI gone mid-download is forgiven as a wait is
        (for up to ``_UNREACHABLE_AFTER_S``, asking again meanwhile): the file is made, and a
        dropped connection must not lose it. Silent for longer, it is :class:`Unreachable`."""
        silence = _Silence(None)
        while True:
            try:
                return self._fetch_once(filename, subfolder, type)
            except Unreachable as exc:
                silence.missed(exc)
                time.sleep(_POLL_INTERVAL_S)

    def _fetch_once(self, filename: str, subfolder: str, type: str) -> bytes:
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
        on_reach: ReachFn | None = None,
    ) -> dict:
        """Block until ``prompt_id`` finishes, then return its history entry.

        ``on_progress`` hears the sampler's step count and ``on_node`` the node
        that is running; both come from the websocket, so the polling fallback
        reports neither. A dropped connection is not the end of the wait: ComfyUI is
        asked again until it answers (for up to ``_UNREACHABLE_AFTER_S``, then
        :class:`Unreachable`), and the prompt is then found by its id, its outputs
        picked up if it finished meanwhile, :class:`Gone` if ComfyUI forgot it.
        ``on_reach`` hears ComfyUI stop answering (False) and answer again (True).
        """
        silence = _Silence(on_reach)
        check = self._checker(prompt_id, silence)
        while not self._await_once(prompt_id, check, on_progress, on_node):
            pass
        return self._finished(prompt_id, silence)

    def _await_once(
        self,
        prompt_id: str,
        check: Callable[[], str],
        on_progress: ProgressFn | None,
        on_node: NodeFn | None,
    ) -> bool:
        """One socket's worth of waiting: True once the prompt is done, False when the socket
        went with ComfyUI and is to be opened again now that ComfyUI answers."""
        try:
            ws = self._open_socket()
        except Exception:  # noqa: BLE001 - ComfyUI down, or a proxy that lets no socket through
            return self._after_socket(prompt_id, check)
        try:
            self._await_ws(ws, prompt_id, check, on_progress, on_node)
            return True
        except (ComfyError, TimeoutError):
            raise  # an answer about the prompt, not trouble with the socket
        except Exception:  # noqa: BLE001 - the socket dropped
            return self._after_socket(prompt_id, check)
        finally:
            ws.close()

    def _after_socket(self, prompt_id: str, check: Callable[[], str]) -> bool:
        """The socket would not open, or dropped: wait for ComfyUI to answer. One that was silent
        meanwhile is asked for a socket again (False); one that answered all along has a socket
        that does not work (a proxy in the way), so the wait polls to the end."""
        where, waited = self._await_answer(prompt_id, check)
        if where == "done":
            return True
        if waited:
            return False
        self._await_poll(prompt_id, check)
        return True

    def _finished(self, prompt_id: str, silence: _Silence) -> dict:
        """The history entry of a prompt that is done, forgiving ComfyUI the same silence the
        wait does: a dropped connection must not lose a finished render."""
        while True:
            try:
                entry = self.history(prompt_id)
            except Unreachable as exc:
                silence.missed(exc)
                time.sleep(_POLL_INTERVAL_S)
                continue
            silence.heard()
            return entry

    def _checker(self, prompt_id: str, silence: _Silence | None = None) -> Callable[[], str]:
        """:meth:`_where`, forgiving ComfyUI its silence (a slow answer, a dropped connection, a
        restart) for up to ``_UNREACHABLE_AFTER_S``; answers ``"unknown"`` while it forgives.
        A prompt stopped while ComfyUI is silent is :class:`Interrupted` at once."""
        heard = silence or _Silence(None)

        def check() -> str:
            try:
                where = self._where(prompt_id)
            except Unreachable as exc:
                if prompt_id in self._stopped:
                    raise Interrupted(f"{prompt_id} was stopped") from None
                heard.missed(exc)
                return "unknown"
            except ComfyError:
                heard.heard()  # it answered: with how the prompt ended
                raise
            heard.heard()
            return where

        return check

    def _await_answer(self, prompt_id: str, check: Callable[[], str]) -> tuple[str, bool]:
        """Ask until ComfyUI says where the prompt is: ``(where, waited)``, ``waited`` True when
        it was silent first. Raises what the check raises (silent too long, gone, stopped)."""
        waited = False
        while True:
            if prompt_id in self._stopped:
                raise Interrupted(f"{prompt_id} was stopped")
            where = check()
            if where != "unknown":
                return where, waited
            waited = True
            time.sleep(_POLL_INTERVAL_S)

    def _open_socket(self):
        import websocket  # imported here so tests need no ws

        scheme = "wss" if self.host.startswith("https") else "ws"
        base = self.host.split("://", 1)[1]
        return websocket.create_connection(
            f"{scheme}://{base}/ws?clientId={self.client_id}", timeout=_RECV_S
        )

    def _await_ws(
        self,
        ws,
        prompt_id: str,
        check: Callable[[], str],
        on_progress: ProgressFn | None,
        on_node: NodeFn | None = None,
    ) -> None:
        import websocket

        read_timeout = getattr(websocket, "WebSocketTimeoutException", TimeoutError)
        # No message names a prompt removed from ComfyUI's queue, and a ComfyUI hung with
        # the socket open says nothing at all; so every few seconds it is asked.
        lively = checked = time.monotonic()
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
                # Still queued, or ComfyUI silent: its silence has a limit of its own.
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
            if self._heard(event, prompt_id, on_progress, on_node):
                return
            if event.get("data", {}).get("prompt_id") == prompt_id:
                lively = time.monotonic()

    @staticmethod
    def _heard(
        event: dict, prompt_id: str, on_progress: ProgressFn | None, on_node: NodeFn | None
    ) -> bool:
        """One message on the socket, passed on: True when it says the prompt is done."""
        kind, data = event.get("type"), event.get("data", {})
        ours = data.get("prompt_id") == prompt_id
        # Progress for other clients' jobs shares this socket's feed.
        mine = ours or data.get("prompt_id") is None
        if kind == "progress" and on_progress is not None and mine:
            on_progress(data.get("value", 0), data.get("max"))
        elif kind == "executing" and on_node is not None and data.get("node") is not None and mine:
            on_node(str(data["node"]))
        elif kind == "execution_interrupted" and ours:
            raise Interrupted(f"{prompt_id} was stopped")
        elif kind == "execution_error" and ours:
            raise ComfyError(f"generation failed: {data.get('exception_message')}")
        return kind == "executing" and data.get("node") is None and ours

    def _await_poll(self, prompt_id: str, check: Callable[[], str] | None = None) -> None:
        asked = check or self._checker(prompt_id)
        lively = time.monotonic()
        while time.monotonic() - lively < self.timeout:
            # A prompt taken off the queue never reaches /history, and an interrupted one
            # is reported there as an error; either way it was us who stopped it.
            if prompt_id in self._stopped:
                raise Interrupted(f"{prompt_id} was stopped")
            where = asked()
            if where == "done":
                return
            if where in ("queued", "unknown"):
                # A silent ComfyUI is given its own limit by the check, not the timeout.
                lively = time.monotonic()
            time.sleep(_POLL_INTERVAL_S)
        raise TimeoutError(f"no sign of {prompt_id} for {self.timeout:.0f} s")


class _Silence:
    """How long ComfyUI has failed to answer one wait, told to ``on_reach`` as the silence starts
    and as it ends. :meth:`missed` raises what ComfyUI failed with once it is silent too long."""

    def __init__(self, on_reach: ReachFn | None) -> None:
        self._on_reach = on_reach
        self._since: float | None = None

    def missed(self, exc: Unreachable) -> None:
        now = time.monotonic()
        if self._since is None:
            self._since = now
            self._tell(False)
        if now - self._since >= _UNREACHABLE_AFTER_S:
            raise exc

    def heard(self) -> None:
        if self._since is not None:
            self._since = None
            self._tell(True)

    def _tell(self, reachable: bool) -> None:
        if self._on_reach is not None:
            self._on_reach(reachable)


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
