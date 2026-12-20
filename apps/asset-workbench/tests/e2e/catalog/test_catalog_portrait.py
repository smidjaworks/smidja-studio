"""A character's portrait on its page: the picture with its star and a full-size button, and a picker of
large pictures with the starred ones first. The library is filled through the real render and keep
routes, with a fake ComfyUI that answers with distinct pictures."""

from __future__ import annotations

import io
import re

from conftest import FakeComfyClient, get_json, post_json, seed_prompts
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import open_assets


def picture(colour):
    buffer = io.BytesIO()
    Image.new("RGBA", (96, 96), colour).save(buffer, "PNG")
    return buffer.getvalue()


class Colours(FakeComfyClient):
    made = 0

    def fetch_image(self, filename, subfolder, type):
        Colours.made += 1
        return picture((40 * (Colours.made % 6), 90, 160, 255))


def library_of_three(workbench, starred=(0,)):
    workbench.fakes.comfy = Colours
    seed_prompts(workbench, 3, "a fox girl")
    _, made = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    post_json(
        workbench.base, "/assets/state", {"ids": [i["id"] for i in made["images"]], "state": "kept"}
    )
    entries = get_json(workbench.base, "/library.json")["entries"]
    post_json(
        workbench.base,
        "/library/mark",
        {"ids": [entries[i]["id"] for i in starred], "starred": True},
    )
    return entries


def fox_girl(workbench, entry=None):
    body = {"name": "Fox Girl", "role": "player", "directions": 8}
    if entry:
        body["portrait"] = {"kind": "library", "ref": entry["id"]}
    return post_json(workbench.base, "/catalog/characters/save", body)[1]


def open_fold(page, name):
    """Opens a section of a character's details that starts folded (references, items)."""
    head = page.get_by_role("region", name=name, exact=True).locator(".fold-head")
    expect(head).to_be_visible()
    if head.get_attribute("aria-expanded") != "true":
        head.click()
    expect(head).to_have_attribute("aria-expanded", "true")


def open_characters(workbench, page):
    open_assets(page, workbench)
    page.locator(".place-catalog").click()
    page.get_by_role("tab", name=re.compile("^characters")).click()


def test_a_linked_portrait_shows_as_a_picture_with_its_star_and_the_list_shows_the_face(
    workbench, page
):
    entries = library_of_three(workbench, starred=(0,))
    fox_girl(workbench, entries[0])
    open_characters(workbench, page)

    tile = page.locator(".pt")
    expect(tile.locator("img.pic")).to_have_js_property("complete", True)
    assert tile.locator("img.pic").evaluate("(img) => img.naturalWidth") > 0
    expect(tile.locator(".bd.star")).to_contain_text("starred")
    expect(page.locator(".cat-item .avw img")).to_have_count(1)
    expect(page.locator(".cat-item .avw .mini")).to_have_count(1)
    expect(page.get_by_text(re.compile(r"library · [0-9a-f]{8}$"))).to_have_count(0)


def test_an_unstarred_portrait_says_so(workbench, page):
    entries = library_of_three(workbench, starred=(0,))
    fox_girl(workbench, entries[1])
    open_characters(workbench, page)

    expect(page.locator(".pt .bd.star")).to_contain_text("not starred")
    expect(page.locator(".cat-item .avw .mini")).to_have_count(0)


def test_the_corner_button_opens_the_portrait_at_full_size_and_escape_comes_back(workbench, page):
    entries = library_of_three(workbench)
    fox_girl(workbench, entries[0])
    open_characters(workbench, page)

    page.get_by_role("button", name="view the portrait at full size").click()
    viewer = page.get_by_role("dialog", name="image details")
    expect(viewer.locator("img.lbx-img")).to_have_attribute("src", re.compile(r"/library/image/"))
    expect(viewer).to_contain_text("portrait of Fox Girl")

    # Key listeners are attached after the first paint; give the viewer its moment.
    page.wait_for_timeout(300)
    page.keyboard.press("Escape")
    expect(viewer).to_have_count(0)
    expect(page.locator(".pt")).to_be_visible()


def test_the_picker_lists_the_starred_first_and_links_only_when_use_is_pressed(workbench, page):
    entries = library_of_three(workbench, starred=(2,))
    fox_girl(workbench)
    open_characters(workbench, page)

    page.get_by_role("button", name="choose a portrait…").click()
    dialog = page.get_by_role("dialog", name="choose a file to link")
    expect(dialog).to_contain_text("choose a portrait for Fox Girl")
    grid = dialog.locator(".ptile")
    expect(grid).to_have_count(len(entries))
    # The starred one leads, under its own heading, with its star.
    expect(dialog.locator(".pkr-grp").first).to_contain_text("Starred")
    expect(grid.first.locator(".ptile-star")).to_have_count(1)
    expect(dialog.get_by_role("button", name="use as portrait")).to_be_disabled()

    grid.nth(1).locator(".ptile-pick").click()
    expect(grid.nth(1)).to_have_class(re.compile("on"))
    assert get_json(workbench.base, "/catalog.json")["characters"][0]["portrait"] is None

    dialog.get_by_role("button", name="use as portrait").click()
    expect(page.locator(".pt img.pic")).to_have_count(1)
    # Choosing sets the form's field; save writes it, like every other field.
    # (The list's row reads "Fox Girl unsaved changes" meanwhile, so the button is named exactly.)
    page.get_by_role("button", name="save", exact=True).click()
    expect(page.get_by_text("saved Fox Girl")).to_be_visible()
    assert (
        get_json(workbench.base, "/catalog.json")["characters"][0]["portrait"]["kind"] == "library"
    )


def test_starred_only_narrows_the_picker_and_the_viewer_inside_it_can_use_a_picture(
    workbench, page
):
    library_of_three(workbench, starred=(0, 1))
    fox_girl(workbench)
    open_characters(workbench, page)
    page.get_by_role("button", name="choose a portrait…").click()
    dialog = page.get_by_role("dialog", name="choose a file to link")

    dialog.get_by_role("group", name="show").get_by_role(
        "button", name=re.compile("starred")
    ).click()
    expect(dialog.locator(".ptile")).to_have_count(2)

    dialog.locator(".ptile").first.hover()
    dialog.locator(".ptile").first.get_by_role("button", name="enlarge").click()
    viewer = page.get_by_role("dialog", name="image details")
    expect(viewer).to_contain_text("choose a portrait for Fox Girl")
    viewer.get_by_role("button", name="use as portrait").click()

    expect(dialog).to_have_count(0)
    expect(page.locator(".pt img.pic")).to_have_count(1)


def test_escape_in_the_viewer_closes_only_the_viewer_not_the_picker(workbench, page):
    library_of_three(workbench)
    fox_girl(workbench)
    open_characters(workbench, page)
    page.get_by_role("button", name="choose a portrait…").click()
    dialog = page.get_by_role("dialog", name="choose a file to link")
    dialog.locator(".ptile").first.hover()
    enlarge = dialog.locator(".ptile").first.get_by_role("button", name="enlarge")
    enlarge.click()
    expect(page.get_by_role("dialog", name="image details")).to_be_visible()
    # The viewer takes the focus as it opens and gives it back to the button as it closes.
    expect(page.get_by_role("dialog", name="image details")).to_be_focused()

    # Key listeners are attached after the first paint; give the viewer its moment.
    page.wait_for_timeout(300)
    page.keyboard.press("Escape")

    expect(page.get_by_role("dialog", name="image details")).to_have_count(0)
    expect(dialog).to_be_visible()
    expect(enlarge).to_be_focused()


def test_a_portrait_whose_file_is_gone_is_shown_as_such(workbench, page):
    fox_girl(workbench)
    character = get_json(workbench.base, "/catalog.json")["characters"][0]
    post_json(
        workbench.base,
        "/catalog/characters/save",
        {"id": character["id"], "portrait": {"kind": "library", "ref": "deadbeef"}},
    )
    open_characters(workbench, page)

    expect(page.locator(".pt.broken")).to_contain_text("the file is gone")
    expect(page.locator(".pt-cap")).to_contain_text("(missing)")
    page.get_by_role("button", name="clear").click()
    expect(page.get_by_role("button", name="choose a portrait…")).to_be_visible()
