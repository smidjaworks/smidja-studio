"""Playing the catalog's animations: a character's reel (every animation on one clock), the
line-up (one animation, every character on one floor) and the player either opens. The files are
real gifs, saved by animate from frame sets drawn here, so the page decodes and measures them."""

from __future__ import annotations

import re

from conftest import get_json, post_json, save_animation
from PIL import Image, ImageDraw
from playwright.sync_api import expect

from e2e.catalog.test_catalog_page import open_catalog
from e2e.conftest import import_set, open_assets, page_until


def figure(tall, clear_below=0, width=12):
    """A figure `tall` pixels high standing on `clear_below` clear rows, its arm in another place
    each frame, so the frames differ."""

    def make(n):
        image = Image.new("RGBA", (width, tall + clear_below + 2), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        top = 2
        draw.rectangle([3, top, width - 4, top + tall - 1], fill=(90, 120, 200, 255))
        draw.point((width - 2, top + 2 + n), fill=(240, 170, 120, 255))
        return image

    return make


def animated(workbench, tmp_path, character, kind_id, directions, set_name, make, fps=8, count=4):
    """`character`'s slot of `kind_id` for `directions`, given a gif saved by animate."""
    import_set(workbench, tmp_path, make, count=count, name=set_name, prefix="f")
    post_json(
        workbench.base,
        "/catalog/animations/save",
        {
            "character_id": character,
            "anim_type_id": kind_id,
            "directions": directions,
            "status": "in_progress",
            "source": {"kind": "frameset", "ref": set_name, "project": str(workbench.project)},
        },
    )
    assert post_json(workbench.base, "/build/frames/open", {"name": set_name})[0] == 200
    assert post_json(workbench.base, "/build/pack/save", {"mode": "grid"})[0] == 200
    assert save_animation(workbench.base, fps)[0] == 200


def cast(workbench, tmp_path):
    kinds = {a["name"]: a["id"] for a in get_json(workbench.base, "/catalog.json")["anim_types"]}
    _, template = post_json(
        workbench.base,
        "/catalog/templates/save",
        {"name": "Hero", "anim_type_ids": [kinds["idle"], kinds["walk"], kinds["attack"]]},
    )
    made = {}
    for name, role, directions, height in (
        ("Fox Girl", "player", 2, 40),
        ("Moss Imp", "enemy", 2, None),
        ("Old Tinker", "npc", 2, None),
    ):
        _, c = post_json(
            workbench.base,
            "/catalog/characters/save",
            {
                "name": name,
                "role": role,
                "directions": directions,
                "template_id": template["id"],
                "standing_height": height,
            },
        )
        made[name] = c["id"]
    animated(
        workbench,
        tmp_path,
        made["Fox Girl"],
        kinds["walk"],
        ["left"],
        "fox-walk",
        figure(20, clear_below=4),
    )
    animated(
        workbench,
        tmp_path,
        made["Fox Girl"],
        kinds["idle"],
        ["left", "right"],
        "fox-idle",
        figure(20, clear_below=4),
    )
    animated(
        workbench,
        tmp_path,
        made["Moss Imp"],
        kinds["walk"],
        ["right"],
        "imp-walk",
        figure(12),
        fps=14,
    )
    animated(
        workbench, tmp_path, made["Old Tinker"], kinds["walk"], ["right"], "tinker-walk", figure(18)
    )
    return made, kinds


def open_reel(workbench, page):
    open_catalog(workbench, page, "characters")
    page.locator(".cat-item").filter(has_text="Fox Girl").click()
    page.locator(".cat-views").get_by_role("button", name=re.compile("reel")).click()


def drawn(locator):
    """What a canvas shows, as a data url, to tell one frame from another."""
    return locator.evaluate("c => c.toDataURL()")


def reel_tile(page, name):
    return page.locator(".reel-tiles").get_by_role("button", name=name, exact=True)


def face(page, direction):
    """The reel shows `direction`."""
    side = page.get_by_role("group", name="direction").get_by_role("button", name=direction)
    side.click()
    expect(side).to_have_attribute("aria-pressed", "true")


def test_the_reel_has_a_tile_per_animation_and_stands_the_chosen_one_on_the_stage(
    workbench, page, tmp_path
):
    cast(workbench, tmp_path)
    open_reel(workbench, page)

    # It starts on the idle of the first side with a file, and says how it differs from the set 40 px.
    stage = page.locator(".reel-stage")
    tiles = page.locator(".reel-tile")
    expect(tiles).to_have_count(2)
    expect(reel_tile(page, "idle")).to_have_attribute("aria-pressed", "true")
    expect(stage.locator(".reel-say b")).to_have_text("idle")
    expect(stage.locator(".reel-figure")).to_have_count(1)
    expect(page.locator(".reel-off")).to_have_text("2 off: idle stands 20 px, walk stands 20 px")
    expect(stage.locator(".reel-standing")).to_have_text("40 px")

    # A tile puts its animation on the stage, the idle faint behind it.
    reel_tile(page, "walk").click()
    expect(reel_tile(page, "walk")).to_have_attribute("aria-pressed", "true")
    read = stage.locator(".reel-read")
    expect(read).to_have_text("20 px · 8 fps · 4 frames · 20 px under its set height")
    expect(read).to_have_class(re.compile(r"\bwarn\b"))
    expect(stage.locator(".reel-figure")).to_have_count(2)
    expect(stage.locator(".reel-figure.behind")).to_have_count(1)

    # Attack is required and not made: a dashed tile that offers to assign one.
    empty = page.locator(".reel-empty")
    expect(empty).to_have_count(1)
    expect(empty).to_contain_text("attack")
    expect(empty).to_contain_text("not made")
    expect(empty.get_by_role("button", name="assign a sheet…")).to_be_visible()

    # Both figures stand on the floor: their four clear rows go under the line.
    page.get_by_role("group", name="zoom").get_by_role("button", name="2×").click()

    def under_the_floor():
        floor = stage.locator(".anim-floor").evaluate("f => f.getBoundingClientRect().bottom")
        feet = stage.locator("canvas").evaluate_all(
            "cs => cs.map(c => c.getBoundingClientRect().bottom)"
        )
        return [round(b - floor) for b in feet]

    # Drawn again at 2x once the zoom has been taken.
    page_until(page, lambda: under_the_floor() == [8, 8], 5)

    # Paused, a step moves the tiles and the stage on by a frame.
    bar = page.get_by_role("toolbar", name="playback")
    bar.get_by_role("button", name="pause").click()
    playing = [
        reel_tile(page, "walk").locator("canvas"),
        reel_tile(page, "idle").locator("canvas"),
        page.get_by_role("button", name="Fox Girl walk left", exact=True).locator("canvas").last,
    ]
    before = [drawn(one) for one in playing]
    bar.get_by_role("button", name="a frame on").click()
    page_until(
        page, lambda: all(drawn(one) != was for one, was in zip(playing, before, strict=True)), 5
    )


def test_the_reel_shows_a_side_at_a_time_and_mirrors_a_missing_one(workbench, page, tmp_path):
    cast(workbench, tmp_path)
    open_reel(workbench, page)
    face(page, "right")

    # The walk has no file on the right: the left one is shown mirrored, and says so.
    mirrored = page.locator(".reel-tile.mirrored")
    expect(mirrored).to_have_count(1)
    expect(mirrored).to_have_attribute("title", "left, mirrored")
    reel_tile(page, "walk").click()
    expect(page.locator(".reel-read")).to_contain_text("left, mirrored")

    # Without mirroring it is an empty tile, and the stage falls back to the idle.
    page.get_by_text("mirror a missing side").click()
    expect(mirrored).to_have_count(0)
    expect(page.locator(".reel-empty")).to_have_count(2)
    expect(page.locator(".reel-say b")).to_have_text("idle")


def test_the_stage_scrolls_inside_its_own_box_when_the_zoom_is_too_big(workbench, page, tmp_path):
    made, kinds = cast(workbench, tmp_path)
    animated(
        workbench,
        tmp_path,
        made["Fox Girl"],
        kinds["attack"],
        ["left"],
        "fox-big",
        figure(300, width=400),
    )
    open_reel(workbench, page)
    reel_tile(page, "attack").click()
    scroll = page.locator(".reel-scroll")
    overflows = "e => e.scrollWidth > e.clientWidth || e.scrollHeight > e.clientHeight"
    page.get_by_role("group", name="zoom").get_by_role("button", name="fit").click()
    page_until(page, lambda: not scroll.evaluate(overflows), 5)

    page.get_by_role("group", name="zoom").get_by_role("button", name="4×").click()
    page_until(page, lambda: scroll.evaluate(overflows), 5)
    assert page.evaluate(
        "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
    )
    # The tiles keep their place beside the stage.
    expect(reel_tile(page, "attack")).to_be_visible()


def test_the_stage_opens_the_player_which_steps_frame_by_frame_and_goes_to_the_slot(
    workbench, page, tmp_path
):
    cast(workbench, tmp_path)
    open_reel(workbench, page)

    reel_tile(page, "walk").click()
    page.get_by_role("button", name="Fox Girl walk left", exact=True).click()
    player = page.get_by_role("dialog", name="Fox Girl · walk · left: player")
    expect(player).to_be_visible()
    frames = player.get_by_role("listbox", name="frames").get_by_role("option")
    expect(frames).to_have_count(4)
    expect(player).to_contain_text("4, at 8 fps")
    expect(player).to_contain_text("stands")

    page.keyboard.press("Home")
    expect(frames.nth(0)).to_have_attribute("aria-selected", "true")
    page.keyboard.press("ArrowRight")
    expect(frames.nth(1)).to_have_attribute("aria-selected", "true")
    frames.nth(3).click()
    expect(frames.nth(3)).to_have_attribute("aria-selected", "true")

    # The character's other animations are a click away; right has no walk of its own.
    expect(
        player.get_by_role("group", name="direction").get_by_role("button", name="right")
    ).to_be_disabled()
    player.get_by_role("radio", name="idle").click()
    expect(page.get_by_role("dialog", name="Fox Girl · idle · left: player")).to_be_visible()

    # Its sheet names an animation, so it can be the base of a scene.
    idle = page.get_by_role("dialog", name="Fox Girl · idle · left: player")
    expect(idle.get_by_role("button", name="open in the scene →")).to_be_enabled()
    page.get_by_role("button", name="open the slot").click()
    expect(page.get_by_role("dialog", name="Fox Girl idle")).to_be_visible()


def test_open_in_scene_lands_on_compose_with_the_animation_as_the_base(workbench, page, tmp_path):
    made, kinds = cast(workbench, tmp_path)
    # fox-walk's sheet gets a second animation, and the walk on the left plays it.
    assert post_json(workbench.base, "/build/frames/open", {"name": "fox-walk"})[0] == 200
    status, stored = post_json(
        workbench.base,
        "/build/animate/save",
        {"name": "wave", "knobs": {"fps": 6, "frames": [0, 1]}},
    )
    assert status == 200, stored
    slot = next(
        a
        for a in get_json(workbench.base, "/catalog.json")["animations"]
        if a["character_id"] == made["Fox Girl"] and a["anim_type_id"] == kinds["walk"]
    )
    post_json(
        workbench.base,
        "/catalog/animations/save",
        {
            "character_id": made["Fox Girl"],
            "anim_type_id": kinds["walk"],
            "directions": ["left"],
            "anim_name": "wave",
        },
    )
    # The walk on the right is only an animation file: no sheet animation for a scene to ride.
    post_json(
        workbench.base,
        "/catalog/animations/save",
        {
            "character_id": made["Fox Girl"],
            "anim_type_id": kinds["walk"],
            "directions": ["right"],
            "anim_ref": slot["anim_ref"],
            "sheet_ref": "",
        },
    )
    # Another set is the open one.
    assert post_json(workbench.base, "/build/frames/open", {"name": "tinker-walk"})[0] == 200
    open_reel(workbench, page)

    # The menu of a tile that is only a file greys what needs a sheet, and says why.
    face(page, "right")
    reel_tile(page, "walk").click(button="right")
    menu = page.get_by_role("menu", name="Fox Girl walk right")
    scene = menu.get_by_role("menuitem", name="open in the scene →")
    expect(scene).to_be_disabled()
    expect(menu).to_contain_text("only an animation file")
    page.keyboard.press("Escape")
    expect(menu).to_have_count(0)

    # The stage's menu is the same one, by a right-click or its ⋯.
    face(page, "left")
    reel_tile(page, "walk").click()
    page.get_by_role("button", name="Fox Girl walk left", exact=True).click(button="right")
    menu = page.get_by_role("menu", name="Fox Girl walk left")
    expect(menu.get_by_role("menuitem", name="open in the scene →")).to_be_visible()
    page.keyboard.press("Escape")
    expect(menu).to_have_count(0)
    page.get_by_role("button", name="more for Fox Girl walk left").click()
    menu.get_by_role("menuitem", name="open in the scene →").click()
    base = page.get_by_role("combobox", name=re.compile(r"^on .*fox-walk.* ›"))
    expect(base).to_contain_text("wave")
    expect(page.locator(".layer-row.base")).to_contain_text("› wave · 2")
    state = get_json(workbench.base, "/build/compose/state.json")
    assert state["base"]["animation"] == "wave" and "fox-walk" in state["sheet"]


def test_edit_its_frames_opens_the_slots_set_in_edit(workbench, page, tmp_path):
    cast(workbench, tmp_path)
    open_reel(workbench, page)
    reel_tile(page, "walk").click()
    page.get_by_role("button", name="edit its frames").click()
    expect(page).to_have_url(re.compile(r"/edit"))
    page_until(
        page, lambda: get_json(workbench.base, "/build/state.json")["active"] == "fox-walk", 5
    )


def test_the_line_up_stands_every_character_on_one_floor_and_checks_heights_and_pace(
    workbench, page, tmp_path
):
    made, _ = cast(workbench, tmp_path)
    open_catalog(workbench, page, "line-up")

    actors = page.locator(".anim-actor:not(.none)")
    expect(actors).to_have_count(3)
    expect(actors.locator("canvas")).to_have_count(3)
    # By height, tallest first: Fox Girl 20 px, Old Tinker 18, Moss Imp 12.
    names = page.locator(".anim-names .lineup-name")
    expect(names).to_have_text(["Fox Girl", "Old Tinker", "Moss Imp"])
    table = page.get_by_role("table", name="heights and pace")
    # The one table (DataTable): the character is its first cell, what is off a warn span.
    rows = table.locator("tbody tr.dt-row")
    expect(rows.locator("td.dt-col-character b")).to_have_text(
        ["Fox Girl", "Old Tinker", "Moss Imp"]
    )
    # Fox Girl faces left only: shown mirrored; she measures 20 px, set to stand 40.
    fox = rows.filter(has_text="Fox Girl")
    expect(fox).to_contain_text("left, mirrored")
    expect(fox.locator("td.dt-col-stands")).to_have_text("20 px")
    expect(fox.locator(".off")).to_have_text(["40 px"])
    # Moss Imp plays faster than the middle pace; Old Tinker has no height set.
    expect(rows.filter(has_text="Moss Imp").locator(".off")).to_have_text(["14"])
    expect(rows.filter(has_text="Old Tinker")).to_contain_text("not set")
    expect(page.locator(".lineup-off")).to_have_text("2 off")
    # The set height's line over Fox Girl, and the bracket to it from her top.
    expect(page.locator(".lineup-set")).to_have_count(1)
    expect(page.locator(".lineup-delta")).to_have_text("−20")

    page.get_by_role("group", name="order").get_by_role("button", name="by role").click()
    expect(names).to_have_text(["Fox Girl", "Old Tinker", "Moss Imp"])  # player, npc, enemy
    page.get_by_role("group", name="order").get_by_role("button", name="by name").click()
    expect(names).to_have_text(["Fox Girl", "Moss Imp", "Old Tinker"])
    page.get_by_role("group", name="order").get_by_role("button", name="by height").click()

    # Feet on one line: Fox Girl's file has four clear rows under her, drawn at 2x under the floor.
    page.get_by_role("group", name="zoom").get_by_role("button", name="2×").click()

    def on_one_line():
        bottoms = actors.locator("canvas").evaluate_all(
            "cs => cs.map(c => c.getBoundingClientRect().bottom)"
        )
        return round(bottoms[0] - bottoms[1]) == 8 and round(bottoms[2] - bottoms[1]) == 0

    page_until(page, on_one_line, 5)

    page.get_by_role("group", name="size").get_by_role("button", name="same height").click()
    expect(page.locator(".anim-ruler")).to_have_count(0)
    # Every one scaled to stand as tall as the tallest (Fox Girl, 20 px at 2x).
    page.wait_for_function("""() => {
      const stands = [...document.querySelectorAll('.anim-actor canvas')].map(c => c.getBoundingClientRect().height);
      return stands.length === 3 && Math.round(stands[2]) === Math.round(14 * 40 / 12);
    }""")

    actors.nth(2).click()
    expect(page.get_by_role("dialog", name="Moss Imp · walk · right: player")).to_be_visible()
    page.keyboard.press("Escape")

    # Set from file: Fox Girl's standing height becomes what her file measures.
    page.get_by_role("button", name="set Fox Girl's standing height from the file").click()
    expect(page.locator(".lineup-off")).to_have_text("1 off")
    expect(page.locator(".lineup-delta")).to_have_count(0)
    fox_now = next(
        c
        for c in get_json(workbench.base, "/catalog.json")["characters"]
        if c["id"] == made["Fox Girl"]
    )
    assert fox_now["standing_height"] == 20


def test_every_animation_is_a_floor_per_anim_type_with_the_missing_ones_dashed(
    workbench, page, tmp_path
):
    cast(workbench, tmp_path)
    open_catalog(workbench, page, "line-up")
    page.get_by_role("group", name="view").get_by_role("button", name="every animation").click()
    expect(page.get_by_role("group", name="animation")).to_have_count(0)

    grid = page.get_by_role("table", name="every animation")
    # The template's three anim types, a floor each; columns tallest first.
    expect(grid.get_by_role("rowheader")).to_contain_text(["idle", "walk", "attack"])
    expect(grid.get_by_role("columnheader")).to_contain_text(
        ["", "Fox Girl", "Old Tinker", "Moss Imp"]
    )
    expect(grid.get_by_role("columnheader").nth(1)).to_contain_text("player · set 40 px")
    walk = grid.get_by_role("row", name="walk")
    expect(walk).to_contain_text("3 of 3")
    expect(walk.locator("canvas")).to_have_count(3)
    expect(walk.locator(".lineup-say.off")).to_have_text(["20 px · 8", "12 px · 14"])
    attack = grid.get_by_role("row", name="attack")
    expect(attack).to_contain_text("0 of 3")
    expect(attack.locator(".lineup-ghost")).to_have_text(["required"] * 3)
    idle = grid.get_by_role("row", name="idle")
    expect(idle).to_contain_text("1 of 3")
    expect(page.locator(".lineup-off")).to_have_text("3 off")

    # The view is remembered.
    page.reload()
    expect(page.get_by_role("table", name="every animation")).to_be_visible()

    page.get_by_role("button", name="Moss Imp idle: open the slot").click()
    expect(page.get_by_role("dialog", name="Moss Imp idle")).to_be_visible()


def _its_animations(page):
    """The sides tab opens on the portrait's sides; its animations are the other half."""
    page.get_by_role("group", name="the sides of").get_by_role(
        "button", name="its animations"
    ).click()


def test_the_sides_lay_a_character_out_as_the_game_is_seen(workbench, page, tmp_path):
    made, kinds = cast(workbench, tmp_path)
    _, knight = post_json(
        workbench.base,
        "/catalog/characters/save",
        {"name": "Moss Knight", "role": "enemy", "directions": 8, "template_id": None},
    )
    post_json(
        workbench.base,
        "/catalog/requirements/set",
        {"character_id": knight["id"], "anim_type_id": kinds["idle"], "mode": "add"},
    )
    animated(
        workbench,
        tmp_path,
        knight["id"],
        kinds["idle"],
        ["right", "down"],
        "knight-idle",
        figure(16),
    )

    # Game › about says how the game is seen; nothing is set at first.
    open_assets(page, workbench)
    page.locator(".place-game").click()
    page.get_by_role("tab", name="about").click()
    view = page.get_by_role("group", name="view")
    expect(view.get_by_role("button", name="not set")).to_have_attribute("aria-pressed", "true")
    view.get_by_role("button", name="isometric").click()
    expect(page.locator(".field-saved")).to_be_visible()
    assert get_json(workbench.base, "/catalog.json")["game"] == {"view": "isometric"}

    # An isometric game's 8-direction character stands round a diamond.
    open_catalog(workbench, page, "characters")
    page.locator(".cat-item").filter(has_text="Moss Knight").click()
    page.locator(".cat-views").get_by_role("button", name=re.compile("sides")).click()
    _its_animations(page)
    expect(page.locator(".sides-compass.diamond")).to_be_visible()
    cells = page.locator(".sides-cell")
    expect(cells).to_have_count(8)
    expect(page.get_by_role("group", name="right", exact=True).locator("canvas")).to_have_count(1)
    left = page.get_by_role("group", name="left", exact=True)
    expect(left).to_have_class(re.compile(r"\bmirrored\b"))
    expect(left.locator(".sides-read")).to_have_text("right, mirrored")
    # up, the two up diagonals, and down left (down right has no file to mirror) are missing.
    expect(page.locator(".sides-missing")).to_have_text("5 sides missing")
    expect(
        page.get_by_role("group", name="up", exact=True).get_by_role(
            "button", name="assign a sheet…"
        )
    ).to_be_visible()

    # Mirroring off, left is missing too.
    page.get_by_text("mirror a missing side").click()
    expect(page.locator(".sides-missing")).to_have_text("6 sides missing")

    # A click on a side opens the player on it.
    page.get_by_role("group", name="down", exact=True).locator(".sides-sprite").click()
    expect(
        page.get_by_role("dialog", name=re.compile(r"^Moss Knight · idle · down"))
    ).to_be_visible()
    page.keyboard.press("Escape")

    # The details offer only the direction counts an isometric game has (and the knight's own).
    page.locator(".cat-views").get_by_role("button", name="details").click()
    counts = page.get_by_role("group", name="directions").get_by_role("button")
    expect(counts).to_have_text(["1", "4", "8"])

    # A 2-direction character is a side view whatever the game: one floor, left and right.
    page.locator(".cat-item").filter(has_text="Fox Girl").click()
    page.locator(".cat-views").get_by_role("button", name=re.compile("sides")).click()
    _its_animations(page)
    expect(page.locator(".sides-floor")).to_be_visible()
    expect(page.locator(".sides-cell")).to_have_count(2)
