"""The workbench on the wire: a small localhost server, nothing more.

Nothing here leaves the machine. The server binds to 127.0.0.1, the page
carries no external assets — the component library it runs on is vendored
under ``static/vendor`` — and frames are served by their position in the
folder rather than by path, so there is no route from a URL to an arbitrary
file.
"""

from __future__ import annotations

import json
import re
import sys
import threading
import webbrowser
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .chain import Workbench

STATIC = Path(__file__).parent / "ui" / "static"

# Save reporting: the stage, its manifest, and where it landed.
OnSave = Callable[[str, dict, Path], None]

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    # The MIME type native ES modules require; anything else and the browser
    # refuses to run the file as JavaScript.
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".bmp": "image/bmp",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
    ".tga": "image/x-tga",
}

STAGES = ("pick", "pack", "animate")


def _static_file(url_path: str) -> Path | None:
    """The file behind a URL path, if it is one this install ships.

    The path is never URL-decoded and must resolve inside the static folder,
    so there is no way to spell a path to anything outside it.
    """
    if url_path == "/":
        return STATIC / "index.html"
    relative = url_path.lstrip("/")
    if not relative:
        return None
    root = STATIC.resolve()
    target = (STATIC / relative).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        return None
    return target


def _knob(body: dict, name: str):
    value = body.get(name)
    if value is None:
        raise KeyError(name)
    return value


def _make_handler(workbench: Workbench, on_save: OnSave | None):
    class WorkbenchHandler(BaseHTTPRequestHandler):
        # The request log would bury the few lines that matter, so it is dropped.
        def log_message(self, format: str, *args) -> None:
            pass

        def do_GET(self) -> None:
            url = urlparse(self.path)

            page = _static_file(url.path)
            if page is not None:
                try:
                    body = page.read_bytes()
                except OSError:
                    self._json(500, {"error": f"{page.name} is missing from the install"})
                    return
                content_type = CONTENT_TYPES.get(
                    page.suffix.lower(), "application/octet-stream"
                )
                self._send(200, content_type, body)
                return

            if url.path == "/state.json":
                self._send(
                    200, "application/json", json.dumps(workbench.state()).encode()
                )
                return

            if url.path == "/pick/frames.json":
                self._send(
                    200,
                    "application/json",
                    json.dumps(workbench.pick.payload()).encode(),
                )
                return

            for prefix, session in (
                ("/pick/thumb/", workbench.pick),
                ("/animate/thumb/", workbench.animate),
            ):
                match = re.fullmatch(prefix + r"(\d+)", url.path)
                if match:
                    try:
                        width = int((parse_qs(url.query).get("w") or [320])[0])
                        body = session.thumbnail(int(match.group(1)), width)
                    except (IndexError, ValueError):
                        self._json(404, {"error": "no such frame"})
                        return
                    self._send(200, "image/jpeg", body, cache=True)
                    return

            for prefix, stage in (
                ("/pick/frame/", workbench.pick),
                ("/animate/frame/", workbench.animate),
            ):
                if url.path.startswith(prefix):
                    try:
                        index = int(url.path[len(prefix) :])
                        body, suffix = stage.frame_bytes(index)
                    except (IndexError, ValueError, OSError):
                        self._json(404, {"error": "no such frame"})
                        return
                    content_type = CONTENT_TYPES.get(suffix, "application/octet-stream")
                    self._send(200, content_type, body, cache=True)
                    return

            self._json(404, {"error": f"no {url.path}"})

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(body, dict):
                    raise TypeError("body must be an object")
            except (ValueError, TypeError) as exc:
                self._json(400, {"error": f"bad request: {exc}"})
                return

            path = urlparse(self.path).path

            if path == "/pick/group":
                try:
                    workbench.pick.regroup(
                        unique=_knob(body, "unique"),
                        threshold=_knob(body, "threshold"),
                        compare=_knob(body, "compare"),
                        scenes=_knob(body, "scenes"),
                        scene_threshold=_knob(body, "scene_threshold"),
                        pick=_knob(body, "pick"),
                    )
                except KeyError as exc:
                    self._json(400, {"error": f"missing knob: {exc.args[0]}"})
                    return
                except (TypeError, ValueError) as exc:
                    self._json(400, {"error": str(exc)})
                    return
                self._json(200, workbench.pick.payload())
                return

            if path == "/pick/save":
                indices = body.get("indices")
                if not isinstance(indices, list) or not indices:
                    self._json(400, {"error": "nothing is selected"})
                    return
                manifest = self._saved(workbench.pick.save, indices)
                if manifest is None:
                    return
                # New picks mean new inputs for everything downstream.
                workbench.note_saved_picks()
                if on_save is not None:
                    on_save("pick", manifest, workbench.pick.output)
                self._json(
                    200,
                    {
                        "written": manifest["frames_picked"],
                        "output": str(workbench.pick.output),
                    },
                )
                return

            if path == "/pack/layout":
                self._answer(body, workbench.pack.layout)
                return

            if path == "/pack/preview":
                try:
                    png = workbench.pack.preview(body)
                except (TypeError, ValueError) as exc:
                    self._json(400, {"error": str(exc)})
                    return
                self._send(200, "image/png", png)
                return

            if path == "/pack/save":
                output = workbench.sheet_output()
                manifest = self._saved(workbench.pack.save, body, output)
                if manifest is None:
                    return
                if on_save is not None:
                    on_save("pack", manifest, output)
                self._json(
                    200,
                    {
                        "output": str(output),
                        "atlas": str(output.with_suffix(".json")),
                        "sheet": manifest["sheet"],
                        "occupancy": manifest["occupancy"],
                    },
                )
                return

            if path == "/animate/plan":
                self._answer(body, workbench.animate.plan)
                return

            if path == "/animate/save":
                try:
                    output = workbench.anim_output(workbench.animate.format_of(body))
                except (TypeError, ValueError) as exc:
                    self._json(400, {"error": str(exc)})
                    return
                manifest = self._saved(workbench.animate.save, body, output)
                if manifest is None:
                    return
                if on_save is not None:
                    on_save("animate", manifest, output)
                self._json(
                    200,
                    {"output": str(output), "animation": manifest["animation"]},
                )
                return

            if path == "/quit":
                self._json(200, {"ok": True})
                # shutdown() blocks until the serving loop exits, so it must
                # not run on the loop's own thread -- but this is a worker.
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return

            self._json(404, {"error": "no such endpoint"})

        def _answer(self, body: dict, call: Callable[[dict], dict]) -> None:
            """Run a stage call, turning knob mistakes into 400s."""
            try:
                payload = call(body)
            except (TypeError, ValueError) as exc:
                self._json(400, {"error": str(exc)})
                return
            self._json(200, payload)

        def _saved(self, call: Callable, *args) -> dict | None:
            """Run a save, answering refused overwrites and broken writes."""
            try:
                return call(*args)
            except (FileExistsError, ValueError, TypeError) as exc:
                # 409 for a refused overwrite, 400 for a knob or frame that
                # is not there, 500 for the disk's own complaints.
                if isinstance(exc, FileExistsError):
                    self._json(409, {"error": str(exc)})
                else:
                    self._json(400, {"error": str(exc)})
                return None
            except OSError as exc:
                self._json(500, {"error": str(exc)})
                return None

        def _send(
            self, status: int, content_type: str, body: bytes, cache: bool = False
        ) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            if cache:
                # Frames do not change under a running session, so the browser
                # may as well keep them.
                self.send_header("Cache-Control", "max-age=3600")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status: int, payload: dict) -> None:
            self._send(status, "application/json", json.dumps(payload).encode())

    return WorkbenchHandler


class WorkbenchServer(ThreadingHTTPServer):
    daemon_threads = True


def workbench_server(
    workbench: Workbench, *, port: int = 0, on_save: OnSave | None = None
) -> WorkbenchServer:
    """The workbench server, bound and ready but not yet serving.

    Port 0 asks the machine for a free one; ``server_address[1]`` holds what
    it got. Serving, stopping and browser-opening are the caller's business,
    which is what makes this testable without a terminal.
    """
    handler = _make_handler(workbench, on_save)
    return WorkbenchServer(("127.0.0.1", port), handler)


def serve_workbench(
    workbench: Workbench,
    *,
    port: int = 0,
    open_browser: bool = True,
    start_stage: str = "pick",
    on_save: OnSave | None = None,
) -> None:
    """Serve the workbench until Ctrl+C or a POST /quit, then return."""
    if start_stage not in STAGES:
        raise ValueError(f"stage must be one of {', '.join(STAGES)}")
    server = workbench_server(workbench, port=port, on_save=on_save)
    base = f"http://127.0.0.1:{server.server_address[1]}/"
    url = f"{base}?stage={start_stage}"
    print(
        f"\rserving {workbench.pick.count} frames from {workbench.folder} "
        f"at {url} (Ctrl+C to stop)",
        file=sys.stderr,
        flush=True,
    )
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
