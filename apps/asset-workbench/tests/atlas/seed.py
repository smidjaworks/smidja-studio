"""A game with work in every place, for the atlas's filled states: real pictures (the fox girl's
frames from the tools' examples) where the fake ComfyUI would answer a 1 px square, and enough of
everything that each dialog and menu in states.py has something to show."""

from __future__ import annotations

import io
import itertools
import re
import tempfile
from pathlib import Path

from conftest import (
    FakeComfyClient,
    MediaComfyClient,
    TrackComfyClient,
    get_json,
    long_clip,
    post_json,
    put_json,
    seed_prompts,
    upload,
)
from e2e.catalog.test_catalog_sheets import built
from e2e.core.test_features import turn
from PIL import Image, ImageDraw
from playwright.sync_api import Page, expect

FOX = sorted(
    (Path(__file__).resolve().parents[4] / "tools/background-remover/examples/input").glob("*.png")
)


def _picture(path: Path, size: int = 384) -> bytes:
    with Image.open(path) as opened:
        bigger = opened.convert("RGB").resize((size, size), Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    bigger.save(buffer, "PNG")
    return buffer.getvalue()


PICTURES = itertools.cycle([_picture(path) for path in FOX])


class FoxComfy(FakeComfyClient):
    """Each render is the next of the fox girl's frames."""

    def fetch_image(self, filename, subfolder, type):
        return next(PICTURES)


def fill(workbench, page: Page) -> dict[str, str]:
    """Renders, the frame set deer-walk (several versions) with its sheet and animation, Moss Imp
    and Old Tinker tied in the catalog, two boards, a quest, a level, a track, two clips; recipes
    on. Answers the ids the states' routes name: {area}, {quest}, {item}, {track}."""
    workbench.fakes.comfy = FoxComfy
    _cut_set(workbench.base)  # first: building deer-walk then makes that the current set
    built(workbench)
    turn(workbench, recipes=True, voices=True)
    for picked in ([0, 1], [0, 1, 2], [0, 2], [0, 1, 2]):  # versions, the newest whole
        post_json(workbench.base, "/build/pick/save", {"indices": picked})
    put_json(workbench.base, "/generate/pipeline", {"pipeline": "global:flux.json"})
    post_json(workbench.base, "/prompt-library/add", {"prompts": LIBRARY})
    _board(workbench.base)
    _ideas_first(workbench.base, page)
    _cast(workbench.base)
    _level(workbench, page)  # first: it makes the area the quest's step is in
    _quest(workbench, page)
    _track(workbench)
    _clips(workbench)
    return ids(workbench.base)


def _cut_out(path: Path, size: int = 384) -> Image.Image:
    """The fox girl's frame at ``path`` with the white around her see-through."""
    with Image.open(io.BytesIO(_picture(path, size))) as opened:
        cut = opened.convert("RGBA")
    for corner in ((0, 0), (size - 1, 0), (0, size - 1), (size - 1, size - 1)):
        ImageDraw.floodfill(cut, corner, (0, 0, 0, 0), thresh=40)
    return cut


def fill_cut_outs(workbench) -> dict[str, str]:
    """Renders of the fox girl with nothing behind her, each of another height: what a contact
    sheet at one scale takes, and on their white it only says it does not."""
    sizes = itertools.cycle((384, 300, 344))

    class CutOutComfy(FakeComfyClient):
        def fetch_image(self, filename, subfolder, type):
            size = next(sizes)
            whole = Image.new("RGBA", (384, 384), (0, 0, 0, 0))
            whole.paste(_cut_out(FOX[0], size), ((384 - size) // 2, 384 - size))
            buffer = io.BytesIO()
            whole.save(buffer, "PNG")
            return buffer.getvalue()

    workbench.fakes.comfy = CutOutComfy
    built(workbench)
    return {}


def _cut_set(base: str) -> None:
    """fox-cut: three of the fox girl's frames with the white around her see-through, for edit's
    selection tiles, which picture a frame's edges (on deer-walk, still on white, they are greyed)."""
    folder = Path(tempfile.mkdtemp(prefix="fox-cut-"))
    for n, path in enumerate(FOX[:3]):
        _cut_out(path).save(folder / f"cut_{n}.png")
    post_json(
        base, "/build/frames/import", {"source": "folder", "path": str(folder), "name": "fox-cut"}
    )


LIBRARY = [
    {"prompt": "a fox girl with orange hair and a teal scarf, 16-bit pixel art", "label": "fox girl", "tags": ["hero"]},
    {"prompt": "a moss imp, small and green, holding a twig", "label": "moss imp", "tags": ["enemy"]},
    {"prompt": "the mill yard at dusk, warm light, side view", "label": "mill yard", "tags": ["level"]},
]  # fmt: skip


def _ideas_first(base: str, page: Page) -> None:
    """Making "the world" opened it; the first board, with the work on it, is the one shown."""
    page.goto(base + "/#/board")
    page.locator(".bd-tabs .run-tab", has=page.locator(".rt-name", has_text="ideas")).locator(
        ".rt-open"
    ).click()
    expect(page.locator('[data-id="n2"]')).to_be_visible()


def ids(base: str) -> dict[str, str]:
    catalog = get_json(base, "/catalog.json")
    story = get_json(base, "/story/overview.json")
    images = get_json(base, "/generate/images.json")["images"]
    quests = [q for act in story["acts"] for q in act["quests"]]
    return {
        "area": str(catalog["areas"][0]["id"]),
        "quest": str(quests[0]["id"]),
        "item": str(images[0]["id"]),
        "track": str(next(image["id"] for image in images if image.get("media") == "audio")),
    }


def _board(base: str) -> None:
    _, fox = post_json(base, "/board/picture", {"upload": upload("fox.png", _picture(FOX[2], 240))})
    items = [
        {"id": "g1", "kind": "group", "x": 40, "y": 40, "w": 560, "h": 400, "name": "the fox girl"},
        {"id": "fox", "kind": "picture", "x": 70, "y": 90, "w": 180, "h": 180,
         "source": fox["source"], "name": "fox girl", "group": "g1"},
        {"id": "n1", "kind": "note", "x": 290, "y": 90, "w": 280, "h": 120,
         "text": "a fox girl, orange hair, teal scarf", "group": "g1"},
        {"id": "sw", "kind": "swatch", "x": 70, "y": 320, "w": 200, "h": 46,
         "colours": ["#c84b2c", "#f0bb5a", "#2b6f6b", "#1d2b3a"], "group": "g1"},
        {"id": "n2", "kind": "note", "x": 680, "y": 60, "w": 240, "h": 120,
         "text": "walks, idles, a short attack"},
        {"id": "n3", "kind": "note", "x": 680, "y": 300, "w": 240, "h": 120,
         "text": "the mill yard: first level"},
    ]  # fmt: skip
    edges = [{"id": "e1", "from": "n2", "to": "n3", "label": "where she learns it"}]
    status, answer = put_json(base, "/board/board.json", {"items": items, "edges": edges})
    assert status == 200, answer
    post_json(base, "/board/boards", {"name": "the world"})


def _cast(base: str) -> None:
    """Old Tinker has a portrait, the last render kept, so a variation of him is asked in the bar;
    Moss Imp has none."""
    render = get_json(base, "/generate/images.json")["images"][-1]
    post_json(base, "/assets/state", {"ids": [render["id"]], "state": "kept"})
    kept = get_json(base, "/library.json?kind=still")["entries"][0]
    portrait = {"kind": "library", "ref": kept["id"]}
    post_json(
        base,
        "/catalog/characters/save",
        {"name": "Old Tinker", "role": "npc", "portrait": portrait},
    )
    named = {c["name"]: c["id"] for c in get_json(base, "/catalog.json")["characters"]}
    post_json(
        base,
        "/catalog/relations/save",
        {"from_id": named["Old Tinker"], "to_id": named["Moss Imp"], "kind": "mentor",
         "label": "", "mutual": False},
    )  # fmt: skip


def _track(workbench) -> None:
    """One track, for the viewer's track player; before the clips, so they stay the newest."""
    workbench.fakes.comfy = TrackComfyClient
    seed_prompts(workbench, 1, "a cosy forest tavern theme, lute and soft flute")
    post_json(workbench.base, "/generate/queue", {"workflow": "flux.json", "images_per_prompt": 1})
    workbench.fakes.comfy = FoxComfy


def _clips(workbench) -> None:
    """Two clips of the fox girl, rendered last so the first renders stay pictures."""
    MediaComfyClient._bytes = {"video": long_clip(tuple(FOX))}
    workbench.fakes.comfy = MediaComfyClient
    seed_prompts(workbench, 2, "the fox girl walks")
    post_json(workbench.base, "/generate/queue", {"workflow": "flux.json", "images_per_prompt": 1})
    workbench.fakes.comfy = FoxComfy


def _quest(workbench, page: Page) -> None:
    page.goto(workbench.base + "/#/story")
    page.get_by_role("button", name="make a quest").click()
    dialog = page.get_by_role("dialog", name="new quest")
    dialog.get_by_role("textbox", name="quest name").fill("the miller's key")
    dialog.get_by_role("button", name="make the quest").click()
    card = page.locator(".story-card")
    expect(card).to_contain_text("the miller's key")
    card.get_by_role("button", name="step", exact=True).click()
    form = page.get_by_role("region", name="step 1")
    form.get_by_role("textbox", name="goal").fill("talk to the miller")
    form.get_by_role("textbox", name="goal").blur()
    form.get_by_role("combobox", name="where").click()
    page.get_by_role("option", name=re.compile(r"^Whispering Woods")).click()
    page.keyboard.press("Escape")
    expect(form).to_have_count(0)


def _level(workbench, page: Page) -> None:
    page.goto(workbench.base + "/#/levels")
    page.get_by_role("button", name="make a level").click()
    dialog = page.get_by_role("dialog", name="new level")
    dialog.get_by_role("textbox", name="name").fill("Whispering Woods 1-1")
    dialog.get_by_role("button", name="make the level").click()
    expect(page.locator(".lv-title")).to_have_text("Whispering Woods 1-1")
    page.locator(".lv-list-foot").get_by_role("button", name="+ add").click()
    page.get_by_role("menuitem", name="character or NPC…").click()
    page.locator(".lv-slot").filter(has_text="Moss Imp").click()
    expect(page.locator(".lv-sprite")).to_have_count(1)
    page.locator(".lv-list-foot").get_by_role("button", name="+ add").click()
    page.get_by_role("menuitem", name="marker").click()
    expect(page.locator(".lv-saved")).to_have_text("saved")
