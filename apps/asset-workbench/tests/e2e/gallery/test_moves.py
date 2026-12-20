"""Make moves (moves canvas 2026-11-02, M1-M5): one picture, a clip per move through an image to
video pipeline, a clip picked per move, each picked clip extracted, picked and cut out as a frame
set of its own and the moves packed onto one sheet, then assigned to a catalog character. The fake
ComfyUI answers the pictures, then the fox clip for every move."""

from __future__ import annotations

import io
import json
import re

import pytest
from conftest import (
    SAMPLES,
    WORKFLOW,
    FakeCompleter,
    MediaComfyClient,
    capture_comfy,
    get_json,
    post_json,
)
from make.test_h3_pipeline import _h3
from make.test_source_images import _img2img
from PIL import Image
from playwright.sync_api import expect

from e2e.catalog.test_catalog_page import open_catalog
from e2e.conftest import eventually, job_button, open_jobs, render_options, rendered, reopen
from e2e.gallery.test_add_to_catalog import _gallery


@pytest.fixture
def fox(monkeypatch):
    """Clips that are the fox-girl clip, 124 frames at 24 fps, once the fake renders video."""
    monkeypatch.setattr(
        MediaComfyClient, "_bytes", {"video": (SAMPLES / "fox-girl.mp4").read_bytes()}
    )


PICK = {
    "unique": False,
    "threshold": 5,
    "compare": "last",
    "scenes": False,
    "scene_threshold": 0.25,
    "pick": "first",
}


def _to_moves(dialog):
    """From the picture (the first step) on to the moves."""
    expect(dialog.locator(".dsc-step")).to_have_text("1 of 2 · the picture")
    dialog.get_by_role("button", name="next: the moves…").click()
    expect(dialog.locator(".dsc-step")).to_have_text("2 of 2 · the moves")


def _back_to_picture(dialog):
    dialog.get_by_role("button", name="← change").click()
    expect(dialog.locator(".dsc-step")).to_have_text("1 of 2 · the picture")


def _only(dialog, keep):
    """Tick only the moves named."""
    rows = dialog.get_by_role("list", name="moves")
    expect(rows.get_by_role("listitem")).to_have_count(7)
    for name in ("idle", "walk", "run", "jump", "attack", "hurt", "death"):
        box = rows.get_by_role("checkbox", name=name, exact=True)
        if name in keep:
            box.check()
        else:
            box.uncheck()


def _render(dialog, keep):
    _only(dialog, keep)
    render_options(dialog).get_by_role("group", name="seeds each").get_by_role(
        "button", name="1"
    ).click()
    expect(dialog).to_contain_text(f"{len(keep)} moves × 1 seed = {len(keep)} clips")
    dialog.get_by_role("button", name=f"render {len(keep)} moves").click()
    # The clips are on the line: the dialog closes, and its toast opens it again.
    expect(dialog).to_have_count(0)
    reopen(dialog.page, "pick the clips…")
    # One clip per move has nothing to choose between: it is picked as it lands.
    expect(dialog).to_contain_text(f"{len(keep)} / {len(keep)} picked", timeout=30000)


def test_a_picture_makes_moves_onto_one_sheet(workbench, page, tmp_path, fox):
    post_json(workbench.base, "/preferences", {"values": {"pick.knobs": PICK}})
    _img2img(workbench, tmp_path)
    _gallery(workbench, page)
    first = get_json(workbench.base, "/generate/images.json")["images"][0]["id"]
    post_json(
        workbench.base, "/catalog/characters/from-images", {"name": "Fox", "render_ids": [first]}
    )
    _h3(workbench, tmp_path)
    workbench.fakes.comfy = MediaComfyClient
    dialog = _open_moves(page)
    expect(dialog.get_by_role("textbox", name="how walk moves")).to_have_value(
        re.compile("walks to the right")
    )
    _render(dialog, ["idle", "walk"])
    images = get_json(workbench.base, "/generate/images.json")["images"]
    clips = [i for i in images if (i.get("tags") or [])[:1] == ["moves"]]
    assert sorted(c["tags"][1] for c in clips) == ["idle", "walk"]
    # A looping move shows how far its last frame is from its first.
    expect(dialog.get_by_role("region", name="idle clips")).to_contain_text(
        re.compile(r"seam \d+ %"), timeout=20000
    )
    expect(dialog.get_by_role("region", name="walk clips").locator(".seam")).to_be_visible()

    dialog.get_by_role("button", name="keep and build the sheet…").click()
    dialog.get_by_role("button", name="build 2 moves").click()
    done = dialog.locator(".dialog-footer").get_by_role("button", name="close", exact=True)
    expect(done).to_be_enabled(timeout=120000)
    steps = dialog.get_by_role("list", name="moves to the sheet").get_by_role("listitem")
    expect(steps).to_have_count(2)
    said = [steps.nth(i).inner_text() for i in range(2)]
    # Each move reaches the sheet, or stops where a person decides (heights that differ).
    # The fox clip's frames are alike in height: both moves reach the sheet.
    assert all("on the sheet" in s for s in said), said
    expect(dialog).to_contain_text("the sheet holds idle, walk")
    sets = {s["name"] for s in get_json(workbench.base, "/build/frames/sets")["sets"]}
    for move in ("idle", "walk"):
        # The background removed is the move's set's next version (A1), no "-nobg" set beside it.
        assert any(name.endswith(f"-{move}") for name in sets), sets
        assert not any(name.endswith("-nobg") for name in sets), sets

    # Then the moves go to a catalog character, each to its anim type.
    dialog.get_by_role("combobox", name="character", exact=True).click()
    page.get_by_role("option", name="Fox", exact=True).click()
    expect(dialog.locator(".moves-assign-list li")).to_have_count(2)
    dialog.get_by_role("button", name="assign 2 to Fox").click()
    expect(dialog).to_contain_text("2 moves assigned; their slots wait for review")
    catalog = get_json(workbench.base, "/catalog.json")
    fox_id = next(c["id"] for c in catalog["characters"] if c["name"] == "Fox")
    matrix = get_json(workbench.base, "/catalog/coverage.json")
    row = next(r for r in matrix["rows"] if r["character_id"] == fox_id)
    kinds = {a["name"]: a["id"] for a in catalog["anim_types"]}
    assert row["cells"][kinds["idle"]]["status"] != "missing", row["cells"][kinds["idle"]]
    done.click()
    expect(dialog).to_have_count(0)


def test_the_catalog_portrait_makes_the_moves_its_character_owes(workbench, page, tmp_path):
    _img2img(workbench, tmp_path)
    ids = rendered(workbench)
    _h3(workbench, tmp_path)
    post_json(
        workbench.base, "/catalog/characters/from-images", {"name": "Mira", "render_ids": ids[:1]}
    )
    page.set_viewport_size({"width": 1400, "height": 900})
    open_catalog(workbench, page, tab="characters")
    page.get_by_role("button", name=re.compile("^Mira")).first.click()
    page.get_by_role("button", name="make", exact=True).click()
    expect(page.get_by_role("menuitem")).to_have_text(
        [
            re.compile("^edit…"),
            re.compile("^change view…the other sides of the portrait"),
            re.compile("^make moves…"),
            re.compile("^recolour…"),
        ]
    )
    page.get_by_role("menuitem", name=re.compile("^make moves…")).click()

    dialog = page.get_by_role("dialog", name="make moves")
    expect(dialog).to_contain_text("make moves of Mira")
    _to_moves(dialog)
    rows = dialog.get_by_role("list", name="moves")
    expect(rows.get_by_role("listitem")).to_have_count(7)
    dialog.get_by_role("button", name="cancel").click()
    expect(dialog).to_have_count(0)


# ---- what is sent, and the words every move shares (make from canvas 2026-11-15, 3A + 3B) ----


def _open_moves(page, tile=1, on_moves=True):
    """Make moves opened on a run's picture (in assets it is a view of the picture's page,
    catalog/test_character_moves.py): on to the moves, or (`on_moves` false) left on the picture, where
    every open starts."""
    # Generate lists what its pipeline makes: the pictures, not the clips the moves are made with.
    base = page.evaluate("location.origin")
    page.request.put(f"{base}/generate/pipeline", data={"pipeline": "global:flux.json"})
    page.goto(f"{base}/?stage=generate")
    page.wait_for_load_state("networkidle")
    page.locator(".rbox.lbx-open").nth(tile).click()
    viewer = page.get_by_role("dialog", name="image details")
    viewer.get_by_role("button", name="every way to change it or make from it").click()
    page.get_by_role("menuitem", name="make moves…").click()
    dialog = page.get_by_role("dialog", name="make moves")
    expect(dialog.get_by_role("img", name="the clip's canvas")).to_be_visible()
    if on_moves:
        _to_moves(dialog)
        expect(dialog.get_by_role("list", name="moves").get_by_role("listitem")).to_have_count(7)
    return dialog


def _graphs(clients):
    return [graph for client in clients for graph in client.graphs]


def _project_prefs(workbench):
    return get_json(workbench.base, "/preferences.json").get("project") or {}


def _negative_clip(workbench, tmp_path):
    """An image to video pipeline whose graph has a negative prompt (node 7)."""
    graph = json.loads(json.dumps(WORKFLOW))
    graph["10"] = {
        "class_type": "LoadImage",
        "inputs": {"image": "example.png", "upload": "image"},
        "_meta": {"title": "start frame"},
    }
    graph["11"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["10", 0], "vae": ["4", 2]}}
    graph["3"]["inputs"]["latent_image"] = ["11", 0]
    graph["12"] = {
        "class_type": "VHS_VideoCombine",
        "inputs": {"images": ["8", 0], "frame_rate": 8, "filename_prefix": "clip"},
    }
    path = tmp_path / "clip_negative.json"
    path.write_text(json.dumps(graph), encoding="utf-8")
    status, data = post_json(
        workbench.base, "/generate/import", {"path": str(path), "scope": "project"}
    )
    assert status == 200, data
    return data["imported"]["ref"]


def test_a_move_unfolds_to_what_is_sent_and_a_changed_text_is_the_one_rendered(
    workbench, page, tmp_path
):
    _gallery(workbench, page)
    _h3(workbench, tmp_path)
    clients = capture_comfy(workbench, MediaComfyClient)
    dialog = _open_moves(page)

    # Unfolded, a row shows the whole text: the move's words, then the ticks'.
    dialog.get_by_role("button", name="show what is sent for walk").click()
    sent = dialog.get_by_role("textbox", name="what is sent · walk")
    expect(sent).to_have_value(
        re.compile(r"^the character walks to the right .*, fixed camera .*plain white background$")
    )
    # MiniMax H3 has no negative prompt: nothing is offered that it could not take.
    expect(dialog.get_by_role("textbox", name=re.compile("^not wanted"))).to_have_count(0)

    # What every move shares is on the picture: the ticks, and the character's words, here from
    # the picture's own prompt; back on the moves, they lead what is sent.
    _back_to_picture(dialog)
    dialog.get_by_role("checkbox", name="plain white background").uncheck()
    dialog.get_by_role("group", name="where the character's words come from").get_by_role(
        "button", name="from its prompt"
    ).click()
    said = dialog.get_by_role("textbox", name="the character, said in every move")
    expect(said).to_have_value(re.compile(r"^a sprite variation \d$"))
    _to_moves(dialog)
    expect(dialog.locator(".moves-summary")).to_contain_text("the character said · 3 sprite rules")
    expect(sent).not_to_have_value(re.compile("plain white background"))
    expect(sent).to_have_value(re.compile(r"^a sprite variation \d\. the character walks to the "))

    # Changed, the text is the person's: the parts no longer rewrite it, until asked back.
    sent.fill("my own walk")
    row = dialog.get_by_role("listitem").filter(
        has=page.get_by_role("checkbox", name="walk", exact=True)
    )
    expect(row.locator(".chip", has_text="yours")).to_be_visible()
    dialog.get_by_role("textbox", name="how walk moves").fill("strolls to the right")
    expect(sent).to_have_value("my own walk")
    row.get_by_role("button", name="back to the parts").click()
    expect(sent).to_have_value(
        re.compile(r"^a sprite variation \d\. the character strolls to the ")
    )
    expect(row.locator(".chip", has_text="yours")).to_have_count(0)
    sent.fill("my own walk")

    # Every ticked move unfolds at once, and folds again.
    _only(dialog, ["idle", "walk"])
    dialog.get_by_role("button", name="show what is sent for each").click()
    expect(dialog.get_by_role("textbox", name=re.compile("^what is sent · "))).to_have_count(2)
    dialog.get_by_role("button", name="fold what is sent", exact=True).click()
    expect(dialog.get_by_role("textbox", name=re.compile("^what is sent · "))).to_have_count(0)

    render_options(dialog).get_by_role("group", name="seeds each").get_by_role(
        "button", name="1"
    ).click()
    dialog.get_by_role("button", name="render 2 moves").click()
    expect(dialog).to_have_count(0)
    reopen(page, "pick the clips…")
    expect(dialog).to_contain_text("2 / 2 picked", timeout=30000)
    prompts = sorted(graph["105:104"]["inputs"]["prompt"] for graph in _graphs(clients))
    assert prompts[1] == "my own walk", prompts
    assert re.match(r"^a sprite variation \d\. the character stands still", prompts[0]), prompts
    assert "plain white background" not in prompts[0]

    # Back on the moves, the changed text is still the person's.
    dialog.get_by_role("button", name="← moves").click()
    dialog.get_by_role("button", name="show what is sent for walk").click()
    expect(sent).to_have_value("my own walk")
    expect(row.locator(".chip", has_text="yours")).to_be_visible()


# ---- the picture first: the clip's canvas (TODO canvas 2026-11-16, P2 + W1) ----

BLUE = (40, 90, 200)
GREEN = (10, 120, 30)


def _pictures_96_by_64(workbench):
    """Every gallery picture 96×64, blue, its top-left pixel green."""
    for image in get_json(workbench.base, "/generate/images.json")["images"]:
        picture = Image.new("RGB", (96, 64), BLUE)
        picture.putpixel((0, 0), GREEN)
        picture.save(image["file"])


def _own_canvas(dialog, width, height):
    dialog.get_by_role("group", name="the clip's size").get_by_role("button", name="own").click()
    # The width last: a side under the picture's is fitted to it only when the field is left.
    dialog.get_by_role("textbox", name="height").fill(height)
    dialog.get_by_role("textbox", name="width").fill(width)


def test_the_picture_comes_first_and_its_canvas_goes_with_every_move(workbench, page, tmp_path):
    _gallery(workbench, page)
    _pictures_96_by_64(workbench)
    _h3(workbench, tmp_path)
    clients = capture_comfy(workbench, MediaComfyClient)
    dialog = _open_moves(page, on_moves=False)

    # As the picture, the clip is the picture; a preset fills the size, the picture kept whole.
    line = dialog.locator(".moves-canvas-line")
    expect(line).to_have_text("the clip 96×64 · the character 96×64, as drawn · nothing round it")
    sizes = dialog.get_by_role("group", name="the clip's size")
    sizes.get_by_role("button", name="16:9").click()
    expect(line).to_have_text(
        "the clip 114×64 · the character 96×64, as drawn · feet on the bottom edge"
    )
    sizes.get_by_role("button", name="square").click()
    expect(dialog.get_by_role("textbox", name="width")).to_have_value("96")
    expect(dialog.get_by_role("textbox", name="height")).to_have_value("96")

    # Own: typed, never smaller than the picture.
    _own_canvas(dialog, "50", "100")
    expect(dialog).to_contain_text("must be 96 to 4096")
    # The line that says why is the field's description, not only its red border.
    expect(dialog.get_by_role("textbox", name="width")).to_have_accessible_description(
        "must be 96 to 4096"
    )
    dialog.get_by_role("textbox", name="width").fill("200")
    dialog.get_by_role("group", name="where the character sits").get_by_role(
        "button", name="bottom left"
    ).click()
    dialog.get_by_role("group", name="fill").get_by_role("button", name="its corner colour").click()
    expect(line).to_have_text(
        "the clip 200×100 · the character 96×64, as drawn · in the bottom left corner"
    )
    # The preview draws the picture at its own size inside the canvas, where the anchor puts it.
    placed = dialog.locator(".moves-canvas-pic").evaluate(
        "(e) => [e.style.left, e.style.top, e.style.width, e.style.height]"
    )
    assert placed == ["0%", "36%", "48%", "64%"], placed

    # On to the moves: the picture in one line, and back to change it.
    dialog.get_by_role("button", name="next: the moves…").click()
    summary = dialog.locator(".moves-summary")
    expect(summary).to_contain_text("every move starts from")
    expect(summary).to_contain_text(
        "clip 200×100 · in the bottom left corner · its corner colour · faces right"
        " · the character not said · 4 sprite rules"
    )
    summary.get_by_role("button", name="← change").click()
    expect(dialog.locator(".dsc-step")).to_have_text("1 of 2 · the picture")
    _to_moves(dialog)

    _only(dialog, ["walk"])
    render_options(dialog).get_by_role("group", name="seeds each").get_by_role(
        "button", name="1"
    ).click()
    expect(dialog).to_contain_text("1 move × 1 seed = 1 clip at 200×100")
    dialog.get_by_role("button", name="render 1 move").click()
    expect(dialog).to_have_count(0)

    # The clip starts from the picture on its canvas.
    eventually(lambda: any(client.uploads for client in clients))
    _, sent = next(client.uploads[0] for client in clients if client.uploads)
    canvas = Image.open(io.BytesIO(sent)).convert("RGB")
    assert canvas.size == (200, 100)
    assert canvas.getpixel((0, 36)) == GREEN and canvas.getpixel((5, 99)) == BLUE
    assert canvas.getpixel((95, 99)) == BLUE and canvas.getpixel((96, 99)) == GREEN
    assert canvas.getpixel((150, 10)) == GREEN


# ---- written for MiniMax H3 (TODO canvas 2026-11-16, MA) ----


def _h3_doc(verb):
    return (
        f"integrated_multimodal_description: [Shot 1] Fixed camera. The fox girl {verb} in place."
        "\n\noverall_soundscape: quiet room tone.\n\nnon_diegetic_music: none."
    )


class _WritesH3(FakeCompleter):
    """The writer answering H3's three-part document for the move it is told, keeping what it
    was told."""

    told: list[str] = []

    def complete(self, messages):
        said = messages[-1]["content"]
        _WritesH3.told.append(said)
        verb = re.search(r"the character (\w+)", said)
        prompt = _h3_doc(verb.group(1) if verb else "moves")
        return json.dumps({"variations": [{"label": "V1", "prompt": prompt, "axes": []}]})


def _move_row(dialog, name):
    return dialog.get_by_role("listitem").filter(
        has=dialog.page.get_by_role("checkbox", name=name, exact=True)
    )


def test_write_all_for_h3_sends_the_writers_document_as_it_is(workbench, page, tmp_path):
    _gallery(workbench, page)
    _h3(workbench, tmp_path)
    clients = capture_comfy(workbench, MediaComfyClient)
    _WritesH3.told = []
    workbench.fakes.llm = _WritesH3
    dialog = _open_moves(page, on_moves=False)
    dialog.get_by_role("checkbox", name="in place, does not travel").uncheck()
    _to_moves(dialog)
    _only(dialog, ["idle", "walk"])

    # Each chosen move is written, and its row unfolds to the text: the writer's, unwrapped.
    dialog.get_by_role("button", name="write all for H3").click()
    walk = dialog.get_by_role("textbox", name="what is sent · walk")
    idle = dialog.get_by_role("textbox", name="what is sent · idle")
    expect(walk).to_have_value(_h3_doc("walks"))
    expect(idle).to_have_value(_h3_doc("stands"))
    expect(_move_row(dialog, "walk")).to_contain_text("written for MiniMax H3")
    # The move box stays the short plain move.
    expect(dialog.get_by_role("textbox", name="how walk moves")).to_have_value(
        re.compile("^walks to the right")
    )

    # The writer was told the picture's words (its own prompt, the way it faces), the move and
    # the ticks left on, and not the one taken off.
    told = next(said for said in _WritesH3.told if "the character walks" in said)
    assert re.search(r"a sprite variation \d, seen from the side, facing right", told), told
    assert "- fixed camera that does not move" in told
    assert "- plain white background" in told
    assert "moves in place" not in told

    # Back to the plain words drops the H3 text; writing it again brings it back.
    idle_row = _move_row(dialog, "idle")
    idle_row.get_by_role("button", name="back to the plain words").click()
    expect(idle).to_have_value(re.compile("^the character stands still"))
    expect(idle_row).to_contain_text("the plain words, not written for H3 yet")
    idle_row.get_by_role("button", name="write for H3").click()
    expect(idle).to_have_value(_h3_doc("stands"))

    # What is rendered is the writer's document, nothing put round it.
    render_options(dialog).get_by_role("group", name="seeds each").get_by_role(
        "button", name="1"
    ).click()
    dialog.get_by_role("button", name="render 2 moves").click()
    expect(dialog).to_have_count(0)
    reopen(page, "pick the clips…")
    expect(dialog).to_contain_text("2 / 2 picked", timeout=30000)
    prompts = sorted(graph["105:104"]["inputs"]["prompt"] for graph in _graphs(clients))
    assert prompts == sorted([_h3_doc("stands"), _h3_doc("walks")]), prompts


def test_the_games_moves_setup_is_kept_and_the_next_picture_starts_from_it(
    workbench, page, tmp_path
):
    _gallery(workbench, page)
    _h3(workbench, tmp_path)
    dialog = _open_moves(page, on_moves=False)
    dialog.get_by_role("checkbox", name="plain white background").uncheck()
    dialog.get_by_role("group", name="where the character's words come from").get_by_role(
        "button", name="from its prompt"
    ).click()
    said = dialog.get_by_role("textbox", name="the character, said in every move")
    expect(said).to_have_value(re.compile(r"^a sprite variation \d$"))
    dialog.get_by_role("group", name="the clip's size").get_by_role("button", name="square").click()
    dialog.get_by_role("group", name="fill").get_by_role("button", name="transparent").click()

    # Kept as the game's setup: the canvas, where the words come from and the ticks, not this
    # picture's words.
    dialog.get_by_role("button", name="keep these as the game's moves setup").click()
    expect(dialog.get_by_role("button", name="kept as the game's moves setup")).to_be_disabled()
    eventually(lambda: "moves.setup" in _project_prefs(workbench))
    setup = _project_prefs(workbench)["moves.setup"]
    assert setup["from"] == "prompt" and "text" not in setup and setup["keeps"] == {"plain": False}
    assert setup["canvas"]["preset"] == "square" and setup["canvas"]["fill"] == "transparent"
    first = said.input_value()

    # The dialog still fits a 900 px window: the foot's button is on the screen.
    _to_moves(dialog)
    box = dialog.get_by_role("button", name="render 5 moves").bounding_box()
    assert box and box["y"] + box["height"] <= 900, box
    dialog.get_by_role("button", name="cancel").click()

    # The next picture's dialog starts from the setup, after a reload too, on the picture: its
    # own prompt read, the tick left off, the canvas as kept.
    page.reload()
    expect(page.locator(".rbox.lbx-open")).to_have_count(8)
    other = _open_moves(page, tile=2, on_moves=False)
    expect(
        other.get_by_role("group", name="the clip's size").get_by_role("button", name="square")
    ).to_have_attribute("aria-pressed", "true")
    expect(other.get_by_role("checkbox", name="plain white background")).not_to_be_checked()
    its_words = other.get_by_role("textbox", name="the character, said in every move")
    expect(its_words).to_have_value(re.compile(r"^a sprite variation \d$"))
    assert its_words.input_value() != first
    expect(other.get_by_role("button", name="kept as the game's moves setup")).to_be_disabled()


def test_what_is_not_wanted_is_sent_as_the_pipelines_negative_prompt(workbench, page, tmp_path):
    _gallery(workbench, page)
    _negative_clip(workbench, tmp_path)
    clients = capture_comfy(workbench, MediaComfyClient)
    dialog = _open_moves(page)

    # The pipeline's own negative is what stays when nothing is written.
    shared = render_options(dialog).get_by_role("textbox", name="not wanted, in every move")
    expect(shared).to_have_attribute("placeholder", "bad")
    shared.fill("blur, text")
    dialog.get_by_role("button", name="show what is sent for walk").click()
    dialog.get_by_role("textbox", name="not wanted in walk").fill("a second character")
    _only(dialog, ["idle", "walk"])
    render_options(dialog).get_by_role("group", name="seeds each").get_by_role(
        "button", name="1"
    ).click()
    dialog.get_by_role("button", name="render 2 moves").click()
    expect(dialog).to_have_count(0)
    reopen(page, "pick the clips…")
    expect(dialog).to_contain_text("2 / 2 picked", timeout=30000)

    graphs = _graphs(clients)
    walk = next(graph for graph in graphs if "walks" in graph["6"]["inputs"]["text"])
    idle = next(graph for graph in graphs if "stands" in graph["6"]["inputs"]["text"])
    assert walk["7"]["inputs"]["text"] == "a second character, blur, text"
    assert idle["7"]["inputs"]["text"] == "blur, text"


def test_the_catalogs_description_is_said_and_long_texts_outlive_a_reload(
    workbench, page, tmp_path
):
    _img2img(workbench, tmp_path)
    ids = rendered(workbench)
    _h3(workbench, tmp_path)
    workbench.fakes.comfy = MediaComfyClient
    post_json(
        workbench.base, "/catalog/characters/from-images", {"name": "Mira", "render_ids": ids[:1]}
    )
    characters = get_json(workbench.base, "/catalog.json")["characters"]
    mira = next(one for one in characters if one["name"] == "Mira")
    status, saved = post_json(
        workbench.base,
        "/catalog/characters/save",
        {"id": mira["id"], "description": "a small fox mage"},
    )
    assert status == 200, saved
    page.set_viewport_size({"width": 1400, "height": 900})
    open_catalog(workbench, page, tab="characters")
    page.get_by_role("button", name=re.compile("^Mira")).first.click()
    page.get_by_role("button", name="make", exact=True).click()
    page.get_by_role("menuitem", name=re.compile("^make moves…")).click()
    dialog = page.get_by_role("dialog", name="make moves")
    names = ("idle", "walk", "run", "jump", "attack", "hurt", "death")

    dialog.get_by_role("group", name="where the character's words come from").get_by_role(
        "button", name="from the catalog"
    ).click()
    expect(dialog.get_by_role("textbox", name="the character, said in every move")).to_have_value(
        "a small fox mage"
    )
    _to_moves(dialog)
    _only(dialog, names)
    # Seven moves, each with a long text of its own: more than one preference holds.
    dialog.get_by_role("button", name="show what is sent for each").click()
    long_text = ("a small fox mage in a char-black gown, " * 18).strip()
    for name in names:
        box = dialog.get_by_role("textbox", name=f"what is sent · {name}")
        expect(box).to_have_value(re.compile(r"^a small fox mage\. the character "))
        box.fill(f"{name}: {long_text}")
    render_options(dialog).get_by_role("group", name="seeds each").get_by_role(
        "button", name="1"
    ).click()
    dialog.get_by_role("button", name="render 7 moves").click()
    expect(dialog).to_have_count(0)

    def kept_in_parts():
        prefs = _project_prefs(workbench)
        slots = prefs.get("dialogs.index") or []
        return bool(slots) and (prefs.get(f"dialogs.{slots[0]}") or {}).get("parts", 0) >= 2

    reopen(page, "pick the clips…")
    expect(dialog).to_contain_text("7 / 7 picked", timeout=60000)
    page.keyboard.press("Escape")
    eventually(kept_in_parts)
    page.reload()
    job_button(open_jobs(page).locator(".jstrip"), "pick the clips…").click()
    dialog.get_by_role("button", name="← moves").click()
    expect(dialog.get_by_role("textbox", name="what is sent · death")).to_have_value(
        f"death: {long_text}"
    )
    expect(dialog.locator(".chip", has_text="yours")).to_have_count(7)
    _back_to_picture(dialog)
    expect(dialog.get_by_role("textbox", name="the character, said in every move")).to_have_value(
        "a small fox mage"
    )


# ---- the clips to pick from (todo canvas 2026-11-15, 3A) ----


def _two_walks(workbench, page, tmp_path, seeds="2"):
    """Walk asked for with `seeds` seeds, and the dialog open again on its clips."""
    _img2img(workbench, tmp_path)
    _gallery(workbench, page)
    _h3(workbench, tmp_path)
    workbench.fakes.comfy = MediaComfyClient
    dialog = _open_moves(page)
    _only(dialog, ["walk"])
    render_options(dialog).get_by_role("group", name="seeds each").get_by_role(
        "button", name=seeds
    ).click()
    dialog.get_by_role("button", name="render 1 move").click()
    expect(dialog).to_have_count(0)
    reopen(page, "pick the clips…")
    walk = dialog.get_by_role("region", name="walk clips")
    expect(walk.locator(".fedit-result img")).to_have_count(int(seeds), timeout=30000)
    return dialog, walk


def test_a_clip_plays_where_it_is_pointed_at_is_ticked_enlarged_and_compared(
    workbench, page, tmp_path, fox
):
    dialog, walk = _two_walks(workbench, page, tmp_path)
    tiles = walk.locator(".fedit-result")
    # Two clips: nothing is picked for the person, and each says its seed and how long it is.
    expect(dialog).to_contain_text("0 / 1 picked")
    expect(tiles.first.locator(".rcap")).to_have_text(re.compile(r"^seed \d+ · \d+\.\d s$"))
    # No clip is loaded until one is pointed at; leaving it shows the still again.
    expect(dialog.locator("video")).to_have_count(0)
    tiles.first.locator(".rbox").hover()
    video = tiles.first.locator("video.clip-hover-video")
    expect(video).to_have_count(1)
    expect(video).to_have_attribute("src", re.compile(r"^(/games/[^/]+)?/generate/image/"))
    expect(tiles.first.locator(".clip-hover-time")).to_have_text(re.compile(r"^\d+\.\d / \S+ s$"))
    expect(tiles.first.get_by_role("progressbar")).to_have_count(1)
    dialog.get_by_role("heading", name="walk", exact=True).hover()
    expect(dialog.locator("video")).to_have_count(0)
    # Keyboard focus plays it too.
    tiles.first.locator(".rbox").focus()
    expect(tiles.first.locator("video")).to_have_count(1)
    page.keyboard.press("Space")
    expect(dialog).to_contain_text("1 / 1 picked")
    expect(tiles.first).to_have_class(re.compile(r"\bon\b"))

    # The tick picks, one per move: ticking the other moves the pick.
    tiles.nth(1).get_by_role("button", name="pick this one").click()
    expect(walk.locator(".fedit-result.on")).to_have_count(1)
    expect(tiles.nth(1)).to_have_class(re.compile(r"\bon\b"))
    expect(tiles.nth(1).get_by_role("button", name="picked")).to_have_attribute(
        "aria-pressed", "true"
    )

    # A click on the clip enlarges it in the viewer, where it plays with its controls; the pick stays.
    tiles.first.locator(".rbox").click()
    viewer = page.get_by_role("dialog", name="image details")
    expect(viewer.locator("video")).to_be_visible()
    page.keyboard.press("Escape")
    expect(viewer).to_have_count(0)
    expect(tiles.nth(1)).to_have_class(re.compile(r"\bon\b"))
    tiles.first.get_by_role("button", name="enlarge", exact=True).click()
    expect(viewer.locator("video")).to_be_visible()
    page.keyboard.press("Escape")

    # The move's head compares its clips side by side.
    walk.get_by_role("button", name="compare 2…").click()
    compare = page.get_by_role("dialog", name="compare 2 renders")
    expect(compare.locator("video")).to_have_count(2)
    page.keyboard.press("Escape")
    expect(compare).to_have_count(0)
    expect(dialog).to_contain_text("1 / 1 picked")


def test_under_reduced_motion_a_clip_plays_only_from_its_play_mark(workbench, page, tmp_path, fox):
    page.emulate_media(reduced_motion="reduce")
    dialog, walk = _two_walks(workbench, page, tmp_path, seeds="1")
    tile = walk.locator(".fedit-result").first
    # The play mark sits over the still's middle, beside the tile's button: point at a corner.
    tile.locator(".rbox").hover(position={"x": 4, "y": 4})
    play = tile.get_by_role("button", name="play the clip")
    expect(play).to_be_visible()
    expect(dialog.locator("video")).to_have_count(0)
    play.click()
    expect(tile.locator("video")).to_have_count(1)
    tile.get_by_role("button", name="stop the clip").click()
    expect(dialog.locator("video")).to_have_count(0)
    # One clip has nothing to choose between: it was picked as it landed, and no compare is offered.
    expect(dialog).to_contain_text("1 / 1 picked")
    expect(walk.get_by_role("button", name=re.compile("^compare"))).to_have_count(0)
