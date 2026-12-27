"""Run inside asset-workbench's environment: what the real app says about itself.

    uv run --project ../../apps/asset-workbench python tests/probe_app.py openapi
    uv run --project ../../apps/asset-workbench python tests/probe_app.py answers

`openapi` prints the document FastAPI derives from the routes (paths, parameters,
request bodies; it knows nothing of the answers). `answers` starts a real server on
a free port with its files in a temporary folder, plays one session that needs
neither ComfyUI nor an LLM, and prints every answer as JSON lines: method, the
route's template, status, content type and the body when it is JSON.

This file is not imported by the tests; they run it as a subprocess, so the schema
project never depends on asset-workbench.
"""

from __future__ import annotations

import base64
import io
import json
import os
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from types import SimpleNamespace

from PIL import Image

from asset_workbench.features.core.editors import EditorService
from asset_workbench.keystore import InMemoryKeyStore
from asset_workbench.server import studio_server

# Nothing listens here, so ComfyUI and the writer fail fast and the same way everywhere.
NOWHERE = "http://127.0.0.1:9"


def fake_editors(home: Path) -> dict:
    found = {}
    for editor_id, name in (("aseprite", "Aseprite.exe"), ("photoshop", "Photoshop.exe")):
        exe = home / "programs" / name
        exe.parent.mkdir(parents=True, exist_ok=True)
        exe.write_bytes(b"")
        found[editor_id] = exe
    return found


def start(home: Path):
    server = studio_server(
        port=0,
        projects_path=home / "projects.json",
        gallery_path=home / "library.json",
        settings_path=home / "settings.json",
        key_store=InMemoryKeyStore(),
        # Two programs "installed" as empty files and a launcher that starts nothing, so the
        # session neither depends on this machine's own editors nor opens one.
        editor_service=EditorService(
            home / "editors.json", finder=lambda: fake_editors(home), launcher=lambda argv: None
        ),
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread, f"http://127.0.0.1:{server.server_address[1]}"


class Session:
    def __init__(self, base: str) -> None:
        self.base = base
        # The game the requests name in their address (ADR 0009), once one is open.
        self.game: str | None = None
        self.answers: list[dict] = []

    def call(self, method: str, template: str, path: str | None = None, body=None) -> object:
        address = path or template
        if self.game and not address.startswith("/games/"):
            address = f"/games/{self.game}{address}"
        url = self.base + address
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(url, data=data, method=method)
        if data is not None:
            request.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                status, ctype, raw = (
                    response.status,
                    response.headers.get("Content-Type", ""),
                    response.read(),
                )
        except urllib.error.HTTPError as exc:
            status, ctype, raw = exc.code, exc.headers.get("Content-Type", ""), exc.read()
        parsed = json.loads(raw) if "json" in ctype else None
        self.answers.append(
            {
                "method": method,
                "path": template,
                "status": status,
                "type": ctype.split(";")[0],
                "body": parsed,
                "request": body,
            }
        )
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


class Shared(SimpleNamespace):
    """What one part of the session leaves for the parts after it."""


def probe_settings_and_editors(s: Session, root: Path, ctx: Shared) -> None:
    project = root / "project"
    project.mkdir()
    walk = frames(root / "walk")

    s.call("GET", "/health")
    s.call("GET", "/state.json")  # 409: nothing open yet
    s.call("GET", "/catalog.json")  # the catalog needs no project open
    s.call(
        "POST",
        "/settings",
        body={"comfy_host": NOWHERE, "llm_provider": "local", "llm_base_url": NOWHERE + "/v1"},
    )
    s.call("GET", "/settings.json")
    s.call("POST", "/settings", body={"no_such_setting": 1})  # 400
    s.call("POST", "/settings/clear-key", body={"provider": "openai"})
    s.call("POST", "/settings/test", body={})
    s.call("GET", "/features.json")
    s.call("POST", "/features", body={"changes": {"story": False}})
    s.call("POST", "/features", body={"changes": {"board": False}})  # 400: locked
    s.call("POST", "/features", body={"changes": {"story": True}})
    # The release feed is out of reach: the check says offline, and a checkout has no setup.
    os.environ["ASSET_WORKBENCH_RELEASES"] = NOWHERE + "/latest"
    s.call("GET", "/updates")
    s.call("POST", "/updates/check")
    s.call("POST", "/updates/skip", body={"version": "9.0.0"})
    s.call("POST", "/updates/unskip")
    s.call("POST", "/updates/seen-updated")
    s.call("POST", "/updates/download")  # 409: nothing newer known
    s.call("POST", "/updates/cancel")
    s.call("POST", "/updates/install")  # 409: nothing downloaded
    s.call("GET", "/editors.json")
    s.call("POST", "/editors/{editor_id}/scan", "/editors/aseprite/scan")
    s.call("POST", "/editors/{editor_id}/shown", "/editors/aseprite/shown", body={"shown": False})
    s.call("POST", "/editors/{editor_id}/shown", "/editors/aseprite/shown", body={"shown": True})
    s.call(
        "POST", "/editors/{editor_id}/shown", "/editors/notepad/shown", body={"shown": True}
    )  # 400
    s.call(
        "POST",
        "/editors/{editor_id}/path",
        "/editors/photoshop/path",
        body={"path": str(root / "gone.exe")},
    )  # 400
    s.call("POST", "/editors/{editor_id}/path", "/editors/photoshop/path", body={"path": None})
    s.call(
        "POST", "/editors/open", body={"editor": "aseprite", "kind": "library", "id": "nobody"}
    )  # 404
    s.call(
        "POST",
        "/editors/open",
        body={"editor": "clip-studio-paint", "kind": "library", "id": "nobody"},
    )  # 400: not installed
    s.call(
        "POST", "/editors/open", body={"editor": "aseprite", "kind": "render", "id": "nobody"}
    )  # 409: no project open
    s.call("POST", "/editors/open", body={"editor": "aseprite", "kind": "pick"})  # 400
    s.call("GET", "/progress/{id}", "/progress/nobody")
    s.call("POST", "/progress/{id}/cancel", "/progress/nobody/cancel")
    vars(ctx).update(project=project, walk=walk)


FORGE = """+++
id = "flux"
name = "FLUX.1"
description = "one paragraph per prompt"
kind = "image"
+++
# FLUX.1 output contract

Write one paragraph.
"""


def probe_forges(s: Session) -> None:
    forge = {"name": "flux.md", "data": base64.b64encode(FORGE.encode()).decode()}
    s.call("GET", "/forges.json")
    s.call("POST", "/forges/check", body=forge)
    s.call(
        "POST", "/forges/check", body={"name": "flux.md", "data": "bm9wZQ=="}
    )  # 400: no front matter
    s.call("POST", "/forges/import", body=forge)
    s.call("POST", "/forges/import", body=forge)  # 400: forge.duplicate
    s.call("GET", "/forges.json")
    s.call("DELETE", "/forges/{forge_id}", "/forges/flux")
    s.call("DELETE", "/forges/{forge_id}", "/forges/qwen")  # 400: built in
    s.call("DELETE", "/forges/{forge_id}", "/forges/nope")  # 404


def probe_projects_and_prompts(s: Session, root: Path, ctx: Shared) -> None:
    project, walk = ctx.project, ctx.walk
    entry = s.call("POST", "/projects/add", body={"path": str(project)})
    s.call("POST", "/projects/add", body={"path": str(root / "gone")})  # 400
    s.call("POST", "/projects/open", body={"id": entry["id"]})
    s.game = entry["id"]
    s.call("POST", "/projects/open", body={})  # 400
    s.call("GET", "/projects.json")
    s.call("GET", "/projects/summaries.json")
    for folder in (project, root / "gone"):  # a listed game's, then none's
        asked = urllib.parse.urlencode({"folder": str(folder)})
        s.call("GET", "/projects/godot/link", f"/projects/godot/link?{asked}")
    s.call("GET", "/sources.json")
    footage = s.call("POST", "/sources/add", body={"path": str(walk)})
    s.call("POST", "/sources/add", body={"path": str(root / "gone")})  # 400
    s.call("POST", "/sources/remove", body={"id": footage["source"]["id"]})
    s.call("POST", "/sources/remove", body={"id": "nobody"})  # 404
    s.call("GET", "/state.json")
    s.call("GET", "/events.json")

    s.call("GET", "/prompts.json")
    s.call("POST", "/prompts/generate", body={})  # 400: no anchor or idea
    s.call(
        "POST",
        "/prompts/edit",
        body={
            "prompts": [
                {"label": "deer", "prompt": "a deer, pixel art"},
                {"label": "fox", "prompt": "a fox, pixel art", "yours": True},
            ]
        },
    )
    s.call("POST", "/prompts/save")
    vars(ctx).update(entry=entry)


def probe_prompt_library_and_describe(s: Session, ctx: Shared) -> None:
    added = s.call(
        "POST",
        "/prompt-library/add",
        body={"prompts": [{"prompt": "a deer", "label": "deer", "tags": ["animal"]}]},
    )
    s.call("GET", "/prompt-library.json")
    s.call(
        "GET",
        "/prompt-library.json",
        "/prompt-library.json?q=tag%3Aanimal%20deer&limit=10&offset=0",
    )
    s.call("GET", "/prompt-library/facets")
    s.call("GET", "/search.json", "/search.json?q=deer&limit=3")
    s.call("GET", "/search.json", "/search.json?q=")
    s.call(
        "GET",
        "/prompt-library.json",
        f"/prompt-library.json?roots=true&parent={added['added'][0]['id']}",
    )
    child = s.call(
        "POST",
        "/prompt-library/add",
        body={"prompts": [{"prompt": "a young deer", "parent_id": added["added"][0]["id"]}]},
    )
    s.call(
        "POST", "/prompt-library/parent", body={"id": child["added"][0]["id"], "parent_id": None}
    )
    s.call(
        "POST",
        "/prompt-library/parent",
        body={"id": child["added"][0]["id"], "parent_id": child["added"][0]["id"]},
    )  # 400
    s.call("POST", "/prompt-library/parent", body={"id": "nope", "parent_id": None})  # 404
    s.call("POST", "/prompt-library/remove", body={"id": child["added"][0]["id"]})
    saved = s.call("POST", "/prompt-searches/save", body={"name": "animals", "query": "tag:animal"})
    s.call("POST", "/prompt-searches/save", body={"name": "", "query": "x"})  # 400
    s.call("GET", "/prompt-searches.json")
    s.call("POST", "/prompt-searches/remove", body={"id": saved["search"]["id"]})
    coll = s.call(
        "POST",
        "/library-collections/save",
        body={"name": "starred foxes", "query": "tag:fox starred:yes"},
    )
    s.call("POST", "/library-collections/save", body={"name": "", "query": "x"})  # 400
    s.call("GET", "/library-collections.json")
    s.call("POST", "/library-collections/remove", body={"id": coll["collection"]["id"]})
    s.call(
        "POST", "/prompt-library/tag", body={"id": added["added"][0]["id"], "add_tags": ["forest"]}
    )
    s.call("POST", "/prompt-library/tag", body={"id": "nope", "add_tags": ["x"]})  # 404
    deer = added["added"][0]["id"]
    s.call("POST", "/prompt-library/edit", body={"id": deer, "prompt": "a stag"})
    s.call("POST", "/prompt-library/edit", body={"id": deer, "prompt": " "})  # 400
    s.call("POST", "/prompt-library/edit", body={"id": "nope", "prompt": "a boar"})  # 404
    older = s.call("GET", "/prompt-library/versions", f"/prompt-library/versions?id={deer}")
    s.call("GET", "/prompt-library/versions", "/prompt-library/versions?id=nope")  # 404
    s.call(
        "POST",
        "/prompt-library/restore",
        body={"id": deer, "version_id": older["versions"][1]["id"]},
    )
    s.call("POST", "/prompt-library/restore", body={"id": deer, "version_id": "nope"})  # 404
    s.call("POST", "/prompt-library/remove", body={"id": added["added"][0]["id"]})
    style = s.call(
        "POST",
        "/prompt-styles/save",
        body={"name": "pixel", "line": "pixel art, flat white background"},
    )
    s.call("GET", "/prompt-styles.json")
    s.call("POST", "/prompt-styles/remove", body={"id": style["style"]["id"]})

    s.call("GET", "/describe.json")
    preset = s.call("POST", "/describe/presets", body={"name": "colours", "text": "Which colours?"})
    s.call("DELETE", "/describe/presets", f"/describe/presets?id={preset['saved']['id']}")
    s.call("DELETE", "/describe/presets", "/describe/presets?id=nope")  # 404
    vars(ctx).update(preset=preset)


def probe_generate_and_renders(s: Session, ctx: Shared) -> None:
    workflows = s.call("GET", "/generate/workflows")["workflows"]
    image_ref = next(w["ref"] for w in workflows if w["type"] == "image")
    s.call("GET", "/generate/compat")
    s.call("GET", "/generate/pipeline")
    s.call("PUT", "/generate/pipeline", body={"pipeline": image_ref})
    s.call("PUT", "/generate/pipeline", body={"pipeline": "starter:nope.json"})  # 400
    # Tabs: a second one, with prompts copied to it, closed, reopened, and back to the first.
    s.call("GET", "/generate/tabs")
    s.call(
        "POST",
        "/generate/tabs",
        body={"start": "blank", "pipeline": image_ref, "prompts": [{"prompt": "a hare"}]},
    )
    s.call(
        "POST", "/generate/tabs", body={"start": "blank", "pipeline": "starter:nope.json"}
    )  # 400
    s.call("PUT", "/generate/tabs/active", body={"id": "1"})
    s.call("PUT", "/generate/tabs/active", body={"id": "99"})  # 404
    s.call(
        "POST",
        "/generate/tabs/{tab_id}/prompts",
        "/generate/tabs/2/prompts",
        body={"prompts": [{"prompt": "a fox"}]},
    )
    s.call(
        "POST",
        "/generate/tabs/{tab_id}/settings",
        "/generate/tabs/2/settings",
        body={"render": "nope"},
    )  # 404
    s.call("POST", "/generate/tabs/{tab_id}/settings", "/generate/tabs/2/settings", body={})  # 400
    s.call("DELETE", "/generate/tabs/{tab_id}", "/generate/tabs/2")
    s.call("DELETE", "/generate/tabs/{tab_id}", "/generate/tabs/1")  # 400: the last one
    s.call("POST", "/generate/tabs/{tab_id}/reopen", "/generate/tabs/2/reopen")
    s.call("POST", "/generate/tabs/{tab_id}/reopen", "/generate/tabs/2/reopen")  # 404: not closed
    s.call("POST", "/generate/tabs", body={"start": "this"})
    s.call("PUT", "/generate/tabs/active", body={"id": "1"})
    # The board: a dropped picture kept by it, the board written whole and read back, a picture served.
    s.call("GET", "/board/board.json")
    dot = io.BytesIO()
    Image.new("RGB", (4, 3), (200, 80, 40)).save(dot, "PNG")
    kept = s.call(
        "POST",
        "/board/picture",
        body={"upload": {"name": "fox.png", "data": base64.b64encode(dot.getvalue()).decode()}},
    )
    s.call(
        "POST", "/board/picture", body={"upload": {"name": "x.png", "data": "bm9wZQ=="}}
    )  # 400: no picture
    s.call("POST", "/board/picture", body={"library_id": "nope"})  # 404
    s.call(
        "PUT",
        "/board/board.json",
        body={
            "items": [
                {
                    "id": "g",
                    "kind": "group",
                    "x": 0,
                    "y": 0,
                    "w": 400,
                    "h": 300,
                    "name": "Fox Girl",
                    "made": [
                        {"kind": "prompts", "label": "6 prompts", "tab": "2"},
                        {"kind": "palette", "label": "palette", "tab": "2"},
                    ],
                },
                {
                    "id": "p",
                    "kind": "picture",
                    "x": 10,
                    "y": 10,
                    "w": 40,
                    "h": 30,
                    "source": kept["source"],
                    "name": "fox",
                    "group": "g",
                },
                {
                    "id": "n",
                    "kind": "note",
                    "x": 500,
                    "y": 0,
                    "w": 200,
                    "h": 120,
                    "text": "# Sword\n- [ ] draw it",
                    "page": True,
                },
                {
                    "id": "s",
                    "kind": "swatch",
                    "x": 0,
                    "y": 320,
                    "w": 120,
                    "h": 30,
                    "colours": ["#c84b2c"],
                },
            ],
            "edges": [
                {"id": "e", "from": "g", "to": "n", "label": "favourite weapon", "loose": True}
            ],
        },
    )
    s.call("GET", "/board/board.json")
    s.call("GET", "/board/picture/{name}", "/board/picture/" + kept["source"]["ref"])
    s.call("GET", "/board/picture/{name}", "/board/picture/000000000000.png")  # 404
    s.call(
        "POST", "/prompts/describe", body={"board": "000000000000.png", "question": "what is it?"}
    )  # 404
    s.call(
        "GET", "/generate/params", f"/generate/params?workflow={urllib.request.quote(image_ref)}"
    )
    s.call(
        "GET", "/generate/sources", f"/generate/sources?workflow={urllib.request.quote(image_ref)}"
    )
    # The line paused first, so nothing in it runs (and fails on ComfyUI) while it is looked at.
    s.call("POST", "/renders/pause")
    s.call(
        "POST",
        "/renders",
        body={"kind": "queue", "body": {"workflow": image_ref}, "label": "deer", "id": "w1"},
    )
    s.call("POST", "/renders", body={"kind": "dance", "body": {}})  # 400
    s.call(
        "POST",
        "/renders/sweep",
        body={
            "body": {"workflow": image_ref},
            "axes": [{"node": "3", "widget": "cfg", "label": "CFG", "values": [3, 5]}],
        },
    )
    s.call(
        "POST",
        "/renders/sweep",
        body={
            "body": {"workflow": image_ref},
            "axes": [{"node": "3", "widget": "cfg", "values": [3]}],
        },
    )  # 422: one value is not a sweep
    s.call(
        "POST", "/renders", body={"kind": "queue", "body": {"workflow": "starter:nope.json"}}
    )  # 404
    s.call("GET", "/renders")
    s.call("GET", "/renders/{id}", "/renders/w1")
    s.call("GET", "/renders/{id}", "/renders/nope")  # 404
    s.call(
        "POST", "/renders/{id}/prompts/{prompt_index}/{action}", "/renders/w1/prompts/0/hold"
    )  # 400: not running
    s.call("POST", "/renders/{id}/stop", "/renders/w1/stop", body={"now": True})
    vars(ctx).update(image_ref=image_ref, dot=dot)


def probe_renders_assets_and_library(s: Session, ctx: Shared) -> None:
    image_ref, dot = ctx.image_ref, ctx.dot
    s.call(
        "POST", "/renders", body={"kind": "prompts", "body": {"indices": [0]}, "id": "w2"}
    )  # 400: never rendered
    s.call(
        "POST",
        "/renders",
        body={
            "kind": "edit",
            "body": {
                "workflow": image_ref,
                "set": "deer",
                "frames": [0],
                "instruction": "seen from behind",
            },
        },
    )  # 400: takes no picture
    s.call(
        "POST", "/prompts/motion", body={"still": "a deer seen from behind", "note": "walking away"}
    )
    s.call("POST", "/prompts/motion", body={"still": ""})  # 400
    s.call("POST", "/prompts/variant", body={"prompt": "a mossy brick tile"})
    s.call("POST", "/prompts/variant", body={"prompt": ""})  # 400
    s.call("GET", "/generate/made-with", "/generate/made-with?render=nope")  # 404
    s.call("GET", "/generate/made-with")  # 400: neither named
    s.call("POST", "/generate/again", body={"render": "nope", "seed": 5})  # 404
    s.call("POST", "/generate/again", body={"seed": 5})  # 400: neither named
    s.call("GET", "/generate/own-prompt", "/generate/own-prompt?render=nope")  # 404
    s.call("GET", "/generate/own-prompt")  # 400: neither named
    s.call("POST", "/renders", body={"kind": "queue", "body": {"workflow": image_ref}, "id": "w3"})
    s.call("DELETE", "/renders/{id}", "/renders/w3")
    s.call("DELETE", "/renders/{id}", "/renders/nope")  # 404
    s.call("POST", "/renders/stop", body={"now": True, "clear": True})
    s.call("POST", "/renders/resume")
    s.call("GET", "/generate/images.json")
    s.call("GET", "/generate/coverage.json")
    s.call("GET", "/generate/backgrounds.json")
    s.call("POST", "/generate/queue", body={"workflow": image_ref})  # 502: ComfyUI is nowhere
    s.call("POST", "/generate/more", body={"image_id": "nope"})  # 400: never rendered
    # A held render without ComfyUI: a picture from disk kept as a source, held in the gallery,
    # then deleted.
    picture = {"name": "fox.png", "data": base64.b64encode(dot.getvalue()).decode()}
    source = s.call("POST", "/generate/sources/keep", body={"upload": picture})
    s.call("POST", "/generate/sources/keep", body={})  # 400: neither
    held = s.call("POST", "/generate/sources/to-gallery", body={"id": source["id"]})
    s.call("POST", "/generate/sources/to-gallery", body={"id": "nope"})  # 400: not a ref:
    s.call("POST", "/generate/delete", body={"ids": [held["image"]["id"]]})
    s.call("POST", "/generate/delete", body={"ids": ["nope"]})  # 404
    s.call("GET", "/assets.json")
    s.call("GET", "/assets.json", "/assets.json?q=state%3Areview%20seed%3A1..9&limit=5")
    s.call("GET", "/assets/facets")
    s.call("POST", "/assets/state", body={"ids": ["nope"], "state": "kept"})  # 404
    s.call("POST", "/assets/state", body={"ids": [], "state": "kept"})  # 400
    s.call("POST", "/assets/mark", body={"ids": ["nope"], "starred": True})  # 404
    s.call("POST", "/assets/remove", body={"ids": ["nope"]})  # 404
    s.call("POST", "/assets/uses", body={"ids": ["nope"]})  # 404
    disk = [
        {"name": "fox.png", "data": base64.b64encode(dot.getvalue()).decode()},
        {"name": "notes.txt", "data": "bm90ZXM="},
    ]
    s.call("POST", "/assets/import/check", body={"files": disk})
    s.call("POST", "/assets/import", body={"files": disk, "tags": ["hand-drawn"]})
    s.call("POST", "/assets/import", body={"files": []})  # 400
    s.call("GET", "/gallery/looks")
    s.call("GET", "/library.json")
    s.call("GET", "/library.json", "/library.json?kind=sheet")
    s.call("GET", "/library/thumb/{entry_id}", "/library/thumb/nope")  # 404


def probe_build_pick_to_animate(s: Session, ctx: Shared) -> None:
    walk = ctx.walk
    s.call("GET", "/build/state.json")
    s.call("GET", "/build/pick/frames.json")  # 409: no set open
    s.call(
        "POST", "/build/frames/import", body={"source": "folder", "path": str(walk), "name": "walk"}
    )
    s.call(
        "POST", "/build/frames/import", body={"source": "folder", "path": str(walk), "name": "walk"}
    )  # 409
    s.call(
        "POST", "/build/frames/import", body={"source": "tape", "path": str(walk), "name": "x"}
    )  # 400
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
    s.call(
        "POST",
        "/build/edit/resize",
        body={"index": 0, "size": {"width": 16, "resample": "nearest"}},
    )
    s.call("POST", "/build/edit/resize", body={"index": 0, "size": {"width": 16, "fit": "squash"}})
    s.call("POST", "/build/edit/save", body={"size": {"width": 16, "height": 16}})
    s.call("POST", "/build/pack/layout", body={"mode": "grid", "columns": 2})
    s.call("POST", "/build/pack/layout", body={"mode": "spiral"})  # 400
    s.call("POST", "/build/pack/preview", body={"mode": "grid"})
    s.call("POST", "/build/pack/save", body={"mode": "grid", "exports": ["godot"]})
    s.call("GET", "/build/pack/sets")
    s.call("POST", "/build/pack/layout", body={"sets": [{"set": "no-such-set"}]})  # 404
    s.call("POST", "/build/pack/layout", body={"frame_order": {"x": "not a list"}})  # 400
    s.call("POST", "/build/pack/pictures/{name}", "/build/pack/pictures/x.png", body={})  # 400
    s.call("GET", "/build/pack/pictures/{name}", "/build/pack/pictures/none")  # 404
    s.call("GET", "/build/animate/state.json")
    s.call("POST", "/build/animate/plan", body={"format": "gif", "fps": 8})
    s.call("GET", "/build/animate/thumb/{index}", "/build/animate/thumb/0")
    s.call("GET", "/build/animate/frame/{index}", "/build/animate/frame/0")
    s.call("POST", "/build/animate/save", body={"name": "walk", "knobs": {"fps": 8}})
    s.call("POST", "/build/animate/save", body={"name": "../x", "knobs": {}})  # 400
    s.call("POST", "/build/animate/save", body={"name": "idle", "knobs": {"frames": [0]}})
    s.call("POST", "/build/animate/save", body={"name": "hop", "knobs": {"frames": [0]}})
    s.call("POST", "/build/animate/order", body={"names": ["idle", "hop", "walk"]})
    s.call("POST", "/build/animate/order", body={"names": ["walk"]})  # 400
    s.call("POST", "/build/animate/remove", body={"name": "idle"})


def probe_build_compose_and_lineage(s: Session, ctx: Shared) -> None:
    s.call("POST", "/build/animate/export", body={"name": "walk", "knobs": {"format": "gif"}})
    s.call("GET", "/build/compose/base/{index}", "/build/compose/base/0")
    s.call("GET", "/build/compose/base-thumb/{index}", "/build/compose/base-thumb/0?w=64")
    s.call("POST", "/build/frames/mirror", body={"name": "walk-left"})
    s.call(
        "POST",
        "/build/frames/derive",
        body={"op": "remove-background", "knobs": {"color": "#ffffff"}, "indices": [0]},
    )
    s.call(
        "POST",
        "/build/frames/derive",
        body={"op": "resize", "size": {"width": 16, "resample": "nearest"}},
    )
    s.call("POST", "/build/frames/derive", body={"op": "resize"})  # 400
    s.call(
        "POST",
        "/build/frames/derive",
        body={"op": "sequence", "sequence": {"frames": "0,0"}},
    )
    s.call("POST", "/build/frames/derive", body={"op": "sequence", "sequence": {}})  # 400
    s.call(
        "POST",
        "/build/frames/derive",
        body={"op": "place", "place": {"size": [16, 16], "at": [[0, 0]]}},
    )
    s.call("POST", "/build/frames/derive", body={"op": "place"})  # 400
    s.call(
        "POST",
        "/build/frames/derive",
        body={"op": "warp", "warp": {"floor": [1, 1.5], "tile": [64, 32]}},
    )
    s.call("POST", "/build/frames/derive", body={"op": "warp", "warp": {"wall": "left"}})  # 400
    s.call("POST", "/build/frames/open", body={"name": "walk"})
    s.call("POST", "/build/frames/open", body={"name": "nope"})  # 404
    library = s.call("GET", "/library.json")
    sheet = next(e for e in library["entries"] if e["kind"] == "sheet")
    s.call("POST", "/assets/mark", body={"ids": [sheet["id"]], "add_tags": ["walk"]})
    s.call("GET", "/tags.json")
    s.call("POST", "/tags/new", body={"tag": "walks"})
    s.call("POST", "/tags/new", body={"tag": "walk"})  # 409: the game has it
    s.call("POST", "/tags/apart", body={"tags": ["walk", "walks"]})
    s.call("POST", "/tags/merge", body={"tags": ["walks"], "into": "walk"})
    s.call("POST", "/tags/rename", body={"tag": "walk", "to": "stroll"})
    s.call("POST", "/tags/rename", body={"tag": "nope", "to": "x"})  # 404
    s.call("POST", "/tags/rename", body={"tag": "stroll", "to": "walk"})
    s.call("POST", "/tags/new", body={"tag": "gone"})
    s.call("POST", "/tags/remove", body={"tag": "gone"})
    s.call("POST", "/tags/suggest", body={})  # 400: no picture named
    s.call("POST", "/assets/state", body={"ids": [sheet["id"]], "state": "dropped"})
    s.call("POST", "/assets/state", body={"ids": [sheet["id"]], "state": "kept"})
    s.call("POST", "/assets/uses", body={"ids": [sheet["id"]]})
    s.call("GET", "/assets.json", "/assets.json?q=kind%3Asheet%20used%3Anone%20size%3Awide")
    s.call("GET", "/assets/facets", "/assets/facets?q=state%3Akept")
    history = s.call("GET", "/lineage.json", f"/lineage.json?kind=library&id={sheet['id']}")
    s.call("GET", "/lineage.json", "/lineage.json?kind=frameset&id=walk-left")
    s.call("GET", "/lineage.json", "/lineage.json?kind=render&id=nope")  # nothing recorded
    s.call("GET", "/lineage.json", "/lineage.json?kind=prompt&id=x")  # 400
    thumb = history["item"]["parents"][0]["node"]["thumb"]
    s.call("GET", "/lineage/thumb/{name}", thumb)
    s.call("GET", "/lineage/thumb/{name}", "/lineage/thumb/nope.jpg")  # 404
    s.call("GET", "/lineage/file", "/lineage/file?kind=frameset&id=walk")
    s.call("GET", "/lineage/file", "/lineage/file?kind=render&id=nope")  # 404
    s.call("GET", "/events.json")


def probe_catalog_characters(s: Session, ctx: Shared) -> None:
    project = ctx.project
    # The catalog: what the game needs and which of it exists.
    s.call("GET", "/catalog.json")  # nothing added yet: the seeded lists, no file
    seeded = s.call("GET", "/catalog.json")
    kinds = {a["name"]: a["id"] for a in seeded["anim_types"]}
    template = s.call(
        "POST",
        "/catalog/templates/save",
        body={"name": "Basic Enemy", "anim_type_ids": [kinds["idle"], kinds["attack"]]},
    )
    s.call(
        "POST", "/catalog/templates/save", body={"name": "Basic Enemy"}
    )  # 400: the name is taken
    goblin = s.call(
        "POST",
        "/catalog/characters/save",
        body={
            "name": "Moss Imp",
            "role": "enemy",
            "directions": 2,
            "template_id": template["id"],
            "tags": ["forest"],
            "portrait": {"kind": "library", "ref": "nothing"},
        },
    )
    s.call(
        "POST",
        "/catalog/characters/save",
        body={"name": "Moss Imp - Pale", "variant_of": goblin["id"]},
    )
    s.call("POST", "/catalog/characters/save", body={"name": "Wizard", "role": "wizard"})  # 400
    s.call("POST", "/catalog/characters/save", body={"id": "nobody", "notes": "x"})  # 404
    s.call(
        "POST", "/catalog/characters/add-references", body={"id": "nobody", "render_ids": ["r1"]}
    )  # 404: no such character
    s.call(
        "POST",
        "/catalog/characters/add-references",
        body={"id": goblin["id"], "render_ids": ["gone"]},
    )  # 404: no such render
    s.call(
        "POST",
        "/catalog/characters/save",
        body={
            "id": goblin["id"],
            "references": [
                {"kind": "library", "ref": "nothing"},
                {"kind": "library", "ref": "poster", "role": "promotional", "caption": "a poster"},
            ],
        },
    )
    shown = next(c for c in s.call("GET", "/catalog.json")["characters"] if c["id"] == goblin["id"])
    s.call(
        "POST",
        "/catalog/characters/refs/update",
        body={
            "character_id": goblin["id"],
            "ids": [shown["references"][0]["id"]],
            "role": "concept",
        },
    )
    s.call(
        "POST",
        "/catalog/characters/refs/update",
        body={"character_id": goblin["id"], "ids": ["nope"], "caption": "x"},
    )  # 404: not one of its pictures
    s.call(
        "POST",
        "/catalog/characters/refs/update",
        body={"character_id": goblin["id"], "ids": [shown["references"][0]["id"]]},
    )  # 400: nothing to set
    s.call(
        "POST",
        "/catalog/characters/refs/remove",
        body={"character_id": goblin["id"], "ids": [shown["references"][1]["id"], "nope"]},
    )
    s.call(
        "POST", "/catalog/characters/refs/remove", body={"character_id": "nobody", "ids": ["x"]}
    )  # 404: no such character
    for way in ("add", "remove"):
        s.call(
            "POST",
            f"/catalog/characters/boards/{way}",
            body={"character_id": goblin["id"], "board": {"board_id": "1"}},
        )
    s.call(
        "POST",
        "/catalog/apply-template",
        body={"character_id": goblin["id"], "template_id": template["id"], "clear_overrides": True},
    )
    s.call("POST", "/catalog/apply-template", body={"template_id": None})  # 400: no character
    s.call(
        "POST",
        "/catalog/requirements/set",
        body={"character_id": goblin["id"], "anim_type_id": kinds["run"], "mode": "add"},
    )
    s.call(
        "POST",
        "/catalog/requirements/set",
        body={"character_id": goblin["id"], "anim_type_id": kinds["run"], "mode": "sometimes"},
    )  # 400
    cell = s.call(
        "POST",
        "/catalog/animations/save",
        body={
            "character_id": goblin["id"],
            "anim_type_id": kinds["idle"],
            "directions": ["left", "right"],
            "status": "in_progress",
            "source": {"kind": "frameset", "ref": "walk", "project": str(project)},
            "frames": 6,
            "fps": 8,
            "notes": "club swing",
        },
    )
    s.call(
        "POST",
        "/catalog/animations/save",
        body={"id": cell["animations"][0]["id"], "status": "approved"},
    )
    s.call(
        "POST",
        "/catalog/animations/save",
        body={"character_id": goblin["id"], "anim_type_id": kinds["idle"], "status": "done"},
    )  # 400
    s.call("POST", "/catalog/animations/remove", body={"id": cell["animations"][1]["id"]})
    s.call("POST", "/catalog/animations/remove", body={"id": "nope"})  # 404
    made = s.call(
        "POST",
        "/catalog/anim-types/save",
        body={"name": "block", "category": "combat", "loops": False, "frames": 4, "fps": 12},
    )
    s.call("POST", "/catalog/anim-types/save", body={"id": made["id"], "fps": 10})
    s.call(
        "POST", "/catalog/anim-types/reorder", body={"ids": [made["id"]]}
    )  # 400: it must name every type
    order = [a["id"] for a in s.call("GET", "/catalog.json")["anim_types"]]
    s.call("POST", "/catalog/anim-types/reorder", body={"ids": list(reversed(order))})
    s.call("POST", "/catalog/anim-types/remove", body={"id": made["id"]})
    area = s.call("POST", "/catalog/areas/save", body={"name": "Whispering Woods", "kind": "biome"})
    preset = s.call(
        "POST",
        "/catalog/layer-presets/save",
        body={
            "name": "Cave",
            "layers": [{"name": "wall", "type": "scene"}, {"name": "mist", "type": "overlay"}],
        },
    )
    s.call(
        "POST",
        "/catalog/layer-presets/apply",
        body={"area_id": area["id"], "preset_id": preset["id"]},
    )
    s.call(
        "POST", "/catalog/layer-presets/apply", body={"area_id": "nope", "preset_id": preset["id"]}
    )  # 404
    background = s.call(
        "POST",
        "/catalog/backgrounds/save",
        body={
            "area_id": area["id"],
            "name": "sky",
            "type": "skybox",
            "w": 640,
            "h": 360,
            "tileable": True,
            "variant": "night",
            "tags": ["sky"],
        },
    )
    s.call("POST", "/catalog/backgrounds/save", body={"name": "sky"})  # 400: an area is needed
    s.call("POST", "/catalog/backgrounds/save", body={"id": background["id"], "scroll": 0.2})
    s.call("GET", "/levels/overview.json")
    s.call(
        "GET", "/levels/level.json", f"/levels/level.json?area={area['id']}"
    )  # never saved: the defaults
    s.call(
        "POST",
        "/levels/save",
        body={
            "area_id": area["id"],
            "actor_h": 40,
            "markers": [{"name": "spawn", "x": 32, "y": 288}],
            "sprites": [
                {"animation_id": cell["animations"][0]["id"], "x": 300, "y": 296, "flip": True}
            ],
        },
    )
    tiles = s.call(
        "POST",
        "/catalog/backgrounds/save",
        body={"area_id": area["id"], "name": "woods tiles", "type": "tileset"},
    )
    vars(ctx).update(
        kinds=kinds,
        template=template,
        goblin=goblin,
        cell=cell,
        area=area,
        preset=preset,
        background=background,
        tiles=tiles,
    )


def probe_made_by(s: Session, scene: Path) -> None:
    """What made an exported file, by its path and by the file."""
    made_by = "/catalog/made-by.json?path="
    s.call("GET", "/catalog/made-by.json", made_by + urllib.parse.quote(str(scene)))
    s.call("GET", "/catalog/made-by.json", made_by + "res%3A%2F%2F..%2Fgone.png")  # 404
    handed = base64.b64encode(scene.read_bytes()).decode()
    s.call("POST", "/catalog/made-by", body={"name": scene.name, "data": handed})
    s.call("POST", "/catalog/made-by", body={"name": "notes.txt", "data": "aGk="})  # 400


def probe_catalog_levels(s: Session, ctx: Shared) -> None:
    area, tiles, background, preset, kinds, goblin = (
        ctx.area,
        ctx.tiles,
        ctx.background,
        ctx.preset,
        ctx.kinds,
        ctx.goblin,
    )
    s.call(
        "POST",
        "/levels/save",
        body={
            "area_id": area["id"],
            "tiles": [
                {
                    "name": "ground",
                    "tileset_id": tiles["id"],
                    "src": 32,
                    "collision": "one_way",
                    "cells": [[0, 21, 0, 0], [1, 21, 1, 0]],
                    "solid": [[0, 0]],
                }
            ],
        },
    )
    s.call(
        "POST",
        "/levels/save",
        body={"area_id": area["id"], "tiles": [{"name": "ground", "collision": "bouncy"}]},
    )  # 400
    game = Path(tempfile.mkdtemp())
    (game / "project.godot").write_text("config_version=5\n", encoding="utf-8")
    s.call("POST", "/levels/export/plan", body={"area_id": area["id"], "folder": str(game)})
    s.call(
        "POST", "/levels/export/plan", body={"area_id": area["id"], "folder": str(game.parent)}
    )  # 400: no project.godot
    s.call("POST", "/levels/export", body={"area_id": area["id"], "folder": str(game)})
    probe_made_by(s, next(game.rglob("*.tscn")))
    s.call(
        "POST",
        "/levels/save",
        body={"area_id": area["id"], "export": {"folder": str(game), "live": True}},
    )
    (game / "project.godot").unlink()
    s.call(
        "POST",
        "/levels/save",
        body={"area_id": area["id"], "export": {"folder": str(game), "live": True}},
    )  # the live write's error
    s.call(
        "POST",
        "/levels/save",
        body={"area_id": area["id"], "export": {"folder": "", "live": False}},
    )
    s.call("GET", "/levels/level.json", f"/levels/level.json?area={area['id']}")
    s.call("GET", "/levels/level.json", "/levels/level.json?area=nope")  # 404
    s.call("POST", "/levels/save", body={"area_id": area["id"], "budget_mb": 16})
    s.call("GET", "/levels/budget.json", f"/levels/budget.json?area={area['id']}")
    s.call("GET", "/levels/budget.json", "/levels/budget.json?area=nope")  # 404
    s.call(
        "GET", "/levels/seam.json", f"/levels/seam.json?background={background['id']}"
    )  # 400: no picture
    s.call("GET", "/levels/seam.json", "/levels/seam.json?background=nope")  # 404
    s.call(
        "POST", "/levels/mend", body={"background_id": background["id"], "strip": 32}
    )  # 400: no picture
    s.call("POST", "/levels/mend", body={"background_id": "nope"})  # 404
    splitters = s.call("GET", "/levels/split.json")["workflows"]
    s.call(
        "POST", "/levels/split", body={"area_id": area["id"], "workflow": "global:none.json"}
    )  # 400: no picture
    if splitters:
        s.call(
            "POST",
            "/levels/split",
            body={
                "area_id": area["id"],
                "workflow": splitters[0]["ref"],
                "upload": {
                    "name": "hills.png",
                    "data": "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==",
                },
            },
        )  # 502: no ComfyUI
    s.call("POST", "/levels/save", body={"area_id": area["id"], "tile": 1})  # 400
    made = s.call(
        "POST", "/levels/new", body={"name": "Moss Cave", "preset_id": preset["id"], "w": 1280}
    )
    s.call("POST", "/levels/new", body={"name": "Moss Cave"})  # 400: the name is taken
    s.call("GET", "/levels/overview.json")
    s.call("POST", "/catalog/areas/remove", body={"id": made["area_id"]})
    s.call("POST", "/catalog/backgrounds/remove", body={"id": background["id"]})
    s.call("POST", "/catalog/layer-presets/remove", body={"id": preset["id"]})
    rule = s.call(
        "POST", "/catalog/tag-rules/save", body={"field": "prompt", "value": "fox", "tag": "fox"}
    )
    s.call(
        "POST", "/catalog/tag-rules/save", body={"field": "size", "value": "big", "tag": "hires"}
    )  # 400
    s.call("POST", "/catalog/tag-rules/apply", body={})
    s.call("POST", "/catalog/tag-rules/remove", body={"id": rule["id"]})
    kind = s.call(
        "POST", "/catalog/asset-types/save", body={"name": "Furniture", "default_status": "planned"}
    )
    s.call("POST", "/catalog/asset-types/remove", body={"id": kind["id"]})
    chest = s.call(
        "POST", "/catalog/assets/save", body={"name": "Lantern", "w": 32, "h": 32, "tags": ["loot"]}
    )
    s.call(
        "POST",
        "/catalog/animations/save",
        body={"asset_id": chest["id"], "anim_type_id": kinds["idle"], "status": "planned"},
    )
    s.call("POST", "/catalog/assets/remove", body={"id": "nope"})  # 404
    imp = s.call("POST", "/catalog/characters/save", body={"name": "Bog Imp", "role": "enemy"})
    tie = s.call(
        "POST",
        "/catalog/relations/save",
        body={"from_id": goblin["id"], "to_id": imp["id"], "kind": "rival", "mutual": True},
    )
    vars(ctx).update(chest=chest, imp=imp, tie=tie)


def probe_story(s: Session, ctx: Shared) -> None:
    s.call("GET", "/story/overview.json")  # nothing written yet
    act = s.call("POST", "/story/acts/save", body={"name": "The swamp"})
    first, second = (
        s.call("POST", "/story/quests/save", body={"act_id": act["id"], "name": name})
        for name in ("The lost lamp", "The way out")
    )
    step = s.call(
        "POST",
        "/story/steps/save",
        body={
            "quest_id": first["id"],
            "goal": "Find the lamp",
            "area_id": ctx.area["id"],
            "who": [ctx.goblin["id"]],
            "gives": ["lamp"],
        },
    )
    s.call(
        "POST",
        "/story/steps/save",
        body={"quest_id": second["id"], "goal": "Light the way", "needs": ["lamp", "a map"]},
    )
    s.call(
        "POST",
        "/story/relations/save",
        body={"from_id": first["id"], "to_id": second["id"], "label": "opens"},
    )
    dialog = s.call("POST", "/story/dialogs/save", body={"step_id": step["id"]})
    for text in ("Moss Imp: Who goes there?", "‣ A friend", "ends"):
        s.call("POST", "/story/lines/save", body={"dialog_id": dialog["id"], "text": text})
    s.call("GET", "/story/overview.json")
    s.call("GET", "/story/map.json")
    s.call("GET", "/story/quest.json", f"/story/quest.json?quest={first['id']}")
    s.call("GET", "/story/quest.json", "/story/quest.json?quest=nobody")  # 404
    s.call("GET", "/story/dialog.json", f"/story/dialog.json?dialog={dialog['id']}")
    s.call("GET", "/story/dialog.json", "/story/dialog.json?dialog=nobody")  # 404
    s.call("GET", "/story/character.json", f"/story/character.json?character={ctx.goblin['id']}")
    s.call("GET", "/story/character.json", "/story/character.json?character=nobody")  # 404
    s.call("POST", "/story/acts/remove", body={"id": act["id"]})  # its quests with it


def probe_palettes_and_recipes(s: Session) -> None:
    s.call(
        "POST",
        "/palettes/save",
        body={"name": "Swamp", "colours": [{"hex": "#203020", "name": "moss"}, {"hex": "#c0a040"}]},
    )
    s.call("GET", "/palettes.json")
    s.call("GET", "/recipes")
    s.call("GET", "/recipe-runs")


def probe_sets_and_disk(s: Session, ctx: Shared) -> None:
    """The sets with their versions and bytes, once the build stages have saved some."""
    s.call("GET", "/build/versions.json")
    s.call("GET", "/build/versions/space.json")
    s.call("GET", "/framesets/overview.json")
    for name in ("walk", "nope"):  # then a 404
        asked = urllib.parse.urlencode({"project": str(ctx.project), "name": name})
        for read in ("/framesets/versions", "/framesets/versions/space", "/framesets/footprint"):
            s.call("GET", read, f"{read}?{asked}")
    s.call("GET", "/disk/overview.json")
    s.call("GET", "/disk/prune-plan", "/disk/prune-plan?keep=1")


def probe_catalog_ties_and_games(s: Session, root: Path, ctx: Shared) -> None:
    tie, imp, goblin, cell, project, area, template, chest, entry = (
        ctx.tie,
        ctx.imp,
        ctx.goblin,
        ctx.cell,
        ctx.project,
        ctx.area,
        ctx.template,
        ctx.chest,
        ctx.entry,
    )
    s.call("POST", "/catalog/relations/save", body={"id": tie["id"], "label": "since the swamp"})
    s.call(
        "POST",
        "/catalog/relations/save",
        body={"from_id": imp["id"], "to_id": goblin["id"], "kind": "enemy"},
    )  # 409: a tie both ways holds its reverse
    s.call(
        "POST",
        "/catalog/relations/save",
        body={"from_id": imp["id"], "to_id": imp["id"], "kind": "friend"},
    )  # 400
    s.call("GET", "/catalog.json")
    s.call("POST", "/catalog/relations/remove", body={"id": tie["id"]})
    s.call("POST", "/catalog/relations/remove", body={"id": "nothing"})  # 404
    s.call("GET", "/catalog/coverage.json")
    s.call("GET", "/catalog/gaps.json")
    s.call(
        "GET",
        "/catalog/gaps.json",
        f"/catalog/gaps.json?scope=character:{goblin['id']}&priority=must&status=missing&status=planned",
    )
    s.call("GET", "/catalog/gaps.json", "/catalog/gaps.json?scope=everything")  # 400
    s.call(
        "GET",
        "/catalog/history.json",
        f"/catalog/history.json?kind=animation&id={cell['animations'][0]['id']}",
    )
    s.call("GET", "/catalog/framesets.json")
    s.call(
        "GET",
        "/catalog/frameset/thumb",
        "/catalog/frameset/thumb?"
        + urllib.parse.urlencode({"project": str(project), "name": "nope"}),
    )  # 404
    s.call("GET", "/catalog/export", "/catalog/export?format=md&group=character")
    s.call("GET", "/catalog/export", "/catalog/export?format=csv&group=none&include=all")
    s.call("GET", "/catalog/export", "/catalog/export?format=pdf")  # 400
    dump = s.call("GET", "/catalog/dump")
    s.call("POST", "/catalog/restore", body=dump)  # 409: there is content to lose
    s.call(
        "POST", "/catalog/restore", body={"format": "something else", "version": 1, "tables": {}}
    )  # 409 too: checked after content
    s.call("POST", "/catalog/restore", body={"format": "asset-workbench-catalog"})  # 400: no tables
    s.call("POST", "/catalog/characters/remove", body={"id": goblin["id"]})
    s.call("GET", "/catalog/removal", f"/catalog/removal?kind=character&id={goblin['id']}")
    s.call("GET", "/catalog/removal", f"/catalog/removal?kind=area&id={area['id']}")
    s.call("GET", "/catalog/removal", "/catalog/removal?kind=area&id=nowhere")  # 404
    s.call("GET", "/catalog/removal", "/catalog/removal?kind=quest&id=1")  # 400
    s.call("POST", "/catalog/characters/remove", body={"id": "nobody"})  # 404
    s.call("POST", "/catalog/templates/remove", body={"id": template["id"]})
    s.call("POST", "/catalog/areas/remove", body={"id": area["id"]})
    s.call("POST", "/catalog/assets/remove", body={"id": chest["id"]})

    (root / "other").mkdir()
    other = s.call("POST", "/projects/add", body={"path": str(root / "other")})
    # Another game's routes under its prefix (/games/<id>/, the server's GameScope): answered as
    # the unprefixed route is, for that game.
    prefix = f"/games/{other['id']}"
    s.call("GET", "/library.json", f"{prefix}/library.json?q=fox&sort=newest&limit=120")
    s.call("GET", "/library/thumb/{entry_id}", f"{prefix}/library/thumb/nobody")  # 404
    s.call("GET", "/library.json", "/games/nobody/library.json")  # 404: not a listed game
    s.call("POST", "/library/copy", body={"game": other["id"], "ids": []})
    s.call("POST", "/library/copy", body={"game": entry["id"], "ids": []})  # 400: the open game
    s.call("GET", "/prompt-library.json", f"{prefix}/prompt-library.json?limit=200")
    s.call("POST", "/prompt-library/copy", body={"game": other["id"], "ids": []})
    s.call("POST", "/prompt-library/copy", body={"game": "nobody", "ids": []})  # 404

    s.game = None  # it closes: nothing is asked under it any more
    s.call("POST", "/projects/remove", body={"id": entry["id"]})
    s.call("GET", "/projects/closed.json")  # the project just closed


def session(s: Session, root: Path) -> None:
    ctx = Shared()
    probe_settings_and_editors(s, root, ctx)
    probe_forges(s)
    probe_projects_and_prompts(s, root, ctx)
    probe_prompt_library_and_describe(s, ctx)
    probe_generate_and_renders(s, ctx)
    probe_renders_assets_and_library(s, ctx)
    probe_build_pick_to_animate(s, ctx)
    probe_build_compose_and_lineage(s, ctx)
    probe_sets_and_disk(s, ctx)
    probe_palettes_and_recipes(s)
    probe_catalog_characters(s, ctx)
    probe_catalog_levels(s, ctx)
    probe_story(s, ctx)
    probe_catalog_ties_and_games(s, root, ctx)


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
