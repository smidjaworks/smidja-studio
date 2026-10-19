"""Talk to a running ComfyUI over its HTTP + websocket API.

The HTTP calls go through :mod:`urllib`; the websocket, used to wait for a job to
finish, through ``websocket-client``. If the socket cannot be reached (a proxy in
the way, a flaky connection), completion falls back to polling ``/history``, which
is also what makes the client testable against a plain HTTP stub.

For a localhost ComfyUI the corporate proxy is bypassed deliberately, so a
TLS-inspecting proxy never sits between the tool and a local server.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections.abc import Callable

# How long to wait for one generation before giving up, and how often to poll.
DEFAULT_TIMEOUT_S = 300.0
_POLL_INTERVAL_S = 0.5
_LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})

# (done_steps, total_steps) for one generation; total is None while unknown.
ProgressFn = Callable[[int, int | None], None]
# The id of the node ComfyUI has just started running.
NodeFn = Callable[[str], None]


class ComfyError(RuntimeError):
    """A ComfyUI request was rejected or a generation failed."""


class Interrupted(ComfyError):
    """A generation was stopped on purpose (``/interrupt`` or a queue delete), not a failure."""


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
            raise ComfyError(f"could not reach ComfyUI at {self.host}: {exc.reason}") from None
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
            raise ComfyError(f"could not reach ComfyUI at {self.host}: {exc.reason}") from None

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
        """The history entry for a prompt id, or ``{}`` if it isn't there yet."""
        data = json.loads(self._get(f"/history/{prompt_id}"))
        return data.get(prompt_id, {})

    def fetch_image(self, filename: str, subfolder: str, type: str) -> bytes:
        """Download one output file: ComfyUI's /view serves images, clips and tracks alike."""
        return self._get(
            "/view", {"filename": filename, "subfolder": subfolder, "type": type}
        )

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
            ).encode("utf-8")
        body += f"{crlf}--{boundary}--{crlf}".encode("utf-8")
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
            raise ComfyError(f"could not reach ComfyUI at {self.host}: {exc.reason}") from None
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
            raise ComfyError(f"could not reach ComfyUI at {self.host}: {exc.reason}") from None
        except (OSError, ValueError) as exc:  # a timeout mid-read, or not ComfyUI at all
            raise ComfyError(f"could not reach ComfyUI at {self.host}: {exc}") from None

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
        except Interrupted:
            raise
        except Exception:  # noqa: BLE001 - any ws trouble means fall back to polling
            self._await_poll(prompt_id)
        return self.history(prompt_id)

    def _await_ws(
        self, prompt_id: str, on_progress: ProgressFn | None, on_node: NodeFn | None = None
    ) -> None:
        from websocket import create_connection  # imported here so tests need no ws

        scheme = "wss" if self.host.startswith("https") else "ws"
        base = self.host.split("://", 1)[1]
        ws = create_connection(
            f"{scheme}://{base}/ws?clientId={self.client_id}", timeout=self.timeout
        )
        deadline = time.monotonic() + self.timeout
        try:
            # The socket opens after the prompt is queued, so a quick or cached
            # job can finish first and its "done" message never reaches us.
            if self.history(prompt_id).get("outputs"):
                return
            while time.monotonic() < deadline:
                message = ws.recv()
                if isinstance(message, bytes):
                    continue  # binary preview frame
                event = json.loads(message)
                kind, data = event.get("type"), event.get("data", {})
                # Progress for other clients' jobs shares this socket's feed.
                mine = data.get("prompt_id") in (None, prompt_id)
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
            raise TimeoutError(f"timed out waiting for {prompt_id}")
        finally:
            ws.close()

    def _await_poll(self, prompt_id: str) -> None:
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            # A prompt taken off the queue never reaches /history, and an interrupted one
            # is reported there as an error; either way it was us who stopped it.
            if prompt_id in self._stopped:
                raise Interrupted(f"{prompt_id} was stopped")
            entry = self.history(prompt_id)
            if entry.get("outputs"):
                return
            status = entry.get("status", {})
            if status.get("status_str") == "error":
                raise ComfyError(f"generation failed for {prompt_id}")
            time.sleep(_POLL_INTERVAL_S)
        raise TimeoutError(f"timed out waiting for {prompt_id}")


def _build_opener(host: str) -> urllib.request.OpenerDirector:
    """An opener that bypasses the proxy for a local host."""
    hostname = urllib.parse.urlparse(host).hostname or ""
    if hostname in _LOCAL_HOSTS:
        # Empty ProxyHandler => no proxy, so a TLS-inspecting proxy can't intercept
        # traffic to a local ComfyUI.
        return urllib.request.build_opener(urllib.request.ProxyHandler({}))
    # A remote host keeps the environment's proxy settings and system trust store.
    return urllib.request.build_opener()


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
