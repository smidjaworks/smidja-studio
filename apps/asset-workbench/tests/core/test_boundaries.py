"""Which part of the package may import which: the areas and the base under them.

Every module under src/asset_workbench/ is either base (what every area stands on) or in
exactly one area (the test areas: core, catalog, frames, gallery, make, refine). An area that
has moved is its folder, features/<area>/ (its services, and its routes under routes/); one
not moved yet is still a list of paths in AREAS, until its move empties it. Base never
imports an area; an area imports another only along an ALLOWED edge; a route never imports
another route; nobody imports another module's _private name. Read with `ast`, so imports
inside functions count too.

    uv run python tests/core/test_boundaries.py     # print the measured area graph

AREAS and FEATURES follow SOURCE_AREAS in scripts/affected-tests.py (that one maps a file to the tests it
can break, which may be several areas; this one names the one area that owns it).
"""

from __future__ import annotations

import ast
import sys
from collections import defaultdict
from fnmatch import fnmatch
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "asset_workbench"
PACKAGE = "asset_workbench"

# Every area, moved to its folder or not.
AREA_NAMES = ("core", "catalog", "frames", "gallery", "make", "refine")

# An area moved to features/<area>/ owns everything under it; features/__init__ is base.
FEATURES = "features"

# The areas not moved yet: paths relative to src/asset_workbench/, without .py; fnmatch
# patterns. Moving one deletes its list (see the recipe in tests/README.md).
AREAS = {
    "core": [
        "summary",
        "services/editors",
        "services/fsbrowse",
        "services/board_writer",
        "services/game_merge",
        "services/prune",
        "web/routes/audit",
        "web/routes/board",
        "web/routes/vectors",
        "web/routes/browse",
        "web/routes/disk",
        "web/routes/editors",
        "web/routes/events",
        "web/routes/features",
        "web/routes/games",
        "web/routes/health",
        "web/routes/preferences",
        "web/routes/progress",
        "web/routes/projects",
        "web/routes/quit",
        "web/routes/search",
        "web/routes/settings",
        "web/routes/sources",
        "web/routes/state",
        "web/routes/static",
        "web/routes/updates",
    ],
    "catalog": [
        # The catalog's own exports: its finished sheets to a game, a level to Godot.
        "exports/game",
        "exports/level",
        "services/catalog_service",
        "services/catalog_assign",
        "services/catalog_links",
        "services/character_sizes",
        "services/levels",
        "services/level_budget",
        "services/level_layers",
        "services/dialog_script",
        "services/story",
        "services/story_writer",
        "web/routes/catalog",
        "web/routes/levels",
        "web/routes/story",
    ],
    "gallery": [
        "services/assets",
        "services/lineage_service",
        "services/looks",
        "services/likeness_service",
        # The game's tags: the tags tab's vocabulary, rename, merge, and describe's suggestions.
        "services/tags",
        "services/tag_suggest",
        "web/routes/tags",
        "web/routes/assets",
        "web/routes/gallery",
        "web/routes/lineage",
        "web/routes/looks",
    ],
    "make": [
        "generate_stage",
        "prompts_stage",
        "tabs",
        "services/render_queue",
        "services/sweep",
        "services/prompt_chat",
        # Improving a prompt: /prompts/improve, and the refine loop's improve step.
        "services/refine_service",
        "services/palette_use",
        "services/character_use",
        "services/backgrounds",
        "services/motion_service",
        "web/render_jobs",
        "web/routes/comfy",
        "web/routes/describe",
        "web/routes/generate",
        "web/routes/prompt_library",
        "web/routes/prompts",
        "web/routes/renders",
        "web/routes/tabs",
    ],
    "refine": [
        "services/refine_runner",
        "web/refine_steps",
        "web/routes/refine",
    ],
}

# What every area stands on: the project's models, the stores, the clients, the web plumbing.
BASE = [
    "__init__",
    "__main__",
    "audit/*",
    "catalog/*",
    "exports/__init__",
    "exports/board/*",
    "exports/bundle",
    "exports/handoff",
    "features/__init__",
    "ui/*",
    "activity_days",
    "board",
    "busy",
    "vectors",
    "clock",
    "events",
    "feature_registry",
    "frameset",
    "gallery",
    "keystore",
    "lineage",
    "marks",
    "preferences",
    "projectdir",
    "projects",
    "providers",
    "settings",
    "settings_registry",
    "sources",
    "studio",
    "thumbs",
    "cli",
    "desktop",
    "server",
    "services/__init__",
    "services/catalog_database",
    "services/comfy_service",
    "services/describe_service",
    "services/feature_service",
    "services/file_facts",
    "services/llm_reply",
    "services/media_knobs",
    "services/prompt_library",
    "services/references",
    "services/saves",
    "services/set_admin",
    "services/gallery_service",
    "services/llm_service",
    "services/progress",
    "services/registry",
    "services/settings_service",
    "services/thumbs_cache",
    # The update check: the desktop program asks it whether a setup waits for the launcher.
    "services/updates",
    "web/__init__",
    "web/routes/__init__",
    "web/app",
    "web/deps",
    "web/errors",
    "web/imaging",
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
    "refine -> make": "the loop renders, describes and improves through make's routes and stages",
}


def _moved() -> list[str]:
    """The areas that have their folder under features/."""
    return sorted(p.name for p in (SRC / FEATURES).iterdir() if (p / "__init__.py").is_file())


def _folder_area(path: str) -> str | None:
    """features/frames/routes/build -> "frames"; None outside an area's folder."""
    parts = path.split("/")
    return parts[1] if parts[0] == FEATURES and len(parts) > 2 else None


def _is_route(path: str) -> bool:
    """web/routes/x, or features/<area>/routes/x; a routes/__init__ is not a route."""
    parts = path.split("/")
    if parts[-1] == "__init__":
        return False
    return parts[:2] == ["web", "routes"] or (
        parts[0] == FEATURES and len(parts) > 3 and parts[2] == "routes"
    )


def _owner(path: str) -> list[str]:
    found = [area for area, patterns in AREAS.items() if any(fnmatch(path, p) for p in patterns)]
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
            for alias in node.names:
                if alias.name.split(".")[0] == PACKAGE:
                    inner = alias.name.split(".", 1)[1] if "." in alias.name else "__init__"
                    target = _resolve(inner, modules)
                    if target:
                        yield node.lineno, target, None
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                if node.level - 1 > len(package):
                    continue
                parts = package[: len(package) - (node.level - 1)]
                parts += node.module.split(".") if node.module else []
            elif node.module and node.module.split(".")[0] == PACKAGE:
                parts = node.module.split(".")[1:]
            else:
                continue
            dotted = ".".join(parts)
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


def test_an_area_is_its_folder_or_its_list():
    moved = _moved()
    assert set(moved) <= set(AREA_NAMES), f"features/ holds a folder that is no area: {moved}"
    both = set(moved) & set(AREAS)
    assert not both, f"a moved area keeps no list in AREAS: {both}"
    assert set(moved) | set(AREAS) == set(AREA_NAMES), (
        f"every area is a folder or a list: {set(AREA_NAMES) - set(moved) - set(AREAS)}"
    )


def test_every_module_has_one_owner():
    modules = _modules()
    wrong = {}
    for key in modules:
        owners = _owner(key)
        if len(owners) != 1:
            wrong[key] = owners or "none"
    assert not wrong, f"each module is in BASE or exactly one area of AREAS: {wrong}"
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
