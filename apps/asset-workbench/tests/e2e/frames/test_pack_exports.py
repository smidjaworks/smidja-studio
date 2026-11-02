"""Pack's engine exports: ticking an engine writes its file beside the sheet."""

from __future__ import annotations

from pathlib import Path

from conftest import post_json
from playwright.sync_api import expect

from e2e.conftest import open_stage, rendered


def test_ticking_engines_on_pack_writes_their_files_beside_the_sheet(workbench, page):
    ids = rendered(workbench)
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids[:4], "name": "deer-walk"})
    open_stage(page, workbench, "pack")
    expect(page.get_by_text("atlas settings").first).to_be_visible()
    save = page.get_by_role("button", name="save sheet")
    expect(save).to_be_enabled()

    exports = page.get_by_role("group", name="also write, for")
    exports.get_by_text("Godot .tres").click()
    exports.get_by_text("Aseprite .aseprite.json").click()
    # The animations are the sheet's own, made on it after it is saved.
    expect(page.get_by_text("animations: save the sheet, then make them on it")).to_be_visible()

    with page.expect_response("**/build/pack/save") as answer:
        page.get_by_role("button", name="save sheet + 2 exports").click()
    assert answer.value.status == 200, answer.value.text()
    result = answer.value.json()
    files = [Path(e["file"]) for e in result["exports"]]
    assert [f.name for f in files] == ["deer-walk.tres", "deer-walk.aseprite.json"]
    assert all(f.is_file() for f in files)
    # With none made yet, the engine files play the whole sheet under its name.
    tres = files[0].read_text(encoding="utf-8")
    assert '"name": &"deer-walk"' in tres
    assert not Path(result["output"]).with_name("deer-walk.png.meta").exists()
    # The library's copy is renamed <project>-<sheet>, and has exports naming it.
    copy = Path(result["library_copy"])
    assert f'path="{copy.name}"' in copy.with_suffix(".tres").read_text(encoding="utf-8")
    expect(page.get_by_text("with ", exact=False).filter(has_text="deer-walk.tres")).to_be_visible()

    # An animation saved on the sheet is written into the engine files beside it.
    expect(
        page.get_by_text(
            'animations: none yet; the engine files play the whole sheet as "deer-walk"'
        )
    ).to_be_visible()
    assert (
        post_json(workbench.base, "/build/animate/save", {"name": "walk", "knobs": {"fps": 10}})[0]
        == 200
    )
    tres = files[0].read_text(encoding="utf-8")
    assert '"name": &"walk"' in tres and '"speed": 10.0' in tres and '&"deer-walk"' not in tres
