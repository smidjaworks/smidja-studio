"""The real page, in a real browser: sprite-workbench's pages mounted in the shell.

Everything else here checks the server over HTTP. These load the page in Chrome
(through pytest-playwright) and do what a person does, which is the only way to
know the import map, the scoped stylesheet and the mounted pages work together.
Skipped when no browser is installed (see conftest.py).
"""

from __future__ import annotations

import re
import time

import pytest
from playwright.sync_api import expect

from conftest import get_json, post_json
from test_build import make_video

def eventually(check, seconds: float = 10.0) -> None:
    """Wait for a plain Python condition (a file on disk, a box's size) to hold."""
    end = time.time() + seconds
    while not check():
        assert time.time() < end, "timed out waiting for the condition"
        time.sleep(0.05)


PICK_THUMBS = '.grid img[src*="/build/pick/thumb/"]'


@pytest.fixture()
def built(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/prompts/save", {})
    _, rendered = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    ids = [image["id"] for image in rendered["images"][:3]]
    status, _ = post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"})
    assert status == 200
    return workbench


def rendered(workbench) -> list[str]:
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/prompts/save", {})
    _, result = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    return [image["id"] for image in result["images"]]


def built_and_saved(workbench) -> None:
    ids = rendered(workbench)[:3]
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"})
    assert post_json(workbench.base, "/build/pack/save", {"mode": "grid", "columns": 3})[0] == 200
    assert post_json(workbench.base, "/build/animate/save", {"format": "gif", "fps": 8})[0] == 200


# ---- the build pages mount in the shell ------------------------------------


def test_the_pick_page_mounts_in_the_shell_with_its_frames(built, page):
    page.goto(f"{built.base}/?stage=pick")

    expect(page.locator(".project.build-scope")).to_be_visible()
    expect(page.get_by_text("pick candidates")).to_be_visible()
    expect(page.locator(PICK_THUMBS)).to_have_count(3)
    # The shell around it: both halves of the chain, the seam, the set bar and the rail.
    for selector in (".step-group.make", ".step-group.build", ".step-seam", ".setbar-select", ".place-library"):
        expect(page.locator(selector)).to_be_visible()
    assert page.problems == []


@pytest.mark.parametrize("stage, title", [("pack", "pack sheet"), ("animate", "build animation")])
def test_the_other_build_pages_mount_too(built, page, stage, title):
    page.goto(f"{built.base}/?stage={stage}")

    expect(page.get_by_text(title).first).to_be_visible()
    assert page.problems == []


def test_the_edit_page_mounts_with_its_filmstrip(built, page):
    page.goto(f"{built.base}/?stage=edit")

    expect(page.locator(".filmstrip")).to_be_visible()
    expect(page.locator('img[src*="/build/edit/source/"]')).not_to_have_count(0)
    assert page.problems == []


def test_with_no_frame_set_the_build_steps_open_a_start_page(workbench, page):
    page.goto(f"{workbench.base}/?stage=pick")

    expect(page.locator(".start-build")).to_be_visible()
    for door in ("from a folder of images", "from a video", "from your renders"):
        expect(page.get_by_role("button", name=door)).to_be_visible()
    # No build step is locked: the build half can be entered with nothing made first.
    for step in ("pick", "edit", "pack", "animate"):
        expect(page.locator(".step").filter(has=page.locator(".step-name", has_text=re.compile(rf"^{step}$")))).to_be_enabled()
    assert page.problems == []


class _SecondLooksOdd:
    """A writer that answers the likeness check: the second frame is not like the rest."""

    def complete(self, messages):
        import json

        return json.dumps({"odd": [{"frame": 2, "reason": "eyes closed, no hair ornament"}], "agree": "face and outfit"})


def test_the_likeness_check_on_pick_tags_the_odd_frame_and_offers_to_unpick_it(workbench, page):
    ids = rendered(workbench)
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids[:4], "name": "deer-walk"})
    workbench.fakes.llm = _SecondLooksOdd
    page.goto(f"{workbench.base}/?stage=pick")
    expect(page.locator(PICK_THUMBS)).to_have_count(4)
    shown = page.locator(".grid .cell:not(.hidden)")

    likeness = page.get_by_role("region", name="likeness")
    likeness.get_by_role("button", name="check likeness of 4 frames").click()

    # The filter lands on the odd one: the grid shows it alone, tagged, with the reason beside it.
    odd_filter = likeness.get_by_role("button", name="odd ones out 1")
    expect(odd_filter).to_have_attribute("aria-pressed", "true", timeout=15000)
    expect(shown).to_have_count(1)
    expect(shown.locator(".flag")).to_have_text("odd")
    card = likeness.get_by_role("group", name="frame 2")
    expect(card).to_contain_text("#2 looks different from the rest")
    expect(card).to_contain_text("eyes closed, no hair ornament")
    expect(likeness).to_contain_text("they agree on face and outfit")

    # Picked, then unpicked from the card.
    expect(card.get_by_role("button", name="not picked")).to_be_disabled()
    shown.first.click()
    expect(shown.first).to_have_class(re.compile(r"\bselected\b"))
    card.get_by_role("button", name="unpick it").click()
    expect(shown.first).not_to_have_class(re.compile(r"\bselected\b"))

    likeness.get_by_role("button", name="all 4").click()
    expect(shown).to_have_count(4)

    # Said to be fine, it is no longer odd.
    likeness.get_by_role("button", name="odd ones out 1").click()
    card.get_by_role("button", name="it is fine").click()
    expect(shown).to_have_count(4)
    expect(page.locator(".grid .flag")).to_have_count(0)
    expect(likeness.get_by_role("button", name="odd ones out 0")).to_be_disabled()
    assert page.problems == []


def test_with_three_or_more_picked_the_likeness_check_compares_only_those(workbench, page):
    ids = rendered(workbench)
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids[:5], "name": "deer-walk"})
    workbench.fakes.llm = _SecondLooksOdd
    page.goto(f"{workbench.base}/?stage=pick")
    cells = page.locator(".grid .cell")
    expect(cells).to_have_count(5)
    # The page opens with the suggestions picked; start from none.
    page.get_by_role("button", name="clear").click()
    expect(page.locator(".grid .cell.selected")).to_have_count(0)
    for at in (0, 2, 4):
        cells.nth(at).click()

    page.get_by_role("button", name="check likeness of 3 picked").click()

    # The second of the three checked is frame 3.
    card = page.get_by_role("region", name="likeness").get_by_role("group", name="frame 3")
    expect(card).to_contain_text("#3 looks different from the rest", timeout=15000)
    expect(card.get_by_role("button", name="unpick it")).to_be_enabled()
    assert page.problems == []


# ---- the hand-off ----------------------------------------------------------


def test_a_person_can_select_renders_build_a_set_and_land_on_pick(workbench, page):
    rendered(workbench)

    page.goto(f"{workbench.base}/?stage=gallery")
    for index in range(3):
        page.locator(".gallery-tile .thumb img").nth(index).click()
    page.locator(".bulk-build").click()

    sheet = page.locator(".dialog.wide")
    expect(sheet).to_contain_text("build sprites from 3 images")
    # The suggested name lands from a fetch; typing into the box before it does can
    # have it inserted in front of the text ("framesdeer-walk"), so wait for it.
    expect(sheet.locator(".handoff-free")).to_have_text("free")
    sheet.get_by_label("frame set name").fill("deer-walk")
    sheet.locator(".dialog-footer .btn.filled").click()

    # It lands on pick, with the new set in the bar and its three frames.
    expect(page.locator(".build-scope .stage-title")).to_be_visible()
    expect(page.get_by_text("pick candidates")).to_be_visible()
    expect(page.get_by_role("combobox", name="frame set")).to_have_attribute("data-value", "deer-walk")
    expect(page.locator(f".build-scope {PICK_THUMBS}")).to_have_count(3)
    expect(page.locator(".step.on .step-name")).to_have_text("pick")
    assert page.problems == []
    assert [s["name"] for s in get_json(workbench.base, "/build/frames/sets")["sets"]] == ["deer-walk"]


def test_a_name_typed_before_the_suggestion_arrives_is_not_overwritten(workbench, page):
    rendered(workbench)
    held = []
    # Hold the list of existing sets back, so the suggested name arrives after typing.
    page.route("**/build/frames/sets", lambda route: held.append(route))

    page.goto(f"{workbench.base}/?stage=gallery")
    page.locator(".gallery-tile .thumb img").first.click()
    page.locator(".bulk-build").click()
    name = page.locator(".dialog.wide").get_by_label("frame set name")
    name.fill("deer-walk")
    # Route handlers only run while the page is being driven, so wait through it.
    for _ in range(100):
        if held:
            break
        page.wait_for_timeout(50)
    assert held, "the sets request never went out"
    held[0].continue_()

    expect(page.locator(".handoff-free")).to_have_text("free")
    expect(name).to_have_value("deer-walk")


def test_the_sheet_refuses_a_taken_name_until_add_or_replace_is_chosen(workbench, page):
    ids = rendered(workbench)
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids[:2], "name": "frames"})

    page.goto(f"{workbench.base}/?stage=gallery")
    page.locator(".gallery-tile .thumb img").nth(0).click()
    page.locator(".gallery-tile .thumb img").nth(2).click()
    page.locator(".bulk-build").click()

    sheet = page.locator(".dialog.wide")
    name = sheet.get_by_label("frame set name")
    build = sheet.locator(".dialog-footer .btn.filled")
    # The suggestion steps past the taken name; typing the taken one is blocked.
    expect(name).to_have_value("frames-2")
    name.fill("frames")
    expect(sheet.locator(".handoff-free")).to_have_text("taken")
    expect(build).to_be_disabled()
    expect(sheet).to_contain_text("that name is taken")

    sheet.locator(".handoff-side .fchip").nth(1).click()  # add to it
    expect(build).to_be_enabled()
    assert page.problems == []


# ---- the library and the activity rail -------------------------------------


def test_the_library_filters_by_kind_and_a_sheet_leads_back_to_its_frame_set(workbench, page):
    built_and_saved(workbench)

    page.goto(f"{workbench.base}/?stage=gallery")
    page.locator(".place-library").click()
    chips = page.locator(".lib-kinds .fchip")
    expect(chips).to_have_count(4)
    assert [" ".join(text.split()) for text in chips.all_inner_texts()] == [
        "all 2", "stills 0", "sheets 1", "animations 1",
    ]

    chips.nth(2).click()  # sheets
    expect(page.locator(".gallery-grid .gallery-tile")).to_have_count(1)
    expect(page.locator(".kind-badge")).to_have_text("sheet")

    page.locator(".gallery-grid .gallery-tile .thumb").click()
    drawer = page.locator(".lib-drawer")
    for step in ("packed from", "frame set", "deer-walk", "1 frame of", "from the prompt"):
        expect(drawer).to_contain_text(step)

    page.locator(".lib-drawer-actions .btn.filled").click()
    expect(page.locator(".build-scope .stage-title")).to_be_visible()
    expect(page.get_by_role("combobox", name="frame set")).to_have_attribute("data-value", "deer-walk")
    assert page.problems == []


def open_activity(page):
    """The activity bar is closed until the title bar's button opens it."""
    page.get_by_role("button", name=re.compile(r"^activity")).click()
    expect(page.locator(".rail")).to_be_visible()
    settle(page)


def settle(page):
    """Wait out the drawer's slide-in, which moves its box while it runs."""
    page.wait_for_function("document.getAnimations().filter(a => a.animationName === 'rail-in').length === 0")


def test_the_activity_rail_lists_the_build_saves_in_blue_and_filters_them(workbench, page):
    built_and_saved(workbench)

    page.goto(f"{workbench.base}/?stage=pack")
    open_activity(page)
    labels = page.locator(".rl-label")
    expect(labels).not_to_have_count(0)
    texts = labels.all_inner_texts()
    assert any(text.startswith("animated") for text in texts)
    assert any(text.startswith("packed") for text in texts)
    assert any(text.startswith("built a set of 3") for text in texts)
    assert page.locator(".rl-node.build").count() >= 3

    page.locator(".rl-filter .rl-count").nth(3).click()  # build
    expect(labels).to_have_count(3)
    assert all(text.split()[0] in ("built", "packed", "animated") for text in labels.all_inner_texts())
    assert page.problems == []


def test_the_activity_bar_takes_no_width_while_closed_and_opens_over_the_stage(workbench, page):
    built_and_saved(workbench)

    page.goto(f"{workbench.base}/?stage=pack")
    expect(page.locator(".rail")).to_have_count(0)
    stepper, stage = (page.locator(s).bounding_box() for s in (".stepper", ".work-main"))
    # The places rail takes the window's left edge; beside it the step bar and the stage have the rest.
    places = page.locator(".places").bounding_box()["width"]
    width = page.evaluate("document.documentElement.clientWidth")
    # Closed, the stage has all of that width and the step bar spans it.
    assert stage["width"] == width - places and stepper["x"] == places and stepper["width"] == width - places
    assert page.evaluate("(() => { const s = document.querySelector('.stepper'); return s.scrollWidth <= s.clientWidth; })()")

    open_activity(page)
    rail = page.locator(".rail").bounding_box()
    assert page.locator(".rail.overlay").count() == 1
    # A drawer on the right edge, under the step bar, that does not move the stage.
    assert rail["x"] + rail["width"] == width and rail["y"] == stepper["y"] + stepper["height"]
    assert page.locator(".work-main").bounding_box()["width"] == width - places

    page.keyboard.press("Escape")
    expect(page.locator(".rail")).to_have_count(0)
    page.get_by_role("button", name=re.compile(r"^activity")).click()
    expect(page.locator(".rail")).to_be_visible()
    page.mouse.click(200, 400)  # outside the drawer
    expect(page.locator(".rail")).to_have_count(0)
    assert page.problems == []


def test_new_activity_shows_a_count_on_the_button_until_the_bar_has_been_open(workbench, page):
    rendered(workbench)  # two events: the prompts and the render

    page.goto(f"{workbench.base}/?stage=gallery")
    button = page.get_by_role("button", name=re.compile(r"^activity"))
    # A project opened for the first time starts at zero, not at its whole history. Wait for
    # the page to have recorded that, or the visit below would be a first visit as well.
    page.wait_for_function("Object.keys(localStorage).some(k => k.startsWith('asset-workbench:activity-seen:'))")
    expect(button.locator(".activity-badge")).to_have_count(0)

    post_json(workbench.base, "/prompts/generate", {"anchor": "a fox", "count": 3})
    post_json(workbench.base, "/prompts/save", {})
    page.goto(f"{workbench.base}/?stage=gallery")
    expect(button.locator(".activity-badge")).to_have_text("1")
    expect(button).to_have_attribute("aria-label", "activity, 1 new")

    button.click()
    expect(page.locator(".rail")).to_be_visible()
    page.keyboard.press("Escape")
    expect(button.locator(".activity-badge")).to_have_count(0)
    page.reload()
    expect(page.get_by_role("button", name=re.compile(r"^activity")).locator(".activity-badge")).to_have_count(0)
    assert page.problems == []


def test_a_pinned_activity_bar_docks_beside_the_stage_and_stays_pinned_after_a_reload(workbench, page):
    built_and_saved(workbench)

    page.goto(f"{workbench.base}/?stage=pack")
    open_activity(page)
    page.get_by_role("button", name="pin activity beside the page").click()
    expect(page.locator(".rail.docked")).to_be_visible()
    settle(page)
    width = page.evaluate("document.documentElement.clientWidth")
    rail, stage = (page.locator(s).bounding_box() for s in (".rail", ".work-main"))
    # Docked, the stage gives up exactly the bar's width and the two sit side by side.
    assert stage["x"] + stage["width"] == rail["x"] and rail["x"] + rail["width"] == width

    page.keyboard.press("Escape")
    expect(page.locator(".rail.docked")).to_be_visible()  # a pinned bar is part of the page
    page.reload()
    expect(page.locator(".rail.docked")).to_be_visible()

    page.get_by_role("button", name="unpin activity").click()
    expect(page.locator(".rail")).to_have_count(0)
    page.reload()
    expect(page.locator(".rail")).to_have_count(0)
    assert page.problems == []


# ---- starting from files, and the replace question --------------------------


def test_a_person_can_start_the_build_half_from_a_folder_of_images(workbench, page, tmp_path):
    from PIL import Image

    pics = tmp_path / "pics"
    pics.mkdir()
    for n in (1, 2, 10):
        Image.new("RGB", (16, 16), (n * 20, 50, 50)).save(pics / f"walk_{n}.png")

    page.goto(f"{workbench.base}/?stage=pick")
    page.get_by_role("button", name="from a folder of images").click()
    sheet = page.locator(".dialog.wide")
    sheet.get_by_label("path").fill(str(pics))
    sheet.get_by_label("path").press("Enter")
    expect(sheet.get_by_label("frame set name")).to_have_value("pics")
    sheet.locator(".dialog-footer .btn.filled").click()

    expect(page.locator(".build-scope .stage-title")).to_be_visible()
    expect(page.get_by_role("combobox", name="frame set")).to_have_attribute("data-value", "pics")
    expect(page.locator(f".build-scope {PICK_THUMBS}")).to_have_count(3)
    assert page.problems == []
    assert [s["name"] for s in get_json(workbench.base, "/build/frames/sets")["sets"]] == ["pics"]


def test_a_video_imports_from_the_page(workbench, page, tmp_path):
    make_video(tmp_path / "clip.mp4")

    page.goto(f"{workbench.base}/?stage=pick")
    page.get_by_role("button", name="from a video").click()
    sheet = page.locator(".dialog.wide")
    sheet.get_by_label("path").fill(str(tmp_path))
    sheet.get_by_label("path").press("Enter")
    sheet.locator(".import-list button", has_text="clip.mp4").click()
    expect(sheet.get_by_label("frame set name")).to_have_value("clip")
    sheet.locator(".dialog-footer .btn.filled").click()

    expect(page.locator(".build-scope .stage-title")).to_be_visible()
    expect(page.get_by_role("combobox", name="frame set")).to_have_attribute("data-value", "clip")
    assert page.problems == []


def test_a_refused_overwrite_asks_and_replace_sends_the_same_save_again(workbench, page):
    built_and_saved(workbench)  # a sheet and an animation are already on disk
    sheet = next((workbench.project / "out").rglob("deer-walk.png"))
    before = sheet.stat().st_mtime_ns

    page.goto(f"{workbench.base}/?stage=pack")
    save = page.get_by_role("button", name="save sheet")
    ask = page.locator(".replace-ask")

    save.click()
    expect(ask).to_contain_text("deer-walk.png already exists")

    # Keeping the old one closes the question and writes nothing.
    ask.get_by_role("button", name="keep the old one").click()
    expect(ask).to_have_count(0)
    assert sheet.stat().st_mtime_ns == before

    # Asking again and replacing sends the same save, allowed to overwrite.
    save.click()
    ask.get_by_role("button", name="replace", exact=True).click()
    expect(ask).to_have_count(0)
    eventually(lambda: sheet.stat().st_mtime_ns > before)
    # The refused first attempts are 409s by design; anything else would be a real error.
    assert [p for p in page.problems if not p.startswith("409 ")] == []


def test_the_pipeline_dialog_lists_scopes_and_the_choice_survives_a_reload(workbench, page):
    page.goto(f"{workbench.base}/?stage=pipeline")
    dialog = page.locator(".dialog[aria-label='choose a pipeline']")
    expect(dialog).to_be_visible()
    expect(dialog.get_by_role("region", name="this project")).to_contain_text("nothing imported")
    expect(dialog.get_by_role("region", name="global")).to_contain_text("flux.json")
    expect(dialog.get_by_role("region", name="starters")).to_contain_text("sdxl-txt2img.json")

    dialog.get_by_role("button", name=re.compile("flux.json")).click()
    dialog.get_by_role("button", name="use this pipeline").click()
    expect(dialog).to_have_count(0)
    eventually(lambda: get_json(workbench.base, "/generate/pipeline")["pipeline"] == "global:flux.json")

    page.reload()
    expect(page.locator(".preset.on.static")).to_contain_text("flux.json")
    assert page.problems == []


def test_the_generate_page_shows_only_the_latest_runs_images_grouped_by_prompt(workbench, page):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/prompts/save", {})
    put_status, _ = post_json(workbench.base, "/generate/pipeline", {"pipeline": "global:flux.json"}, method="PUT")
    assert put_status == 200
    # An earlier run, so the project holds more images than the page should show.
    post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})

    page.goto(f"{workbench.base}/?stage=generate")
    # The server remembers the newest run, so a fresh page shows that run, not the
    # whole project: the earlier 8 images are all there is to see.
    expect(page.locator(".rbox img")).to_have_count(8)
    expect(page.locator(".empty-line")).to_have_count(0)

    page.get_by_role("button", name=re.compile(r"^render \d+ images?$")).click()
    expect(page.locator(".job-title")).to_contain_text("Rendered 8 images from 8 prompts")
    expect(page.locator(".rprompt")).to_have_count(8)
    expect(page.locator(".rbox img")).to_have_count(8)
    assert len(get_json(workbench.base, "/generate/images.json")["images"]) == 16
    assert page.problems == []


def test_a_failed_tile_can_be_retried_and_joins_the_run(workbench, page):
    from conftest import FakeComfyClient

    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/prompts/save", {})
    post_json(workbench.base, "/generate/pipeline", {"pipeline": "global:flux.json"}, method="PUT")
    workbench.fakes.comfy = lambda: FakeComfyClient(fail={3})

    page.goto(f"{workbench.base}/?stage=generate")
    page.get_by_role("button", name=re.compile(r"^render \d+ images?$")).click()
    expect(page.locator(".job-title")).to_contain_text("Rendered 7 of 8: 1 failed")
    expect(page.locator(".rbox.failed")).to_have_count(1)

    workbench.fakes.comfy = lambda: FakeComfyClient()
    page.get_by_role("button", name="render the failed one again").click()
    expect(page.locator(".job-title")).to_contain_text("Rendered 8 images from 8 prompts")
    expect(page.locator(".rbox.failed")).to_have_count(0)
    expect(page.locator(".rbox img")).to_have_count(8)
    assert page.problems == []


def test_writing_prompts_while_a_render_runs_leaves_the_render_and_its_result_alone(workbench, page):
    import threading

    from conftest import FakeComfyClient, StreamingCompleter

    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/prompts/save", {})
    post_json(workbench.base, "/generate/pipeline", {"pipeline": "global:flux.json"}, method="PUT")
    release_render, release_prompts = threading.Event(), threading.Event()
    render_reached, prompts_reached = threading.Event(), threading.Event()

    def hold_the_second_image(n):
        if n == 2:
            render_reached.set()
            release_render.wait(20)

    def hold_the_first_chunk(n):
        if n == 0:
            prompts_reached.set()
            release_prompts.wait(20)

    workbench.fakes.comfy = lambda: FakeComfyClient(on_wait=hold_the_second_image)
    workbench.fakes.llm = lambda: StreamingCompleter(on_chunk=hold_the_first_chunk)

    page.goto(f"{workbench.base}/?stage=generate")
    page.get_by_role("button", name=re.compile(r"^render \d+ images?$")).click()
    assert render_reached.wait(10)

    # Off to the prompts step, and write more while the render is held mid-way.
    page.locator(".step").filter(has=page.locator(".step-name", has_text=re.compile(r"^prompts$"))).click()
    page.get_by_role("button", name=re.compile(r"add \d+ prompts")).click()
    assert prompts_reached.wait(10)

    # Both jobs are live and neither is on screen, so each has its own strip.
    page.locator(".step").filter(has=page.locator(".step-name", has_text=re.compile(r"^pipeline$"))).click()
    expect(page.locator(".jstrips .jstrip")).to_have_count(2)

    release_prompts.set()
    expect(page.locator(".jstrips .jstrip")).to_have_count(1)  # the prompts finished; the render goes on
    release_render.set()
    expect(page.locator(".jstrips .jstrip")).to_have_count(0)
    page.locator(".step").filter(has=page.locator(".step-name", has_text=re.compile(r"^generate$"))).click()
    expect(page.locator(".job-title")).to_contain_text("Rendered 8 images from 8 prompts")
    expect(page.locator(".rbox img")).to_have_count(8)
    assert page.problems == []


def test_the_strip_reports_percent_time_left_and_a_slow_count_only_for_counted_jobs(workbench, page):
    page.goto(f"{workbench.base}/")
    detail = lambda job, idle: page.evaluate(
        "([job, idle]) => import('/state/progress.js').then((m) => m.stripDetail(job, idle))", [job, idle]
    )
    measuring = {"running": True, "stalled": False, "items": [], "total": 1280, "done": 412,
                 "elapsed_ms": 40000}

    moving = detail(measuring, 1000)
    assert moving["detail"] == "412 / 1,280 · 32% · about 01:24 left"
    assert moving["slow"] is False

    stuck = detail(measuring, 21000)
    assert stuck["slow"] is True and stuck["detail"].endswith("nothing new for 21 s")

    # Too early to trust a rate: the count alone, and nothing is promised.
    assert detail({**measuring, "elapsed_ms": 1500}, 0)["detail"] == "412 / 1,280"
    assert detail({**measuring, "done": 0}, 0)["detail"] == "0 / 1,280"

    # A render legitimately spends longer than 20 s on one image, so it is never "slow".
    rendering = {**measuring, "total": 8, "done": 2, "items": [{"image_index": 0, "status": "running", "step": 7, "steps": 20}]}
    shown = detail(rendering, 60000)
    assert shown["slow"] is False and shown["detail"] == "image 3 / 8 · step 7 / 20"
    assert page.problems == []


def test_a_long_error_still_leaves_the_retry_button_inside_its_tile(workbench, page):
    from comfy_batch.client import ComfyError
    from conftest import FakeComfyClient

    class Wordy(FakeComfyClient):
        def await_prompt(self, prompt_id, on_progress=None, on_node=None):
            if self.queued == 3:
                raise ComfyError("Prompt outputs failed validation: " + "KSampler: value not in list; " * 4)
            return super().await_prompt(prompt_id, on_progress, on_node)

    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/prompts/save", {})
    post_json(workbench.base, "/generate/pipeline", {"pipeline": "global:flux.json"}, method="PUT")
    workbench.fakes.comfy = lambda: Wordy()

    page.goto(f"{workbench.base}/?stage=generate")
    page.get_by_role("button", name=re.compile(r"^render \d+ images?$")).click()
    tile = page.locator(".rbox.failed")
    expect(tile).to_have_count(1)
    box, retry = tile.bounding_box(), tile.get_by_role("button", name=re.compile("Retry")).bounding_box()
    assert retry["y"] + retry["height"] <= box["y"] + box["height"] + 1
    assert page.problems == []


def test_a_page_opened_mid_render_waits_for_it_and_then_shows_its_result(workbench, page):
    import threading

    from conftest import FakeComfyClient

    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/prompts/save", {})
    post_json(workbench.base, "/generate/pipeline", {"pipeline": "global:flux.json"}, method="PUT")
    release, reached = threading.Event(), threading.Event()

    def hold_the_second(n):
        if n == 2:
            reached.set()
            release.wait(20)

    workbench.fakes.comfy = lambda: FakeComfyClient(on_wait=hold_the_second)
    # Started from elsewhere (another tab, say), so this page has no job of its own.
    threading.Thread(target=post_json, args=(workbench.base, "/generate/queue", {"workflow": "flux.json"}),
                     daemon=True).start()
    assert reached.wait(10)

    page.goto(f"{workbench.base}/?stage=generate")
    expect(page.get_by_text("in progress for this project")).to_be_visible()
    # Pressing render during a render queues another; the button says so.
    expect(page.get_by_role("button", name="queue ")).to_be_enabled()

    release.set()
    expect(page.locator(".job-title")).to_contain_text("Rendered 8 images from 8 prompts", timeout=15000)
    assert page.problems == []


def test_a_workflow_that_starts_from_a_picture_renders_once_one_is_chosen_from_the_gallery(workbench, page, tmp_path):
    from conftest import FakeComfyClient
    from test_source_images import _first_image, _img2img

    ref = _img2img(workbench, tmp_path)
    _first_image(workbench)  # something in the gallery to start from
    post_json(workbench.base, "/generate/pipeline", {"pipeline": ref}, method="PUT")
    clients = []
    workbench.fakes.comfy = lambda: (clients.append(FakeComfyClient()), clients[-1])[1]

    page.goto(f"{workbench.base}/?stage=generate")
    render = page.get_by_role("button", name=re.compile(r"^render \d+ images?$"))
    expect(page.get_by_text("starts from a picture")).to_be_visible()
    expect(render).to_be_disabled()

    page.get_by_role("button", name="choose from gallery").click()
    page.locator(".picker-tile").first.click()
    expect(page.locator(".source-thumb img")).to_have_count(1)
    expect(render).to_be_enabled()

    render.click()
    expect(page.locator(".job-title")).to_contain_text("Rendered 8 images from 8 prompts")
    assert len(clients[-1].uploads) == 1
    assert page.problems == []



def test_a_source_image_can_be_chosen_for_each_prompt_and_switched_back_to_one_for_all(workbench, page, tmp_path):
    from conftest import FakeComfyClient
    from test_source_images import _first_image, _img2img

    ref = _img2img(workbench, tmp_path)
    _first_image(workbench)  # eight images in the gallery, eight prompts
    post_json(workbench.base, "/generate/pipeline", {"pipeline": ref}, method="PUT")
    clients = []
    workbench.fakes.comfy = lambda: (clients.append(FakeComfyClient()), clients[-1])[1]

    page.goto(f"{workbench.base}/?stage=generate")
    render = page.get_by_role("button", name=re.compile(r"^render \d+ images?$"))
    page.get_by_role("button", name="one per prompt").click()
    expect(page.locator(".source-list li")).to_have_count(8)
    expect(render).to_be_disabled()

    for n in range(8):  # an image for every prompt; the selection moves down by itself
        page.locator(".filmstrip-side .picker-tile").nth(n).click()
        if n < 7:
            expect(render).to_be_disabled()
    expect(render).to_be_enabled()

    # Back to one image for all: nothing chosen there yet, so it asks again.
    page.get_by_role("button", name="same for every prompt").click()
    expect(render).to_be_disabled()
    page.get_by_role("button", name="one per prompt").click()
    expect(render).to_be_enabled()  # the eight choices were kept

    render.click()
    expect(page.locator(".job-title")).to_contain_text("Rendered 8 images from 8 prompts")
    assert len(clients[-1].uploads) == 8
    assert page.problems == []


def test_the_render_bar_states_the_cost_and_why_it_cannot_be_pressed(workbench, page, tmp_path):
    from test_source_images import _first_image, _img2img

    ref = _img2img(workbench, tmp_path)
    _first_image(workbench)
    post_json(workbench.base, "/generate/pipeline", {"pipeline": ref}, method="PUT")

    page.goto(f"{workbench.base}/?stage=generate")
    bar = page.get_by_role("region", name="render", exact=True)
    expect(bar).to_contain_text("8 prompts × 1 image = 8 renders")
    expect(bar).to_contain_text("choose a source image")

    page.get_by_label("images per prompt").fill("2")
    expect(bar).to_contain_text("8 prompts × 2 images = 16 renders")

    page.get_by_role("button", name="one per prompt").click()
    tiles = page.locator(".filmstrip-side .picker-tile")
    for n in (0, 1, 2):
        tiles.nth(n).click()
    page.get_by_role("button", name=re.compile(r"^prompt 5:")).click()  # skip prompt 04
    for n in (4, 5, 6, 7):
        tiles.nth(n).click()
    expect(bar).to_contain_text("prompt 04 still needs a source image")
    expect(bar.get_by_role("button")).to_be_disabled()

    tiles.nth(3).click()  # the selection came back round to the empty row
    expect(bar).to_contain_text("ready")
    expect(bar.get_by_role("button", name="render 16 images")).to_be_enabled()
    assert page.problems == []


def test_the_cost_line_reads_plainly_and_only_guesses_a_time_from_earlier_images(workbench, page):
    page.goto(f"{workbench.base}/")
    cost = lambda *args: page.evaluate(
        "(args) => import('/stages/generate_bar.js').then((m) => m.costLine(...args))", list(args)
    )

    assert cost(8, 2, 14)["line"] == "8 prompts × 2 images = 16 renders"
    assert cost(8, 2, 14)["note"] == "about 4 min, from the last images' 14 s each"
    assert cost(1, 1, 20)["line"] == "1 prompt × 1 image = 1 render"
    assert cost(1, 1, 20)["note"] == "about 20 s, from the last images' 20 s each"
    assert cost(8, 2, None)["note"] == ""


def test_the_filmstrip_helpers_fill_the_rest_cycle_the_gallery_and_clear(workbench, page, tmp_path):
    from test_source_images import _first_image, _img2img

    ref = _img2img(workbench, tmp_path)
    _first_image(workbench)
    post_json(workbench.base, "/generate/pipeline", {"pipeline": ref}, method="PUT")
    page.goto(f"{workbench.base}/?stage=generate")
    bar = page.get_by_role("region", name="render", exact=True)
    page.get_by_role("button", name="one per prompt").click()
    states = page.locator(".source-state")

    page.locator(".filmstrip-side .picker-tile").first.click()
    page.get_by_role("button", name="fill the rest with this one").click()
    expect(states.filter(has_text="chosen")).to_have_count(8)
    expect(bar).to_contain_text("ready")

    page.get_by_role("button", name="clear all").click()
    expect(states.filter(has_text="chosen")).to_have_count(0)
    expect(bar).to_contain_text("still need a source image")

    page.get_by_role("button", name="cycle through the gallery").click()
    expect(states.filter(has_text="chosen")).to_have_count(8)
    assert page.problems == []


def test_each_step_says_what_it_holds_and_a_failed_render_marks_generate(workbench, page):
    from conftest import FakeComfyClient

    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/prompts/save", {})
    post_json(workbench.base, "/generate/pipeline", {"pipeline": "global:flux.json"}, method="PUT")
    workbench.fakes.comfy = lambda: FakeComfyClient(fail={3})
    post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})

    page.goto(f"{workbench.base}/?stage=generate")
    note = lambda name: page.locator(".step").filter(
        has=page.locator(".step-name", has_text=re.compile(f"^{name}$"))).locator(".step-note")
    expect(note("pipeline")).to_have_text("flux")
    expect(note("prompts")).to_have_text("8 prompts")
    expect(note("generate")).to_have_text("1 failed, retry")
    expect(page.locator(".step.attention .step-name")).to_have_text("generate")
    expect(note("pick")).to_have_text("needs frames")

    workbench.fakes.comfy = lambda: FakeComfyClient()
    page.get_by_role("button", name="render the failed one again").click()
    expect(note("generate")).to_have_text("8 images")
    expect(page.locator(".step.attention")).to_have_count(0)
    assert page.problems == []


def test_pipeline_cards_say_what_a_preset_needs_and_what_comfyui_lacks(workbench, page, tmp_path):
    from test_pipeline_cards import Installed
    from test_source_images import _img2img

    _img2img(workbench, tmp_path)
    Installed.lacking = {"VAEDecode"}
    workbench.fakes.comfy = lambda: Installed()

    page.goto(f"{workbench.base}/?stage=pipeline")
    dialog = page.locator(".dialog[aria-label='choose a pipeline']")
    card = dialog.get_by_role("button", name=re.compile("img2img.json"))
    expect(card).to_contain_text("a picture from a source image")
    expect(card).to_contain_text("missing VAEDecode")
    expect(dialog.get_by_role("button", name=re.compile("sdxl-txt2img.json"))).to_contain_text("missing")

    card.click()
    facts = dialog.locator(".facts")
    expect(facts).to_contain_text("1 source image (the character)")
    expect(facts).to_contain_text("a picture per prompt")
    expect(facts).to_contain_text("this ComfyUI lacks VAEDecode")
    assert page.problems == []



def test_the_gallery_search_narrows_the_renders_and_the_selection_exports_as_a_zip(workbench, page):
    import json
    import zipfile

    ids = rendered(workbench)
    post_json(workbench.base, "/generate/mark", {"ids": ids[:2], "add_tags": ["frost"]})

    page.goto(f"{workbench.base}/?stage=gallery")
    expect(page.locator(".gallery-tile")).to_have_count(8)
    page.get_by_label("search prompts, tags and seeds").fill("frost")
    expect(page.locator(".gallery-tile")).to_have_count(2)
    expect(page.get_by_text("showing 2 of 8")).to_be_visible()

    page.get_by_label("search prompts, tags and seeds").fill("no such thing")
    expect(page.locator(".no-match")).to_contain_text("nothing matches")
    page.get_by_role("button", name=re.compile("clear filters")).click()
    expect(page.locator(".gallery-tile")).to_have_count(8)

    page.get_by_label("search prompts, tags and seeds").fill("frost")
    page.locator(".gallery-tile .thumb img").nth(0).click()
    page.locator(".gallery-tile .thumb img").nth(1).click()
    page.get_by_role("button", name="export 2…").click()
    with page.expect_download() as download:
        page.get_by_role("button", name="download zip").click()

    assert download.value.suggested_filename == "renders.zip"
    with zipfile.ZipFile(download.value.path()) as archive:
        manifest = json.loads(archive.read("manifest.json"))
    assert manifest["count"] == 2 and all(i["tags"] == ["frost"] for i in manifest["images"])
    assert page.problems == []


def test_prompts_can_be_saved_to_the_library_and_inserted_or_swapped_back_in(workbench, page):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})

    page.goto(f"{workbench.base}/?stage=prompts")
    rows = page.locator(".prow")
    expect(rows).to_have_count(8)
    first_text = rows.nth(0).locator(".ptext").inner_text()

    rows.nth(0).get_by_label("save to the library").click()
    expect(page.get_by_role("button", name=re.compile(r"^prompt library\s*1$"))).to_be_visible()
    # Saving the whole batch skips the one already there and says so.
    page.get_by_role("button", name="save to library").click()
    expect(page.get_by_text("already there")).to_be_visible()
    expect(page.get_by_role("button", name=re.compile(r"^prompt library\s*8$"))).to_be_visible()

    page.get_by_role("button", name=re.compile(r"^prompt library")).click()
    drawer = page.get_by_label("prompt library")
    expect(drawer.locator(".plib-item")).to_have_count(8)
    drawer.get_by_label("search saved prompts").fill(first_text.split()[0] + " zzz-nothing")
    expect(drawer).to_contain_text("No saved prompt matches")
    drawer.get_by_label("search saved prompts").fill("")

    # Insert adds below the last prompt; replace needs one open for editing.
    expect(drawer.get_by_role("button", name="replace").first).to_be_disabled()
    drawer.get_by_role("button", name="insert").first.click()
    expect(rows).to_have_count(9)

    third_text = rows.nth(2).locator(".ptext").inner_text()
    assert third_text != first_text
    rows.nth(2).get_by_title("edit").click()
    # The newest saved prompt is listed first, so the last one is the batch's first.
    drawer.get_by_role("button", name="replace").last.click()
    expect(rows.nth(2).locator(".ptext")).to_have_text(first_text)

    drawer.get_by_role("button", name=re.compile("remove from the library")).first.click()
    expect(drawer.locator(".plib-item")).to_have_count(7)
    assert page.problems == []
    assert len(get_json(workbench.base, "/prompt-library.json")["entries"]) == 7


def test_the_gallery_narrows_by_kept_pipeline_and_run_and_copies_a_selection_to_a_folder(workbench, page, tmp_path):
    import json
    import shutil

    rendered(workbench)
    other = tmp_path / "other.json"
    shutil.copy(tmp_path / "workflows" / "flux.json", other)
    assert post_json(workbench.base, "/generate/import", {"path": str(other), "scope": "global"})[0] == 200
    assert post_json(workbench.base, "/generate/queue", {"workflow": "global:other.json"})[0] == 200

    page.goto(f"{workbench.base}/?stage=gallery")
    tiles = page.locator(".gallery-tile")
    expect(tiles).to_have_count(16)

    page.get_by_role("button", name=re.compile(r"^other\.json\s*8$")).click()
    expect(tiles).to_have_count(8)
    run = page.get_by_role("combobox", name="run")
    expect(run).to_have_text("any run")
    run.click()
    expect(page.get_by_role("option")).to_have_count(3)  # any run, and the two runs
    page.get_by_role("option").nth(1).click()
    expect(tiles).to_have_count(8)
    page.get_by_role("button", name="clear", exact=True).first.click()
    expect(tiles).to_have_count(16)

    tiles.nth(0).get_by_role("button", name="keep this render").click()
    tiles.nth(1).get_by_role("button", name="keep this render").click()
    page.get_by_role("button", name=re.compile(r"^kept\s*2$")).click()
    expect(tiles).to_have_count(2)

    tiles.nth(0).locator(".thumb img").click()
    tiles.nth(1).locator(".thumb img").click()
    target = tmp_path / "exported"
    for expected in (["manifest.json"], ["manifest-2.json"]):
        page.get_by_role("button", name="export 2…").click()
        dialog = page.get_by_role("dialog")
        dialog.get_by_role("radio", name=re.compile("Copy to a folder")).click()
        dialog.get_by_label("folder").fill(str(target))
        dialog.get_by_role("button", name="copy to folder").click()
        expect(dialog).to_have_count(0)
        assert all(name in [p.name for p in target.iterdir()] for name in expected)

    names = sorted(p.name for p in target.iterdir())
    assert len([n for n in names if n.endswith(".png")]) == 4 and "001_" + names[0][4:] != ""
    assert json.loads((target / "manifest.json").read_text())["count"] == 2
    assert page.problems == []


def test_a_prompt_can_be_tagged_and_the_tag_travels_into_the_library_where_it_filters(workbench, page):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})

    page.goto(f"{workbench.base}/?stage=prompts")
    first = page.locator(".prow").nth(0)
    first.get_by_title("edit").click()
    tag_box = first.get_by_label("add a tag")
    tag_box.fill("Enemy")
    tag_box.press("Enter")
    first.get_by_role("button", name="done").click()
    expect(first.locator(".pbody > .tag-row .tag-chip")).to_have_text("enemy")

    first.get_by_label("save to the library").click()
    expect(page.get_by_role("button", name=re.compile(r"^prompt library\s*1$"))).to_be_visible()
    page.get_by_role("button", name=re.compile(r"^prompt library")).click()
    drawer = page.get_by_label("prompt library")
    drawer.get_by_role("button", name=re.compile(r"^enemy\s*1$")).click()
    expect(drawer.locator(".plib-item")).to_have_count(1)

    drawer.get_by_role("button", name="remove tag enemy").click()
    expect(drawer.get_by_text("No saved prompt matches those tags")).to_be_visible()
    assert page.problems == []
    assert get_json(workbench.base, "/prompt-library.json")["entries"][0]["tags"] == []


def test_the_rules_can_be_saved_as_a_style_and_applied_to_the_rules_or_every_prompt_with_undo(workbench, page):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})

    page.goto(f"{workbench.base}/?stage=prompts")
    rules = page.get_by_label("rules for the writer (optional)")
    rules.fill("flat white background")
    page.get_by_role("button", name=re.compile(r"^prompt library")).click()
    drawer = page.get_by_label("prompt library")
    drawer.get_by_role("tab", name=re.compile(r"^styles")).click()

    drawer.get_by_label("style name").fill("Flat bg")
    drawer.get_by_role("button", name="save rules as style").click()
    expect(drawer.locator(".plib-item")).to_have_count(1)
    assert get_json(workbench.base, "/prompt-styles.json")["styles"][0]["line"] == "flat white background"

    before = page.locator(".prow .ptext").all_inner_texts()
    drawer.get_by_role("button", name="append to all").click()
    expect(page.get_by_role("status")).to_contain_text("Added “Flat bg” to 8 prompts")
    after = page.locator(".prow .ptext").all_inner_texts()
    assert all(a == b.rstrip(" .,;") + ", flat white background" for a, b in zip(after, before))

    # A second press changes nothing, so it says so rather than stacking the line twice.
    drawer.get_by_role("button", name="append to all").click()
    assert page.locator(".prow .ptext").all_inner_texts() == after

    page.get_by_role("status").get_by_role("button", name="undo").click()
    assert page.locator(".prow .ptext").all_inner_texts() == before

    rules.fill("keep it short")
    drawer.get_by_role("button", name="add to rules").click()
    expect(rules).to_have_value("keep it short\nflat white background")

    drawer.get_by_role("button", name="remove the style Flat bg").click()
    expect(drawer.locator(".plib-item")).to_have_count(0)
    assert page.problems == []


def test_the_activity_button_shows_a_blue_dot_while_a_job_of_this_page_runs(workbench, page):
    import threading

    from conftest import FakeComfyClient

    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/prompts/save", {})
    post_json(workbench.base, "/generate/pipeline", {"pipeline": "global:flux.json"}, method="PUT")
    release, reached = threading.Event(), threading.Event()

    def hold_the_second(n):
        if n == 2:
            reached.set()
            release.wait(20)

    workbench.fakes.comfy = lambda: FakeComfyClient(on_wait=hold_the_second)

    page.goto(f"{workbench.base}/?stage=generate")
    button = page.get_by_role("button", name=re.compile(r"^activity"))
    expect(button.locator(".jdot")).to_have_count(0)
    page.get_by_role("button", name=re.compile(r"^render \d+ images?$")).click()
    assert reached.wait(10)
    expect(button.locator(".jdot")).to_have_count(1)
    expect(button).to_have_attribute("aria-label", re.compile("a job is running"))

    release.set()
    expect(button.locator(".jdot")).to_have_count(0, timeout=15000)
    assert page.problems == []


# ---- describing a picture ----------------------------------------------------


def test_a_picture_is_described_and_the_ticked_lines_land_in_the_anchor_and_the_rules(workbench, page):
    rendered(workbench)

    page.goto(f"{workbench.base}/?stage=prompts")
    anchor = page.get_by_label("anchor prompt (or a rough idea)")
    anchor.fill("a deer")
    page.get_by_role("button", name="from an image").click()
    dialog = page.get_by_role("dialog", name="describe an image")
    # Nothing is sent until a picture is chosen.
    expect(dialog.get_by_role("button", name="use this picture")).to_be_disabled()
    dialog.locator(".picker-tile").first.click()
    dialog.get_by_role("button", name="use this picture").click()
    dialog.get_by_role("button", name="Style only").click()
    expect(dialog.get_by_label("what should it look for?")).to_have_value(re.compile("^Look only at how this image is drawn"))
    dialog.get_by_role("button", name="describe", exact=True).click()

    rows = dialog.locator(".dsc-row")
    expect(rows).to_have_count(3)
    expect(dialog).to_contain_text("asked:")
    # Untick the palette, then insert what is left.
    dialog.get_by_label("use palette").uncheck()
    dialog.get_by_role("button", name="insert 2").click()

    expect(dialog).to_have_count(0)
    expect(anchor).to_have_value("a deer, a fox girl with orange hair")
    expect(page.get_by_label("rules for the writer (optional)")).to_have_value("16-bit pixel art")
    expect(page.locator(".made-from")).to_contain_text("made from")

    page.get_by_role("button", name="undo insert").click()
    expect(anchor).to_have_value("a deer")
    expect(page.get_by_label("rules for the writer (optional)")).to_have_value("")
    assert page.problems == []


def test_a_file_from_disk_can_be_described_and_a_question_saved_as_a_preset(workbench, page, tmp_path):
    from conftest import PNG_1x1

    picture = tmp_path / "fox.png"
    picture.write_bytes(PNG_1x1)

    page.goto(f"{workbench.base}/?stage=prompts")
    page.get_by_role("button", name="from an image").click()
    dialog = page.get_by_role("dialog", name="describe an image")
    dialog.get_by_role("tab", name="from disk").click()
    dialog.get_by_label("choose an image file").set_input_files(str(picture))
    # A file from disk is final as soon as it is read, so the dialog moves on to the question.
    expect(dialog.locator(".dsc-picked")).to_contain_text("fox.png")

    dialog.get_by_label("what should it look for?").fill("only the hex colours")
    page.once("dialog", lambda d: d.accept("hex colours"))
    dialog.get_by_role("button", name="save as preset…").click()
    expect(dialog.get_by_role("button", name="★ hex colours")).to_be_visible()
    assert any(p["name"] == "hex colours" for p in get_json(workbench.base, "/describe.json")["presets"])

    dialog.get_by_role("button", name="describe", exact=True).click()
    expect(dialog.locator(".dsc-row")).to_have_count(3)
    assert page.problems == []


def test_a_picture_can_be_found_by_search_enlarged_and_used_from_the_viewer(workbench, page):
    rendered(workbench)

    page.goto(f"{workbench.base}/?stage=prompts")
    page.get_by_role("button", name="from an image").click()
    dialog = page.get_by_role("dialog", name="describe an image")
    tiles = dialog.locator(".pk-tile")
    expect(tiles).to_have_count(8)
    expect(dialog.locator(".pk-run").first).to_be_visible()

    dialog.get_by_label("search prompts, tags and seeds").fill("variation 3")
    # Every word has to match, and the seeds are searched too, so this leaves a couple rather than one.
    expect(tiles).not_to_have_count(8)
    # The picture is chosen but not final until it is used.
    expect(dialog.get_by_role("button", name="use this picture")).to_be_disabled()
    tiles.first.hover()
    tiles.first.get_by_label("enlarge").click()
    viewer = page.get_by_role("dialog", name="image details")
    expect(viewer).to_contain_text("a sprite variation")
    viewer.get_by_role("button", name="use this one").click()

    expect(dialog.locator(".dsc-picked")).to_contain_text("renders")
    expect(dialog.get_by_label("what should it look for?")).to_be_visible()
    assert page.problems == []


def test_a_picture_is_used_on_double_click_and_offered_again_next_time(workbench, page):
    rendered(workbench)

    page.goto(f"{workbench.base}/?stage=prompts")
    page.get_by_role("button", name="from an image").click()
    dialog = page.get_by_role("dialog", name="describe an image")
    expect(dialog.locator(".pk-recent")).to_have_count(0)
    dialog.locator(".pk-tile .picker-tile").nth(2).dblclick()
    expect(dialog.locator(".dsc-picked")).to_be_visible()
    dialog.get_by_role("button", name="describe", exact=True).click()
    expect(dialog.locator(".dsc-row")).to_have_count(3)
    dialog.get_by_role("button", name="insert 3").click()

    page.get_by_role("button", name="from an image").click()
    dialog = page.get_by_role("dialog", name="describe an image")
    expect(dialog.locator(".pk-recent .picker-tile")).to_have_count(1)
    # Changing the picture goes back to the picker with the same list.
    dialog.locator(".pk-recent .picker-tile").click()
    dialog.get_by_role("button", name="use this picture").click()
    dialog.get_by_role("button", name="change picture").click()
    expect(dialog.locator(".pk-tile")).to_have_count(8)
    assert page.problems == []


# ---- prompts written by hand -------------------------------------------------


def test_prompts_are_written_by_hand_one_after_another_and_saved_as_yours(workbench, page):
    page.goto(f"{workbench.base}/?stage=prompts")
    page.get_by_role("button", name="write a prompt myself").click()
    box = page.get_by_label("your prompt")
    box.fill("a deer with a lantern")
    box.press("Enter")

    # Enter adds it and leaves the next one open and empty, ready to type.
    expect(page.locator(".prow")).to_have_count(1)
    expect(box).to_have_value("")
    expect(box).to_be_focused()
    box.fill("a deer asleep")
    box.press("Enter")
    expect(page.locator(".prow")).to_have_count(2)
    expect(page.locator(".pcount.you")).to_have_text("2 yours")
    expect(page.locator(".prow").first.locator(".yourtag")).to_be_visible()

    box.press("Escape")
    expect(page.get_by_role("group", name="write your own prompt")).to_have_count(0)
    page.get_by_role("button", name="apply edits").click()
    # The click returns before the edit reaches the server.
    eventually(lambda: [(p["prompt"], p.get("yours")) for p in get_json(workbench.base, "/prompts.json")["prompts"]] == [
        ("a deer with a lantern", True), ("a deer asleep", True)])
    assert page.problems == []


def test_cancelling_the_composer_drops_the_draft_but_keeps_what_was_added(workbench, page):
    page.goto(f"{workbench.base}/?stage=prompts")
    page.get_by_role("button", name="write a prompt myself").click()
    box = page.get_by_label("your prompt")
    box.fill("a deer with a lantern")
    box.press("Enter")
    box.fill("a half-typed idea")

    page.get_by_role("button", name="cancel").click()

    expect(page.get_by_role("group", name="write your own prompt")).to_have_count(0)
    expect(page.locator(".prow")).to_have_count(1)
    expect(page.locator(".prow")).to_contain_text("a deer with a lantern")
    assert page.problems == []


def test_a_pasted_numbered_list_is_split_and_a_repeated_prompt_is_left_out(workbench, page):
    page.goto(f"{workbench.base}/?stage=prompts")
    page.get_by_role("button", name="paste a list of prompts").click()
    dialog = page.get_by_role("dialog", name="paste prompts")
    dialog.get_by_label("prompts to paste").fill(
        "1. a deer with a lantern\n2) a deer asleep\n3. a deer with a lantern\n4. deer")

    expect(dialog.locator(".own-item")).to_have_count(4)
    expect(dialog).to_contain_text("detected: numbered list")
    expect(dialog).to_contain_text("very short")
    dialog.get_by_role("button", name="add 3 prompts").click()
    expect(page.locator(".prow")).to_have_count(3)
    expect(page.locator(".prow .yourtag")).to_have_count(3)

    # Pasting the same list again adds nothing: every prompt is already in the batch.
    page.get_by_role("button", name="add my own").click()
    page.get_by_role("button", name="paste several at once →").click()
    dialog = page.get_by_role("dialog", name="paste prompts")
    dialog.get_by_label("prompts to paste").fill("a deer asleep\n\na deer with a lantern")
    expect(dialog.get_by_role("button", name="add 0 prompts")).to_be_disabled()
    assert page.problems == []


def test_replace_all_warns_about_your_own_prompts_and_variations_start_from_one(workbench, page):
    page.goto(f"{workbench.base}/?stage=prompts")
    page.get_by_label("anchor prompt (or a rough idea)").fill("a fox")
    page.get_by_role("button", name="generate", exact=True).click()
    expect(page.locator(".prow")).to_have_count(8)
    page.get_by_role("button", name="add my own").click()
    box = page.get_by_label("your prompt")
    box.fill("a fox in the snow")
    box.press("Enter")
    box.press("Escape")

    page.get_by_role("button", name="replace all").click()
    expect(page.locator(".genhelp")).to_contain_text("including your 1 own")

    page.get_by_role("button", name="write variations of this one").click()
    expect(page.get_by_label("anchor prompt (or a rough idea)")).to_have_value("a fox in the snow")
    expect(page.locator(".made-from")).to_contain_text("your prompt")
    page.get_by_role("button", name="undo insert").click()
    expect(page.get_by_label("anchor prompt (or a rough idea)")).to_have_value("a fox")
    assert page.problems == []


def _described_and_saved(workbench, page):
    """A batch with one prompt of your own, made from the first render by a question of your own, saved."""
    rendered(workbench)
    page.goto(f"{workbench.base}/?stage=prompts")
    page.get_by_role("button", name="add my own").click()
    box = page.get_by_label("your prompt")
    box.fill("a deer")
    box.press("Enter")
    box.press("Escape")
    page.get_by_role("button", name="from an image").click()
    dialog = page.get_by_role("dialog", name="describe an image")
    dialog.locator(".picker-tile").first.click()
    dialog.get_by_role("button", name="use this picture").click()
    dialog.get_by_label("what should it look for?").fill("only the palette please")
    dialog.get_by_role("button", name="describe", exact=True).click()
    expect(dialog.locator(".dsc-row")).to_have_count(3)
    dialog.get_by_role("button", name="insert 3").click()
    page.get_by_role("button", name="apply edits").click()
    expect(page.locator(".made-from")).to_contain_text("made from")


def test_the_picture_a_batch_was_made_from_comes_back_after_a_reload_and_can_be_asked_again(workbench, page):
    _described_and_saved(workbench, page)

    page.reload()
    made = page.locator(".made-from")
    expect(made).to_contain_text("made from")
    expect(made).to_contain_text("renders")
    expect(made.locator("img")).to_be_visible()
    made.get_by_role("button", name="ask again").click()

    # It opens on the question, not the picker, with the picture and the words used before.
    dialog = page.get_by_role("dialog", name="describe an image")
    expect(dialog.locator(".dsc-picked")).to_contain_text("renders")
    expect(dialog.get_by_label("what should it look for?")).to_have_value("only the palette please")
    dialog.get_by_role("button", name="describe", exact=True).click()
    expect(dialog.locator(".dsc-row")).to_have_count(3)
    assert page.problems == []


def test_undoing_a_variations_anchor_brings_the_picture_row_back(workbench, page):
    _described_and_saved(workbench, page)

    page.get_by_role("button", name="write variations of this one").click()
    expect(page.locator(".made-from")).to_contain_text("your prompt")
    expect(page.locator(".made-from img")).to_have_count(0)
    page.get_by_role("button", name="undo insert").click()
    expect(page.locator(".made-from")).to_contain_text("made from")
    expect(page.locator(".made-from")).not_to_contain_text("your prompt")
    assert page.problems == []


def test_a_picture_that_is_no_longer_stored_says_so_and_offers_no_way_back(workbench, page, browser):
    import shutil

    _described_and_saved(workbench, page)
    shutil.rmtree(workbench.project / "references")

    # A fresh browser, as after a restart: this one has not cached the thumbnail.
    later = browser.new_context().new_page()
    later.goto(f"{workbench.base}/?stage=prompts")
    made = later.locator(".made-from")
    expect(made).to_contain_text("image no longer stored")
    expect(made.get_by_role("button", name="ask again")).to_have_count(0)


def test_describing_a_picture_shows_in_the_activity_bar_as_what_was_read(workbench, page):
    from conftest import PNG_1x1
    import base64

    post_json(workbench.base, "/prompts/describe", {
        "upload": {"name": "fox.png", "data": base64.b64encode(PNG_1x1).decode()}, "question": "what is it?"})

    page.goto(f"{workbench.base}/?stage=prompts")
    open_activity(page)
    expect(page.locator(".rl-label").first).to_have_text(re.compile("^read 3 things off a picture"))
    assert page.problems == []


def test_the_gallery_is_reviewed_from_the_keyboard_and_kept_marks_survive_a_reload(workbench, page):
    rendered(workbench)
    page.goto(f"{workbench.base}/?stage=gallery")
    tiles = page.locator(".gallery-grid .gallery-tile")
    expect(tiles.first).to_be_visible()

    # Arrows move the cursor, k keeps, x selects, s stars.
    page.keyboard.press("ArrowRight")
    expect(tiles.nth(0)).to_have_class(re.compile(r"\bcursor\b"))
    page.keyboard.press("k")
    expect(tiles.nth(0)).to_have_class(re.compile(r"\bkept\b"))
    page.keyboard.press("ArrowRight")
    page.keyboard.press("k")
    page.keyboard.press("x")
    expect(tiles.nth(1)).to_have_class(re.compile(r"\bpicked\b"))
    # Selected under the cursor, the tile keeps one edge: no second ring outside it.
    expect(tiles.nth(1)).to_have_class(re.compile(r"\bcursor\b"))
    assert tiles.nth(1).evaluate("e => getComputedStyle(e).outlineStyle") == "none"
    page.keyboard.press("s")
    expect(tiles.nth(1).locator(".star-btn")).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".stage-head .count")).to_have_text("2 kept")

    # The selected tile can be discarded in bulk.
    page.get_by_role("button", name="discard selected").click()
    expect(tiles.nth(1)).not_to_have_class(re.compile(r"\bkept\b"))
    expect(page.locator(".stage-head .count")).to_have_text("1 kept")

    # Esc clears the selection; a reload still shows the one kept.
    page.keyboard.press("Escape")
    expect(page.locator(".bulk")).to_have_count(0)
    page.reload()
    expect(page.locator(".stage-head .count")).to_have_text("1 kept")
    expect(page.locator(".gallery-grid .gallery-tile.kept")).to_have_count(1)

    # "keep shown" keeps every tile the filter shows.
    page.get_by_role("button", name=re.compile(r"keep shown \(\d+\)")).click()
    expect(page.locator(".gallery-grid .gallery-tile.kept")).to_have_count(tiles.count())
    assert page.problems == []


def test_more_like_this_in_the_viewer_adds_images_under_the_same_prompt(workbench, page):
    rendered(workbench)
    before = len(get_json(workbench.base, "/generate/images.json")["images"])
    page.goto(f"{workbench.base}/?stage=gallery")
    tiles = page.locator(".gallery-grid .gallery-tile")
    expect(tiles).to_have_count(before)

    # Open the first image; the viewer offers more like it, and m jumps to the button.
    page.keyboard.press("ArrowRight")
    page.keyboard.press("Enter")
    expect(page.locator(".lbx-more")).to_be_visible()
    # The viewer's key handler is registered just after it paints, so a key pressed in that
    # instant is lost; press again until it has taken hold rather than racing it.
    render = page.get_by_role("button", name="render 8 more")
    for attempt in range(5):
        page.keyboard.press("m")
        try:
            expect(render).to_be_focused(timeout=400)
            break
        except AssertionError:
            if attempt == 4:
                raise

    page.get_by_role("group", name="how many more").get_by_role("button", name="4").click()
    page.get_by_role("button", name="render 4 more").click()

    # The list is read again when the render ends: four more tiles, same prompt.
    expect(tiles).to_have_count(before + 4)
    images = get_json(workbench.base, "/generate/images.json")["images"]
    first = images[0]
    same = [i for i in images if i["prompt_index"] == first["prompt_index"]]
    assert len(same) == 5
    assert page.problems == []


def test_a_prompt_is_edited_and_rendered_from_its_row_without_leaving_the_list(workbench, page):
    rendered(workbench)
    before = len(get_json(workbench.base, "/generate/images.json")["images"])
    page.goto(f"{workbench.base}/?stage=prompts")
    first = page.locator(".prow").first
    expect(first.locator(".render-state")).to_have_text("rendered")
    expect(page.locator(".stale-note")).to_have_count(0)

    # Editing the words puts the row, and a note above the list, out of date.
    first.locator(".ptext").click()
    first.locator("textarea").fill("a deer with silver fur")
    first.get_by_role("button", name="done").click()
    expect(first.locator(".render-state")).to_have_text("edited, not rendered")
    expect(page.locator(".stale-note")).to_contain_text("1 prompt changed")

    # One click renders that prompt only, with the last run's settings.
    page.get_by_role("combobox", name="images for each prompt").click()
    page.get_by_role("option", name="2", exact=True).click()
    first.get_by_role("button", name=re.compile(r"render prompt 1")).click()
    expect(first.locator(".render-state")).to_have_text("rendered")
    expect(first.locator(".row-takes img")).to_have_count(2)
    expect(page.locator(".stale-note")).to_have_count(0)
    assert len(get_json(workbench.base, "/generate/images.json")["images"]) == before + 2
    assert page.problems == []


def test_the_gallery_can_be_laid_out_by_prompt_with_an_edited_prompts_earlier_take_folded(workbench, page):
    rendered(workbench)
    rows = get_json(workbench.base, "/prompts.json")["prompts"]
    rows[0] = {**rows[0], "prompt": "a deer with silver fur"}
    post_json(workbench.base, "/prompts/edit", {"prompts": rows})
    post_json(workbench.base, "/generate/prompts", {"indices": [0], "count": 2})
    page.goto(f"{workbench.base}/?stage=gallery")
    tiles = page.locator(".gallery-tile")
    expect(tiles.first).to_be_visible()
    total = tiles.count()

    # Today's grid stays the default; "by prompt" puts the renders under their prompts.
    expect(page.locator(".prompt-group")).to_have_count(0)
    page.get_by_role("button", name="by prompt").click()
    first = page.locator(".prompt-group").first
    expect(first.locator(".group-num")).to_have_text("prompt 1")
    expect(first.locator(".group-text")).to_have_text("a deer with silver fur")
    expect(first.locator(".gallery-tile")).to_have_count(2)
    expect(tiles).to_have_count(total - 1)  # the old take is folded away

    first.get_by_role("button", name=re.compile("earlier take")).click()
    expect(tiles).to_have_count(total)

    # The keyboard follows what is on screen, across groups.
    page.keyboard.press("ArrowRight")
    page.keyboard.press("k")
    expect(page.locator(".gallery-tile.kept")).to_have_count(1)
    assert page.problems == []


def test_the_frame_set_bar_offers_kept_renders_that_are_not_in_the_set_and_adds_them(workbench, page):
    ids = rendered(workbench)
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids[:2], "name": "deer-walk"})
    post_json(workbench.base, "/gallery/keep-all", {"ids": ids[:4]})
    page.goto(f"{workbench.base}/?stage=pick")
    expect(page.locator(PICK_THUMBS)).to_have_count(2)

    # Two kept renders are not in the set; the chip says so and nothing changes yet.
    chip = page.get_by_role("button", name=re.compile(r"\+2 kept renders not in the set"))
    expect(chip).to_be_visible()
    chip.click()
    expect(page.locator(".newer-thumbs img")).to_have_count(2)
    expect(page.locator(PICK_THUMBS)).to_have_count(2)

    page.get_by_role("button", name="add 2 to deer-walk").click()
    expect(page.locator(PICK_THUMBS)).to_have_count(4)
    expect(page.locator(".newer-chip")).to_have_count(0)
    assert page.problems == []


def test_a_render_from_a_prompt_row_keeps_the_list_and_shows_its_progress_on_generate(workbench, page):
    import threading

    from conftest import FakeComfyClient

    rendered(workbench)
    post_json(workbench.base, "/generate/pipeline", {"pipeline": "global:flux.json"}, method="PUT")
    reached, release = threading.Event(), threading.Event()

    def hold_the_first_image(n):
        if n == 1:
            reached.set()
            release.wait(20)

    workbench.fakes.comfy = lambda: FakeComfyClient(on_wait=hold_the_first_image)
    page.goto(f"{workbench.base}/?stage=prompts")
    rows = page.locator(".prow")
    expect(rows.first.get_by_role("button", name=re.compile("render prompt 1"))).to_be_visible()
    count = rows.count()
    rows.first.get_by_role("button", name=re.compile("render prompt 1")).click()
    assert reached.wait(10)

    # The list stays while it renders, and the strip says a render is going.
    expect(page.locator(".prow")).to_have_count(count)
    expect(page.locator(".jstrips .jstrip")).to_have_count(1)

    # Generate shows it in full, as it does for a render started there.
    page.locator(".step").filter(has=page.locator(".step-name", has_text=re.compile(r"^generate$"))).click()
    expect(page.locator(".job-title")).to_be_visible()
    release.set()
    expect(page.locator(".jstrips .jstrip")).to_have_count(0)
    assert page.problems == []


# ---- refining a prompt -------------------------------------------------------


class _Proposes:
    """A writer that answers the improve step with a fixed proposal."""

    def complete(self, messages):
        import json

        return json.dumps({"prompt": "a sprite variation 1, forest-green cloak", "reason": "the cloak was teal",
                           "lines": [{"label": "palette", "verdict": "differs"}, {"label": "style", "verdict": "matches"}]})


def open_refine(workbench, page):
    rendered(workbench)
    workbench.fakes.llm = _Proposes
    page.goto(f"{workbench.base}/?stage=prompts")
    page.get_by_role("button", name="refine this prompt").first.click()
    panel = page.get_by_role("dialog", name="refine a prompt")
    expect(panel.get_by_role("button", name="start round 1")).to_be_disabled()
    panel.get_by_label("what you want").fill("a deer with a forest-green cloak")
    return panel


def test_a_round_renders_describes_and_proposes_and_the_proposal_can_be_used_on_the_row(workbench, page):
    panel = open_refine(workbench, page)

    panel.get_by_role("button", name="start round 1").click()

    card = panel.get_by_label("round 1")
    expect(card).to_contain_text("a sprite variation 1", timeout=15000)
    expect(card).to_contain_text("a fox girl with orange hair")
    # Two images a round that say the same, so each line is shown once, for both.
    expect(card.locator(".rf-verdict.differs")).to_have_count(1)
    expect(card.get_by_role("row").filter(has_text="palette")).to_contain_text("both")
    expect(card.locator(".rf-w.add").filter(has_text="forest-green")).to_have_count(1)
    expect(panel.get_by_role("button", name="accept and run round 2")).to_be_enabled()

    panel.get_by_role("button", name="use this proposal without rendering it").click()
    expect(panel).to_have_count(0)
    expect(page.locator(".ptext").first).to_have_text("a sprite variation 1, forest-green cloak")
    page.get_by_role("button", name="keep old").first.click()
    expect(page.locator(".ptext").first).to_have_text("a sprite variation 1")
    assert page.problems == []


def test_a_line_the_images_disagree_on_lists_what_each_said_and_rounds_sit_in_the_header(workbench, page):
    import itertools

    from conftest import FakeComfyClient

    said = itertools.count()

    class Disagrees(FakeComfyClient):
        # Every other description puts her sitting, and only the first image mentions a lantern.
        @property
        def answer(self):
            n = next(said)
            pose = "standing" if n % 2 == 0 else "sitting"
            return FakeComfyClient.answer + f"\npose: {pose}" + ("\nprop: a lantern" if n % 2 == 0 else "")

    panel = open_refine(workbench, page)
    workbench.fakes.comfy = Disagrees
    panel.get_by_role("button", name="start round 1").click()

    card = panel.get_by_label("round 1")
    expect(card).to_contain_text("a fox girl with orange hair", timeout=15000)
    pose = card.get_by_role("rowgroup").filter(has=page.get_by_text("pose", exact=True))
    expect(pose).to_contain_text("they differ")
    expect(pose).to_contain_text("image 1")
    expect(pose).to_contain_text("sitting")
    expect(card.get_by_role("row").filter(has_text="prop")).to_contain_text("image 1 only")

    # Keeping one image's version keeps that line as the image said it.
    pose.get_by_role("row").filter(has_text="sitting").get_by_role("button", name="keep").click()
    expect(panel.locator('[aria-label="lines to keep"]')).to_contain_text("pose: sitting")

    # The rounds are in the header, with what is still off, and no strip under the card.
    rounds = panel.locator(".dialog-header").get_by_role("group", name="rounds")
    expect(rounds.get_by_role("button")).to_have_count(1)
    expect(rounds).to_contain_text("1 of 2 differ")
    expect(rounds).to_contain_text("palette still off")
    expect(panel).not_to_contain_text("rounds so far")
    assert page.problems == []


def test_auto_run_goes_round_again_and_stops_when_the_writer_has_nothing_new(workbench, page):
    panel = open_refine(workbench, page)

    panel.get_by_role("combobox", name="rounds to run unasked").click()
    page.get_by_role("option", name="3×").click()
    panel.get_by_role("button", name="auto-run 3").click()

    # Round 1 proposes the forest-green prompt; round 2 renders it and gets the same proposal back,
    # so there is nothing new and the third round is not run.
    expect(panel.get_by_role("group", name="rounds").get_by_role("button")).to_have_count(2, timeout=20000)
    expect(panel.get_by_role("button", name="accept and run round 3")).to_be_enabled()
    assert page.problems == []


def test_a_closed_refine_panel_reopens_on_its_rounds_and_they_are_saved_with_the_prompt(workbench, page):
    import json

    panel = open_refine(workbench, page)
    panel.get_by_role("button", name="start round 1").click()
    expect(panel.get_by_label("round 1")).to_contain_text("a fox girl with orange hair", timeout=15000)

    panel.locator(".rf-foot").get_by_role("button", name="close", exact=True).click()
    expect(panel).to_have_count(0)
    page.get_by_role("button", name="refined · 1 round").click()
    reopened = page.get_by_role("dialog", name="refine a prompt")
    expect(reopened.get_by_label("what you want")).to_have_value("a deer with a forest-green cloak")
    expect(reopened.get_by_label("round 1")).to_contain_text("a fox girl with orange hair")
    expect(reopened.get_by_role("button", name="accept and run round 2")).to_be_enabled()
    reopened.locator(".rf-foot").get_by_role("button", name="close", exact=True).click()

    # The history goes into prompts.json with the prompt, and is there after a reload.
    page.get_by_role("button", name="save prompts").click()
    on_disk = workbench.project / ".asset-workbench" / "prompts.json"
    eventually(lambda: "refine" in json.loads(on_disk.read_text(encoding="utf-8"))["prompts"][0])
    saved = json.loads(on_disk.read_text(encoding="utf-8"))
    assert saved["prompts"][0]["refine"]["rounds"][0]["proposal"] == "a sprite variation 1, forest-green cloak"
    assert "refine" not in saved["prompts"][1]
    page.goto(f"{workbench.base}/?stage=prompts")
    page.get_by_role("button", name="refined · 1 round").click()
    expect(page.get_by_role("dialog", name="refine a prompt").get_by_label("what you want")).to_have_value("a deer with a forest-green cloak")
    assert page.problems == []


def test_stopping_a_refine_round_that_is_waiting_for_the_queue_leaves_the_running_render_alone(workbench, page):
    import threading

    from conftest import FakeComfyClient

    rendered(workbench)
    post_json(workbench.base, "/generate/pipeline", {"pipeline": "global:flux.json"}, method="PUT")
    before = len(get_json(workbench.base, "/generate/images.json")["images"])
    release, reached = threading.Event(), threading.Event()

    def hold_the_second(n):
        if n == 2:
            reached.set()
            release.wait(20)

    workbench.fakes.comfy = lambda: FakeComfyClient(on_wait=hold_the_second)
    workbench.fakes.llm = _Proposes
    page.goto(f"{workbench.base}/?stage=generate")
    page.get_by_role("button", name=re.compile(r"^render \d+ images?$")).click()
    assert reached.wait(10)

    # The batch render holds the line, so the refine render waits behind it.
    page.locator(".step").filter(has=page.locator(".step-name", has_text=re.compile(r"^prompts$"))).click()
    page.get_by_role("button", name="refine this prompt").first.click()
    panel = page.get_by_role("dialog", name="refine a prompt")
    panel.get_by_label("what you want").fill("green cloak")
    panel.get_by_role("button", name="start round 1").click()
    expect(panel).to_contain_text("waiting for the render queue")

    panel.get_by_role("button", name="stop", exact=True).click()
    expect(panel.get_by_role("button", name="start round 1")).to_be_visible()

    # The batch render was not the one stopped, and the stopped round rendered nothing.
    release.set()
    eventually(lambda: len(get_json(workbench.base, "/generate/images.json")["images"]) == before + 8, seconds=20)
    assert page.problems == []


def test_closing_the_refine_panel_hands_the_prompts_stage_its_jobs_back(workbench, page):
    import threading

    from conftest import StreamingCompleter

    panel = open_refine(workbench, page)
    panel.locator(".rf-foot").get_by_role("button", name="close", exact=True).click()
    expect(panel).to_have_count(0)

    release, reached = threading.Event(), threading.Event()

    def hold_the_first_chunk(n):
        if n == 0:
            reached.set()
            release.wait(20)

    workbench.fakes.llm = lambda: StreamingCompleter(on_chunk=hold_the_first_chunk)
    page.get_by_role("button", name=re.compile(r"add \d+ prompts")).click()
    assert reached.wait(10)

    # The stage is on screen, so its panel shows the job and the strip stays out of the way.
    expect(page.locator(".job-title, .jobpanel").first).to_be_visible()
    expect(page.locator(".jstrips .jstrip")).to_have_count(0)
    release.set()
    assert page.problems == []


def hold_the_refine_render(workbench):
    """Hold the first render a refine round makes until released; describing is left alone."""
    import threading

    from conftest import FakeComfyClient

    reached, release = threading.Event(), threading.Event()

    def hold_once(n):
        if not reached.is_set():
            reached.set()
            release.wait(20)

    workbench.fakes.comfy = lambda: FakeComfyClient(on_wait=hold_once)
    return reached, release


def test_a_refine_round_carries_on_with_its_panel_closed_and_its_proposal_waits_on_the_row(workbench, page):
    panel = open_refine(workbench, page)
    reached, release = hold_the_refine_render(workbench)
    panel.get_by_role("button", name="start round 1").click()
    assert reached.wait(10)

    panel.locator(".rf-foot").get_by_role("button", name="close", exact=True).click()
    expect(panel).to_have_count(0)
    row = page.locator(".prow").first
    expect(row.get_by_role("status", name="refining")).to_contain_text("refining · round 1")

    release.set()
    waiting = row.get_by_role("status", name="refine proposal")
    expect(waiting).to_contain_text("proposal ready · 1 round", timeout=15000)
    expect(waiting.locator(".rf-w.add").filter(has_text="forest-green")).to_have_count(1)
    expect(page.locator(".rf-notice")).to_contain_text("V1: the writer has a new prompt")

    waiting.get_by_role("button", name="use it").click()
    expect(row.locator(".ptext")).to_have_text("a sprite variation 1, forest-green cloak")
    expect(row.get_by_role("button", name="keep old")).to_be_visible()
    expect(row.get_by_role("status")).to_have_count(0)
    # The round went onto the row with the prompt, as one used from the panel does.
    expect(row.get_by_role("button", name="refined · 1 round")).to_be_visible()
    assert page.problems == []


def test_show_on_a_refine_notice_brings_back_the_prompts_step_with_the_round_open(workbench, page):
    panel = open_refine(workbench, page)
    reached, release = hold_the_refine_render(workbench)
    panel.get_by_role("button", name="start round 1").click()
    assert reached.wait(10)
    panel.get_by_role("button", name="close", exact=True).first.click()
    expect(panel).to_have_count(0)

    # Off to another step while it runs; the round ends there.
    page.locator(".step").filter(has=page.locator(".step-name", has_text=re.compile(r"^gallery$"))).click()
    expect(page.locator(".prow")).to_have_count(0)
    release.set()
    notice = page.locator(".rf-notice")
    expect(notice).to_contain_text("V1: the writer has a new prompt", timeout=15000)

    notice.get_by_role("button", name="show").click()
    reopened = page.get_by_role("dialog", name="refine a prompt")
    expect(reopened.get_by_label("round 1")).to_contain_text("a fox girl with orange hair")
    expect(reopened.get_by_label("what you want")).to_have_value("a deer with a forest-green cloak")
    reopened.locator(".rf-foot").get_by_role("button", name="close", exact=True).click()
    # Looked at in the panel, so the row no longer holds it out; its history is on the row.
    expect(page.locator(".prow").first.get_by_role("status")).to_have_count(0)
    expect(page.get_by_role("button", name="refined · 1 round")).to_be_visible()
    assert page.problems == []


def test_a_refine_round_stopped_from_its_row_leaves_the_row_as_it_was(workbench, page):
    panel = open_refine(workbench, page)
    reached, release = hold_the_refine_render(workbench)
    panel.get_by_role("button", name="start round 1").click()
    assert reached.wait(10)
    panel.locator(".rf-foot").get_by_role("button", name="close", exact=True).click()

    row = page.locator(".prow").first
    status = row.get_by_role("status", name="refining")
    status.get_by_role("button", name="stop").click()
    expect(status.get_by_role("button", name="stopping…")).to_be_disabled()
    release.set()
    expect(row.get_by_role("status")).to_have_count(0, timeout=15000)
    expect(row.locator(".ptext")).to_have_text("a sprite variation 1")
    expect(page.locator(".rf-notice")).to_have_count(0)
    expect(row.get_by_role("button", name=re.compile("^refined"))).to_have_count(0)
    assert page.problems == []


def test_refining_a_row_below_a_culled_one_stays_on_that_row(workbench, page):
    rendered(workbench)
    workbench.fakes.llm = _Proposes
    page.goto(f"{workbench.base}/?stage=prompts")
    # Culling is only committed by apply, which opening the panel does: the culled row leaves the list.
    page.get_by_title("keep / cull").first.click()
    page.get_by_role("button", name="refine this prompt").nth(2).click()
    panel = page.get_by_role("dialog", name="refine a prompt")
    expect(panel).to_contain_text("Refine “V3”")
    panel.get_by_label("what you want").fill("green cloak")

    panel.get_by_role("button", name="start round 1").click()

    card = panel.get_by_label("round 1")
    expect(card).to_contain_text("a sprite variation 3", timeout=15000)
    expect(panel).to_contain_text("Refine “V3”")
    assert page.problems == []


def test_refine_describes_with_the_pipeline_chosen_in_its_panel_and_remembers_it(workbench, page, tmp_path):
    from pathlib import Path

    # A second describe pipeline in the project, which lists first and so is the default.
    starter = Path(__file__).parents[2] / "src/asset_workbench/starters/describe-qwen3vl.json"
    copy = tmp_path / "describe-copy.json"
    copy.write_text(starter.read_text(encoding="utf-8"), encoding="utf-8")
    post_json(workbench.base, "/generate/import", {"path": str(copy), "scope": "project"})
    panel = open_refine(workbench, page)

    picker = panel.get_by_role("combobox", name="describe pipeline")
    expect(picker).to_have_text("describe-copy.json")
    picker.click()
    page.get_by_role("option", name="describe-qwen3vl.json").click()
    expect(picker).to_have_text("describe-qwen3vl.json")
    panel.get_by_role("button", name="start round 1").click()
    expect(panel.get_by_label("round 1")).to_contain_text("a fox girl with orange hair", timeout=15000)

    # Both renders were described, and by the pipeline chosen, not the default.
    described = [e for e in get_json(workbench.base, "/events.json")["events"] if e["kind"] == "described"]
    assert [e["workflow"] for e in described] == ["starter:describe-qwen3vl.json"] * 2

    panel.locator(".rf-foot").get_by_role("button", name="close", exact=True).click()
    page.get_by_role("button", name="refined · 1 round").click()
    reopened = page.get_by_role("dialog", name="refine a prompt")
    expect(reopened.get_by_role("combobox", name="describe pipeline")).to_have_text("describe-qwen3vl.json")
    assert page.problems == []


def test_the_gallery_key_hints_stay_in_view_however_many_images_there_are(workbench, page):
    rendered(workbench)
    for _ in range(3):
        post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    page.set_viewport_size({"width": 1000, "height": 500})
    page.goto(f"{workbench.base}/?stage=gallery")
    hints = page.get_by_label("keyboard shortcuts")
    expect(hints).to_be_visible()

    def in_view():
        box = hints.bounding_box()
        return box is not None and box["y"] + box["height"] <= 500 + 1

    eventually(in_view)
    assert page.locator(".gallery-grid .gallery-tile").count() > 20


# ---- reopening a project ------------------------------------------------------


def current_step(page):
    return page.locator(".step.on .step-name")


def test_a_project_opens_on_its_first_unfinished_step(workbench, page):
    page.goto(f"{workbench.base}/")
    expect(current_step(page)).to_have_text("pipeline")

    post_json(workbench.base, "/generate/pipeline", {"pipeline": "global:flux.json"}, method="PUT")
    page.goto(f"{workbench.base}/")
    expect(current_step(page)).to_have_text("prompts")

    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 3})
    post_json(workbench.base, "/prompts/save", {})
    page.goto(f"{workbench.base}/")
    expect(current_step(page)).to_have_text("generate")

    post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    page.goto(f"{workbench.base}/")
    expect(current_step(page)).to_have_text("gallery")
    assert page.problems == []


def test_a_stage_asked_for_in_the_address_wins_over_the_resumed_one(workbench, page):
    rendered(workbench)
    post_json(workbench.base, "/generate/pipeline", {"pipeline": "global:flux.json"}, method="PUT")

    page.goto(f"{workbench.base}/?stage=pipeline")

    expect(current_step(page)).to_have_text("pipeline")
    assert page.problems == []


def test_the_page_does_not_move_on_by_itself_once_it_has_opened(workbench, page):
    post_json(workbench.base, "/generate/pipeline", {"pipeline": "global:flux.json"}, method="PUT")
    page.goto(f"{workbench.base}/")
    expect(current_step(page)).to_have_text("prompts")

    # Prompts are written from elsewhere; the open page keeps the step it is on.
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 3})
    post_json(workbench.base, "/prompts/save", {})
    page.wait_for_timeout(800)
    expect(current_step(page)).to_have_text("prompts")


# ---- renders waiting in line survive a reload -------------------------------


def _hold_the_second_image(workbench):
    import threading

    from conftest import FakeComfyClient

    release, reached = threading.Event(), threading.Event()

    def hold(n):
        if n == 2:
            reached.set()
            release.wait(20)

    workbench.fakes.comfy = lambda: FakeComfyClient(on_wait=hold)
    return release, reached


def test_a_render_that_has_to_wait_is_filed_in_the_project_until_it_starts(workbench, page):
    rendered(workbench)
    post_json(workbench.base, "/generate/pipeline", {"pipeline": "global:flux.json"}, method="PUT")
    release, reached = _hold_the_second_image(workbench)

    page.goto(f"{workbench.base}/?stage=generate")
    page.get_by_role("button", name=re.compile(r"^render \d+ images?$")).click()
    assert reached.wait(10)
    # The first render has the line; this one waits behind it, and is kept in the project.
    page.get_by_role("button", name="queue ").click()
    eventually(lambda: len(get_json(workbench.base, "/generate/waiting")["waiting"]) == 1)
    kept = get_json(workbench.base, "/generate/waiting")["waiting"][0]
    assert kept["kind"] == "queue" and kept["body"]["workflow"] == "global:flux.json"

    # Its turn comes, it starts, and it is no longer something that could be lost.
    release.set()
    eventually(lambda: get_json(workbench.base, "/generate/waiting")["waiting"] == [], seconds=20)
    assert page.problems == []


def test_renders_left_waiting_by_a_closed_page_are_offered_and_can_be_resumed(workbench, page):
    rendered(workbench)
    before = len(get_json(workbench.base, "/generate/images.json")["images"])
    post_json(workbench.base, "/generate/waiting",
              {"id": "gone-1", "kind": "queue", "body": {"workflow": "flux.json"}, "label": "rendering"})

    page.goto(f"{workbench.base}/?stage=gallery")
    note = page.locator(".waiting-note")
    expect(note).to_contain_text("1 render was waiting when this page closed")
    note.get_by_role("button", name="resume").click()

    expect(note).to_have_count(0)
    eventually(lambda: len(get_json(workbench.base, "/generate/images.json")["images"]) == before + 8, seconds=20)
    assert get_json(workbench.base, "/generate/waiting")["waiting"] == []
    assert page.problems == []


def test_discarding_the_renders_left_waiting_forgets_them_without_rendering(workbench, page):
    rendered(workbench)
    before = len(get_json(workbench.base, "/generate/images.json")["images"])
    for n in (1, 2):
        post_json(workbench.base, "/generate/waiting",
                  {"id": f"gone-{n}", "kind": "queue", "body": {"workflow": "flux.json"}})

    page.goto(f"{workbench.base}/?stage=gallery")
    expect(page.locator(".waiting-note")).to_contain_text("2 renders were waiting")
    page.locator(".waiting-note").get_by_role("button", name="discard").click()

    expect(page.locator(".waiting-note")).to_have_count(0)
    eventually(lambda: get_json(workbench.base, "/generate/waiting")["waiting"] == [])
    assert len(get_json(workbench.base, "/generate/images.json")["images"]) == before
    assert page.problems == []


def test_a_render_the_server_stopped_answering_can_be_given_up_on_so_the_line_moves(workbench, page):
    rendered(workbench)
    post_json(workbench.base, "/generate/pipeline", {"pipeline": "global:flux.json"}, method="PUT")
    hung = []

    def hang_the_first_render(route):
        # Never answered, as when the server dies mid-request; a second request is left alone.
        if hung:
            return route.continue_()
        hung.append(route)

    page.route("**/generate/queue", hang_the_first_render)
    page.goto(f"{workbench.base}/?stage=generate")
    page.get_by_role("button", name=re.compile(r"^render \d+ images?$")).click()
    eventually(lambda: len(hung) == 1)
    # The polls stop being answered too, so the page calls the contact lost.
    page.route("**/progress/**", lambda route: route.abort())
    expect(page.locator(".job-title")).to_contain_text("Lost contact", timeout=10000)

    page.get_by_role("button", name=re.compile(r"^stop")).click()

    expect(page.locator(".snackbar")).to_contain_text("stopped answering")
    expect(page.locator(".job-title")).not_to_contain_text("Lost contact")
    page.unroute("**/progress/**")
    # The line is free again: another render starts instead of waiting behind the dead one.
    page.get_by_role("button", name=re.compile(r"^render \d+ images?$")).click()
    expect(page.locator(".job-title")).to_contain_text("Rendered", timeout=15000)
