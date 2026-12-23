"""Recolour on edit: the colours tab finds the set's groups, a moved group shows on the canvas
only, "on this set" lays it on every frame as one undo step, and "recolour · new set…" makes a
linked set named after the look whose pixels are the ones the canvas showed."""

from __future__ import annotations

from pathlib import Path

from conftest import open_section
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage

SIDE = 16
RED, DARK_RED, BLUE = (200, 40, 44), (120, 24, 28), (40, 70, 170)
# One pixel of each: the red robe's two shades and the blue band (frame 0).
AT_RED, AT_DARK, AT_BLUE = (2, 3), (3, 3), (3, 9)


def robed(n: int) -> Image.Image:
    """A red robe in two shades over a blue band, on a see-through ground; `n` shifts the shades."""
    image = Image.new("RGBA", (SIDE, SIDE), (0, 0, 0, 0))
    for x in range(2, 14):
        for y in range(2, 8):
            image.putpixel((x, y), (*(RED if (x + n) % 3 else DARK_RED), 255))
        for y in range(8, 12):
            image.putpixel((x, y), (*BLUE, 255))
    return image


def canvas(page) -> dict[tuple[int, int], tuple[int, ...]]:
    data = page.evaluate(
        f"() => Array.from(document.querySelector('canvas.pixels').getContext('2d').getImageData(0, 0, {SIDE}, {SIDE}).data)"
    )
    return {(i % SIDE, i // SIDE): tuple(data[i * 4 : i * 4 + 4]) for i in range(SIDE * SIDE)}


def slide(scope, label: str, value: int) -> None:
    """Set one of the tab's sliders, as a drag would: the value, then the input event."""
    scope.get_by_label(label, exact=True).evaluate(
        "(input, value) => { input.value = value; input.dispatchEvent(new Event('input', { bubbles: true })); }",
        str(value),
    )


def found(page, workbench, tmp_path):
    """The set imported, edit open on the colours tab and the colours found: the tab."""
    import_set(workbench, tmp_path, robed)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    open_section(panel, "colours")
    tab = panel.locator(".colours-section")
    with page.expect_response("**/build/recolour/groups/find") as answer:
        tab.get_by_role("button", name="find the colours").click()
    assert answer.value.status == 200
    expect(tab.locator(".colour-row")).to_have_count(2)
    return tab


def turn_the_robe_green(tab) -> None:
    red = tab.locator(".colour-row").first  # the robe has the most pixels
    expect(red.locator(".colour-name")).to_have_text("red")
    red.locator(".colour-pick").click()
    slide(tab, "hue", 120)
    expect(red.locator(".colour-after")).to_be_visible()
    tab.page.mouse.move(0, 0)  # off the row, which lights its group while hovered


def is_green(pixel) -> bool:
    r, g, b, a = pixel
    return a == 255 and g > r and g > b


def test_the_tab_finds_the_groups_and_a_moved_group_shows_on_the_canvas_only(
    workbench, page, tmp_path
):
    tab = found(page, workbench, tmp_path)
    rows = tab.locator(".colour-row")
    expect(rows.nth(1).locator(".colour-name")).to_have_text("blue")
    expect(rows.first.locator(".colour-share")).to_have_text("60%")
    assert canvas(page)[AT_RED] == (*RED, 255)

    turn_the_robe_green(tab)
    chip = page.locator(".hud-chip.recolour-chip")
    expect(chip).to_have_text("recolour preview")
    page.wait_for_function(
        f"() => {{ const d = document.querySelector('canvas.pixels').getContext('2d').getImageData({AT_RED[0]}, {AT_RED[1]}, 1, 1).data; return d[1] > d[0]; }}"
    )
    shown = canvas(page)
    assert is_green(shown[AT_RED]) and is_green(shown[AT_DARK])
    assert shown[AT_DARK][1] < shown[AT_RED][1]  # the shading is kept
    assert shown[AT_BLUE] == (*BLUE, 255) and shown[(0, 0)][3] == 0
    # Only the canvas: nothing is a step yet, and the preview turns off.
    expect(page.locator('.square-btn[title="undo (ctrl Z)"]')).to_be_disabled()
    chip.click()
    expect(chip).to_have_text("recolour preview off")
    page.wait_for_function(
        f"() => document.querySelector('canvas.pixels').getContext('2d').getImageData({AT_RED[0]}, {AT_RED[1]}, 1, 1).data[0] === {RED[0]}"
    )

    # A group renamed where it stands (rename… in its menu) is kept with the set.
    with page.expect_response("**/build/recolour/groups") as kept:
        rows.first.get_by_role("button", name="red: more").click()
        page.get_by_role("menuitem", name="rename…").click()
        rows.first.get_by_label("group name").fill("robe")
        rows.first.get_by_label("group name").press("Enter")
    assert kept.value.json()["table"]["groups"][0]["name"] == "robe"
    expect(rows.first.locator(".colour-name")).to_have_text("robe")


def test_on_this_set_recolours_every_frame_as_one_undo_step(workbench, page, tmp_path):
    tab = found(page, workbench, tmp_path)
    turn_the_robe_green(tab)
    with page.expect_response("**/build/recolour/groups/find"):
        tab.get_by_role("button", name="on this set").click()
    expect(page.locator(".toast", has_text="recoloured 3 frames")).to_be_visible()
    # The look is on the frames now: no preview is left, and the groups found again are green and blue.
    expect(page.locator(".hud-chip.recolour-chip")).to_have_count(0)
    expect(tab.locator(".colour-row").first.locator(".colour-name")).to_have_text("green")
    assert is_green(canvas(page)[AT_RED])
    page.locator(".film-tile").nth(1).click()
    page.wait_for_function(
        "() => document.querySelector('.film-head .anim-at').textContent.includes('2 /')"
    )
    page.wait_for_function(
        "() => { const d = document.querySelector('canvas.pixels').getContext('2d').getImageData(3, 3, 1, 1).data; return d[1] > d[0]; }"
    )

    # One undo takes it back on every frame.
    page.keyboard.press("Control+z")
    page.wait_for_function(
        "() => { const d = document.querySelector('canvas.pixels').getContext('2d').getImageData(3, 3, 1, 1).data; return d[0] > d[1]; }"
    )
    page.locator(".film-tile").first.click()
    page.wait_for_function(
        "() => document.querySelector('.film-head .anim-at').textContent.includes('1 /')"
    )
    page.wait_for_function(
        f"() => document.querySelector('canvas.pixels').getContext('2d').getImageData({AT_RED[0]}, {AT_RED[1]}, 1, 1).data[0] === {RED[0]}"
    )
    assert canvas(page)[AT_RED] == (*RED, 255)


def test_recolour_new_set_makes_a_linked_set_with_the_pixels_the_canvas_showed(
    workbench, page, tmp_path
):
    tab = found(page, workbench, tmp_path)
    turn_the_robe_green(tab)
    page.wait_for_function(
        f"() => {{ const d = document.querySelector('canvas.pixels').getContext('2d').getImageData({AT_RED[0]}, {AT_RED[1]}, 1, 1).data; return d[1] > d[0]; }}"
    )
    shown = canvas(page)
    tab.get_by_role("button", name="recolour · new set…").click()
    dialog = page.get_by_role("dialog", name="recolour as new sets")
    expect(dialog.locator(".look-tile.on")).to_have_text("as on the canvas")
    expect(
        dialog.get_by_role("button", name="recolour 1 set", exact=True)
    ).to_be_disabled()  # a look needs a name
    dialog.get_by_label("look name").fill("green robe")
    expect(dialog.locator(".recolour-new")).to_have_text("→ deer-green-robe")
    expect(dialog.locator(".dialog-footer")).to_contain_text("1 new set · 3 frames")
    with page.expect_response("**/build/recolour/sets") as made:
        dialog.get_by_role("button", name="recolour 1 set", exact=True).click()
    body = made.value.json()
    assert body["opened"] == "deer-green-robe" and body["look"]["name"] == "green robe"
    expect(page.locator(".setbar-from")).to_have_text("↩ from deer")
    expect(
        page.locator(".toast", has_text="made deer-green-robe in the look green robe")
    ).to_be_visible()

    # What was written is what the canvas showed, a rounding step at most.
    folder = Path(next(s["path"] for s in body["all"] if s["name"] == "deer-green-robe"))
    with Image.open(sorted(folder.glob("*.png"))[0]) as first:
        saved = first.convert("RGBA")
        for at in (AT_RED, AT_DARK, AT_BLUE, (0, 0)):
            wrote, saw = saved.getpixel(at), shown[at]
            assert wrote[3] == saw[3]
            assert not wrote[3] or all(abs(a - b) <= 1 for a, b in zip(wrote[:3], saw[:3])), (
                at,
                wrote,
                saw,
            )
    # The look is kept with the game, and the new set is offered it too.
    kept = page.evaluate(
        "() => import('/lib/api.js').then((api) => api.getJson('/build/recolour/looks.json'))"
    )
    assert kept["set"] == "deer-green-robe" and [look["name"] for look in kept["looks"]] == [
        "green robe"
    ]


def rendered(n: int) -> Image.Image:
    """A render's many colours: a red robe over a blue band, each in a smooth ramp with a little
    noise, so the set has far more colours than are read one by one."""
    side = 96
    image = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    for x in range(8, 88):
        for y in range(8, 88):
            wobble = (x * 7 + y * 13 + n * 5) % 23
            if y < 56:
                image.putpixel((x, y), (120 + x + wobble % 9, 20 + y // 3, 24 + wobble, 255))
            else:
                image.putpixel((x, y), (30 + wobble, 50 + y // 2, 120 + x + wobble % 7, 255))
    return image


def test_a_set_of_many_colours_is_recoloured_by_a_gathered_group(workbench, page, tmp_path):
    import_set(workbench, tmp_path, rendered)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    open_section(panel, "colours")
    tab = panel.locator(".colours-section")
    with page.expect_response("**/build/recolour/groups/find") as answer:
        tab.get_by_role("button", name="find the colours").click()
    assert answer.value.json()["table"]["reduced"] is True
    expect(tab).to_contain_text("each group still changes as one")
    # Until a group is changed the two ends wait, and the tab says what to do.
    here = tab.get_by_role("button", name="on this set")
    expect(here).to_be_disabled()
    why = tab.get_by_text("nothing to recolour yet")
    expect(why).to_be_visible()
    # A group's name picks it, as its shades do.
    row = tab.locator(".colour-row").first
    row.locator(".colour-name").click()
    expect(row.locator(".colour-pick")).to_have_attribute("aria-pressed", "true")
    slide(tab, "hue", 120)
    expect(row.locator(".colour-after")).to_be_visible()
    expect(here).to_be_enabled()
    expect(why).to_have_count(0)
    # The knobs make the tab taller than the panel; its two ends stay in sight at its foot.
    expect(here).to_be_in_viewport(ratio=1)
    # Some of the robe turns green on the canvas (it is red: no pixel of it is greener).
    page.wait_for_function(
        "() => { const d = document.querySelector('canvas.pixels').getContext('2d').getImageData(8, 8, 80, 48).data;"
        " for (let i = 0; i < d.length; i += 4) if (d[i + 1] > d[i]) return true; return false; }"
    )
    with page.expect_response("**/build/recolour/groups/find"):
        here.click()
    expect(page.locator(".toast", has_text="recoloured 3 frames")).to_be_visible()
