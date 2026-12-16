"""A variant of a picture (make from canvas 2026-11-15, 2A + 2B; since TODO canvas 2026-11-18, E1,
edit… with its words switched to *rewrite its prompt*): the edit dialog opens holding the prompt
that made the picture, to be changed; its renders are `<label> · variant`, followed by
the jobs pill like every make dialog; and "open in generate" makes the picture and the prompt a
row of a tab whose pipeline takes a picture. The fake ComfyUI answers every edit."""

from __future__ import annotations

import json
import re

from conftest import capture_comfy, get_json, post_json
from make.test_source_images import _edit_pipeline, _img2img
from playwright.sync_api import expect

from e2e.conftest import eventually, open_jobs, render_options
from e2e.gallery.test_add_to_catalog import _gallery

SNOW = ", covered in snow"


def _edit(page, at=2):
    """Tile `at`'s edit… (TODO canvas 2026-11-18, E1: once a variant… and edit with a
    pipeline…), the dialog's words switch, and the dialog (named by the way its words are)."""
    page.locator(".gallery-tile").nth(at).click(button="right")
    page.get_by_role("menuitem", name="edit…").click()
    dialog = page.locator(".fedit")
    return dialog, dialog.get_by_role("group", name="what you write")


def _variant(page, at=2):
    """The edit dialog of tile `at` rewriting its prompt (a variant), its prompt box once the
    picture's prompt is in it, and that prompt."""
    _, words = _edit(page, at)
    words.get_by_role("button", name="rewrite its prompt").click()
    dialog = page.get_by_role("dialog", name=re.compile("^a variant of"))
    box = dialog.get_by_label(re.compile("^prompt · the words that made it"))
    expect(box).to_have_value(re.compile("a sprite variation"))
    return dialog, box, box.input_value()


def test_the_words_switch_keeps_each_text_is_remembered_and_takes_one_picture_for_a_prompt(
    workbench, page, tmp_path
):
    _img2img(workbench, tmp_path)
    _gallery(workbench, page)
    dialog, words = _edit(page)
    say = words.get_by_role("button", name="say what to change")
    prompt = words.get_by_role("button", name="rewrite its prompt")
    # Before any choice the words say what to change: an edit, as edit with a pipeline was.
    expect(say).to_have_attribute("aria-pressed", "true")
    expect(page.get_by_role("dialog", name="edit 1 render with a pipeline")).to_be_visible()
    expect(dialog).to_contain_text("what to change, the rest stays")
    expect(dialog.get_by_role("button", name="open in generate →")).to_have_count(0)
    dialog.get_by_label("instruction").fill("holding a staff")

    # Rewriting its prompt is the variant: its own prompt, its own title, button and foot.
    prompt.click()
    expect(page.get_by_role("dialog", name=re.compile("^a variant of"))).to_be_visible()
    box = dialog.get_by_label(re.compile("^prompt · the words that made it"))
    expect(box).to_have_value(re.compile("a sprite variation"))
    expect(dialog).to_contain_text("change what should differ")
    expect(dialog.get_by_role("button", name=re.compile(r"^render \d+ variants?$"))).to_be_visible()
    expect(dialog.get_by_role("button", name="open in generate →")).to_be_visible()
    box.fill("a fox in the snow")
    # Each way keeps its own words.
    say.click()
    expect(dialog.get_by_label("instruction")).to_have_value("holding a staff")
    prompt.click()
    expect(box).to_have_value("a fox in the snow")
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)

    # The way chosen last is the person's, so another picture opens on its prompt.
    eventually(
        lambda: (
            get_json(workbench.base, "/preferences.json")["global"].get("picture_edit.words")
            == "prompt"
        )
    )
    dialog, words = _edit(page, 3)
    expect(words.get_by_role("button", name="rewrite its prompt")).to_have_attribute(
        "aria-pressed", "true"
    )
    page.keyboard.press("Escape")

    # Two pictures have a prompt each: the words say what to change, a prompt is not offered.
    page.locator(".gallery-tile").nth(0).click()
    page.locator(".gallery-tile").nth(1).click(modifiers=["Control"])
    page.get_by_role("group", name="selected images").get_by_role("button", name="more").click()
    page.get_by_role("menuitem", name="edit…").click()
    two = page.get_by_role("dialog", name="edit 2 renders with a pipeline")
    words = two.get_by_role("group", name="what you write")
    expect(words.get_by_role("button", name="say what to change")).to_have_attribute(
        "aria-pressed", "true"
    )
    expect(words.get_by_role("button", name="rewrite its prompt")).to_be_disabled()
    expect(words.get_by_role("button", name="rewrite its prompt")).to_have_attribute(
        "title", "takes one picture: each picture has its own prompt"
    )


def test_a_variant_opens_on_the_pictures_prompt_and_its_renders_are_followed(
    workbench, page, tmp_path
):
    _img2img(workbench, tmp_path)
    _gallery(workbench, page)
    dialog, box, own = _variant(page)
    expect(dialog).to_contain_text("its own prompt is filled in")

    # Changed, the prompt can be put back; the writer drafts another from the picture's own.
    back = dialog.get_by_role("button", name="back to its prompt")
    expect(back).to_be_disabled()
    box.fill("something else")
    back.click()
    expect(box).to_have_value(own)
    dialog.get_by_role("button", name="draft with the writer").click()
    expect(box).not_to_have_value(own)
    box.fill(own + SNOW)

    render_options(dialog).get_by_role("group", name="seeds").get_by_role(
        "button", name="2"
    ).click()
    dialog.get_by_role("button", name="render 2 variants").click()
    expect(dialog).to_have_count(0)
    toast = page.locator(".toast", has_text="rendering 2 variants")
    expect(toast.get_by_role("button", name="see the variants…")).to_be_visible()

    # The session is kept with the project: after a reload the pill's strip opens the results.
    eventually(lambda: "dialogs.index" in json.dumps(get_json(workbench.base, "/preferences.json")))
    page.reload()
    strip = open_jobs(page).locator(".jstrip")
    expect(strip).to_contain_text("a variant of")
    strip.get_by_role("button", name="see the variants…").click()
    # No results step (gaps canvas 6B): they wait in assets, under a band that names the picture.
    band = page.locator(".source-group")
    expect(band.locator(".gallery-tile")).to_have_count(2, timeout=20000)
    expect(band.locator(".group-head")).to_contain_text("variants of")
    expect(band.locator(".group-source")).to_have_js_property("complete", True)
    expect(dialog).to_have_count(0)
    expect(band.get_by_role("button", name="drop the rest")).to_have_count(0)

    images = get_json(workbench.base, "/generate/images.json")["images"]
    variants = [i for i in images if "variant" in (i.get("tags") or [])]
    assert len(variants) == 2
    assert all(i["label"].endswith(" · variant") for i in variants)
    assert all(i["prompt"] == own + SNOW and i["edit"]["variant"] for i in variants)
    assert len({i["edit"]["image"] for i in variants}) == 1

    # One kept, the rest of the group is dropped in one go; again opens on the words asked.
    band.locator(".gallery-tile").first.hover()
    band.locator(".gallery-tile").first.get_by_role("button", name=re.compile("^keep")).click()
    band.get_by_role("button", name="drop the rest").click()
    expect(page.locator(".toast", has_text="dropped 1")).to_be_visible()
    waiting = get_json(workbench.base, "/assets.json?q=state:review+tag:variant")["entries"]
    assert waiting == []


def _kept_session(workbench):
    """The one dialog session the open project keeps, and its slot."""
    project = get_json(workbench.base, "/preferences.json")["project"] or {}
    slots = project.get("dialogs.index") or []
    return (slots[0], project.get(f"dialogs.{slots[0]}")) if len(slots) == 1 else (None, None)


def _as_before(session):
    """A variant session as it was kept before edit… was one entry: `variant:<key>`, its asked
    words with no `variant`."""
    key = session["key"]
    asked = {k: v for k, v in session["state"]["asked"].items() if k != "variant"}
    runs = {k.replace("edit:", "variant:", 1): v for k, v in session["runs"].items()}
    props = {**session["props"], "variant": True}
    return {
        **session,
        "id": f"variant:{key}",
        "kind": "variant",
        "state": {"asked": asked},
        "props": props,
        "runs": runs,
    }


def test_a_variant_session_from_before_still_reopens_and_asks_again_as_a_variant(
    workbench, page, tmp_path
):
    _img2img(workbench, tmp_path)
    _gallery(workbench, page)
    dialog, _box, own = _variant(page)
    render_options(dialog).get_by_role("group", name="seeds").get_by_role(
        "button", name="1"
    ).click()
    dialog.get_by_role("button", name="render 1 variant").click()
    expect(dialog).to_have_count(0)

    # Asked as a prompt, the pictures' one session (`edit:`) says it was a variant.
    def finished():
        _slot, session = _kept_session(workbench)
        return bool(session and session["runs"]) and all(
            r["made"] is not None for r in session["runs"].values()
        )

    eventually(finished, seconds=20)
    page.goto("about:blank")
    slot, session = _kept_session(workbench)
    assert session["kind"] == "edit" and session["state"]["asked"]["variant"] is True
    post_json(workbench.base, "/preferences", {"values": {f"dialogs.{slot}": _as_before(session)}})
    post_json(
        workbench.base, "/preferences", {"values": {"picture_edit.words": "say"}, "scope": "global"}
    )

    page.goto(workbench.base + "/#/board")
    strip = open_jobs(page).locator(".jstrip")
    expect(strip).to_contain_text("a variant of")
    strip.get_by_role("button", name="see the variants…").click()
    band = page.locator(".source-group")
    expect(band.locator(".gallery-tile")).to_have_count(1, timeout=20000)
    expect(band.locator(".group-head")).to_contain_text("variants of")
    # Again, with changes: the same way (its prompt), though the words last chosen say.
    band.get_by_role("button", name="again, with changes…").click()
    again = page.get_by_role("dialog", name=re.compile("^a variant of"))
    expect(again.get_by_label(re.compile("^prompt · the words that made it"))).to_have_value(own)


def test_each_picture_says_what_it_gets_and_generate_s_knobs_go_with_the_variant(
    workbench, page, tmp_path
):
    # Variant canvas VA: the picture worked on is the render; a reference starts with nothing
    # and can take another picture; the render options carry the size and the parameters.
    _edit_pipeline(workbench, tmp_path)
    clients = capture_comfy(workbench)
    _gallery(workbench, page)
    dialog, _, _ = _variant(page)

    rows = dialog.locator(".fedit-slot")
    expect(rows).to_have_count(2)
    expect(rows.first).to_contain_text("← the render · edited")
    gets = dialog.get_by_role("group", name="what Load Image gets")
    expect(gets.get_by_role("button", name="nothing")).to_have_attribute("aria-pressed", "true")
    expect(rows.nth(1)).to_contain_text("left empty, it is taken out")
    gets.get_by_role("button", name="another picture…").click()
    picker = page.get_by_role("dialog", name="choose Load Image")
    picker.locator(".ptile-pick").first.click()
    expect(picker).to_have_count(0)
    expect(gets.get_by_role("button", name="another picture…")).to_have_attribute(
        "aria-pressed", "true"
    )
    expect(rows.nth(1).locator(".fedit-slot-pick img")).to_be_visible()

    options = render_options(dialog)
    expect(options.get_by_role("combobox", name="size")).to_have_attribute(
        "placeholder", "as the source"
    )
    options.get_by_role("combobox", name="size").fill("640x320")
    options.get_by_label("steps", exact=True).fill("9")
    head = dialog.get_by_role("button", name=re.compile("^render options"))
    expect(head).to_contain_text("640×320")
    expect(head).to_contain_text("9 steps")
    dialog.get_by_role("button", name=re.compile(r"^render \d+ variants?$")).click()
    expect(dialog).to_have_count(0)

    eventually(lambda: bool(clients) and bool(clients[-1].graphs), seconds=20)
    graph = clients[-1].graphs[-1]
    assert graph["21"]["inputs"]["image"].startswith("asset-workbench-")
    assert (graph["5"]["inputs"]["width"], graph["5"]["inputs"]["height"]) == (640, 320)
    assert graph["3"]["inputs"]["steps"] == 9


def test_open_in_generate_makes_the_picture_and_the_prompt_a_row(workbench, page, tmp_path):
    ref = _img2img(workbench, tmp_path)
    _gallery(workbench, page)
    dialog, box, own = _variant(page)
    box.fill(own + SNOW)
    dialog.get_by_role("button", name="open in generate →").click()
    expect(dialog).to_have_count(0)

    # No open tab's pipeline takes a picture, so the row is a new tab's, on the one that does.
    toast = page.locator(".toast", has_text="a variant is row 01")
    expect(toast).to_contain_text("its picture as the source, its prompt as the words")
    expect(toast.get_by_role("button", name="render it")).to_be_visible()
    row = page.locator(".prow")
    expect(row).to_have_count(1)
    expect(row).to_contain_text(own + SNOW)
    expect(row.locator(".row-source")).to_contain_text("from a picture")
    expect(row.get_by_role("button", name="change picture")).to_be_visible()

    tabs = get_json(workbench.base, "/generate/tabs")
    active = next(tab for tab in tabs["tabs"] if tab["id"] == tabs["active"])
    assert active["pipeline"] == ref and len(tabs["tabs"]) == 2

    def kept():
        # Saved as edited: a moment after the row joined the list.
        prompts = get_json(workbench.base, "/prompts.json")["prompts"]
        return [p["prompt"] for p in prompts] == [own + SNOW] and prompts[0]["source"][
            "prompt"
        ] == own

    eventually(kept)
    (prompt,) = get_json(workbench.base, "/prompts.json")["prompts"]
    held = {i["id"] for i in get_json(workbench.base, "/generate/images.json")["images"]}
    assert prompt["source"]["render_id"] in held and prompt["label"].startswith("variant · ")
