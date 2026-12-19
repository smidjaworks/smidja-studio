"""The ask bar (in the window canvas 2026-12-16, rows a and b): the assets' selection bar takes what
should change on the pictures selected, with no dialog. The results land beside their picture while
the bar waits for the next words; how it renders is a panel over the bar. The fake ComfyUI answers."""

from __future__ import annotations

import re

from conftest import FakeComfyClient, get_json, post_json
from make.test_source_images import _edit_pipeline, _img2img
from playwright.sync_api import expect

from e2e.conftest import eventually
from e2e.gallery.test_add_to_catalog import _gallery


def _tiles(page):
    return page.locator(".gallery-tile:not(.coming)")


def _ask(page, *indices):
    """The bar asking of the tiles picked, from the selection bar's *edit*."""
    for at, index in enumerate(indices):
        _tiles(page).nth(index).click(modifiers=["Control"] if at else [])
    page.get_by_role("group", name="selected images").get_by_role(
        "button", name="edit", exact=True
    ).click()
    bar = page.get_by_role("group", name="what to do with the selection")
    expect(bar.get_by_role("textbox")).to_be_focused()
    return bar


def _how(page, bar):
    """The panel over the bar, opened from its chip."""
    bar.get_by_role("button", name=re.compile(" · ")).click()
    return page.get_by_role("group", name="how it renders")


def _seeds(panel, count: int) -> None:
    panel.get_by_role("group", name="pictures").get_by_role("button", name=str(count)).click()


def _edits(workbench) -> list[dict]:
    images = get_json(workbench.base, "/generate/images.json")["images"]
    return [image for image in images if "edited" in (image.get("tags") or [])]


def test_words_and_enter_render_beside_the_picture_and_the_bar_waits_for_more(
    workbench, page, tmp_path
):
    _img2img(workbench, tmp_path)
    _gallery(workbench, page)
    before = _tiles(page).locator(".cap").all_inner_texts()
    bar = _ask(page, 2)
    expect(page.get_by_role("dialog")).to_have_count(0)
    expect(bar.get_by_role("button", name=re.compile(r"^render \d"))).to_be_disabled()
    _seeds(_how(page, bar), 2)
    words = bar.get_by_role("textbox")
    words.fill("holding a wooden staff")
    words.press("Enter")

    # Asked, the bar stays on the picture, empty for the next change.
    expect(words).to_have_value("")
    expect(words).to_have_attribute("placeholder", "what else should change?")
    expect(_tiles(page)).to_have_count(10, timeout=20000)
    expect(page.locator(".gallery-tile.coming")).to_have_count(0)
    edits = _edits(workbench)
    assert len(edits) == 2
    assert {edit["edit"]["instruction"] for edit in edits} == {"holding a wooden staff"}
    # By run, they are in the picture's own group, just after it.
    after = _tiles(page).locator(".cap").all_inner_texts()
    assert after[:3] == before[:3] and after[5:] == before[3:], after
    expect(page.locator(".source-group")).to_have_count(0)
    assert page.problems == []


def test_several_pictures_take_the_same_words_and_the_button_says_how_many(
    workbench, page, tmp_path
):
    _img2img(workbench, tmp_path)
    _gallery(workbench, page)
    bar = _ask(page, 0, 1)
    expect(bar).to_contain_text("2 pictures")
    _seeds(_how(page, bar), 2)
    bar.get_by_role("textbox").fill("seen from behind")
    bar.get_by_role("button", name="render 4").click()
    expect(_tiles(page)).to_have_count(12, timeout=20000)
    edits = _edits(workbench)
    assert len(edits) == 4
    assert len({edit["edit"]["image"] for edit in edits}) == 2


def test_the_words_keep_their_line_when_comfyui_is_down(workbench, page, tmp_path):
    _img2img(workbench, tmp_path)
    _gallery(workbench, page)
    bar = _ask(page, 1)
    words, go = bar.locator(".writer-idea"), bar.get_by_role("button", name=re.compile("^render"))
    before, foot = words.bounding_box(), go.bounding_box()
    assert before["y"] + before["height"] <= foot["y"]
    assert before["width"] > 0.95 * bar.bounding_box()["width"]

    class Down(FakeComfyClient):
        down = True

    workbench.fakes.comfy = lambda: Down()
    post_json(workbench.base, "/checks/comfyui/run", {})
    # Said where the chip was; the words are as wide and as tall as they were.
    expect(bar.get_by_text("ComfyUI is not answering")).to_be_visible(timeout=20000)
    expect(bar.locator(".fchip")).to_have_count(0)
    expect(go).to_be_disabled()
    after = words.bounding_box()
    assert (after["width"], after["height"]) == (before["width"], before["height"])


def test_esc_gives_the_actions_back_and_the_words_stay_with_the_picture(workbench, page, tmp_path):
    _img2img(workbench, tmp_path)
    _gallery(workbench, page)
    bar = _ask(page, 1)
    bar.get_by_role("textbox").fill("a red cloak")
    page.keyboard.press("Escape")
    expect(bar).to_have_count(0)
    expect(page.get_by_role("group", name="selected images")).to_contain_text("1 selected")
    # The x is in the middle of its button, so level with the count beside it.
    off = page.get_by_role("button", name="deselect").evaluate("""(button) => {
      const mid = (at) => { const box = at.getBoundingClientRect(); return (box.top + box.bottom) / 2; };
      return Math.abs(mid(button) - mid(button.querySelector("svg")));
    }""")
    assert off < 1

    expect(_ask(page, 3).get_by_role("textbox")).to_have_value("")
    page.keyboard.press("Escape")
    expect(_ask(page, 1).get_by_role("textbox")).to_have_value("a red cloak")


def test_the_panel_holds_the_settings_and_the_whole_prompt_goes_in_the_bar(
    workbench, page, tmp_path
):
    _edit_pipeline(workbench, tmp_path)
    _gallery(workbench, page)
    bar = _ask(page, 2)
    panel = _how(page, bar)
    _seeds(panel, 1)
    panel.get_by_role("button", name=re.compile(r"^\d+ more$")).click()
    panel.get_by_label("steps", exact=True).fill("9")
    chip = bar.locator(".fchip")
    expect(chip).to_contain_text("9 steps")
    panel.get_by_role("button", name="put it back").click()
    expect(chip).not_to_contain_text("steps")
    expect(bar.get_by_role("button", name="add a reference")).to_be_enabled()

    # Its own prompt in the bar instead: the render is a variant of it.
    bar.get_by_role("button", name="whole prompt").click()
    words = bar.get_by_role("textbox", name="the whole prompt")
    expect(words).to_have_value(re.compile("a sprite variation"))
    expect(bar).to_contain_text("this is the prompt it was made with")
    own = words.input_value()
    words.fill(own + " holding a staff")
    expect(bar.get_by_role("group", name="what you changed")).to_contain_text("holding a staff")
    bar.get_by_role("button", name="put it back").click()
    expect(words).to_have_value(own)
    words.fill("a fox in the snow")
    bar.get_by_role("button", name="render 1").click()

    def made():
        images = get_json(workbench.base, "/generate/images.json")["images"]
        return [i for i in images if i["prompt"] == "a fox in the snow" and i["edit"]["variant"]]

    eventually(lambda: len(made()) == 1, seconds=20)
    assert page.problems == []


def test_pointing_at_whole_prompt_reads_it_and_each_way_keeps_its_words(workbench, page, tmp_path):
    _img2img(workbench, tmp_path)
    _gallery(workbench, page)
    bar = _ask(page, 2)
    card = page.get_by_role("dialog", name="the whole prompt")
    whole = bar.get_by_role("button", name="whole prompt")
    whole.hover()
    expect(card).to_contain_text("a sprite variation")
    expect(card.get_by_role("button", name="copy")).to_be_visible()
    # It stays while the pointer is on it, and goes when the pointer leaves.
    # Over the bar, not over the words being typed.
    over = card.bounding_box()
    assert over["y"] + over["height"] <= bar.bounding_box()["y"]
    card.hover()
    page.wait_for_timeout(400)
    expect(card).to_be_visible()
    page.mouse.move(5, 5)
    expect(card).to_have_count(0)

    # The card is honest about a change typed: the prompt shown does not have it.
    bar.get_by_role("textbox").fill("a red scarf")
    whole.focus()
    expect(card).to_contain_text("your change is not in it")
    page.keyboard.press("Escape")
    expect(card).to_have_count(0)
    expect(bar).to_be_visible()

    whole.click()
    expect(card).to_have_count(0)
    prompt = bar.get_by_role("textbox", name="the whole prompt")
    prompt.fill("a fox in the rain")
    bar.get_by_role("button", name="a change", exact=True).click()
    expect(bar.get_by_role("textbox")).to_have_value("a red scarf")
    whole.click()
    expect(prompt).to_have_value("a fox in the rain")


def test_several_pictures_have_no_one_prompt_to_write(workbench, page, tmp_path):
    _img2img(workbench, tmp_path)
    _gallery(workbench, page)
    whole = _ask(page, 0, 1).get_by_role("button", name="whole prompt")
    expect(whole).to_be_disabled()
    expect(whole).to_have_attribute("title", "each picture has its own prompt; choose one")
