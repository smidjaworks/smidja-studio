"""Make the missing directions, from a cell's drawer: a direction with an opposite is mirrored at
once and linked into its slot; the others go through an edit pipeline (a view, picked from its
seeds) and then a clip from that view, held in the gallery under the character's name."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from make.test_h3_pipeline import _h3
from make.test_source_images import _img2img
from PIL import Image
from playwright.sync_api import expect

from e2e.catalog.test_catalog_page import enemy, open_catalog
from e2e.conftest import import_set, reopen


def _scene(workbench, tmp_path):
    import_set(
        workbench,
        tmp_path,
        lambda n: Image.new("RGBA", (16, 12), (40 * n, 90, 200, 255)),
        count=3,
        name="fox-run",
        prefix="f",
    )
    _img2img(workbench, tmp_path)
    _h3(workbench, tmp_path)
    imp, kinds = enemy(workbench, directions=4)
    post_json(
        workbench.base,
        "/catalog/animations/save",
        {
            "character_id": imp,
            "anim_type_id": kinds["idle"],
            "directions": ["left"],
            "status": "approved",
            "source": {"kind": "frameset", "ref": "fox-run", "project": str(workbench.project)},
        },
    )
    return imp, kinds


def _slots(workbench, imp, kind):
    return {
        a["direction"]: a
        for a in get_json(workbench.base, "/catalog.json")["animations"]
        if a["character_id"] == imp and a["anim_type_id"] == kind
    }


def test_a_mirror_is_linked_at_once_and_the_other_directions_go_view_then_clip(
    workbench, page, tmp_path
):
    imp, kinds = _scene(workbench, tmp_path)
    open_catalog(workbench, page)
    page.get_by_role("button", name=re.compile("Moss Imp idle")).click()
    page.get_by_role("button", name="make 3 more").click()

    dialog = page.get_by_role("dialog", name="missing directions")
    expect(dialog).to_contain_text("make the missing directions of Moss Imp's idle")
    expect(
        dialog.get_by_role("group", name="right made by").get_by_role("button", name="mirror")
    ).to_have_attribute("aria-pressed", "true")
    expect(
        dialog.get_by_role("group", name="up made by").get_by_role("button", name="mirror")
    ).to_be_disabled()
    expect(dialog.get_by_role("textbox", name="up view")).to_have_value(
        re.compile("seen from behind")
    )
    dialog.get_by_role("button", name="make right, render the views").click()

    expect(dialog).to_have_count(0)
    reopen(page, "pick the views…")
    expect(
        dialog.get_by_role("region", name="down view").locator(".fedit-result img")
    ).to_have_count(4, timeout=20000)
    slots = _slots(workbench, imp, kinds["idle"])
    assert (
        slots["right"]["source"]["ref"] == "fox-run-right"
        and slots["right"]["status"] == "needs_review"
    )
    for direction in ("up", "down"):
        # The tick picks; a click on the view itself would enlarge it.
        dialog.get_by_role("region", name=f"{direction} view").locator(
            ".fedit-result"
        ).first.get_by_role("button", name="pick this one").click()
    dialog.get_by_role("button", name="render 2 clips").click()

    reopen(page, "see the clips…", "rendering 2 clips of")
    expect(dialog.get_by_text("in assets", exact=True)).to_have_count(2, timeout=20000)
    images = get_json(workbench.base, "/generate/images.json")["images"]
    clips = [i for i in images if i.get("label") == "Moss Imp · idle · up"]
    assert len(clips) == 1 and clips[0]["tags"] == ["moss imp", "idle", "up"]
    assert [i for i in images if i.get("label") == "Moss Imp · idle · down · view"]
    assert _slots(workbench, imp, kinds["idle"])["up"]["status"] == "in_progress"
    dialog.locator(".dialog-footer").get_by_role("button", name="close", exact=True).click()
    expect(dialog).to_have_count(0)


def test_asked_again_from_the_cell_it_opens_where_its_renders_are(workbench, page, tmp_path):
    _scene(workbench, tmp_path)
    open_catalog(workbench, page)
    page.get_by_role("button", name=re.compile("Moss Imp idle")).click()
    page.get_by_role("button", name="make 3 more").click()
    dialog = page.get_by_role("dialog", name="missing directions")
    dialog.get_by_role("group", name="right made by").get_by_role("button", name="skip").click()
    dialog.get_by_role("group", name="down made by").get_by_role("button", name="skip").click()
    dialog.get_by_role("button", name="render the views").click()
    expect(dialog).to_have_count(0)

    page.get_by_role("button", name="make 3 more").click()
    expect(dialog.get_by_role("region", name="up view").locator(".fedit-result img")).to_have_count(
        4, timeout=20000
    )
    expect(dialog.get_by_role("region", name="down view")).to_have_count(0)


def test_the_portraits_make_list_has_missing_directions_with_what_is_owed(
    workbench, page, tmp_path
):
    imp, _ = _scene(workbench, tmp_path)
    # A portrait that is no picture in assets: the entries stay, and this one needs no picture.
    portrait = {"kind": "frameset", "ref": "fox-run", "project": str(workbench.project)}
    post_json(workbench.base, "/catalog/characters/save", {"id": imp, "portrait": portrait})
    page.goto(workbench.base + "/#/catalog/characters")
    page.locator(".cat-item", has_text="Moss Imp").click()
    page.get_by_title("make more from the portrait").click()

    entry = page.get_by_role("menuitem", name=re.compile("missing directions…"))
    expect(entry).to_contain_text("idle: 3 sides")
    expect(entry).to_be_enabled()
    entry.click()
    expect(page.get_by_role("dialog", name="missing directions")).to_contain_text(
        "make the missing directions of Moss Imp's idle"
    )
