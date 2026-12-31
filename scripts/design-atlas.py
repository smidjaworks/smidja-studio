#!/usr/bin/env python3
"""The design atlas: Smidja Studio as it is, a Claude Design canvas of the page's own markup.

tests/atlas/ (asset-workbench) captures every state as frozen DOM into a folder; this turns that
folder into the canvas's files, in two steps around an upload only the Artifact tool can do:

    python scripts/design-atlas.py stage out/atlas ROOT
        ROOT/upload/: atlas.css (the page's two stylesheets, rewritten so a board's root holds
        what :root and <body> held) and each picture once, named by its hash.
        Upload them to the canvas as assets; write ROOT/blobs.json, {file name: "/_blob/<id>"}.

    python scripts/design-atlas.py build out/atlas ROOT [--previous canvas.json] [--ref main@<sha>]
        ROOT/project/<state>.dc.html, one board per state, and ROOT/project/canvas.json: a page
        per place, then settings, drawers and themes. --previous keeps the canvas's own keys
        (createdOnFiles, designSystems, notes the generator did not write).

See tests/atlas/README.md in apps/asset-workbench. Standard library only.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import re
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

WIDTH, HEIGHT = 1440, 860  # the capture's viewport; every board is one window
GAP_X, GAP_Y = 80, 120
TITLE_ABOVE = 300
DESIGN_SYSTEM = "https://claude.ai/artifact/QAfyb5a8BhExZJw7agD4cS"
FIRST_PAGES = ["landing", "shell"]
LAST_PAGES = ["settings", "themes"]
COLUMNS = {"settings": 4, "themes": 2}
ENTRY = "landing"  # the canvas's entry board is Main.dc.html


def file_of(state: dict) -> str:
    return "Main.dc.html" if state["id"] == ENTRY else f"{state['id']}.dc.html"


# What the page's root and <body> held, held by each board's root instead: a canvas board is
# not a document of its own, and every board carries its own theme.
ROOT_SELECTOR = re.compile(r":root\b")
BODY_SELECTOR = re.compile(r"(^|[\s,}(])body(?=[\s{:.,\[)])", re.MULTILINE)
STATIC = Path(__file__).parents[1] / "apps/asset-workbench/src/asset_workbench/ui/static"
PAGE_PICTURE = re.compile(r'url\("/([\w-]+\.png)"\)')
EXTRAS = f"""
/* design atlas: a board is one window of the page, and what is fixed sits in it */
.atlas-root {{ position: relative; width: {WIDTH}px; height: {HEIGHT}px; overflow: hidden;
  transform: translateZ(0); margin: 0; }}
.atlas-root .shell {{ height: 100%; }}
/* the page's own wrapper, so a place that scrolls keeps its foot (the bars, the status line) in view */
.atlas-root > div:has(> .shell) {{ height: 100%; }}
"""


def rewrite(css: str) -> str:
    css = BODY_SELECTOR.sub(r"\1.atlas-root", ROOT_SELECTOR.sub(".atlas-root", css))
    return PAGE_PICTURE.sub(inline_picture, css)


def inline_picture(match: re.Match[str]) -> str:
    """A picture the stylesheet asks the server for (the anvil), held in the stylesheet itself."""
    data = base64.b64encode((STATIC / match.group(1)).read_bytes()).decode("ascii")
    return f'url("data:image/png;base64,{data}")'


def states(atlas: Path) -> list[dict]:
    """Every state captured whole (a meta.json, no error.txt), in the order states.py lists."""
    found = []
    for folder in sorted(p for p in atlas.iterdir() if p.is_dir() and not p.name.startswith("_")):
        if (folder / "meta.json").is_file() and not (folder / "error.txt").is_file():
            meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
            found.append({**meta, "folder": folder})
    return sorted(found, key=lambda state: state.get("order", 0))


def picture_name(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16] + path.suffix


def stage(atlas: Path, root: Path) -> None:
    upload = root / "upload"
    if upload.exists():
        shutil.rmtree(upload)
    upload.mkdir(parents=True)
    styles = atlas / "_styles"
    css = "\n".join(
        rewrite((styles / name).read_text(encoding="utf-8"))
        for name in ("style.css", "build-ui.css")
    )
    (upload / "atlas.css").write_text(css + EXTRAS, encoding="utf-8", newline="\n")
    names = {"atlas.css"}
    for state in states(atlas):
        for picture in sorted((state["folder"] / "images").glob("*")):
            name = picture_name(picture)
            if name not in names:
                shutil.copyfile(picture, upload / name)
                names.add(name)
    print(f"{len(names)} files in {upload}: upload each, then write {root / 'blobs.json'}")


def board(state: dict, blobs: dict[str, str]) -> str:
    """One state as a Design Component page: the frozen body inside a root that holds its theme."""
    dom = (state["folder"] / "dom.html").read_text(encoding="utf-8")

    def blob(match: re.Match[str]) -> str:
        return blobs[picture_name(state["folder"] / "images" / match.group(1))]

    dom = re.sub(r"images/(\d+\.\w+)", blob, dom).replace("{{", "{&#123;")
    root_class = " ".join(["atlas-root", state.get("body_class", "")]).strip()
    root_style = f"width: {WIDTH}px; height: {HEIGHT}px; {state.get('root_style', '')}".strip()
    props = json.dumps({"$preview": {"width": WIDTH, "height": HEIGHT}})
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{html.escape(state["title"])}</title>
<script src="./support.js"></script>
<link rel="stylesheet" href="{blobs["atlas.css"]}">
</head>
<body>
<x-dc>
<helmet>
<style>
body{{margin:0}}
</style>
</helmet>
<div class="{html.escape(root_class)}" data-theme="{html.escape(state["theme"])}" style="{html.escape(root_style)}">
{dom}
</div>
</x-dc>
<script type="text/x-dc" data-dc-script data-props='{props}'>
class Component extends DCLogic {{
renderVals() {{
return {{}};
}}
}}
</script>
</body>
</html>
"""


def page_order(found: list[dict]) -> list[str]:
    middle = []
    for state in found:
        page = state["page"]
        if page not in FIRST_PAGES + LAST_PAGES and page not in middle:
            middle.append(page)
    present = {state["page"] for state in found}
    return [p for p in FIRST_PAGES + middle + LAST_PAGES if p in present]


def layout(found: list[dict], order: list[str]) -> tuple[dict, dict]:
    """Boards and title notes: on each page its states left to right, a new row every few
    (themes: a row per place, light then dark)."""
    boards, notes = {}, {}
    for page in order:
        on_page = [s for s in found if s["page"] == page]
        columns = COLUMNS.get(page, 4)
        for n, state in enumerate(on_page):
            row, column = divmod(n, columns)
            boards[file_of(state)] = {
                "x": column * (WIDTH + GAP_X),
                "y": row * (HEIGHT + GAP_Y),
                "w": WIDTH,
                "h": HEIGHT,
                "title": state["title"],
                "page": page,
            }
        width = min(len(on_page), columns) * (WIDTH + GAP_X) - GAP_X
        notes[f"title-{page}"] = {"x": 0, "y": -TITLE_ABOVE, "text": page, "kind": "title1",
                                  "maxW": width, "page": page}  # fmt: skip
    return boards, notes


def canvas(found: list[dict], previous: dict, ref: str) -> dict:
    order = page_order(found)
    stamp = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    boards, notes = layout(found, order)
    kept = {
        k: v for k, v in previous.get("notes", {}).items() if not k.startswith(("title-", "about"))
    }
    notes["about"] = {
        "x": 2 * (WIDTH + GAP_X), "y": 0, "w": 520, "page": "landing", "fill": "teal",
        "text": f"Smidja Studio as it is: every board is the page's own markup, frozen ({ref}, "
        f"{stamp[:10]}). A reference: copy a board onto a design canvas, never edit it here; "
        "a refresh rewrites every board (apps/asset-workbench/tests/atlas/README.md).",
    }  # fmt: skip
    return {
        **previous,
        "v": 3,
        "createdOnFiles": previous.get("createdOnFiles", {"v": 1, "at": stamp}),
        "title": previous.get("title", "Smidja Studio as is"),
        "launch": {"view": "canvas", "page": order[0]},
        "pages": [{"id": page, "name": page} for page in order],
        "boards": boards,
        "order": list(boards),
        "notes": {**kept, **notes},
        "designSystems": previous.get("designSystems")
        or [
            {
                "title": "Smidja Studio",
                "namespace": "smidja-studio",
                "artifact": DESIGN_SYSTEM,
                "version": None,
                "copiedAt": stamp,
            }
        ],
    }


def build(atlas: Path, root: Path, previous: Path | None, ref: str) -> None:
    blobs = json.loads((root / "blobs.json").read_text(encoding="utf-8"))
    project = root / "project"
    project.mkdir(parents=True, exist_ok=True)
    for old in project.glob("*.dc.html"):
        old.unlink()
    found = states(atlas)
    for state in found:
        (project / file_of(state)).write_text(board(state, blobs), encoding="utf-8", newline="\n")
    before = json.loads(previous.read_text(encoding="utf-8")) if previous else {}
    index = canvas(found, before, ref)
    (project / "canvas.json").write_text(
        json.dumps(index, indent=1), encoding="utf-8", newline="\n"
    )
    print(f"{len(found)} boards on {len(index['pages'])} pages in {project}")
    for name in index["order"]:
        print(name)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("step", choices=["stage", "build"])
    parser.add_argument("atlas", type=Path, help="the capture's folder (AW_ATLAS_OUT)")
    parser.add_argument("root", type=Path, help="the canvas's folder, holding project/")
    parser.add_argument("--previous", type=Path, help="the canvas's canvas.json as it is now")
    parser.add_argument("--ref", default="main", help="what was captured, e.g. main@3df20692")
    args = parser.parse_args(argv)
    if args.step == "stage":
        stage(args.atlas, args.root)
    else:
        build(args.atlas, args.root, args.previous, args.ref)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
