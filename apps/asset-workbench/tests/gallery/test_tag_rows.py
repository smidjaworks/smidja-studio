"""A tag is a row of the game's (revision 0029), so what comes in another way than typing in a
tag field saves an old spelling as the kept tag too: an import, a copy from another game's
library, and an auto-tag rule."""

from __future__ import annotations

import base64

from conftest import PNG_1x1, get_json, post_json
from PIL import Image

from asset_workbench.services.catalog_database import shared
from asset_workbench.services.gallery_service import GalleryService


def _post(workbench, path, body, status=200):
    got, answer = post_json(workbench.base, path, body)
    assert got == status, answer
    return answer


def _old_spelling(workbench, spelling: str, kept: str) -> None:
    """``spelling`` an old one of ``kept`` in the open game, as a merge leaves it."""
    _post(workbench, "/tags/new", {"tag": spelling})
    _post(workbench, "/tags/new", {"tag": kept})
    _post(workbench, "/tags/merge", {"tags": [spelling], "into": kept})


def test_an_import_saves_an_old_spelling_as_the_kept_tag(workbench):
    _old_spelling(workbench, "foxgirl", "fox-girl")

    (picture,) = _post(
        workbench,
        "/assets/import",
        {
            "files": [{"name": "fox.png", "data": base64.b64encode(PNG_1x1).decode()}],
            "tags": ["FoxGirl"],
        },
    )["files"]

    entries = get_json(workbench.base, "/assets.json?q=state%3Akept")["entries"]
    assert next(e for e in entries if e["id"] == picture["id"])["tags"] == ["fox-girl"]


def test_an_auto_tag_rule_saves_an_old_spelling_as_the_kept_tag(workbench):
    _old_spelling(workbench, "foxgirl", "fox-girl")

    rule = _post(
        workbench, "/catalog/tag-rules/save", {"field": "kind", "value": "still", "tag": "foxgirl"}
    )

    assert rule["tag"] == "fox-girl"
    assert get_json(workbench.base, "/catalog.json")["tag_rules"][0]["tag"] == "fox-girl"


def test_a_copy_from_another_game_saves_an_old_spelling_as_the_kept_tag(bare_workbench, tmp_path):
    ids = {}
    for name in ("fox", "deer"):
        (tmp_path / name).mkdir()
        ids[name] = _post(bare_workbench, "/projects/add", {"path": str(tmp_path / name)})["id"]
    picture = tmp_path / "deer.png"
    Image.new("RGB", (8, 8), "brown").save(picture)
    GalleryService(shared(tmp_path / "deer" / ".asset-workbench" / "catalog.sqlite3")).append(
        [{"id": "d0", "file": str(picture), "prompt": "a deer", "tags": ["foxgirl", "deer"]}]
    )
    _post(bare_workbench, "/projects/open", {"id": ids["fox"]})
    _old_spelling(bare_workbench, "foxgirl", "fox-girl")

    _post(bare_workbench, "/library/copy", {"game": ids["deer"], "ids": ["d0"]})

    (entry,) = get_json(bare_workbench.base, "/library.json")["entries"]
    assert entry["tags"] == ["fox-girl", "deer"]
