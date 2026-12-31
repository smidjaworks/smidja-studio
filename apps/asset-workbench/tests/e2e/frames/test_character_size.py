"""Character size: pick and edit say how tall the character is in each frame, flag the ones off the
set, and normalise saves the set's next version at one height (A1)."""

from __future__ import annotations

import random
import re
from pathlib import Path

from conftest import post_json
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import PICK_THUMBS, import_set, open_stage, pick_what_differs

HEIGHTS = [64, 62, 66, 44, 63, 74]


def walker(n: int) -> Image.Image:
    """A cutout: an opaque figure HEIGHTS[n] tall standing on row 90 of a transparent 96x96 cell.
    Its blocks differ per frame, so pick sees six looks and not one run."""
    rng = random.Random(n)
    image = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    top = 90 - HEIGHTS[n]
    for y in range(top, 90, 6):
        for x in range(38, 58, 5):
            shade = rng.randrange(40, 255)
            for dy in range(6):
                for dx in range(5):
                    if y + dy < 90:
                        image.putpixel((x + dx, y + dy), (shade, 110, 50, 255))
    return image


def heights_in(folder: Path) -> list[int]:
    out = []
    for path in sorted(folder.glob("*.png")):
        with Image.open(path) as frame:
            box = frame.getchannel("A").getbbox()
            out.append(box[3] - box[1])
    return out


def test_edit_measures_every_frame_flags_the_two_off_size_and_normalise_makes_a_new_set(
    workbench, page, tmp_path
):
    source = import_set(workbench, tmp_path, walker, count=6) / "deer"
    before = {p.name: p.read_bytes() for p in source.iterdir()}
    open_stage(page, workbench, "edit")
    # The survey is on the filmstrip's head, not in the panel.
    expect(page.locator(".edit-panel .character-section")).to_have_count(0)
    strip = page.locator(".film-head")
    expect(strip.locator(".film-median")).to_have_text("64 px")
    # The chip says how many are off size and checks them; pressed again it unchecks them.
    off = strip.get_by_role("button", name="2 off size")
    off.click()
    expect(strip.locator(".film-count")).to_have_text("2 of 6 checked")
    expect(page.locator(".film-tile.checked.off")).to_have_count(2)
    off.click()
    expect(strip.locator(".film-count")).to_have_text("6 frames")

    # The filmstrip carries a height per frame, amber on the two; the canvas draws the guides.
    expect(page.locator(".film-height")).to_have_text(
        [("↓" if h == 44 else "↑" if h == 74 else "") + str(h) for h in HEIGHTS]
    )
    expect(page.locator(".film-tile.off")).to_have_count(2)
    expect(page.locator(".hud-chip.size-chip")).to_have_text("character 64 px")
    expect(page.locator(".size-guides")).to_have_count(0)
    page.locator(".hud-chip.size-chip").click()
    expect(page.locator(".size-guides .guide-box")).to_be_visible()
    expect(page.locator(".size-guides")).to_contain_text("set median 64 px")
    page.locator(".film-tile").nth(3).click()
    expect(page.locator(".hud-chip.size-chip.warn")).to_contain_text(
        "character 44 px · −31% of the set"
    )

    # The band is a knob of the dialog; the strip behind it follows.
    strip.get_by_role("button", name="normalise…").click()
    dialog = page.get_by_role("dialog", name="normalise character size")
    dialog.get_by_label("flag past").fill("40")
    expect(strip).to_contain_text("even")
    # Nothing would change: the foot says why, and the button waits.
    expect(dialog.locator(".dialog-footer")).to_contain_text(
        "every frame is within 40% of 64 px · tick one to rescale it anyway"
    )
    dialog.get_by_label("flag past").fill("10")
    expect(strip).to_contain_text("2 off size")
    expect(dialog.locator(".norm-table tbody tr")).to_have_count(6)
    expect(dialog.locator(".norm-strip")).to_have_count(2)
    footer = dialog.get_by_role("button", name=re.compile(r"^normalise \d+ frames? · save v\d+$"))
    expect(footer).to_have_text("normalise 2 frames · save v2")
    # The table shows only the frames that change on "rescaled", each count beside its word.
    dialog.get_by_role("button", name="rescaled", exact=True).click()
    expect(dialog.locator(".norm-table tbody tr")).to_have_count(2)
    dialog.get_by_role("button", name="all", exact=True).click()
    expect(dialog.locator(".norm-table tbody tr")).to_have_count(6)

    # A tick forces a frame either way: the crouch (frame 4) stays short.
    dialog.get_by_label("rescale frame 4").uncheck()
    expect(footer).to_have_text("normalise 1 frame · save v2")
    # Each tick asks for the survey again (after a pause): let it answer before the set is made.
    # (A derive waits for a survey still on its way, lib/looks.ts, which once reached the server
    # with the old set's revision and was refused, 409.)
    with page.expect_response("**/build/edit/size"):
        dialog.get_by_label("rescale frame 4").check()
    expect(footer).to_have_text("normalise 2 frames · save v2")

    with page.expect_response("**/build/frames/derive") as made:
        footer.click()
    body = made.value.json()
    assert body["name"] == "deer" and body["version"]["n"] == 2
    assert body["version"]["mark"] == "h64" and body["version"]["by"] == "derive"
    assert body["normalise"]["flagged"] == [3, 5]
    # Every frame is now within a pixel or two of the set's 64, and v1 is still there to go back to.
    assert all(abs(h - 64) <= 3 for h in heights_in(Path(body["path"])))
    assert {p.name: p.read_bytes() for p in source.iterdir()} == before
    expect(page.locator(".setbar-from")).to_have_count(0)


def on_green(n: int) -> Image.Image:
    """`walker` before its background is removed: the same figure on a flat green."""
    image = Image.new("RGBA", (96, 96), (0, 200, 0, 255))
    image.alpha_composite(walker(n))
    return image


# What a dialog's picture has in its top left corner, as rgba.
CORNER = """async (img) => {
  await img.decode();
  const canvas = document.createElement("canvas");
  canvas.width = img.naturalWidth; canvas.height = img.naturalHeight;
  const ctx = canvas.getContext("2d");
  ctx.drawImage(img, 0, 0);
  return [...ctx.getImageData(1, 1, 1, 1).data];
}"""


def test_normalise_and_crop_show_and_save_the_frames_as_they_are_cut(workbench, page, tmp_path):
    """The hand work is not in the frames edit reads, so their originals still stand on green."""
    import_set(workbench, tmp_path, on_green, count=6)
    key = {"op": "remove-background", "knobs": {"method": "pixel"}}
    work = {"frames": {str(n): {"source": key, "layers": []} for n in range(6)}}
    assert post_json(workbench.base, "/build/edit/work", work)[0] == 200
    open_stage(page, workbench, "edit")

    page.locator(".film-tile").nth(1).click(button="right")
    page.get_by_role("menuitem", name=re.compile(r"^crop…")).click()
    crop = page.get_by_role("dialog", name="crop")
    for picture in (crop.locator(".crop-pic > img"), crop.locator(".crop-cell img").first):
        assert picture.evaluate(CORNER)[3] == 0
    page.keyboard.press("Escape")
    expect(crop).to_have_count(0)

    page.locator(".film-head").get_by_role("button", name="normalise…").click()
    dialog = page.get_by_role("dialog", name="normalise character size")
    pictures = dialog.locator(".norm-fig img")
    expect(pictures).to_have_count(12)
    assert [pictures.nth(n).evaluate(CORNER)[3] for n in (0, 6, 11)] == [0, 0, 0]
    footer = dialog.get_by_role("button", name=re.compile(r"^normalise \d+ frames? · save v\d+$"))
    with page.expect_response("**/build/frames/derive") as made:
        footer.click()
    for path in Path(made.value.json()["path"]).glob("*.png"):
        with Image.open(path) as frame:
            assert frame.convert("RGBA").getpixel((1, 1))[3] == 0, path.name


def test_pick_flags_the_off_size_picks_with_a_note_a_filter_and_a_switch(workbench, page, tmp_path):
    import_set(workbench, tmp_path, walker, count=6)
    open_stage(page, workbench, "pick")
    expect(page.locator(PICK_THUMBS)).to_have_count(6)
    # Every frame its own run, so all six are suggested.
    pick_what_differs(page)
    page.locator("label.switch", has_text="near-duplicates").click()
    expect(page.locator(".grid .cell.selected")).to_have_count(6)

    expect(page.locator(".stage-head .size-chip")).to_contain_text("height 44–74 px · 2 off size")
    note = page.locator(".size-note")
    expect(note).to_contain_text("2 picks are off size")
    expect(page.locator(".cell .size-badge")).to_have_text(["44 px · −31%", "74 px · +16%"])
    expect(page.locator(".picks-tray .pick-drift")).to_have_text(["−31%", "+16%"])

    note.get_by_role("button", name=re.compile(r"off size")).click()
    expect(page.locator(".grid .cell:not(.hidden)")).to_have_count(2)
    note.get_by_role("button", name=re.compile(r"off size")).click()
    expect(page.locator(".grid .cell:not(.hidden)")).to_have_count(6)

    # Un-picking the two takes the note away: the picks are even.
    for index in (3, 5):
        page.locator(".grid .cell").nth(index).click()
    expect(note).to_have_count(0)
    expect(page.locator(".stage-head .size-chip")).to_have_text(re.compile(r"height 62–66 px$"))


def test_normalise_on_save_opens_edit_on_the_dialog_once(workbench, page, tmp_path):
    import_set(workbench, tmp_path, walker, count=6)
    open_stage(page, workbench, "pick")
    expect(page.locator(PICK_THUMBS)).to_have_count(6)
    # Every frame its own run, so all six are suggested.
    pick_what_differs(page)
    page.locator("label.switch", has_text="near-duplicates").click()
    expect(page.locator(".grid .cell.selected")).to_have_count(6)
    page.locator("label.switch", has_text="normalise on save").click()
    expect(page.locator(".picks-save")).to_contain_text("all picks at 64 px, then edit")
    page.get_by_role("button", name=re.compile(r"^save 6 picks")).click()
    expect(page.get_by_role("dialog", name="normalise character size")).to_be_visible()
    page.get_by_role("button", name="cancel").click()

    # Once: the next visit to edit does not open it again.
    open_stage(page, workbench, "edit")
    expect(page.locator(".edit-panel")).to_be_visible()
    expect(page.get_by_role("dialog", name="normalise character size")).to_have_count(0)


# ---- the catalog's standing height ------------------------------------------------------------


def link_set_to_character(workbench, name="Knight", height=None):
    """A catalog character whose idle animation links the open set `deer`."""
    from conftest import get_json, post_json

    kinds = {a["name"]: a["id"] for a in get_json(workbench.base, "/catalog.json")["anim_types"]}
    body = {"name": name, "role": "player"}
    if height:
        body["standing_height"] = height
    _, made = post_json(workbench.base, "/catalog/characters/save", body)
    post_json(
        workbench.base,
        "/catalog/animations/save",
        {
            "character_id": made["id"],
            "anim_type_id": kinds["idle"],
            "source": {"kind": "frameset", "ref": "deer", "project": str(workbench.project)},
        },
    )
    return made["id"]


def test_the_catalog_keeps_a_standing_height_read_against_the_sets_it_links(
    workbench, page, tmp_path
):
    import_set(workbench, tmp_path, walker, count=6)
    character = link_set_to_character(workbench)
    open_stage(page, workbench, "generate")
    page.locator(".place-catalog").click()
    page.get_by_role("tab", name=re.compile(r"^characters")).click()

    field = page.locator(".cat-sprite-size")
    # The set measures 44-74 px, median 64; nothing is typed yet, so use median fills it in.
    expect(field.locator(".badge")).to_have_text("1 set · 64 px")
    field.get_by_role("button", name="use median").click()
    expect(field.get_by_label("standing height")).to_have_value("64")
    with page.expect_response("**/catalog/characters/save"):
        page.get_by_role("button", name="save", exact=True).click()
    # Until the catalog is read again the form may be made afresh, losing what is typed.
    expect(page.locator(".cat-form")).not_to_have_attribute("aria-busy", "true")
    expect(field.locator(".badge")).not_to_have_class(re.compile(r"warn"))

    from conftest import get_json

    saved = next(
        c for c in get_json(workbench.base, "/catalog.json")["characters"] if c["id"] == character
    )
    assert saved["standing_height"] == 64

    # A height the set does not keep turns the chip amber.
    field.get_by_label("standing height").fill("100")
    with page.expect_response("**/catalog/characters/save") as sent:
        page.get_by_role("button", name="save", exact=True).click()
    assert sent.value.request.post_data_json["standing_height"] == 100
    expect(field.locator(".badge")).to_have_class(re.compile(r"warn"))


def test_edit_and_pick_offer_the_characters_height_as_the_target(workbench, page, tmp_path):
    import_set(workbench, tmp_path, walker, count=6)
    link_set_to_character(workbench, height=60)

    open_stage(page, workbench, "pick")
    expect(page.locator(PICK_THUMBS)).to_have_count(6)
    pick_what_differs(page)
    page.locator("label.switch", has_text="near-duplicates").click()
    # Against Knight's 60, not the picks' own median of 64.
    expect(page.locator(".stage-head .size-chip")).to_contain_text("Knight 60")

    open_stage(page, workbench, "edit")
    strip = page.locator(".film-head")
    strip.get_by_role("button", name="normalise…").click()
    dialog = page.get_by_role("dialog", name="normalise character size")
    dialog.get_by_role("button", name="Knight 60").click()
    expect(dialog.get_by_role("button", name="Knight 60")).to_have_attribute("aria-pressed", "true")
    # 60 ± 10%: 54-66. Frames 4 (44) and 6 (74) are still out; so is nothing else.
    expect(strip).to_contain_text("2 off size")
    with page.expect_response("**/build/frames/derive") as made:
        dialog.get_by_role(
            "button", name=re.compile(r"^normalise \d+ frames? · save v\d+$")
        ).click()
    assert made.value.json()["version"]["mark"] == "h60"
    assert all(abs(h - 60) <= 6 for h in heights_in(Path(made.value.json()["path"])))


def measure(page):
    """The filmstrip's *measure the character*, on or off."""
    page.locator(".film-head").get_by_role("button", name=re.compile("^more: guides")).click()
    page.get_by_role("menuitemcheckbox", name=re.compile("^measure the character")).click()


def test_character_size_opens_from_the_set_bar_and_turns_off_for_an_item(workbench, page, tmp_path):
    import_set(workbench, tmp_path, walker, count=6)
    open_stage(page, workbench, "edit")
    expect(page.locator(".film-head")).to_contain_text("2 off size")

    page.get_by_role("button", name="this set").click()
    page.get_by_role("menuitem", name=re.compile(r"character size")).click()
    expect(page.get_by_role("dialog", name="normalise character size")).to_be_visible()
    page.get_by_role("button", name="cancel").click()

    # An item has no character: off measures nothing, and the chip, heights and strip go.
    measure(page)
    expect(page.locator(".film-median")).to_have_count(0)
    expect(page.locator(".film-height")).to_have_count(0)
    expect(page.locator(".hud-chip.size-chip")).to_have_count(0)

    # It is remembered with the set across a reload, and switches back on.
    page.reload()
    open_stage(page, workbench, "edit")
    expect(page.locator(".film-tile")).to_have_count(6)
    expect(page.locator(".film-median")).to_have_count(0)
    measure(page)
    expect(page.locator(".film-head")).to_contain_text("2 off size")


def test_the_set_bar_buttons_sit_ten_pixels_apart(workbench, page, tmp_path):
    import_set(workbench, tmp_path, walker, count=2)
    open_stage(page, workbench, "edit")
    imp = page.get_by_role("button", name="+ import…").bounding_box()
    this = page.get_by_role("button", name="this set").bounding_box()
    assert 8 <= this["x"] - (imp["x"] + imp["width"]) <= 12


def test_normalise_to_a_frame_brings_the_others_to_the_frame_chosen_in_the_table(
    workbench, page, tmp_path
):
    # TODO canvas 2026-11-18-b, S3: the target "a frame" is one frame's own height.
    import_set(workbench, tmp_path, walker, count=6)
    open_stage(page, workbench, "edit")
    page.locator(".film-head").get_by_role("button", name="normalise…").click()
    dialog = page.get_by_role("dialog", name="normalise character size")
    dialog.get_by_role("button", name="a frame", exact=True).click()
    expect(dialog.locator(".two-pane-side")).to_contain_text("frame 001, measured 64 px tall")
    expect(dialog.locator("tr.is-reference")).to_contain_text("reference")

    dialog.get_by_role("button", name="004", exact=True).click()

    expect(dialog.locator(".two-pane-side")).to_contain_text("frame 004, measured 44 px tall")
    expect(dialog.locator("tr.is-reference")).to_contain_text("004")
    expect(dialog.locator(".dialog-footer")).to_contain_text("at frame 004's 44 px")
    footer = dialog.get_by_role("button", name=re.compile(r"^normalise \d+ frames? · save v\d+$"))
    expect(footer).to_have_text("normalise 5 frames · save v2")
    with page.expect_response("**/build/frames/derive") as made:
        footer.click()
    body = made.value.json()
    assert body["name"] == "deer" and body["version"]["mark"] == "h44"
    assert all(abs(h - 44) <= 2 for h in heights_in(Path(body["path"])))
