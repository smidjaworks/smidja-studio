"""Playing the catalog's animations: a character's reel (every animation on one clock), the
line-up (one animation, every character on one floor) and the player either opens. The files are
real gifs, saved by animate from frame sets drawn here, so the page decodes and measures them."""

from __future__ import annotations

import re

from conftest import get_json, post_json, save_animation
from PIL import Image, ImageDraw
from playwright.sync_api import expect

from e2e.catalog.test_catalog_page import open_catalog
from e2e.conftest import import_set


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
    open_catalog(workbench, page, "Characters")
    page.locator(".cat-item").filter(has_text="Fox Girl").click()
    page.locator(".cat-views").get_by_role("button", name=re.compile("reel")).click()


def drawn(locator):
    """What a canvas shows, as a data url, to tell one frame from another."""
    return locator.evaluate("c => c.toDataURL()")


def test_the_reel_plays_every_animation_mirrors_a_missing_side_and_steps_together(
    workbench, page, tmp_path
):
    cast(workbench, tmp_path)
    open_reel(workbench, page)

    tiles = page.locator(".anim-tile:not(.empty)")
    # idle left and right, walk left, and walk right shown as left mirrored
    expect(tiles).to_have_count(4)
    expect(tiles.locator("canvas")).to_have_count(4)
    expect(page.get_by_role("button", name="Fox Girl walk right")).to_contain_text("left, mirrored")
    expect(page.get_by_role("button", name="Fox Girl walk left")).to_contain_text("4 f · 8 fps")
    expect(page.locator(".anim-tile.empty")).to_have_count(2)  # attack, both sides

    page.get_by_text("mirror a missing side").click()
    expect(page.locator(".anim-tile.empty")).to_have_count(3)

    # Paused, a step moves every tile on by a frame.
    bar = page.get_by_role("toolbar", name="playback")
    bar.get_by_role("button", name="pause").click()
    walk = page.get_by_role("button", name="Fox Girl walk left").locator("canvas")
    idle = page.get_by_role("button", name="Fox Girl idle left").locator("canvas")
    before = (drawn(walk), drawn(idle))
    bar.get_by_role("button", name="a frame on").click()
    page.wait_for_timeout(100)
    assert drawn(walk) != before[0] and drawn(idle) != before[1]


def test_a_tile_opens_the_player_which_steps_frame_by_frame_and_goes_to_the_slot(
    workbench, page, tmp_path
):
    cast(workbench, tmp_path)
    open_reel(workbench, page)

    page.get_by_role("button", name="Fox Girl walk left").click()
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

    page.get_by_role("button", name="open the slot").click()
    expect(page.get_by_role("dialog", name="Fox Girl idle")).to_be_visible()


def test_the_line_up_stands_every_character_on_one_floor_and_says_what_is_off(
    workbench, page, tmp_path
):
    cast(workbench, tmp_path)
    open_catalog(workbench, page, "Line-up")

    actors = page.locator(".anim-actor:not(.none)")
    expect(actors).to_have_count(3)
    expect(actors.locator("canvas")).to_have_count(3)
    names = page.locator(".anim-name")
    # Fox Girl faces left only: shown mirrored. Moss Imp plays faster than the rest.
    expect(names.filter(has_text="Fox Girl")).to_contain_text("left, mirrored")
    expect(names.filter(has_text="Fox Girl")).to_contain_text("set to stand 40 px")
    expect(names.filter(has_text="Fox Girl")).to_contain_text("20 px")
    expect(names.filter(has_text="Moss Imp")).to_contain_text("faster than most (8 fps)")
    expect(names.filter(has_text="Old Tinker")).to_contain_text("no standing height set")

    # Feet on one line: Fox Girl's file has four clear rows under her, drawn at 2x under the floor.
    page.get_by_role("group", name="zoom").get_by_role("button", name="2×").click()
    page.wait_for_timeout(200)
    bottoms = actors.locator("canvas").evaluate_all(
        "cs => cs.map(c => c.getBoundingClientRect().bottom)"
    )
    assert round(bottoms[0] - bottoms[2]) == 8 and round(bottoms[1] - bottoms[2]) == 0

    page.get_by_role("group", name="size").get_by_role("button", name="same height").click()
    expect(page.locator(".anim-ruler")).to_have_count(0)
    # Every one scaled to stand as tall as the tallest (Fox Girl, 20 px at 2x).
    page.wait_for_function("""() => {
      const stands = [...document.querySelectorAll('.anim-actor canvas')].map(c => c.getBoundingClientRect().height);
      return stands.length === 3 && Math.round(stands[1]) === Math.round(14 * 40 / 12);
    }""")

    actors.nth(1).click()
    expect(page.get_by_role("dialog", name="Moss Imp · walk · right: player")).to_be_visible()
