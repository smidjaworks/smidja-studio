"""The levels place in the real page: a level made from the rail, opened, given a sprite from a
slot with a sheet and a marker, and both kept; things added with a right click where it was pressed."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from playwright.sync_api import expect

from e2e.catalog.test_catalog_sheets import built
from e2e.conftest import eventually, page_until


def saved_level(workbench, area_id):
    return get_json(workbench.base, f"/levels/level.json?area={area_id}")["level"]


def add(page, what):
    """Adds through the list's + add, at the camera's centre."""
    page.locator(".lv-list-foot").get_by_role("button", name="+ add").click()
    page.get_by_role("menuitem", name=what).click()


def test_a_level_is_made_opened_and_given_a_sprite_and_a_marker(workbench, page):
    built(workbench)
    page.goto(workbench.base + "/#/levels")
    expect(page.get_by_text("no levels yet")).to_be_visible()

    page.get_by_role("button", name="make a level").click()
    dialog = page.get_by_role("dialog", name="new level")
    dialog.get_by_role("textbox", name="name").fill("Whispering Woods 1-1")
    dialog.get_by_role("button", name="make the level").click()
    expect(page.locator(".lv-title")).to_have_text("Whispering Woods 1-1")
    area_id = get_json(workbench.base, "/catalog.json")["areas"][0]["id"]
    # The preset made the area's backgrounds, listed as its layers.
    expect(page.locator(".lv-tree .lv-row")).not_to_have_count(0)

    add(page, "character or NPC…")
    page.locator(".lv-slot").filter(has_text="Moss Imp").click()
    expect(page.locator(".lv-sprite")).to_have_count(1)
    expect(page.locator(".lv-sprite > span")).to_have_count(1)  # drawn from the sheet, not a box
    add(page, "marker")
    expect(page.locator(".lv-marker")).to_have_text("spawn")
    expect(page.locator(".lv-saved")).to_have_text("saved")

    level = saved_level(workbench, area_id)
    assert [m["name"] for m in level["markers"]] == ["spawn"]
    assert level["sprites"][0]["slot"]["owner"] == "Moss Imp"

    # Dragging the sprite moves it, and the move is kept.
    sprite = page.locator(".lv-sprite")
    box = sprite.bounding_box()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] / 2 + 80, box["y"] + box["height"] / 2, steps=5)
    page.mouse.up()
    expect(page.locator(".lv-saved")).to_have_text("saved")
    assert saved_level(workbench, area_id)["sprites"][0]["x"] > level["sprites"][0]["x"]

    page.locator(".lv-head").get_by_role("button", name="levels").click()
    card = page.locator(".lv-card")
    expect(card).to_contain_text("Moss Imp")

    # Its ⋯ menu removes it, asking first with what goes along; Enter answers.
    card.get_by_role("button", name="more for Whispering Woods 1-1").click()
    page.get_by_role("menuitem", name="remove…").click()
    question = page.get_by_role("alertdialog", name="remove Whispering Woods 1-1?")
    counts = question.get_by_role("table", name="what goes with it")
    expect(counts.get_by_role("row").filter(has_text="placed sprites")).to_contain_text("1")
    expect(counts.get_by_role("row").filter(has_text="markers")).to_contain_text("1")
    expect(question.get_by_role("button", name="remove Whispering Woods 1-1")).to_be_focused()
    page.keyboard.press("Enter")
    expect(question).to_have_count(0)
    expect(page.get_by_text("no levels yet")).to_be_visible()
    assert get_json(workbench.base, "/catalog.json")["areas"] == []


def test_a_tile_layer_is_painted_from_the_areas_tileset_filled_and_undone(workbench, page):
    built(workbench)
    sheet = next(
        e for e in get_json(workbench.base, "/library.json")["entries"] if e["kind"] == "sheet"
    )
    _, made = post_json(
        workbench.base, "/levels/new", {"name": "Moss Cave", "w": 640, "h": 320, "tile": 32}
    )
    area_id = made["area_id"]
    post_json(
        workbench.base,
        "/catalog/backgrounds/save",
        {
            "area_id": area_id,
            "name": "cave tiles",
            "type": "tileset",
            "source": {"kind": "library", "ref": sheet["id"]},
        },
    )
    page.goto(workbench.base + f"/#/levels?level={area_id}")

    add(page, "tile layer")
    palette = page.get_by_role("grid", name="tileset")
    expect(palette).to_be_visible()
    box = palette.bounding_box()
    page.mouse.click(box["x"] + 3, box["y"] + 3)
    expect(page.locator(".lv-pal-pick")).to_have_count(1)

    # A brush stroke across the level paints a row of cells, kept once let go.
    stage = page.locator(".lv-stage").bounding_box()
    y = stage["y"] + stage["height"] * 0.8
    page.mouse.move(stage["x"] + 10, y)
    page.mouse.down()
    page.mouse.move(stage["x"] + stage["width"] * 0.5, y, steps=8)
    page.mouse.up()
    expect(page.locator(".lv-saved")).to_have_text("saved")
    eventually(lambda: saved_level(workbench, area_id)["tiles"])
    eventually(lambda: len(saved_level(workbench, area_id)["tiles"][0]["cells"]) >= 5)
    painted = saved_level(workbench, area_id)["tiles"][0]
    assert painted["name"] == "ground" and painted["collision"] == "solid"
    assert len(painted["cells"]) >= 5 and len({c[1] for c in painted["cells"]}) == 1

    # Fill takes the rest of the empty level; ctrl+z gives the row back.
    page.get_by_role("group", name="paint tool").get_by_role("button", name="fill").click()
    page.mouse.click(stage["x"] + 10, stage["y"] + 10)
    eventually(lambda: len(saved_level(workbench, area_id)["tiles"][0]["cells"]) == 20 * 10)
    page.keyboard.press("Control+z")
    expect(page.locator(".lv-saved")).to_have_text("saved")
    eventually(
        lambda: len(saved_level(workbench, area_id)["tiles"][0]["cells"]) == len(painted["cells"])
    )


def test_a_level_is_exported_into_a_godot_game_and_its_live_link_turned_on(
    workbench, page, tmp_path
):
    built(workbench)
    game = tmp_path / "fox-quest"
    game.mkdir()
    (game / "project.godot").write_text("config_version=5\n", encoding="utf-8")
    _, made = post_json(workbench.base, "/levels/new", {"name": "Moss Cave"})
    area_id = made["area_id"]
    post_json(
        workbench.base,
        "/levels/save",
        {"area_id": area_id, "markers": [{"name": "spawn", "x": 32, "y": 288}]},
    )
    page.goto(workbench.base + f"/#/levels?level={area_id}")

    page.get_by_role("button", name="export…").click()
    dialog = page.get_by_role("dialog", name="export level")
    expect(dialog.get_by_text("needs the game's folder")).to_be_visible()
    dialog.get_by_title("type or paste a path").fill(str(game))
    dialog.get_by_role("button", name=re.compile("^what will be written")).click()
    rows = dialog.get_by_role("table", name="files to write").locator("tbody tr")
    expect(rows.first).to_contain_text("levels/moss_cave/moss_cave.tscn")
    expect(rows.first).to_contain_text("new")
    dialog.get_by_role("button", name="export 1 file").click()
    expect(dialog).to_be_hidden()
    assert 'name="Spawn" type="Marker2D"' in (game / "levels/moss_cave/moss_cave.tscn").read_text(
        encoding="utf-8"
    )

    # The live link writes each save straight into the game.
    page.get_by_role("button", name="export to Godot…").click()
    dialog.get_by_text("write every save into the game").click()
    expect(page.locator(".lv-head").get_by_role("button", name="live · Godot")).to_be_visible()
    dialog.get_by_role("button", name="cancel").click()
    add(page, "marker")
    expect(page.locator(".lv-saved")).to_have_text("saved")
    scene = game / "levels/moss_cave/moss_cave.tscn"
    eventually(lambda: 'name="Exit" type="Marker2D"' in scene.read_text(encoding="utf-8"))


def test_a_level_is_exported_as_a_tiled_map_into_any_folder_and_keeps_its_engine(
    workbench, page, tmp_path
):
    built(workbench)
    folder = tmp_path / "moss-runner"
    folder.mkdir()
    _, made = post_json(workbench.base, "/levels/new", {"name": "Moss Cave"})
    area_id = made["area_id"]
    page.goto(workbench.base + f"/#/levels?level={area_id}")

    page.get_by_role("button", name="export…").click()
    dialog = page.get_by_role("dialog", name="export level")
    # A form of rows (approved 2026-12-19, L2): engine, game folder, live link; the engine's hint
    # says what the chosen one writes.
    engines = dialog.get_by_role("radiogroup", name="engine")
    expect(dialog.locator(".dialog-header > span")).to_have_text("export level")
    expect(dialog.locator(".form-rows > .set-row .set-row-name")).to_have_text(
        ["engine", "game folder", "live link"]
    )
    engines.get_by_role("radio", name="Tiled").click()
    expect(dialog.get_by_text("a .tmx map, which most engines import")).to_be_visible()
    dialog.get_by_title("type or paste a path").fill(str(folder))
    dialog.get_by_role("button", name=re.compile("^what will be written")).click()
    rows = dialog.get_by_role("table", name="files to write").locator("tbody tr")
    expect(rows.first).to_contain_text("levels/moss_cave/moss_cave.tmx")
    dialog.get_by_role("button", name="export 1 file").click()
    expect(dialog).to_be_hidden()
    assert "<map " in (folder / "levels/moss_cave/moss_cave.tmx").read_text(encoding="utf-8")
    expect(page.locator(".lv-head").get_by_role("button", name="export to Tiled…")).to_be_visible()
    assert saved_level(workbench, area_id)["export"]["engine"] == "tiled"


def test_play_mode_drops_the_character_on_solid_tiles_runs_it_and_says_what_it_found(
    workbench, page
):
    built(workbench)
    _, made = post_json(
        workbench.base, "/levels/new", {"name": "Moss Cave", "w": 960, "h": 320, "tile": 32}
    )
    area_id = made["area_id"]
    post_json(
        workbench.base,
        "/levels/save",
        {
            "area_id": area_id,
            "markers": [{"name": "spawn", "x": 100, "y": 64}],
            "tiles": [
                {
                    "name": "ground",
                    "collision": "solid",
                    "cells": [[x, 8, 0, 0] for x in range(30)],
                    "solid": [[0, 0]],
                }
            ],
        },
    )
    page.goto(workbench.base + f"/#/levels?level={area_id}")
    page.get_by_role("group", name="mode").get_by_role("button", name="play").click()
    status = page.locator(".lv-inspect [role=status]")
    # It falls from the spawn onto the solid row, 8 tiles down.
    expect(status).to_have_text("idle · 100, 256")
    expect(page.locator(".lv-finding").filter(has_text="no run")).to_be_visible()

    # A switch just clicked keeps the game's keys.
    page.get_by_text("boxes").click()
    expect(page.locator(".lv-box")).to_have_count(1)

    def x() -> int:
        return int(status.inner_text().split("·")[1].split(",")[0])

    # Held until it has run past 140 (the page's own timer runs it on meanwhile).
    page.keyboard.down("ArrowRight")
    page_until(page, lambda: x() > 140, 5)
    page.keyboard.up("ArrowRight")
    expect(status).to_contain_text(", 256")

    # Slow, switched on while playing, leaves it where it ran to.
    page.get_by_text("slow ×0.25").click()
    expect(page.get_by_role("checkbox", name="slow ×0.25")).to_be_checked()
    page.wait_for_timeout(300)
    assert x() > 140

    page.keyboard.press("Escape")
    expect(
        page.get_by_role("group", name="mode").get_by_role("button", name="edit")
    ).to_have_attribute("aria-pressed", "true")
    # Playing changed nothing.
    assert (
        get_json(workbench.base, f"/levels/level.json?area={area_id}")["level"]["markers"][0]["x"]
        == 100
    )


def test_budget_mode_weighs_what_the_level_loads_and_keeps_its_budget(workbench, page):
    goblin, _ = built(workbench)
    slot = next(
        a
        for a in get_json(workbench.base, "/catalog.json")["animations"]
        if a["character_id"] == goblin and a["sheet_ref"]
    )
    _, made = post_json(workbench.base, "/levels/new", {"name": "Moss Cave"})
    area_id = made["area_id"]
    post_json(
        workbench.base,
        "/levels/save",
        {"area_id": area_id, "sprites": [{"animation_id": slot["id"], "x": 100, "y": 300}]},
    )
    page.goto(workbench.base + f"/#/levels?level={area_id}")
    page.get_by_role("group", name="mode").get_by_role("button", name="budget").click()

    expect(page.locator(".lv-budget-total")).to_contain_text("of a 32 MB budget")
    expect(page.locator(".lv-budget-total .chip")).to_contain_text("fits")
    expect(page.get_by_role("table", name="biggest costs").locator("tbody tr")).to_have_count(1)
    field = page.locator(".lv-inspect").get_by_label("budget", exact=True)
    field.fill("8")
    expect(page.locator(".lv-budget-total")).to_contain_text("of a 8 MB budget")
    expect(page.locator(".lv-saved")).to_have_text("saved")
    eventually(lambda: saved_level(workbench, area_id)["budget_mb"] == 8)


def test_a_picture_is_split_into_layers_placed_on_the_level_and_a_seam_mended(workbench, page):
    import io
    import json

    from catalog.test_level_layers import LAYERED, LayersComfyClient
    from conftest import render
    from PIL import Image

    class Gradient(LayersComfyClient):
        """Its first layer runs black to white across, so its edges do not meet."""

        def fetch_image(self, filename, subfolder, type):
            if filename != "layer_0.png":
                return super().fetch_image(filename, subfolder, type)
            img = Image.new("RGB", (64, 32))
            img.putdata([(x * 4, x * 4, x * 4) for _ in range(32) for x in range(64)])
            out = io.BytesIO()
            img.save(out, "PNG")
            return out.getvalue()

    workbench.fakes.comfy = Gradient
    (workbench.home.parent / "workflows" / "qwen-layered.json").write_text(
        json.dumps(LAYERED), encoding="utf-8"
    )
    render(workbench, count=1)
    _, made = post_json(workbench.base, "/levels/new", {"name": "Moss Cave"})
    area_id = made["area_id"]
    post_json(
        workbench.base,
        "/catalog/backgrounds/save",
        {"area_id": area_id, "name": "far hills", "type": "parallax"},
    )
    page.goto(workbench.base + f"/#/levels?level={area_id}")

    page.locator(".lv-list-foot").get_by_role("button", name="more for the layers").click()
    page.get_by_role("menuitem", name="split a picture into layers…").click()
    dialog = page.get_by_role("dialog", name="split a picture into layers")
    dialog.locator(".ptile-pick").first.click()
    dialog.get_by_role("button", name="use this picture").click()
    expect(dialog.get_by_label("pipeline")).to_contain_text("qwen-layered.json")
    dialog.get_by_role("button", name="split", exact=True).click()
    # Back to front: the first onto far hills, the second onto a new layer, the empty third left out.
    expect(dialog.get_by_role("list", name="split layers").locator("li")).to_have_count(3)
    dialog.get_by_role("button", name="place 2 layers").click()
    expect(dialog).to_be_hidden()
    backgrounds = {
        b["name"]: b
        for b in get_json(workbench.base, "/catalog.json")["backgrounds"]
        if b["area_id"] == area_id
    }
    assert set(backgrounds) == {"far hills", "split layer 2"}
    assert all(b["source"]["kind"] == "library" for b in backgrounds.values())
    expect(page.locator(".lv-side .lv-row", has_text="split layer 2")).to_be_visible()

    page.locator(".lv-side .lv-row", has_text="far hills").click()
    page.locator(".lv-inspect").get_by_text("repeat across").click()
    seam = page.locator(".lv-seam")
    expect(seam).to_contain_text("doesn't meet the left")
    seam.get_by_role("button", name="mend the seam").click()
    expect(seam).to_contain_text("The edges meet")
    expect(page.locator(".lv-inspect").get_by_label("repeat across")).to_be_checked()
    after = next(
        b
        for b in get_json(workbench.base, "/catalog.json")["backgrounds"]
        if b["name"] == "far hills"
    )
    assert after["source"]["ref"] != backgrounds["far hills"]["source"]["ref"]


def test_a_right_click_adds_a_marker_and_a_prop_where_it_was_pressed_and_acts_on_the_prop(
    workbench, page
):
    from conftest import render

    render(workbench, count=1)
    _, made = post_json(
        workbench.base, "/levels/new", {"name": "Moss Cave", "w": 640, "h": 320, "tile": 32}
    )
    area_id = made["area_id"]
    page.goto(workbench.base + f"/#/levels?level={area_id}")
    expect(page.locator(".lv-empty")).to_be_visible()
    page.get_by_role("group", name="zoom").get_by_role("button", name="1×").click()
    stage = page.locator(".lv-stage").bounding_box()

    page.mouse.click(stage["x"] + 200, stage["y"] + 100, button="right")
    menu = page.get_by_role("menu", name="add to the level")
    expect(menu).to_contain_text("add here · 200, 100")
    menu.get_by_role("menuitem", name="marker").click()
    expect(page.locator(".lv-marker")).to_have_text("spawn")
    expect(
        page.get_by_role("group", name="show").get_by_role("button", name="markers 1")
    ).to_have_attribute("aria-pressed", "true")

    # A prop: a render clicked on the shelf, kept in the library and stood where the menu opened.
    page.mouse.click(stage["x"] + 300, stage["y"] + 280, button="right")
    page.get_by_role("menuitem", name="prop…").click()
    shelf = page.get_by_role("complementary", name="add to the level")
    shelf.locator(".ptile-pick").first.click()
    expect(page.locator(".lv-prop")).to_have_count(1)
    expect(page.locator(".lv-empty")).to_have_count(0)
    expect(page.locator(".lv-saved")).to_have_text("saved")
    eventually(lambda: len(saved_level(workbench, area_id)["props"]) == 1)
    level = saved_level(workbench, area_id)
    assert [m["x"] for m in level["markers"]] == [200] and level["markers"][0]["y"] == 100
    prop = level["props"][0]
    assert (prop["x"], prop["y"]) == (300, 280) and prop["front"] is False
    assert prop["picture"] in {
        e["id"] for e in get_json(workbench.base, "/library.json")["entries"]
    }

    # The shelf stays for the next, in the inspector's place, until it is closed. Two clicks in a
    # row are two props, each clear of the other; one dragged stands where it is let go.
    expect(page.get_by_label("inspector")).to_have_count(0)
    shelf.locator(".ptile-pick").first.click()
    shelf.locator(".ptile-pick").nth(1).click()
    expect(page.locator(".lv-prop")).to_have_count(3)
    shelf.locator(".ptile").first.drag_to(
        page.locator(".lv-stage"), target_position={"x": 120, "y": 60}
    )
    expect(page.locator(".lv-prop")).to_have_count(4)
    eventually(lambda: len(saved_level(workbench, area_id)["props"]) == 4)
    placed = [(p["x"], p["y"]) for p in saved_level(workbench, area_id)["props"]]
    assert len(set(placed)) == 4 and placed[3] == (120, 60)
    for _ in range(3):
        page.keyboard.press("Control+z")
    expect(page.locator(".lv-prop")).to_have_count(1)
    shelf.get_by_role("button", name="close").click()
    expect(page.get_by_label("inspector")).to_be_visible()

    # Its own menu: in front of the characters, then a copy with ctrl+d.
    box = page.locator(".lv-prop").bounding_box()
    page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, button="right")
    page.get_by_role("menuitem", name="in front of the characters").click()
    expect(page.locator(".lv-tree")).to_contain_text("props in front")
    page.keyboard.press("Control+d")
    expect(page.locator(".lv-prop")).to_have_count(2)
    expect(page.locator(".lv-saved")).to_have_text("saved")
    eventually(lambda: len(saved_level(workbench, area_id)["props"]) == 2)
    props = saved_level(workbench, area_id)["props"]
    assert [p["front"] for p in props] == [True, True] and props[1]["x"] == 332


def test_the_level_reads_saved_only_once_its_last_change_is(workbench, page):
    _, made = post_json(
        workbench.base, "/levels/new", {"name": "Moss Cave", "w": 640, "h": 320, "tile": 32}
    )
    held = []
    page.route("**/levels/save", lambda route: held.append(route))
    page.goto(workbench.base + f"/#/levels?level={made['area_id']}")
    word = page.locator(".lv-saved")
    add(page, "marker")
    page_until(page, lambda: len(held) == 1)
    # A second change waits while the first save answers.
    add(page, "marker")
    with page.expect_response("**/levels/save"):
        held[0].continue_()
    page_until(page, lambda: len(held) == 2)
    expect(word).to_have_text("saving…")
    held[1].continue_()
    expect(word).to_have_text("saved")
    assert len(saved_level(workbench, made["area_id"])["markers"]) == 2


def test_a_fall_lands_on_the_first_floor_however_fast(workbench, page):
    page.goto(workbench.base + "/#/levels")
    missed = page.evaluate(
        """async () => {
          const { worldOf, startBody, stepBody } = await import('/panels/level/play_model.js');
          const floor = 640, missed = [];
          for (const collision of ['solid', 'one_way']) for (const thick of [1, 4])
            for (const dt of [1 / 60, 1 / 30, 0.05]) for (let drop = 16; drop <= 600; drop += 1) {
              const cells = [];
              for (let y = 0; y < thick; y += 1) for (let x = 0; x < 20; x += 1) cells.push([x, 40 + y, 0, 0]);
              const level = { w: 320, h: 900, tile: 16, view_w: 320, actor_h: 32, props: [],
                markers: [{ name: 'spawn', x: 160, y: floor - drop }], tiles: [{ collision, solid: [[0, 0]], cells }] };
              const world = worldOf(level), body = startBody(level);
              for (let step = 0; step < 150; step += 1) stepBody(world, body, new Set(), dt, { run: 140, jump: 3 });
              if (body.y !== floor || !body.isGrounded) missed.push([collision, thick, dt, drop, body.y]);
            }
          return missed;
        }"""
    )
    assert missed == []
