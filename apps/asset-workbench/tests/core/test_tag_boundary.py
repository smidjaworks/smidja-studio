"""Tags have one way in: who may touch the tag tables, clean a tag, or write a link.

- Only the store (``catalog/repository/tags.py``, ``TagRepository``) imports ``Tag`` and the link
  models; the models themselves (``catalog/db/``) and the migrations name them too. A repository
  that searches by tag asks the store for the condition (``has_tag``) and the counts
  (``tag_counts``).
- Only ``services/tag_service.py`` (``TagService`` and its readers ``words``, ``typed``, ``one``,
  ``carried``) and the store call ``marks.clean_tags`` or ``marks.apply_marks``; ``marks.py`` is
  where they live.
- Only the repositories and ``TagService`` import ``TagRepository`` (or ``aliases_of``) or call a
  link writer (``set_tags``, ``add_tags``, ``remove_tags``): above the repositories, everything
  tags through ``TagService.tag``. A repository saving an owner with its tags (an asset, a prompt,
  a catalog item, a dump) hands them to the store in the same write.

Read with ``ast``, so an import inside a function counts too. No allowlist: nothing outside these
needs one.
"""

from __future__ import annotations

import ast
from fnmatch import fnmatch
from pathlib import Path

import pytest

pytestmark = pytest.mark.guard

SRC = Path(__file__).resolve().parents[2] / "src" / "asset_workbench"
PACKAGE = "asset_workbench"

MODELS = {
    "Tag",
    "LibraryTag",
    "PromptTag",
    "CharacterTag",
    "BackgroundTag",
    "AssetTag",
    "LookTag",
    "TagAlias",
    "TagPair",
}
CLEANERS = {"clean_tags", "apply_marks"}
STORE = {"TagRepository", "aliases_of"}
LINK_WRITERS = {"set_tags", "add_tags", "remove_tags"}

# Who may, by module path under src/asset_workbench/ (no .py).
MAY_IMPORT_MODELS = ["catalog/repository/tags", "catalog/db/*", "catalog/migrations/*"]
MAY_CLEAN = ["catalog/repository/tags", "services/tag_service", "marks"]
MAY_USE_STORE = ["catalog/repository/*", "services/tag_service"]


def _package_of(key: str) -> list[str]:
    return key.split("/")[:-1]


def _from(node: ast.ImportFrom, key: str) -> str | None:
    """The dotted module an import reads from, inside the package; None outside it."""
    if node.level:
        package = _package_of(key)
        if node.level - 1 > len(package):
            return None
        parts = package[: len(package) - (node.level - 1)]
        return ".".join([*parts, *(node.module.split(".") if node.module else [])])
    if node.module and node.module.split(".")[0] == PACKAGE:
        return ".".join(node.module.split(".")[1:])
    return None


def _forbidden(key: str) -> set[str]:
    """The names module ``key`` may not import or reach."""
    names: set[str] = set()
    if not any(fnmatch(key, p) for p in MAY_IMPORT_MODELS):
        names |= MODELS
    if not any(fnmatch(key, p) for p in MAY_CLEAN):
        names |= CLEANERS
    if not any(fnmatch(key, p) for p in MAY_USE_STORE):
        names |= STORE | LINK_WRITERS
    return names


def _offences(key: str, source: str) -> list[str]:
    """What module ``key`` (``features/gallery/looks``) does that it may not, one line each: a
    forbidden name imported from the package, reached as an attribute (``marks.clean_tags``;
    ``.Tag`` alone is too common a word to count), or a link writer called (``repo.add_tags(...)``;
    a request body's ``add_tags`` field is no call)."""
    forbidden = _forbidden(key)
    reached = forbidden - LINK_WRITERS - {"Tag"}
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom) and _from(node, key) is not None:
            found += [
                f"{key}:{node.lineno} imports {alias.name}"
                for alias in node.names
                if alias.name in forbidden
            ]
        elif isinstance(node, ast.Attribute) and node.attr in reached:
            found.append(f"{key}:{node.lineno} reaches {node.attr}")
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in forbidden & LINK_WRITERS
        ):
            found.append(f"{key}:{node.lineno} calls {node.func.attr}")
    return found


def _modules() -> dict[str, Path]:
    return {
        file.relative_to(SRC).with_suffix("").as_posix(): file
        for file in sorted(SRC.rglob("*.py"))
        if "__pycache__" not in file.parts
    }


def test_only_the_store_and_tag_service_touch_tags():
    found = [
        offence
        for key, file in _modules().items()
        for offence in _offences(key, file.read_text(encoding="utf-8"))
    ]
    assert found == [], "\n".join(found)


def test_the_check_finds_each_kind_of_offence():
    # The rules above would pass by finding nothing; each kind of offence is found.
    route = "features/gallery/routes/assets"
    assert _offences(route, "from ....catalog.db import LibraryTag") == [
        f"{route}:1 imports LibraryTag"
    ]
    assert _offences(route, "from asset_workbench.catalog.db.shared import Tag") == [
        f"{route}:1 imports Tag"
    ]
    assert _offences(route, "from ....marks import clean_tags") == [f"{route}:1 imports clean_tags"]
    assert _offences(route, "from .... import marks\nmarks.apply_marks({})") == [
        f"{route}:2 reaches apply_marks"
    ]
    assert _offences(route, "from ....catalog.repository import TagRepository") == [
        f"{route}:1 imports TagRepository"
    ]
    assert _offences(route, "repo.add_tags(owner, ['x'])") == [f"{route}:1 calls add_tags"]
    assert _offences(route, "library.tag(body.id, add=body.add_tags)") == []
    # The ones that may, may.
    assert _offences("catalog/repository/tags", "from ..db import Tag\nclean_tags([])") == []
    assert _offences("services/tag_service", "from ..marks import clean_tags") == []
    assert _offences("catalog/repository/library", "self._tag_repo.set_tags(o, [])") == []
