"""Edit's transform (canvas 2026-10-30, 11A + 11B): flips and turns as operations on the frame model
(two flips or four quarter turns give the frame back, the anchors follow, undo restores), the
transform tool with its options bar and free turn, its keys with any tool in hand, and the same
operations from the frame's and the filmstrip's menus. A set keeps one size: a turn that grows a
frame grows the others with it, in one undo step."""

from __future__ import annotations

import re

from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage

W, H = 16, 8
BLUE = (32, 96, 192, 255)
RED = (230, 40, 40, 255)
GREEN = (40, 200, 90, 255)


def strip(n):
    """A 16x8 frame, flat blue with a red pixel at its top left and a green one near its bottom right."""
    image = Image.new("RGBA", (W, H), BLUE)
    image.putpixel((1, 1), RED)
    image.putpixel((14, 6), GREEN)
    return image


def open_edit(workbench, page, tmp_path, count=3):
    import_set(workbench, tmp_path, strip, count=count, name="imp", prefix="tr")
    open_stage(page, workbench, "edit")
    expect(page.locator(".edit-viewport canvas.pixels")).to_be_visible()
    size_is(page, W, H)


def size_is(page, w, h):
    page.wait_for_function(
        f"() => {{ const c = document.querySelector('canvas.pixels'); return c && c.width === {w} && c.height === {h}; }}"
    )


def shown(page):
    """The frame on the canvas: {(x, y): rgba} of every pixel."""
    w, h, data = page.evaluate(
        "() => { const c = document.querySelector('canvas.pixels');"
        " return [c.width, c.height, Array.from(c.getContext('2d').getImageData(0, 0, c.width, c.height).data)]; }"
    )
    return {(i % w, i // w): tuple(data[i * 4 : i * 4 + 4]) for i in range(w * h)}


def where(page, rgba):
    return sorted(xy for xy, value in shown(page).items() if value == rgba)


def tool(page, key, name):
    page.evaluate("document.activeElement && document.activeElement.blur()")
    page.keyboard.press(key)
    expect(page.locator(".edit-options .tool-name")).to_have_text(name)


def frame_menu(page):
    page.locator("canvas.pixels").click(button="right", position={"x": 4, "y": 4})
    menu = page.get_by_role("menu", name="frame menu")
    expect(menu).to_be_visible()
    return menu


def transform_menu(page):
    frame_menu(page).get_by_role("menuitem", name="transform").hover()
    sub = page.get_by_role("menu", name="transform")
    expect(sub).to_be_visible()
    return sub


# ---- the operations, on the model ------------------------------------------------------------


def model_run(page, script: str):
    """Run `script` with the model's modules in scope as `layers`, `history` and `transform`."""
    return page.evaluate(
        "async (script) => {"
        " const layers = await import('/stages/build/edit/model/layers.js');"
        " const history = await import('/stages/build/edit/model/history.js');"
        " const transform = await import('/stages/build/edit/model/transform.js');"
        " return new Function('layers', 'history', 'transform', script)(layers, history, transform); }",
        script,
    )


MODEL = """

  const w = 5, h = 3, n = w * h;
  let seed = 11;
  const rand = () => (seed = (seed * 16807) % 2147483647) % 256;
  const fill = (len) => Uint8ClampedArray.from({ length: len }, rand);
  const make = () => {
    const frame = { index: 0, width: w, height: h, source: fill(n * 4), sourceOp: null, layers: [] };
    frame.layers = [["mask", "mask"], ["paint", "pixels"]].map(([id, kind]) => layers.makeLayer(frame, id, kind));
    frame.layers[0].data = fill(n);
    frame.layers[1].data = fill(n * 4);
    history.startHistory(frame);
    return frame;
  };
  const state = (f) => JSON.stringify([f.width, f.height, Array.from(f.source), f.layers.map((l) => Array.from(l.data))]);
  const turn = (f, spec, edges = "grow", smooth = false) =>
    transform.transformFrame(f, transform.geometry(f.width, f.height, spec, edges), smooth);
"""


def test_two_flips_and_four_quarter_turns_give_the_frame_back(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    result = model_run(
        page,
        MODEL
        + """
      const f = make();
      const start = state(f);
      turn(f, transform.SPECS.flipX);
      const flipped = state(f);
      turn(f, transform.SPECS.flipX);
      const backX = state(f) === start;
      turn(f, transform.SPECS.flipY);
      turn(f, transform.SPECS.flipY);
      const backY = state(f) === start;
      turn(f, transform.SPECS.right);
      const once = [f.width, f.height];
      for (let k = 0; k < 3; k++) turn(f, transform.SPECS.right, "grow", true);
      const turned = state(f) === start;
      for (let k = 0; k < 4; k++) turn(f, transform.SPECS.left);
      return { moved: flipped !== start, backX, backY, once, turned, back: state(f) === start };
    """,
    )
    assert result == {
        "moved": True,
        "backX": True,
        "backY": True,
        "once": [3, 5],
        "turned": True,
        "back": True,
    }


def test_a_quarter_turn_puts_each_pixel_where_it_belongs(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    result = model_run(
        page,
        MODEL
        + """
      const f = make();
      const at = (frame, x, y) => Array.from(frame.source.slice((y * frame.width + x) * 4, (y * frame.width + x) * 4 + 4));
      const corner = at(f, 0, 0), far = at(f, w - 1, h - 1);
      turn(f, transform.SPECS.right);
      // Turned right, the top left corner is the top right one, and the bottom right the bottom left.
      return [JSON.stringify(at(f, f.width - 1, 0)) === JSON.stringify(corner), JSON.stringify(at(f, 0, f.height - 1)) === JSON.stringify(far)];
    """,
    )
    assert result == [True, True]


def test_the_anchors_follow_the_frame(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    result = model_run(
        page,
        """

      const entry = { pivot: [4, 8], hurtbox: [2, 1, 3, 4], hitbox: { shape: "ellipse", box: [0, 0, 4, 2] }, points: { hand: [15, 0] } };
      const across = transform.mapEntry(entry, transform.geometry(16, 8, transform.SPECS.flipX, "grow"));
      const right = transform.mapEntry(entry, transform.geometry(16, 8, transform.SPECS.right, "grow"));
      const free = transform.mapEntry(entry, transform.geometry(16, 8, transform.turnBy(30), "grow"));
      const twice = transform.mapEntry(across, transform.geometry(16, 8, transform.SPECS.flipX, "grow"));
      return { across, right, freeShape: free.hurtbox.shape, freeCorners: free.hurtbox.points.length, twice: JSON.stringify(twice) === JSON.stringify(entry) };
    """,
    )
    assert result["across"] == {
        "pivot": [12, 8],
        "hurtbox": [11, 1, 3, 4],
        "hitbox": {"shape": "ellipse", "box": [12, 0, 4, 2]},
        "points": {"hand": [1, 0]},
    }
    # Turned right, a 16x8 frame is 8x16: (x, y) goes to (8 - y, x).
    assert result["right"] == {
        "pivot": [0, 4],
        "hurtbox": [3, 2, 4, 3],
        "hitbox": {"shape": "ellipse", "box": [6, 0, 2, 4]},
        "points": {"hand": [8, 15]},
    }
    assert result["freeShape"] == "polygon" and result["freeCorners"] == 4
    assert result["twice"] is True


def test_undo_restores_a_turn_and_a_grouped_step_comes_back_on_every_frame(
    workbench, page, tmp_path
):
    open_edit(workbench, page, tmp_path)
    result = model_run(
        page,
        MODEL
        + """
      const a = make(), b = make();
      const startA = state(a), startB = state(b);
      const g = (f) => transform.geometry(f.width, f.height, transform.SPECS.right, "grow");
      history.recordTransform(a, "turn", 7, (f) => transform.transformFrame(f, g(f), false));
      history.recordTransform(b, "turn", 7, (f) => transform.transformFrame(f, g(f), false));
      const turnedA = state(a);
      const undone = history.stepGroup([a, b], 7, -1).moved.length;
      const back = state(a) === startA && state(b) === startB;
      const redone = history.stepGroup([a, b], 7, 1).moved.length;
      return { undone, back, redone, again: state(a) === turnedA, size: [b.width, b.height], steps: a.ops.map((op) => op.type) };
    """,
    )
    assert result == {
        "undone": 2,
        "back": True,
        "redone": 2,
        "again": True,
        "size": [3, 5],
        "steps": ["open", "transform"],
    }


# ---- the tool, its keys and the menus ---------------------------------------------------------


def test_the_tool_flips_and_turns_at_once_and_a_turn_grows_the_set_in_one_step(
    workbench, page, tmp_path
):
    open_edit(workbench, page, tmp_path)
    tool(page, "t", "transform")
    options = page.locator(".edit-options")
    expect(options.get_by_role("button", name="grow canvas")).to_be_visible()
    expect(page.locator(".transform-box")).to_be_visible()

    options.get_by_role("button", name="flip across").click()
    assert where(page, RED) == [(14, 1)]
    assert where(page, GREEN) == [(1, 6)]
    page.keyboard.press("Control+z")
    assert where(page, RED) == [(1, 1)]

    # Turned right, the 16x8 frame is 8x16, and the set grows to 16x16 so its frames stay one size.
    options.get_by_role("button", name="turn right 90°").click()
    size_is(page, 16, 16)
    assert where(page, RED) == [(4 + 6, 1)]
    page.keyboard.press("ArrowRight")
    size_is(page, 16, 16)
    assert where(page, RED) == [(1, 5)]  # the next frame, padded: 4 rows above it
    page.keyboard.press("ArrowLeft")
    size_is(page, 16, 16)

    # One undo takes the turn and the padding off every frame.
    page.keyboard.press("Control+z")
    size_is(page, W, H)
    page.keyboard.press("ArrowRight")
    size_is(page, W, H)


def test_a_free_angle_previews_until_enter_and_esc_drops_it(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path, count=1)
    tool(page, "t", "transform")
    angle = page.locator(".edit-options .transform-angle input")
    angle.fill("30")
    expect(page.locator(".transform-preview")).to_be_visible()
    expect(page.locator(".transform-box")).to_have_attribute(
        "style", re.compile(r"rotate\(30deg\)")
    )
    angle.press("Escape")
    expect(page.locator(".transform-preview")).to_have_count(0)
    size_is(page, W, H)

    angle.fill("30")
    angle.press("Enter")
    expect(page.locator(".transform-preview")).to_have_count(0)
    # The turned box: 16*cos30 + 8*sin30 = 17.9 wide, 16*sin30 + 8*cos30 = 14.9 tall, kept even with the frame.
    size_is(page, 18, 16)
    assert set(shown(page).values()) <= {BLUE, RED, GREEN, (0, 0, 0, 0)}  # nearest: no new colours

    angle.blur()  # ctrl+z in the field is the field's own
    page.keyboard.press("Control+z")
    size_is(page, W, H)


def test_dragging_round_the_box_turns_it_and_shift_takes_15_degree_steps(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path, count=1)
    tool(page, "t", "transform")
    box = page.locator("canvas.pixels").bounding_box()
    cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(cx + 100, cy)
    page.mouse.down()
    page.keyboard.down("Shift")
    page.mouse.move(cx + 100, cy + 95, steps=4)
    page.keyboard.up("Shift")
    page.mouse.up()
    expect(page.locator(".edit-options .transform-angle input")).to_have_value("45")
    page.keyboard.press("Enter")
    expect(page.locator(".transform-preview")).to_have_count(0)
    page.wait_for_function("document.querySelector('canvas.pixels').width > 16")


def test_the_flip_and_turn_keys_work_with_any_tool_in_hand(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path, count=1)
    tool(page, "p", "pencil")
    page.keyboard.press("Shift+H")
    assert where(page, RED) == [(14, 1)]
    page.keyboard.press("Shift+V")
    assert where(page, RED) == [(14, 6)]
    page.keyboard.press("Control+]")
    size_is(page, H, W)  # a set of one frame turns to 8x16
    page.keyboard.press("Control+[")
    size_is(page, W, H)
    assert where(page, RED) == [(14, 6)]
    expect(page.locator(".edit-options .tool-name")).to_have_text("pencil")


def test_the_selection_turns_on_the_paint_layer_and_the_frame_keeps_its_size(
    workbench, page, tmp_path
):
    open_edit(workbench, page, tmp_path, count=1)
    tool(page, "w", "magic wand")
    box = page.locator("canvas.pixels").bounding_box()
    page.mouse.click(
        box["x"] + 1.5 * box["width"] / W, box["y"] + 1.5 * box["height"] / H
    )  # the red pixel
    expect(page.locator(".hud-chip.selected button").first).to_have_text("1 px selected")
    page.keyboard.press("Shift+H")  # about the selection's middle: a single pixel stays where it is
    assert where(page, RED) == [(1, 1)]

    page.keyboard.press("Escape")
    tool(page, "l", "lasso")
    # Select the left half's top rows by hand: a lasso round x 0-4, y 0-3.
    to = lambda x, y: (box["x"] + x * box["width"] / W, box["y"] + y * box["height"] / H)
    page.mouse.move(*to(0.1, 0.1))
    page.mouse.down()
    for x, y in ((4.9, 0.1), (4.9, 3.9), (0.1, 3.9), (0.1, 0.2)):
        page.mouse.move(*to(x, y), steps=3)
    page.mouse.up()
    expect(page.locator(".hud-chip.selected button").first).to_have_text("20 px selected")
    page.keyboard.press(
        "Shift+H"
    )  # across the selection's middle (x 2.5): the red pixel goes to x 3
    size_is(page, W, H)
    assert where(page, RED) == [(3, 1)]
    page.keyboard.press("Control+z")
    assert where(page, RED) == [(1, 1)]


def test_the_frame_menu_turns_by_an_angle_and_every_frame_in_one_step(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    sub = transform_menu(page)
    sub.get_by_role("menuitem", name="turn 180°").click()
    expect(page.get_by_role("menu")).to_have_count(0)
    assert where(page, RED) == [(14, 6)]
    page.keyboard.press("Control+z")

    transform_menu(page).get_by_role("menuitem", name="turn by…").click()
    dialog = page.get_by_role("dialog", name="turn by…")
    expect(dialog).to_be_visible()
    dialog.get_by_role("textbox", name="angle, clockwise").fill("-90")
    dialog.get_by_role("textbox", name="angle, clockwise").press("Enter")
    expect(dialog).to_have_count(0)
    size_is(page, 16, 16)  # turned left to 8x16, the set grown to 16x16
    page.keyboard.press("Control+z")
    size_is(page, W, H)

    transform_menu(page).get_by_role("menuitem", name="on every frame…").click()
    dialog = page.get_by_role("dialog", name="transform every frame")
    dialog.get_by_role("button", name="flip across").click()
    dialog.locator(".dialog-footer").get_by_role("button", name="flip").click()
    assert where(page, RED) == [(14, 1)]
    page.keyboard.press("ArrowRight")
    assert where(page, RED) == [(14, 1)]
    page.keyboard.press("Control+z")  # one step, on every frame
    assert where(page, RED) == [(1, 1)]
    page.keyboard.press("ArrowLeft")
    assert where(page, RED) == [(1, 1)]


def test_the_filmstrip_menu_flips_the_checked_frames(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    tiles = page.locator(".film-tile")
    tiles.nth(1).click(button="right")
    page.get_by_role("menuitem", name="check this frame").click()
    tiles.nth(2).click(button="right")
    page.get_by_role("menuitem", name="check this frame").click()
    tiles.nth(2).click(button="right")
    page.get_by_role("menuitem", name="flip the 2 checked frames").click()
    assert where(page, RED) == [(1, 1)]  # frame 1 is not checked
    page.keyboard.press("ArrowRight")
    assert where(page, RED) == [(14, 1)]
    page.keyboard.press("ArrowRight")
    assert where(page, RED) == [(14, 1)]


def test_a_turned_frame_comes_back_after_a_reload(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path, count=1)
    page.keyboard.press("Control+]")
    size_is(page, H, W)
    expect(page.locator(".keep-note")).to_have_text(re.compile(r"^work kept · "))
    page.reload()
    size_is(page, H, W)
    assert where(page, RED) == [(6, 1)]
    page.keyboard.press("Control+z")
    size_is(page, W, H)
