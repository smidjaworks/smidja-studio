"""Which part of the package may import which: the areas and the base under them.

Every module under src/asset_workbench/ is either base (what every area stands on) or in
exactly one area (the test areas: core, catalog, frames, gallery, make, refine). An area is
its folder, features/<area>/ (its services, and its routes under routes/). Base never
imports an area; an area imports another only along an ALLOWED edge; a route never imports
another route; nobody imports another module's _private name. Read with `ast`, so imports
inside functions count too.

    uv run python tests/core/test_boundaries.py     # print the measured area graph

FEATURES follows SOURCE_AREAS in scripts/affected-tests.py (that one maps a file to the tests it
can break, which may be several areas; this one names the one area that owns it).
"""

from __future__ import annotations

import ast
import sys
from collections import defaultdict
from fnmatch import fnmatch
from pathlib import Path

import pytest

pytestmark = pytest.mark.guard

SRC = Path(__file__).resolve().parents[2] / "src" / "asset_workbench"
PACKAGE = "asset_workbench"

# Every area, moved to its folder or not.
AREA_NAMES = ("core", "catalog", "frames", "gallery", "make", "refine")

# An area moved to features/<area>/ owns everything under it; features/__init__ is base.
FEATURES = "features"

# What every area stands on: the project's models, the stores, the clients, the web plumbing.
BASE = [
    "__init__",
    "__main__",
    "audit/*",
    # The background colours a render may be asked for: the setting and the renders read them.
    "backdrops",
    "catalog/*",
    # Whether each connection still answers: the checks' registry and scheduler, and the app's own.
    "checks/*",
    "exports/__init__",
    "exports/board/*",
    "exports/bundle",
    "exports/handoff",
    "features/__init__",
    # Lines of long jobs kept on disk; a kind of work subclasses a line in its area.
    "jobs/*",
    # The recipe engine: steps registered by the areas that do them.
    "recipes/*",
    "ui/*",
    "activity_days",
    # The agent tools' registry: described in workbench-api, handlers registered by an area.
    "agent_tools",
    # The words every turn tells a model of a refused or stopped call (the chat, the planner).
    "agent_words",
    "board",
    "board_shapes",
    "busy",
    "docsync",
    "vectors",
    "clock",
    "events",
    "feature_registry",
    # The forges the writer writes for (prompt-forge's, and those imported): the target-model
    # setting's choices and the prompts stage both read them.
    "forges",
    "frameset",
    # A game's id, kept in its folder so what names the game (the history) survives a move.
    "game_ids",
    # The library and the prompt pairings name a game by that id too, read back as its folder.
    "game_keys",
    # A game in a Godot project: its work in smidja/, the project.godot read (ADR 0006).
    "godot_project",
    "gallery",
    "keystore",
    # What the server asks of the operating system, one module per system (ADR 0010).
    "platforms/*",
    "lineage",
    "marks",
    "media",
    # What a pipeline's models let you do with what it makes: the models known by licence.
    "model_licences",
    # The model prompts: the registry of what the server sends the models, and its files.
    "model_prompts/__init__",
    "preferences",
    "projectdir",
    "projects",
    # What was made from each saved prompt, recorded beside the render (as lineage is).
    "prompt_outputs",
    "providers",
    # The saved ComfyUI hosts and LLM connections, one of each in use: settings settles them.
    "saved_connections",
    "settings",
    "settings_registry",
    # A game's frame sets as catalog rows: made, listed, renamed and removed with their folders.
    "set_rows",
    "sources",
    # The sprite work's settings as an agent and a recipe say them, read into the stages' knobs.
    "sprite_args",
    # Paths as the files and the catalog keep them: relative to a root, else with forward slashes.
    "stored_paths",
    # Housekeeping for the SQLite files: compacted and analysed on open, optimised on close.
    "sqlite_upgrade",
    "sqlite_upkeep",
    "studio",
    "thumbs",
    # What each place takes of the files handed in, checked by workbench-files.
    "uploads",
    "cli",
    "desktop",
    "server",
    "services/__init__",
    "services/about",
    # The assets' search as the areas beside the gallery ask it.
    "services/asset_search",
    # Files moved all or none: a game into a Godot project, a set's outputs to its new name.
    "services/carried",
    "services/catalog_database",
    "services/comfy_service",
    "services/describe_service",
    "services/feature_service",
    "services/file_facts",
    # A game made before moved into a Godot project (ADR 0006).
    "services/game_relocate",
    "services/godot_move",
    "services/library_keeper",
    "services/llm_reply",
    "services/media_knobs",
    "services/pipeline_takes",
    "services/model_service",
    # One picture handed to a ComfyUI run: describe, suggest tags.
    "services/picture_file",
    "services/picture_in",
    # A library picture's character measured: the catalog's portrait and the assets' match size.
    "services/picture_size",
    "services/prompt_library",
    "services/prompt_service",
    "services/references",
    "services/saves",
    # The web search's test: settings' test and its check ask it the same way.
    "services/search_check",
    # Saved palettes: generate, the colour box and the board all offer them.
    "services/saved_palettes",
    "services/set_admin",
    # A set's pivots and boxes taken along: the studio's copies carry them, and frames' recolour.
    "services/set_anchors",
    "services/sheets",
    # The one way into tags: everything above the repositories that tags goes through it.
    "services/tag_service",
    "services/gallery_service",
    "services/llm_models",
    "services/llm_service",
    "services/progress",
    "services/registry",
    "services/settings_service",
    # The settings as the page sees them, answered by every route that changes them.
    "services/settings_answer",
    "services/thumbs_cache",
    # The update check: the desktop program asks it whether a setup waits for the launcher.
    "services/updates",
    # What holds a set's version (a sheet, a link, the library): the studio, frames and core ask it.
    "services/version_holds",
    # The voice server on this computer: its check asks it, settings starts it (ADR 0014).
    "services/voice_server",
    "web/__init__",
    "web/routes/__init__",
    "web/app",
    "web/deps",
    "web/errors",
    "web/imaging",
    "web/inside",
    "web/leaving",
    "web/game_scope",
    "web/scopecss",
    "web/wire",
]

# Base modules that may import areas, and why.
ROOTS = {
    "__init__": "the package's public names, the stages among them",
    "server": "builds every service the app holds",
    "studio": "a project: it holds every area's stage",
    "web/app": "mounts every area's router and wires the services in",
    "web/deps": "hands each route the service it asks for",
}

# "from -> to": why that area reaches into the other.
ALLOWED = {
    "core -> catalog": "the disk place and search say what the catalog uses a set or a file for",
    "frames -> catalog": "a frame set's catalog links: what uses it, renamed and removed with it",
    "frames -> gallery": "build compares a set's frames by likeness",
    "gallery -> make": "likeness bounds what was seen as the improve step does",
    "make -> catalog": "generate and renders draw a character's palette and references",
    "refine -> make": "the loop renders, describes and improves through make's flows and stages",
}


def _moved() -> list[str]:
    """The areas that have their folder under features/."""
    return sorted(p.name for p in (SRC / FEATURES).iterdir() if (p / "__init__.py").is_file())


def _folder_area(path: str) -> str | None:
    """features/frames/routes/build -> "frames"; None outside an area's folder."""
    parts = path.split("/")
    return parts[1] if parts[0] == FEATURES and len(parts) > 2 else None


def _is_route(path: str) -> bool:
    """features/<area>/routes/x; a routes/__init__ is not a route."""
    parts = path.split("/")
    if parts[-1] == "__init__":
        return False
    return parts[0] == FEATURES and len(parts) > 3 and parts[2] == "routes"


def _owner(path: str) -> list[str]:
    found = []
    if _folder_area(path):
        found.append(_folder_area(path))
    if any(fnmatch(path, p) for p in BASE):
        found.append("base")
    return found


def _modules() -> dict[str, Path]:
    """{"services/levels": path, "catalog/db/__init__": path, ...}"""
    out = {}
    for file in sorted(SRC.rglob("*.py")):
        if "__pycache__" in file.parts:
            continue
        out[file.relative_to(SRC).with_suffix("").as_posix()] = file
    return out


def _resolve(name: str, modules: dict[str, Path]) -> str | None:
    """A dotted name inside the package -> its module key, or None when it is not a module."""
    path = name.replace(".", "/")
    if path in modules:
        return path
    if f"{path}/__init__" in modules:
        return f"{path}/__init__"
    return None


def _imports(key: str, file: Path, modules: dict[str, Path]):
    """(line, target module, imported name or None) for each import into the package."""
    tree = ast.parse(file.read_text(encoding="utf-8"), filename=str(file))
    package = key.split("/")[:-1]
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from _plain_imports(node, modules)
        elif isinstance(node, ast.ImportFrom):
            parts = _from_parts(node, package)
            if parts is not None:
                yield from _from_imports(node, ".".join(parts), modules)


def _plain_imports(node: ast.Import, modules: dict[str, Path]):
    """(line, target module, None) for each ``import asset_workbench.x`` of an ``import``."""
    for alias in node.names:
        if alias.name.split(".")[0] == PACKAGE:
            inner = alias.name.split(".", 1)[1] if "." in alias.name else "__init__"
            target = _resolve(inner, modules)
            if target:
                yield node.lineno, target, None


def _from_parts(node: ast.ImportFrom, package: list[str]) -> list[str] | None:
    """The module a ``from`` imports from, as parts inside the package; None when outside it."""
    if node.level:
        if node.level - 1 > len(package):
            return None
        parts = package[: len(package) - (node.level - 1)]
        return parts + (node.module.split(".") if node.module else [])
    if node.module and node.module.split(".")[0] == PACKAGE:
        return node.module.split(".")[1:]
    return None


def _from_imports(node: ast.ImportFrom, dotted: str, modules: dict[str, Path]):
    """(line, target module, imported name or None) for each name of a ``from`` import."""
    for alias in node.names:
        # `from . import frameset` names a module; `from .x import y` a name in x.
        sub = _resolve(f"{dotted}.{alias.name}" if dotted else alias.name, modules)
        if sub:
            yield node.lineno, sub, None
            continue
        target = _resolve(dotted, modules) if dotted else "__init__"
        if target:
            yield node.lineno, target, alias.name


def _edges():
    modules = _modules()
    for key, file in modules.items():
        for line, target, name in _imports(key, file, modules):
            if target != key:
                yield key, line, target, name


def _area(path: str) -> str:
    owners = _owner(path)
    return owners[0] if len(owners) == 1 else "?"


def _side(path: str) -> str:
    """Its area, or "root" for a base module that wires the areas together."""
    return "root" if path in ROOTS else _area(path)


def test_every_area_is_its_folder():
    moved = _moved()
    assert set(moved) <= set(AREA_NAMES), f"features/ holds a folder that is no area: {moved}"
    assert set(moved) == set(AREA_NAMES), f"an area with no folder: {set(AREA_NAMES) - set(moved)}"


def test_every_module_has_one_owner():
    modules = _modules()
    wrong = {}
    for key in modules:
        owners = _owner(key)
        if len(owners) != 1:
            wrong[key] = owners or "none"
    assert not wrong, f"each module is in BASE or exactly one area's folder: {wrong}"
    assert not set(ROOTS) - set(modules), f"ROOTS names no module: {set(ROOTS) - set(modules)}"


def test_base_imports_no_area():
    wrong = [
        f"{key}.py:{line} imports {target} ({_area(target)})"
        for key, line, target, _ in _edges()
        if _area(key) == "base" and key not in ROOTS and _area(target) not in ("base", "?")
    ]
    assert not wrong, (
        "base never imports an area; move what both need into base, or the importer into the"
        " area:\n" + "\n".join(wrong)
    )


def test_areas_import_each_other_only_along_allowed_edges():
    used = set()
    wrong = []
    for key, line, target, _ in _edges():
        a, b = _area(key), _area(target)
        if a in ("base", "?") or b in ("base", "?") or a == b:
            continue
        edge = f"{a} -> {b}"
        used.add(edge)
        if edge not in ALLOWED:
            wrong.append(f"{key}.py:{line} imports {target} ({edge})")
    assert not wrong, (
        "an area imports another only along ALLOWED; add the edge with its reason, or move what"
        " both need into base:\n" + "\n".join(wrong)
    )
    assert not set(ALLOWED) - used, f"ALLOWED edges nothing uses: {set(ALLOWED) - used}"


def test_allowed_edges_have_no_cycle():
    graph = defaultdict(set)
    for edge in ALLOWED:
        a, b = edge.split(" -> ")
        graph[a].add(b)

    def reaches(start, goal, seen):
        for nxt in graph[start]:
            if nxt == goal or (nxt not in seen and reaches(nxt, goal, seen | {nxt})):
                return True
        return False

    cycles = [a for a in list(graph) if reaches(a, a, {a})]
    assert not cycles, f"ALLOWED has a cycle through {cycles}"


def test_no_route_imports_another_route():
    wrong = [
        f"{key}.py:{line} imports {target}"
        for key, line, target, _ in _edges()
        if _is_route(key) and _is_route(target)
    ]
    assert not wrong, (
        "a route never imports another route; move what they share to a service or web/wire.py:\n"
        + "\n".join(wrong)
    )


def test_no_private_name_imported_from_another_module():
    wrong = [
        f"{key}.py:{line} imports {name} from {target}"
        for key, line, target, name in _edges()
        if name and name.startswith("_") and not name.startswith("__")
    ]
    assert not wrong, (
        "never import another module's _name; make it public where it belongs:\n" + "\n".join(wrong)
    )


if __name__ == "__main__":
    # Modules per side, then the imports between sides, a root's own apart.
    sizes = defaultdict(int)
    for key in _modules():
        sizes[_side(key)] += 1
    print("modules: " + ", ".join(f"{side} {n}" for side, n in sorted(sizes.items())))
    counts = defaultdict(int)
    for key, _line, target, _ in _edges():
        a, b = _side(key), _side(target)
        if a != b:
            counts[f"{a} -> {b}"] += 1
    for edge, n in sorted(counts.items()):
        print(f"{n:4}  {edge}")
    sys.exit(0)
