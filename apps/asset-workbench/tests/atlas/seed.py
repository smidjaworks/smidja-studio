"""A game with work in every place, for the atlas's filled states: real pictures (the fox girl's
frames from the tools' examples) where the fake ComfyUI would answer a 1 px square."""

from __future__ import annotations

import io
import itertools
import re
from pathlib import Path

from conftest import FakeComfyClient, board_change, group, note, put_op
from e2e.catalog.test_catalog_sheets import built
from e2e.core.test_features import turn
from PIL import Image
from playwright.sync_api import Page, expect

FOX = sorted(
    (Path(__file__).resolve().parents[4] / "tools/background-remover/examples/input").glob("*.png")
)


def _picture(path: Path) -> bytes:
    with Image.open(path) as opened:
        bigger = opened.convert("RGB").resize((384, 384), Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    bigger.save(buffer, "PNG")
    return buffer.getvalue()


PICTURES = itertools.cycle([_picture(path) for path in FOX])


class FoxComfy(FakeComfyClient):
    """Each render is the next of the fox girl's frames."""

    def fetch_image(self, filename, subfolder, type):
        return next(PICTURES)


BOARD = [
    group("g1", "the fox girl", x=40, y=40, w=520, h=340),
    note("n1", "a fox girl, orange hair, teal scarf", x=60, y=90, group="g1"),
    note("n2", "walks, idles, a short attack", x=300, y=90, group="g1"),
    note("n3", "warm oranges on teal; 16-bit pixel art", x=620, y=60),
    note("n4", "the mill yard: first level", x=620, y=240),
]


def fill(workbench, page: Page) -> None:
    """Renders, the frame set deer-walk with its sheet and animation, Moss Imp in the catalog, a
    board, a quest and a level; recipes on."""
    workbench.fakes.comfy = FoxComfy
    built(workbench)
    turn(workbench, recipes=True)
    status, answer = board_change(workbench.base, [put_op(item) for item in BOARD])
    assert status == 200, answer
    _level(workbench, page)  # first: it makes the area the quest's step is in
    _quest(workbench, page)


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
    expect(page.locator(".lv-saved")).to_have_text("saved")
