"""Talk to a running ComfyUI over its HTTP + websocket API.

The HTTP calls go through :mod:`urllib`; the websocket, used to wait for a job to
finish, through ``websocket-client``. If the socket cannot be reached (a proxy in
the way, a flaky connection), completion falls back to polling ``/history``, which
is also what makes the client testable against a plain HTTP stub.

For a localhost ComfyUI the corporate proxy is bypassed deliberately, so a
TLS-inspecting proxy never sits between the tool and a local server.

A host that asks for a key is sent one (``api_key``) with every request, as ``X-API-Key``.
Comfy Cloud is such a host, and speaks a dialect of its own besides: what differs is
:mod:`comfy_batch.cloud`, and the few places here that ask ``self.cloud``.
"""

from __future__ import annotations

import http.client
import json
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections.abc import Callable
from typing import TypeVar

from . import cloud as cloud_dialect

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
# The header a host that asks for a key reads it from (Comfy Cloud's name for it).
KEY_HEADER = "X-API-Key"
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


class Refused(ComfyError):
    """The host would not take the API key (401 or 403): a wrong one, or none where one is
    asked for (``keyed`` says which). Every request after it would be refused the same way."""

    def __init__(self, message: str, *, keyed: bool) -> None:
        super().__init__(message)
        self.keyed = keyed


def _why(exc: BaseException) -> str:
    """What stopped a request, in words. Windows out of sockets is said as that: its own
    "No buffer space available" names neither the cause nor what to do about it."""
    reason = getattr(exc, "reason", exc)
    if _NO_SOCKETS in (getattr(reason, "winerror", None), getattr(reason, "errno", None)):
        return (
            "this machine has run out of sockets (WinError 10055): something on it opens "
            "connections faster than Windows frees them; stop that, or wait a minute"
        )
    if isinstance(reason, ConnectionRefusedError):
        return "nothing answers there: is ComfyUI running, and on that port?"
    if isinstance(reason, socket.gaierror):
        return "the host name is not known: check its spelling"
    if isinstance(reason, TimeoutError):
        return "it did not answer in time"
    return str(reason)


class ComfyClient:
    """A minimal client for one ComfyUI server."""

    def __init__(
        self,
        host: str = "http://127.0.0.1:8188",
        *,
        client_id: str | None = None,
        timeout: float = DEFAULT_TIMEOUT_S,
        api_key: str | None = None,
        cloud: bool | None = None,
    ) -> None:
        self.host = host.rstrip("/")
        self.client_id = client_id or uuid.uuid4().hex
        self.timeout = timeout
        # Sent with every request and never said: not in a message, a manifest or a repr.
        self._api_key = (api_key or "").strip() or None
        # Whether the host is Comfy Cloud, told by its address unless said.
        self.cloud = cloud_dialect.is_cloud(self.host) if cloud is None else cloud
        # How often a wait without a websocket asks: a hosted service is asked more gently.
        self._poll_every = cloud_dialect.POLL_INTERVAL_S if self.cloud else _POLL_INTERVAL_S
        self._opener = _build_opener(self.host)
        # Prompt ids this client stopped itself, so a wait can tell that from a failure.
        self._stopped: set[str] = set()

    # -- HTTP -------------------------------------------------------------

    def _url(self, path: str, query: dict | None = None) -> str:
        url = f"{self.host}{cloud_dialect.PREFIX if self.cloud else ''}{path}"
        if query:
            url += "?" + urllib.parse.urlencode(query)
        return url

    def _request(
        self,
        path: str,
        query: dict | None = None,
        *,
        data: bytes | None = None,
        content_type: str | None = None,
    ) -> urllib.request.Request:
        """A request to the host, with the key when there is one. The key is a header urllib
        does not repeat when it follows a redirect: Comfy Cloud answers ``/view`` with one to
        a signed address at its file store, which must never be sent the key."""
        headers = {"Content-Type": content_type} if content_type else {}
        request = urllib.request.Request(self._url(path, query), data=data, headers=headers)
        if self._api_key:
            request.add_unredirected_header(KEY_HEADER, self._api_key)
        return request

    def _open(self, request: urllib.request.Request, timeout: float | None = None):
        """Send ``request``; a host that will not take the key is :class:`Refused`, and Comfy
        Cloud's own refusals (no credits, no subscription) are said as what they are. Any
        other failure is the caller's to say."""
        try:
            return self._opener.open(request, timeout=timeout or self.timeout)
        except urllib.error.HTTPError as exc:
            refusal = self._refusal(exc)
            if refusal is None:
                raise
            exc.close()
            raise refusal from None

    def _refusal(self, exc: urllib.error.HTTPError) -> ComfyError | None:
        """What a 401, 403, 402 or 429 means, when it is the host that said it (a file store
        the host redirected to refuses for reasons of its own); None for any other answer."""
        answered = urllib.parse.urlparse(getattr(exc, "url", None) or self.host).netloc
        if answered != urllib.parse.urlparse(self.host).netloc:
            return None
        who = "Comfy Cloud" if self.cloud else f"ComfyUI at {self.host}"
        if exc.code in (401, 403):
            keyed = self._api_key is not None
            said = "refused the API key" if keyed else "asks for an API key"
            return Refused(f"{who} {said}", keyed=keyed)
        if self.cloud and exc.code in cloud_dialect.REFUSALS:
            return ComfyError(f"{who} {cloud_dialect.REFUSALS[exc.code]}")
        return None

    def _get(self, path: str, query: dict | None = None, *, timeout: float | None = None) -> bytes:
        with self._open(self._request(path, query), timeout) as response:
            return response.read()

    def queue(self, graph: dict) -> str:
        """Submit a graph and return its prompt id."""
        asked = (
            cloud_dialect.prompt_body(graph, self._api_key)
            if self.cloud
            else {"prompt": graph, "client_id": self.client_id}
        )
        request = self._request(
            "/prompt", data=json.dumps(asked).encode("utf-8"), content_type="application/json"
        )
        try:
            with self._open(request) as response:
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

    def _post_json(self, path: str, payload: dict | None, timeout: float | None = None) -> None:
        """POST ``payload`` as JSON; None posts nothing at all."""
        request = (
            self._request(path, data=b"")
            if payload is None
            else self._request(
                path, data=json.dumps(payload).encode("utf-8"), content_type="application/json"
            )
        )
        try:
            with self._open(request, timeout) as response:
                response.read()
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")
            raise ComfyError(f"ComfyUI refused {path}: {detail}") from None
        except urllib.error.URLError as exc:
            raise Unreachable(f"could not reach ComfyUI at {self.host}: {_why(exc)}") from None

    def free_memory(self, timeout: float | None = None) -> None:
        """Have ComfyUI unload its models from the graphics card and forget what it cached. It
        does once it is idle, a moment after it answers, and loads them again with the next
        prompt. ``timeout`` overrides the client's, made for a whole generation. Comfy Cloud has
        no such call and is not asked."""
        if not self.cloud:
            self._post_json("/free", {"unload_models": True, "free_memory": True}, timeout)

    def interrupt(self, prompt_id: str) -> str:
        """Stop ``prompt_id`` wherever it is, and say where that was.

        Answers ``"running"`` (interrupted), ``"pending"`` (taken off the queue) or
        ``"gone"`` (already finished, or not ours to find). It looks at ``/queue``
        first so that a prompt another client is running is never interrupted by
        mistake: ``/interrupt`` alone stops whatever happens to be running. (Comfy Cloud's
        takes no prompt id: it stops what this account is running, so it too is asked only
        once the prompt is seen to run.)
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
            self._post_json("/interrupt", None if self.cloud else {"prompt_id": prompt_id})
            return "running"
        if any(len(row) > 1 and row[1] == prompt_id for row in queue.get("queue_pending", [])):
            self._stopped.add(prompt_id)
            self._post_json("/queue", {"delete": [prompt_id]})
            return "pending"
        return "gone"

    def history(self, prompt_id: str) -> dict:
        """The history entry for a prompt id, or ``{}`` if it isn't there yet.

        ComfyUI not answering is :class:`Unreachable`. Comfy Cloud keeps no ``/history``:
        its record of the job is read as the entry a ComfyUI would answer.
        """
        if self.cloud:
            return cloud_dialect.history_entry(self._ask(f"/jobs/{prompt_id}", absent={}))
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

    def _ask(self, path: str, absent: object = None) -> object:
        """A GET made while waiting, read as JSON: short, and any failure to answer is
        :class:`Unreachable`. A server error (5xx) and an answer cut off mid-way (an antivirus on
        loopback does that, see :class:`_ClientClosesConnection`) are ComfyUI not answering
        properly, not a verdict on the prompt; a 4xx is a refusal (:class:`ComfyError`), but
        for a 404 where ``absent`` says what a thing that is not there reads as."""
        try:
            return json.loads(self._get(path, timeout=_ASK_TIMEOUT_S))
        except urllib.error.HTTPError as exc:
            if exc.code == 404 and absent is not None:
                return absent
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
            why = status.get("reason")  # Comfy Cloud's record says why; a ComfyUI's does not
            raise ComfyError(f"generation failed for {prompt_id}" + (f": {why}" if why else ""))
        return "done" if status.get("completed") else "queued"

    def fetch_image(self, filename: str, subfolder: str, type: str) -> bytes:
        """Download one output file: ComfyUI's /view serves images, clips and tracks alike.
        A refusal is a :class:`ComfyError`. ComfyUI gone mid-download is forgiven as a wait is
        (for up to ``_UNREACHABLE_AFTER_S``, asking again meanwhile): the file is made, and a
        dropped connection must not lose it. Silent for longer, it is :class:`Unreachable`."""
        return _forgiving(lambda: self._fetch_once(filename, subfolder, type), _Silence(None))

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
        request = self._request(
            "/upload/image", data=body, content_type=f"multipart/form-data; boundary={boundary}"
        )
        try:
            with self._open(request) as response:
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
        reachability check answers in seconds. Any failure is a :class:`ComfyError`; a key
        the host will not take is :class:`Refused`. Comfy Cloud answers this one to anybody,
        so there the key is tried first, by asking whose it is.
        """
        try:
            if self.cloud:
                self._get(cloud_dialect.WHOSE_KEY, timeout=timeout)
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
        return _forgiving(lambda: self.history(prompt_id), silence)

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
        url = f"{scheme}://{base}/ws?clientId={self.client_id}"
        if self._api_key is None:
            return websocket.create_connection(url, timeout=_RECV_S)
        if self.cloud:  # its socket takes the key in the address
            url += "&" + urllib.parse.urlencode({"token": self._api_key})
        return websocket.create_connection(
            url, timeout=_RECV_S, header=[f"{KEY_HEADER}: {self._api_key}"]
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
            event = self._read_event(ws, read_timeout)
            if event is None:
                continue
            done = self._heard(event, prompt_id, on_progress, on_node)
            if self.cloud and (done or cloud_dialect.says_done(event, prompt_id)):
                # Its record of the job may trail the message: asked until it says so too.
                self._await_poll(prompt_id, check)
                return
            if done:
                return
            if event.get("data", {}).get("prompt_id") == prompt_id:
                lively = time.monotonic()

    @staticmethod
    def _read_event(ws, read_timeout: type[BaseException]) -> dict | None:
        """The next message on the socket, or ``None`` when none came (a timeout, a preview frame)."""
        try:
            message = ws.recv()
        except read_timeout:
            return None
        if isinstance(message, bytes):
            return None  # binary preview frame
        return json.loads(message)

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
            time.sleep(self._poll_every)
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


_T = TypeVar("_T")


def _forgiving(ask: Callable[[], _T], silence: _Silence) -> _T:
    """``ask()``, asked again while ComfyUI does not answer, for as long as ``silence`` forgives
    it (then its :class:`Unreachable`)."""
    while True:
        try:
            answer = ask()
        except Unreachable as exc:
            silence.missed(exc)
            time.sleep(_POLL_INTERVAL_S)
            continue
        silence.heard()
        return answer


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
