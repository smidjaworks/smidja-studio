"""Pack's engine exports: ticking an engine writes its file beside the sheet."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import expect

from conftest import post_json
from test_page_smoke import rendered


def test_ticking_engines_on_pack_writes_their_files_beside_the_sheet(workbench, page):
    ids = rendered(workbench)
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids[:4], "name": "deer-walk"})
    page.goto(f"{workbench.base}/?stage=pack")
    expect(page.get_by_text("pack sheet").first).to_be_visible()
    save = page.get_by_role("button", name="save sheet")
    expect(save).to_be_enabled()

    exports = page.get_by_role("group", name="also write, for")
    expect(page.get_by_label("animation")).to_have_count(0)  # nothing ticked, nothing to name
    exports.get_by_text("Godot .tres").click()
    exports.get_by_text("Aseprite .aseprite.json").click()
    expect(page.get_by_label("animation")).to_have_attribute("placeholder", "deer-walk")
    page.get_by_label("animation").fill("walk")
    page.get_by_label("fps").fill("10")

    with page.expect_response("**/build/pack/save") as answer:
        page.get_by_role("button", name="save sheet + 2 exports").click()
    assert answer.value.status == 200, answer.value.text()
    result = answer.value.json()
    files = [Path(e["file"]) for e in result["exports"]]
    assert [f.name for f in files] == ["deer-walk.tres", "deer-walk.aseprite.json"]
    assert all(f.is_file() for f in files)
    tres = files[0].read_text(encoding="utf-8")
    assert '"name": &"walk"' in tres and '"speed": 10.0' in tres
    assert not Path(result["output"]).with_name("deer-walk.png.meta").exists()
    # The library's copy is renamed <project>-<sheet>, and has exports naming it.
    copy = Path(result["library_copy"])
    assert f'path="{copy.name}"' in copy.with_suffix(".tres").read_text(encoding="utf-8")
    expect(page.get_by_text("with ", exact=False).filter(has_text="deer-walk.tres")).to_be_visible()
    assert page.problems == []
