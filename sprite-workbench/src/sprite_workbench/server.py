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
import string
import sys
import threading
import webbrowser
from collections import OrderedDict
from collections.abc import Callable
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from frame_extractor.extract import write_frames

from . import gallery, projects
from .chain import Workbench
from .thumbs import thumbnail_of_file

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

GALLERY_THUMB_CACHE = 512  # entries; a 200px JPEG is a few KB, so this is tens of MB

# Recognized as something `POST /extract` can decode, everywhere a folder is
# browsed or an `input` is checked -- not an attempt at an exhaustive list of
# every container ffmpeg/PyAV can open.
VIDEO_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}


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


def _list_dir(target: Path) -> dict:
    """Immediate subdirectories and video files of `target`, metadata only."""
    target = target.resolve()
    try:
        children = list(target.iterdir())
    except OSError:
        children = []
    entries = []
    for child in children:
        try:
            if child.is_dir():
                entries.append({"name": child.name, "path": str(child), "kind": "dir"})
            elif child.suffix.lower() in VIDEO_SUFFIXES and child.is_file():
                entries.append({"name": child.name, "path": str(child), "kind": "video"})
        except OSError:
            continue
    # Folders (browsable) before videos (a leaf pick), each alphabetical.
    entries.sort(key=lambda e: (e["kind"] != "dir", e["name"].lower()))
    parent = str(target.parent) if target.parent != target else None
    return {"path": str(target), "parent": parent, "entries": entries}


def _browse(path_str: str | None) -> dict:
    """Directory listing behind `GET /browse` -- drives/home if no path is given.

    Intentionally unrestricted to the whole disk: the same trust boundary
    the CLI's own positional `input` folder already has. It can only ever
    answer with directory names, never file bytes, so it cannot become an
    arbitrary-file-read route.
    """
    if not path_str:
        if sys.platform == "win32":
            entries = [
                {"name": f"{letter}:\\", "path": f"{letter}:\\", "kind": "dir"}
                for letter in string.ascii_uppercase
                if Path(f"{letter}:\\").exists()
            ]
            return {"path": None, "parent": None, "entries": entries}
        return _list_dir(Path.home())
    target = Path(path_str)
    if not target.is_dir():
        raise FileNotFoundError(f"no such directory: {path_str}")
    return _list_dir(target)


class Registry:
    """Which folders are open right now, backed by the persisted projects list.

    Constructing a `Workbench` does real work -- it scans and hashes every
    frame -- so folders are only ever built on `open()`, and then kept alive
    for the life of the process rather than rebuilt each time they're
    revisited.
    """

    def __init__(self, projects_path: Path):
        self.projects_path = projects_path
        self._open: dict[str, Workbench] = {}
        self.active_id: str | None = None

    def bootstrap(self, workbench: Workbench, id: str = "cli") -> None:
        """Seed with a folder opened directly on the command line.

        Deliberately bypasses projects.json -- opening a folder from the CLI
        should not silently start persisting it to a file the user never
        asked to write to.
        """
        self._open[id] = workbench
        self.active_id = id

    def active(self) -> Workbench | None:
        if self.active_id is None:
            return None
        return self._open.get(self.active_id)

    def entries(self) -> list[dict]:
        entries = projects.load(self.projects_path)
        for entry in entries:
            entry["is_open"] = entry["id"] in self._open
            entry["is_active"] = entry["id"] == self.active_id
        return entries

    def add(
        self,
        folder: Path,
        *,
        output_root: Path | None = None,
        label: str | None = None,
    ) -> dict:
        entries = projects.load(self.projects_path)
        entry = projects.make_entry(folder, output_root=output_root, label=label)
        entries.append(entry)
        projects.save(entries, self.projects_path)
        return entry

    def remove(self, entry_id: str) -> None:
        entries = [e for e in projects.load(self.projects_path) if e["id"] != entry_id]
        projects.save(entries, self.projects_path)
        self._open.pop(entry_id, None)
        if self.active_id == entry_id:
            self.active_id = None

    def open(self, entry_id: str) -> Workbench:
        entries = projects.load(self.projects_path)
        entry = next((e for e in entries if e["id"] == entry_id), None)
        if entry is None:
            raise KeyError(entry_id)
        if entry_id not in self._open:
            self._open[entry_id] = Workbench(
                Path(entry["path"]), output_root=Path(entry["output_root"])
            )
        entry["last_opened"] = datetime.now(timezone.utc).isoformat()
        projects.save(entries, self.projects_path)
        self.active_id = entry_id
        return self._open[entry_id]

    def project_identity(self, folder_name: str) -> tuple[str | None, str]:
        """The active entry's id/label, or a fallback for an unlisted folder.

        A CLI-bootstrapped workbench (id "cli") never has a matching entry --
        its label falls back to the folder's own name rather than a
        fabricated project id.
        """
        matched = next(
            (e for e in projects.load(self.projects_path) if e["id"] == self.active_id),
            None,
        )
        if matched is None:
            return None, folder_name
        return matched["id"], matched["label"]


def _make_handler(registry: Registry, on_save: OnSave | None, gallery_path: Path):
    # A gallery thumbnail's own cache, separate from a stage's -- keyed by
    # mtime too, so a force-overwritten output at the same path invalidates
    # itself rather than serving a stale picture.
    thumb_lock = threading.Lock()
    thumb_cache: OrderedDict[tuple[str, int, int], bytes] = OrderedDict()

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

            if url.path == "/projects.json":
                self._json(200, {"entries": registry.entries()})
                return

            if url.path == "/browse":
                query_path = (parse_qs(url.query).get("path") or [None])[0]
                try:
                    payload = _browse(query_path)
                except FileNotFoundError as exc:
                    self._json(404, {"error": str(exc)})
                    return
                self._json(200, payload)
                return

            if url.path == "/gallery.json":
                entries = gallery.load(gallery_path)
                for entry in entries:
                    entry["exists"] = Path(entry["file"]).is_file()
                self._json(200, {"entries": entries})
                return

            match = re.fullmatch(r"/gallery/thumb/(\w+)", url.path)
            if match:
                entry = self._gallery_entry(match.group(1))
                if entry is None:
                    self._json(404, {"error": "no such gallery entry"})
                    return
                path = Path(entry["file"])
                if not path.is_file():
                    self._json(404, {"error": "the file is no longer on disk"})
                    return
                width = int((parse_qs(url.query).get("w") or [200])[0])
                width = max(48, min(640, width))
                key = (entry["id"], path.stat().st_mtime_ns, width)
                with thumb_lock:
                    cached = thumb_cache.get(key)
                    if cached is not None:
                        thumb_cache.move_to_end(key)
                if cached is None:
                    try:
                        cached = thumbnail_of_file(path, width)
                    except OSError as exc:
                        self._json(500, {"error": str(exc)})
                        return
                    with thumb_lock:
                        thumb_cache[key] = cached
                        while len(thumb_cache) > GALLERY_THUMB_CACHE:
                            thumb_cache.popitem(last=False)
                self._send(200, "image/jpeg", cached, cache=True)
                return

            match = re.fullmatch(r"/gallery/frame/(\w+)", url.path)
            if match:
                entry = self._gallery_entry(match.group(1))
                if entry is None:
                    self._json(404, {"error": "no such gallery entry"})
                    return
                path = Path(entry["file"])
                try:
                    body = path.read_bytes()
                except OSError:
                    self._json(404, {"error": "the file is no longer on disk"})
                    return
                content_type = CONTENT_TYPES.get(
                    path.suffix.lower(), "application/octet-stream"
                )
                self._send(200, content_type, body, cache=True)
                return

            workbench = registry.active()
            if workbench is None:
                self._json(409, {"error": "no folder open"})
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

            if path == "/projects/add":
                raw_path = body.get("path")
                if not raw_path:
                    self._json(400, {"error": "path is required"})
                    return
                folder = Path(raw_path)
                if not folder.is_dir():
                    self._json(400, {"error": f"no such directory: {raw_path}"})
                    return
                output_root = (
                    Path(body["output_root"]) if body.get("output_root") else None
                )
                entry = registry.add(
                    folder, output_root=output_root, label=body.get("label")
                )
                self._json(200, entry)
                return

            if path == "/projects/remove":
                entry_id = body.get("id")
                if not entry_id:
                    self._json(400, {"error": "id is required"})
                    return
                registry.remove(entry_id)
                self._json(200, {"ok": True})
                return

            if path == "/projects/open":
                entry_id = body.get("id")
                if not entry_id:
                    self._json(400, {"error": "id is required"})
                    return
                try:
                    opened = registry.open(entry_id)
                except KeyError:
                    self._json(404, {"error": "no such project"})
                    return
                except (OSError, ValueError) as exc:
                    self._json(400, {"error": str(exc)})
                    return
                self._json(200, opened.state())
                return

            if path == "/gallery/remove":
                entry_id = body.get("id")
                if not entry_id:
                    self._json(400, {"error": "id is required"})
                    return
                entries = [e for e in gallery.load(gallery_path) if e["id"] != entry_id]
                gallery.save(entries, gallery_path)
                self._json(200, {"ok": True})
                return

            if path == "/extract":
                raw_video = body.get("video")
                if not raw_video:
                    self._json(400, {"error": "video is required"})
                    return
                video = Path(raw_video)
                if not video.is_file():
                    self._json(400, {"error": f"no such file: {raw_video}"})
                    return
                output = (
                    Path(body["output"])
                    if body.get("output")
                    else video.parent / "frames" / video.stem
                )
                if (
                    not body.get("force")
                    and output.is_dir()
                    and any(output.iterdir())
                ):
                    self._json(
                        409,
                        {"error": f"{output} is not empty; pass force to overwrite"},
                    )
                    return
                try:
                    manifest = write_frames(
                        video,
                        output,
                        start=body.get("start"),
                        end=body.get("end"),
                        max_frames=body.get("max_frames"),
                    )
                except Exception as exc:  # noqa: BLE001 - decode failures come from PyAV in many shapes
                    self._json(400, {"error": str(exc)})
                    return
                self._json(
                    200,
                    {
                        "output": str(output),
                        "frames_extracted": manifest["frames_extracted"],
                    },
                )
                return

            if path == "/quit":
                self._json(200, {"ok": True})
                # shutdown() blocks until the serving loop exits, so it must
                # not run on the loop's own thread -- but this is a worker.
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return

            workbench = registry.active()
            if workbench is None:
                self._json(409, {"error": "no folder open"})
                return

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
                self._record_save(workbench, "pack", manifest, output)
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
                self._record_save(workbench, "animate", manifest, output)
                if on_save is not None:
                    on_save("animate", manifest, output)
                self._json(
                    200,
                    {"output": str(output), "animation": manifest["animation"]},
                )
                return

            self._json(404, {"error": "no such endpoint"})

        def _record_save(
            self, workbench: Workbench, stage: str, manifest: dict, output: Path
        ) -> None:
            """Append a gallery entry for a finished pack or animate save."""
            project_id, project_label = registry.project_identity(workbench.folder.name)
            entry = gallery.make_entry(
                stage,
                manifest,
                output,
                project_path=workbench.folder,
                project_output_root=workbench.output_root,
                project_label=project_label,
                project_id=project_id,
            )
            entries = gallery.load(gallery_path)
            entries.append(entry)
            gallery.save(entries, gallery_path)

        def _gallery_entry(self, entry_id: str) -> dict | None:
            return next(
                (e for e in gallery.load(gallery_path) if e["id"] == entry_id), None
            )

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
    workbench: Workbench | None = None,
    *,
    port: int = 0,
    on_save: OnSave | None = None,
    projects_path: Path | None = None,
    gallery_path: Path | None = None,
) -> WorkbenchServer:
    """The workbench server, bound and ready but not yet serving.

    Port 0 asks the machine for a free one; ``server_address[1]`` holds what
    it got. Serving, stopping and browser-opening are the caller's business,
    which is what makes this testable without a terminal. A `workbench`
    given here is opened directly, bypassing the persisted projects list (see
    `Registry.bootstrap`); omit it to start with nothing open, for a UI that
    opens one after the fact.
    """
    registry = Registry(projects_path or projects.default_path())
    if workbench is not None:
        registry.bootstrap(workbench)
    handler = _make_handler(registry, on_save, gallery_path or gallery.default_path())
    return WorkbenchServer(("127.0.0.1", port), handler)


def serve_workbench(
    workbench: Workbench | None = None,
    *,
    port: int = 0,
    open_browser: bool = True,
    start_stage: str = "pick",
    on_save: OnSave | None = None,
    projects_path: Path | None = None,
    gallery_path: Path | None = None,
) -> None:
    """Serve the workbench until Ctrl+C or a POST /quit, then return."""
    if start_stage not in STAGES:
        raise ValueError(f"stage must be one of {', '.join(STAGES)}")
    server = workbench_server(
        workbench,
        port=port,
        on_save=on_save,
        projects_path=projects_path,
        gallery_path=gallery_path,
    )
    base = f"http://127.0.0.1:{server.server_address[1]}/"
    url = f"{base}?stage={start_stage}"
    if workbench is not None:
        print(
            f"\rserving {workbench.pick.count} frames from {workbench.folder} "
            f"at {url} (Ctrl+C to stop)",
            file=sys.stderr,
            flush=True,
        )
    else:
        print(f"\rserving at {url} (Ctrl+C to stop)", file=sys.stderr, flush=True)
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
