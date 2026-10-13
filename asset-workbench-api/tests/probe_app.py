"""Run inside asset-workbench's environment: what the real app says about itself.

    uv run --project ../asset-workbench python tests/probe_app.py openapi
    uv run --project ../asset-workbench python tests/probe_app.py answers

`openapi` prints the document FastAPI derives from the routes (paths, parameters,
request bodies; it knows nothing of the answers). `answers` starts a real server on
a free port with its files in a temporary folder, plays one session that needs
neither ComfyUI nor an LLM, and prints every answer as JSON lines: method, the
route's template, status, content type and the body when it is JSON.

This file is not imported by the tests; they run it as a subprocess, so the schema
project never depends on asset-workbench.
"""

from __future__ import annotations

import json
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image

from asset_workbench.keystore import InMemoryKeyStore
from asset_workbench.server import studio_server

# Nothing listens here, so ComfyUI and the writer fail fast and the same way everywhere.
NOWHERE = "http://127.0.0.1:9"


def start(home: Path):
    server = studio_server(
        port=0,
        projects_path=home / "projects.json",
        gallery_path=home / "library.json",
        settings_path=home / "settings.json",
        key_store=InMemoryKeyStore(),
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread, f"http://127.0.0.1:{server.server_address[1]}"


class Session:
    def __init__(self, base: str) -> None:
        self.base = base
        self.answers: list[dict] = []

    def call(self, method: str, template: str, path: str | None = None, body=None) -> object:
        url = self.base + (path or template)
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(url, data=data, method=method)
        if data is not None:
            request.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                status, ctype, raw = response.status, response.headers.get("Content-Type", ""), response.read()
        except urllib.error.HTTPError as exc:
            status, ctype, raw = exc.code, exc.headers.get("Content-Type", ""), exc.read()
        parsed = json.loads(raw) if "json" in ctype else None
        self.answers.append({"method": method, "path": template, "status": status,
                             "type": ctype.split(";")[0], "body": parsed, "request": body})
        return parsed


def frames(folder: Path, count: int = 6) -> Path:
    folder.mkdir(parents=True)
    for i in range(count):
        image = Image.new("RGBA", (32, 32), (255, 255, 255, 255))
        for x in range(8 + i, 16 + i):
            for y in range(8, 24):
                image.putpixel((x, y), (200, 40 + 30 * i, 40, 255))
        image.save(folder / f"frame_{i:03d}.png")
    return folder


def session(s: Session, root: Path) -> None:
    project = root / "project"
    project.mkdir()
    walk = frames(root / "walk")

    s.call("GET", "/state.json")  # 409: nothing open yet
    s.call("POST", "/settings", body={"comfy_host": NOWHERE, "llm_provider": "local", "llm_base_url": NOWHERE + "/v1"})
    s.call("GET", "/settings.json")
    s.call("POST", "/settings", body={"no_such_setting": 1})  # 400
    s.call("POST", "/settings/clear-key", body={"provider": "openai"})
    s.call("POST", "/settings/test", body={})
    s.call("GET", "/browse", f"/browse?path={urllib.request.quote(str(root))}")
    s.call("GET", "/browse", f"/browse?path={urllib.request.quote(str(root / 'gone'))}")  # 404
    s.call("GET", "/progress/{id}", "/progress/nobody")
    s.call("POST", "/progress/{id}/cancel", "/progress/nobody/cancel")

    entry = s.call("POST", "/projects/add", body={"path": str(project)})
    s.call("POST", "/projects/add", body={"path": str(root / "gone")})  # 400
    s.call("POST", "/projects/open", body={"id": entry["id"]})
    s.call("POST", "/projects/open", body={})  # 400
    s.call("GET", "/projects.json")
    s.call("GET", "/projects/summaries.json")
    s.call("GET", "/projects/{entry_id}/prompts.json", f"/projects/{entry['id']}/prompts.json")
    s.call("GET", "/projects/{entry_id}/prompts.json", "/projects/nobody/prompts.json")  # 404
    s.call("POST", "/projects/{entry_id}/prompts/save-to-library", f"/projects/{entry['id']}/prompts/save-to-library",
           body={"prompts": [{"prompt": "a fox", "label": "fox"}]})
    s.call("POST", "/projects/{entry_id}/prompts/save-to-library", "/projects/nobody/prompts/save-to-library", body={"prompts": []})  # 404
    s.call("GET", "/state.json")
    s.call("GET", "/events.json")

    s.call("GET", "/prompts.json")
    s.call("POST", "/prompts/generate", body={})  # 400: no anchor or idea
    s.call("POST", "/prompts/edit", body={"prompts": [{"label": "deer", "prompt": "a deer, pixel art"},
                                                      {"label": "fox", "prompt": "a fox, pixel art", "yours": True}]})
    s.call("POST", "/prompts/save")

    added = s.call("POST", "/prompt-library/add", body={"prompts": [{"prompt": "a deer", "label": "deer", "tags": ["animal"]}]})
    s.call("GET", "/prompt-library.json")
    s.call("POST", "/prompt-library/tag", body={"id": added["added"][0]["id"], "add_tags": ["forest"]})
    s.call("POST", "/prompt-library/tag", body={"id": "nope", "add_tags": ["x"]})  # 404
    s.call("POST", "/prompt-library/remove", body={"id": added["added"][0]["id"]})
    style = s.call("POST", "/prompt-styles/save", body={"name": "pixel", "line": "pixel art, flat white background"})
    s.call("GET", "/prompt-styles.json")
    s.call("POST", "/prompt-styles/remove", body={"id": style["style"]["id"]})

    s.call("GET", "/describe.json")
    preset = s.call("POST", "/describe/presets", body={"name": "colours", "text": "Which colours?"})
    s.call("DELETE", "/describe/presets", f"/describe/presets?id={preset['saved']['id']}")
    s.call("DELETE", "/describe/presets", "/describe/presets?id=nope")  # 404

    workflows = s.call("GET", "/generate/workflows")["workflows"]
    image_ref = next(w["ref"] for w in workflows if w["type"] == "image")
    s.call("GET", "/generate/compat")
    s.call("GET", "/generate/pipeline")
    s.call("PUT", "/generate/pipeline", body={"pipeline": image_ref})
    s.call("PUT", "/generate/pipeline", body={"pipeline": "starter:nope.json"})  # 400
    s.call("GET", "/generate/params", f"/generate/params?workflow={urllib.request.quote(image_ref)}")
    s.call("GET", "/generate/sources", f"/generate/sources?workflow={urllib.request.quote(image_ref)}")
    s.call("POST", "/generate/waiting", body={"id": "w1", "kind": "queue", "body": {"workflow": image_ref}, "label": "deer"})
    s.call("POST", "/generate/waiting", body={"id": "w2", "kind": "dance", "body": {}})  # 400
    s.call("GET", "/generate/waiting")
    s.call("DELETE", "/generate/waiting", "/generate/waiting?id=w1")
    s.call("GET", "/generate/images.json")
    s.call("GET", "/generate/coverage.json")
    s.call("GET", "/generate/backgrounds.json")
    s.call("POST", "/generate/queue", body={"workflow": image_ref})  # 502: ComfyUI is nowhere
    s.call("POST", "/generate/more", body={"image_id": "nope"})  # 400: never rendered
    s.call("POST", "/gallery/save")  # 400: nothing kept
    s.call("GET", "/gallery/looks")
    s.call("GET", "/library.json")
    s.call("GET", "/library.json", "/library.json?kind=sheet")
    s.call("GET", "/library/thumb/{entry_id}", "/library/thumb/nope")  # 404

    s.call("GET", "/build/state.json")
    s.call("GET", "/build/pick/frames.json")  # 409: no set open
    s.call("POST", "/build/frames/import", body={"source": "folder", "path": str(walk), "name": "walk"})
    s.call("POST", "/build/frames/import", body={"source": "folder", "path": str(walk), "name": "walk"})  # 409
    s.call("POST", "/build/frames/import", body={"source": "tape", "path": str(walk), "name": "x"})  # 400
    s.call("GET", "/build/state.json")
    s.call("GET", "/build/frames/sets")
    s.call("GET", "/build/frames/newer")
    picks = s.call("GET", "/build/pick/frames.json")
    s.call("POST", "/build/pick/group", body=picks["knobs"])
    s.call("POST", "/build/pick/group", body={})  # 400: every knob is needed
    s.call("GET", "/build/pick/thumb/{index}", "/build/pick/thumb/0?w=64")
    s.call("GET", "/build/pick/frame/{index}", "/build/pick/frame/0")
    s.call("GET", "/build/pick/frame/{index}", "/build/pick/frame/99")  # 404
    s.call("POST", "/build/pick/save", body={"indices": [0, 2, 4, 5]})
    s.call("POST", "/build/pick/save", body={"indices": [0]})  # 409: already written
    s.call("GET", "/build/edit/frames.json")
    s.call("GET", "/build/edit/source/{index}", "/build/edit/source/0")
    s.call("GET", "/build/edit/frame/{index}", "/build/edit/frame/0?tolerance=20&soft=2&defringe=1")
    s.call("POST", "/build/edit/save", body={})
    s.call("POST", "/build/pack/layout", body={"mode": "grid", "columns": 2})
    s.call("POST", "/build/pack/layout", body={"mode": "spiral"})  # 400
    s.call("POST", "/build/pack/preview", body={"mode": "grid"})
    s.call("POST", "/build/pack/save", body={"mode": "grid", "exports": ["godot"]})
    s.call("POST", "/build/animate/plan", body={"format": "gif", "fps": 8})
    s.call("GET", "/build/animate/thumb/{index}", "/build/animate/thumb/0")
    s.call("POST", "/build/animate/save", body={"format": "gif", "fps": 8})
    s.call("POST", "/build/frames/mirror", body={"name": "walk-left"})
    s.call("POST", "/build/frames/open", body={"name": "walk"})
    s.call("POST", "/build/frames/open", body={"name": "nope"})  # 404
    s.call("GET", "/library.json")
    s.call("GET", "/events.json")
    s.call("POST", "/projects/remove", body={"id": entry["id"]})


def main(argv: list[str]) -> int:
    mode = argv[1] if len(argv) > 1 else "answers"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        server, thread, base = start(root / "home")
        try:
            if mode == "openapi":
                print(json.dumps(server._uvicorn.config.app.openapi()))
                return 0
            for _ in range(200):
                try:
                    urllib.request.urlopen(base + "/settings.json", timeout=1).read()
                    break
                except OSError:
                    time.sleep(0.02)
            s = Session(base)
            session(s, root)
            for answer in s.answers:
                print(json.dumps(answer))
        finally:
            server.request_stop()
            thread.join(timeout=10)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
