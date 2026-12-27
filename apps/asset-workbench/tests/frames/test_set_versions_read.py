"""A set's versions read by the app: protected ones are kept, a look never reads a set in."""

from __future__ import annotations

import io
import json
from pathlib import Path

from conftest import get_bytes, get_json, post_json
from PIL import Image

from asset_workbench.features.catalog.catalog_links import made_by
from asset_workbench.services import set_admin
from frames.test_framesets_place import make_set, two_projects


def _versions(out: Path, name: str, rows: list[dict], current: int, edit_base: int) -> Path:
    """``versions.json`` of ``name`` with a folder of one blue frame for each row after 1."""
    root = out / "versions" / name
    for row in rows:
        if row["n"] != 1:
            (root / str(row["n"])).mkdir(parents=True, exist_ok=True)
            Image.new("RGBA", (8, 8), (0, 0, 255, 255)).save(root / str(row["n"]) / "f_0.png")
    full = [{"what": "", "detail": None, "at": None, "count": 1, **row} for row in rows]
    data = {"current": current, "edit_base": edit_base, "versions": full}
    (root / "versions.json").write_text(json.dumps(data), encoding="utf-8")
    return root


def test_a_prune_keeps_what_the_current_pick_was_made_from(tmp_path):
    out = tmp_path / "out"
    root = _versions(
        out,
        "walk",
        [
            {"n": 1, "by": "import", "base": None},
            {"n": 2, "by": "edit", "base": 1},
            {"n": 3, "by": "pick", "base": 2},
            {"n": 4, "by": "edit", "base": 3},
            {"n": 5, "by": "pick", "base": 2},
        ],
        current=5,
        edit_base=5,
    )

    assert set_admin.older_versions(out, "walk") == [root / "4", root / "3"]
    assert set_admin.older_versions(out, "walk", keep_current=False) == [
        root / str(n) for n in (5, 4, 3, 2)
    ]
    assert made_by(out, "walk", "pick") and not made_by(out, "nope", "pick")


def _legacy(project: Path, name: str) -> Path:
    """Picks saved before versions, beside the set."""
    picked = project / "out" / "picked" / name
    picked.mkdir(parents=True)
    Image.new("RGBA", (8, 8)).save(picked / "frame_000.png")
    return project / "out" / "versions" / name


def test_listing_a_set_from_before_versions_does_not_read_it_in(bare_workbench, tmp_path):
    paths = two_projects(bare_workbench, tmp_path)
    forest = _legacy(Path(paths["forest"]), "forest-walk")

    (listed,) = get_json(bare_workbench.base, "/build/frames/sets")["sets"]
    held = get_json(
        bare_workbench.base, f"/framesets/versions?project={paths['forest']}&name=forest-walk"
    )

    assert listed["waits_for_pick"] is False
    assert held["current"] == 1
    assert not forest.exists()


def test_a_footage_sets_thumbnail_reads_its_own_folders_versions(bare_workbench, tmp_path):
    two_projects(bare_workbench, tmp_path)
    footage = tmp_path / "clips"
    make_set(footage, "clips-walk")
    post_json(bare_workbench.base, "/sources/add", {"path": str(footage)})
    _versions(
        footage / "out",
        "clips-walk",
        [{"n": 1, "by": "import", "base": None}, {"n": 2, "by": "pick", "base": 1}],
        current=2,
        edit_base=2,
    )

    body = get_bytes(bare_workbench.base, "/catalog/frameset/thumb?name=clips-walk&w=8")[0]

    assert Image.open(io.BytesIO(body)).convert("RGB").getpixel((4, 4))[2] > 200


def test_a_version_of_a_set_in_any_project_is_made_current_by_its_number(bare_workbench, tmp_path):
    paths = two_projects(bare_workbench, tmp_path)
    _versions(
        Path(paths["forest"]) / "out",
        "forest-walk",
        [{"n": 1, "by": "import", "base": None}, {"n": 2, "by": "pick", "base": 1}],
        current=2,
        edit_base=2,
    )
    where = f"project={paths['forest']}&name=forest-walk"

    status, made = post_json(bare_workbench.base, f"/framesets/versions/1/current?{where}", {})
    _, refused = post_json(bare_workbench.base, f"/framesets/versions/9/current?{where}", {})

    assert status == 200 and made["current"] == 1 and made["made"]["n"] == 1
    assert [v["n"] for v in made["versions"]] == [2, 1]
    assert refused["code"] == "versions.no_version"


def test_a_copy_of_a_set_from_before_versions_has_its_picks(workbench):
    make_set(Path(workbench.project), "walk")
    _legacy(Path(workbench.project), "walk")

    _, copy = post_json(workbench.base, "/build/frames/duplicate", {"name": "b", "source": "walk"})
    _, turned = post_json(workbench.base, "/build/frames/mirror", {"name": "c", "source": "walk"})

    assert len(copy["frames"]) == len(turned["frames"]) == 1
