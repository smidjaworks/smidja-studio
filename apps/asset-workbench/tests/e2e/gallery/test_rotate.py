"""Change view (rotate in the code): a picture seen from the sides chosen on a pad around it, each
with its own words and an edit render whose seeds you pick from; the picks are kept in the library, or added to a character's references (from
the catalog), and a clip of each side may follow, each its own render (never one frame set of the
sides). The fake ComfyUI answers every edit."""

from __future__ import annotations

import re

from conftest import capture_comfy, get_json, post_json
from make.test_h3_pipeline import _h3
from make.test_source_images import _edit_pipeline, _img2img
from playwright.sync_api import expect

from e2e.catalog.test_catalog_page import open_catalog
from e2e.catalog.test_catalog_portrait import open_fold
from e2e.conftest import eventually, render_options, rendered, reopen
from e2e.gallery.test_add_to_catalog import _gallery


def _ask(dialog, sides, seeds="2"):
    for side in sides:
        dialog.get_by_role("group", name="directions").get_by_role(
            "button", name=side, exact=True
        ).click()
    render_options(dialog).get_by_role("group", name="seeds each").get_by_role(
        "button", name=seeds
    ).click()


def _pick_first(dialog, sides, count):
    for side in sides:
        tiles = dialog.get_by_role("region", name=f"{side} view").locator(".fedit-result")
        expect(tiles.locator("img")).to_have_count(count, timeout=20000)
        # The tick picks; a click on the view itself would enlarge it.
        tiles.first.get_by_role("button", name="pick this one").click()


def test_a_render_rotated_from_its_menu_keeps_the_picked_views_in_the_library(
    workbench, page, tmp_path
):
    _img2img(workbench, tmp_path)
    _gallery(workbench, page)
    source = page.locator(".gallery-tile").nth(1)
    source.locator(".item-menu button").click()
    page.get_by_role("menuitem", name="change view…").click()

    dialog = page.get_by_role("dialog", name="change view")
    expect(dialog.get_by_role("button", name="front (this)")).to_be_disabled()
    _ask(dialog, ["left", "back"])
    # A row per side chosen, left empty: the side's own words are sent.
    back = dialog.get_by_role("textbox", name="back · what to ask for")
    expect(back).to_have_value("")
    expect(back).to_have_attribute("placeholder", "the back view of the same character")
    expect(dialog).to_contain_text("sides to render · 2 chosen")
    expect(dialog).to_contain_text("2 directions × 2 seeds = 4 renders")
    same = render_options(dialog).get_by_role("checkbox", name=re.compile("start from its seed"))
    expect(same).to_be_checked()
    seed = int(re.search(r"\((\d+)\)", same.locator("xpath=..").inner_text()).group(1))
    dialog.get_by_role("button", name="render 2 directions").click()

    # The renders are on the line: the dialog closes and the window is free.
    expect(dialog).to_have_count(0)
    expect(page.locator(".toast", has_text="rendering 4 views of")).to_be_visible()
    reopen(page, "pick the views…")
    _pick_first(dialog, ["back", "left"], 2)
    expect(dialog).to_contain_text("2 / 2 picked")
    expect(dialog.get_by_role("textbox", name="new frame set")).to_have_count(0)
    dialog.get_by_role("button", name="keep 2 in assets").click()

    expect(dialog).to_have_count(0)
    expect(page.get_by_text("kept 2 views in assets")).to_be_visible()
    entries = get_json(workbench.base, "/library.json")["entries"]
    assert sorted(e["label"].rsplit(" · ", 1)[1] for e in entries) == ["back", "left"]
    images = get_json(workbench.base, "/generate/images.json")["images"]
    views = [i for i in images if "rotate" in (i.get("tags") or [])]
    assert len(views) == 4
    assert {i["tags"][1] for i in views} == {"back", "left"}
    assert all(re.search(r" · (back|left)$", i["label"]) for i in views)
    # Each side starts from the picture's own seed, the next one after it.
    for side in ("back", "left"):
        assert sorted(i["seed"] for i in views if i["tags"][1] == side) == [seed, seed + 1]


def test_asked_again_from_the_tile_it_opens_where_its_renders_are(workbench, page, tmp_path):
    _img2img(workbench, tmp_path)
    _gallery(workbench, page)
    page.locator(".gallery-tile").nth(0).locator(".item-menu button").click()
    page.get_by_role("menuitem", name="change view…").click()
    dialog = page.get_by_role("dialog", name="change view")
    _ask(dialog, ["right"], seeds="1")
    dialog.get_by_role("button", name="render 1 direction").click()
    expect(dialog).to_have_count(0)

    page.locator(".gallery-tile").nth(0).locator(".item-menu button").click()
    page.get_by_role("menuitem", name="change view…").click()
    expect(
        dialog.get_by_role("region", name="right view").locator(".fedit-result img")
    ).to_have_count(1, timeout=20000)


def test_a_characters_portrait_rotated_adds_the_picks_to_its_references(workbench, page, tmp_path):
    _img2img(workbench, tmp_path)
    ids = rendered(workbench)
    post_json(
        workbench.base, "/catalog/characters/from-images", {"name": "Mira", "render_ids": ids[:1]}
    )
    page.set_viewport_size({"width": 1400, "height": 900})
    open_catalog(workbench, page, tab="Characters")
    page.get_by_role("button", name=re.compile("^Mira")).first.click()
    open_fold(page, "references")
    expect(page.locator(".cat-ref")).to_have_count(1)
    page.get_by_role("button", name="make", exact=True).click()
    page.get_by_role("menuitem", name=re.compile("^change view…")).click()

    dialog = page.get_by_role("dialog", name="change view")
    expect(dialog).to_contain_text("change the view of Mira")
    _ask(dialog, ["back"])
    dialog.get_by_role("button", name="render 1 direction").click()
    reopen(page, "pick the views…")
    _pick_first(dialog, ["back"], 2)
    expect(dialog.get_by_role("button", name="keep 1 in assets")).to_be_enabled()
    dialog.get_by_role("button", name="add 1 to Mira's references").click()

    expect(dialog).to_have_count(0)
    expect(page.get_by_text("added 1 reference to Mira")).to_be_visible()
    expect(page.locator(".cat-ref")).to_have_count(2)
    (character,) = get_json(workbench.base, "/catalog.json")["characters"]
    assert len(character["references"]) == 2


def test_a_library_picture_rotated_then_clipped_makes_a_clip_of_each_side(
    workbench, page, tmp_path
):
    _img2img(workbench, tmp_path)
    _h3(workbench, tmp_path)
    ids = rendered(workbench)
    post_json(workbench.base, "/assets/state", {"ids": ids[:1], "state": "kept"})
    page.set_viewport_size({"width": 1400, "height": 900})
    page.goto(f"{workbench.base}/#/library")
    tile = page.locator(".assets .gallery-tile")
    expect(tile).to_have_count(1)
    tile.locator(".item-menu button").click()
    page.get_by_role("menuitem", name="change view…").click()

    dialog = page.get_by_role("dialog", name="change view")
    _ask(dialog, ["back"], seeds="1")
    dialog.get_by_role("button", name="render 1 direction").click()
    reopen(page, "pick the views…")
    # One view of a side has nothing to choose between: it is picked as it lands.
    expect(dialog).to_contain_text("1 / 1 picked", timeout=20000)
    dialog.get_by_role("button", name="keep and make clips…").click()

    front = dialog.get_by_role("region", name="front clip")
    front.get_by_role("checkbox", name="a clip too").uncheck()
    expect(front.get_by_role("textbox")).to_have_count(0)
    make = dialog.get_by_role("button", name="make 1 clip")
    expect(make).to_be_disabled()
    dialog.get_by_role("textbox", name="back clip").fill(
        "walks away from the camera, a steady loop"
    )
    make.click()

    expect(dialog).to_have_count(0)
    reopen(page, "see the clips…", "rendering 1 clip of")
    expect(dialog.get_by_text("in assets", exact=True)).to_have_count(1, timeout=20000)
    entries = get_json(workbench.base, "/library.json")["entries"]
    assert len(entries) == 2  # the picture and its back view, kept on the way
    images = get_json(workbench.base, "/generate/images.json")["images"]
    clips = [i for i in images if i.get("label", "").endswith(" · back · clip")]
    assert len(clips) == 1 and clips[0]["tags"][:2] == ["rotate", "back"]
    dialog.locator(".dialog-footer").get_by_role("button", name="close", exact=True).click()
    expect(dialog).to_have_count(0)


def _views(clients, count):
    """The graphs of the views asked: the edit pipeline's (its Load Image node), not the gallery's
    own renders."""

    def views():
        return [graph for client in clients for graph in client.graphs if "10" in graph]

    eventually(lambda: len(views()) >= count, seconds=20)
    return views()


def test_the_views_are_asked_from_the_games_camera(workbench, page, tmp_path):
    post_json(workbench.base, "/catalog/game", {"view": "isometric"})
    _img2img(workbench, tmp_path)
    clients = capture_comfy(workbench)
    _gallery(workbench, page)
    page.locator(".gallery-tile").nth(1).locator(".item-menu button").click()
    page.get_by_role("menuitem", name="change view…").click()

    dialog = page.get_by_role("dialog", name="change view")
    _ask(dialog, ["back"], seeds="1")
    dialog.get_by_role("button", name="render 1 direction").click()
    expect(dialog).to_have_count(0)

    (graph,) = _views(clients, 1)
    assert re.search(
        r"seen from behind, in an isometric view, the camera above", graph["6"]["inputs"]["text"]
    )


def test_each_side_on_the_pad_sends_its_own_words(workbench, page, tmp_path):
    # Two sides from the pad, one by the keyboard; words typed for one, the other left empty
    # sends its own.
    _img2img(workbench, tmp_path)
    clients = capture_comfy(workbench)
    _gallery(workbench, page)
    page.locator(".gallery-tile").nth(1).locator(".item-menu button").click()
    page.get_by_role("menuitem", name="change view…").click()

    dialog = page.get_by_role("dialog", name="change view")
    pad = dialog.get_by_role("group", name="directions")
    expect(pad.get_by_role("button", name="front (this)")).to_be_disabled()
    pad.get_by_role("button", name="back", exact=True).click()
    page.keyboard.press("ArrowRight")
    expect(pad.get_by_role("button", name="back-right")).to_be_focused()
    page.keyboard.press("Space")
    expect(pad.get_by_role("button", name="back-right")).to_have_attribute("aria-pressed", "true")
    expect(dialog).to_contain_text("sides to render · 2 chosen")
    words = "seen from behind: the robe and its silver embroidery, the tail curled"
    dialog.get_by_role("textbox", name="back · what to ask for").fill(words)
    # Another direction is one more row; left out again, it is not asked.
    dialog.get_by_role("button", name="another direction…").click()
    dialog.get_by_role("textbox", name="other direction").fill("seen from above")
    expect(dialog).to_contain_text("3 directions")
    dialog.get_by_role("button", name="leave other out").click()
    render_options(dialog).get_by_role("group", name="seeds each").get_by_role(
        "button", name="1"
    ).click()
    dialog.get_by_role("button", name="render 2 directions").click()
    expect(dialog).to_have_count(0)

    texts = sorted(graph["6"]["inputs"]["text"] for graph in _views(clients, 2))
    assert len(texts) == 2
    assert words in texts
    (other,) = [text for text in texts if text != words]
    assert "three-quarter view from behind, turned to face right" in other


def test_the_views_carry_the_size_and_the_parameters_as_a_variant_does(workbench, page, tmp_path):
    # The render options are a variant's: the size, the seed strategy and the pipeline's
    # parameters go with every side, and the pipeline says how many pictures it takes.
    _edit_pipeline(workbench, tmp_path)
    clients = capture_comfy(workbench)
    _gallery(workbench, page)
    page.locator(".gallery-tile").nth(1).locator(".item-menu button").click()
    page.get_by_role("menuitem", name="change view…").click()

    dialog = page.get_by_role("dialog", name="change view")
    pipeline = dialog.get_by_role("combobox", name="pipeline")
    pipeline.click()
    expect(page.locator(".dd-list")).to_contain_text("takes 2 pictures")
    pipeline.click()
    _ask(dialog, ["back"], seeds="1")
    options = render_options(dialog)
    expect(options.get_by_role("combobox", name="size")).to_have_attribute(
        "placeholder", "as the source"
    )
    options.get_by_role("combobox", name="size").fill("640x320")
    options.get_by_label("steps", exact=True).fill("9")
    head = dialog.get_by_role("button", name=re.compile("^render options"))
    expect(head).to_contain_text("640×320")
    expect(head).to_contain_text("9 steps")
    dialog.get_by_role("button", name="render 1 direction").click()
    expect(dialog).to_have_count(0)

    eventually(lambda: bool(clients) and bool(clients[-1].graphs), seconds=20)
    graph = clients[-1].graphs[-1]
    assert (graph["5"]["inputs"]["width"], graph["5"]["inputs"]["height"]) == (640, 320)
    assert graph["3"]["inputs"]["steps"] == 9
