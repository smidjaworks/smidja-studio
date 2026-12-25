"""The real page, in a real browser: sprite-workbench's pages mounted in the shell.

Everything else here checks the server over HTTP. These load the page in Chrome
(through pytest-playwright) and do what a person does, which is the only way to
know the import map, the scoped stylesheet and the mounted pages work together.
Skipped when no browser is installed (see conftest.py).
"""

from __future__ import annotations

import re
import threading

import pytest
from conftest import SRC, get_json, post_json
from frames.test_build import make_video
from playwright.sync_api import expect

from e2e.conftest import (
    PICK_THUMBS,
    Proposes,
    built_and_saved,
    choose_pipeline,
    close_jobs,
    eventually,
    hold_comfy,
    hold_the_refine_render,
    open_activity,
    open_assets,
    open_jobs,
    open_refine,
    open_set_tab,
    open_stage,
    open_tab,
    page_until,
    pick_on_filmstrip,
    rendered,
    seed_prompts,
    settle,
)

# ---- the build pages mount in the shell ------------------------------------


def test_the_pick_page_mounts_in_the_shell_with_its_frames(built, page):
    open_stage(page, built, "pick")

    expect(page.locator(".project.build-scope")).to_be_visible()
    expect(page.get_by_text("pick candidates")).to_be_visible()
    expect(page.locator(PICK_THUMBS)).to_have_count(3)
    # The shell around it: the set's tab, its bar and the rail, edit lit; no stepper on the build places.
    for selector in (".set-tabs .run-tab.on", ".setbar", ".place-assets"):
        expect(page.locator(selector)).to_be_visible()
    expect(page.locator(".step")).to_have_count(0)
    expect(page.locator(".place-edit")).to_have_attribute("aria-current", "page")


def test_with_no_frame_set_the_build_steps_open_a_start_page(workbench, page):
    open_stage(page, workbench, "pick")

    expect(page.locator(".start-build")).to_be_visible()
    for door in ("from a folder of images", "from a video", "from your renders"):
        expect(page.get_by_role("button", name=door)).to_be_visible()
    # No build place is locked: each can be entered with nothing made first.
    for place in ("edit", "sheet", "layers"):
        expect(page.locator(f".places .place-{place}")).to_be_enabled()


class _SecondLooksOdd:
    """A writer that answers the likeness check: the second frame is not like the rest."""

    def complete(self, messages):
        import json

        return json.dumps(
            {
                "odd": [{"frame": 2, "reason": "eyes closed, no hair ornament"}],
                "agree": "face and outfit",
            }
        )


def test_the_likeness_check_on_pick_tags_the_odd_frame_and_offers_to_unpick_it(workbench, page):
    ids = rendered(workbench)
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids[:4], "name": "deer-walk"})
    workbench.fakes.llm = _SecondLooksOdd
    open_stage(page, workbench, "pick")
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


def test_a_likeness_answer_for_the_set_left_is_dropped(workbench, page):
    ids = rendered(workbench)
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids[:4], "name": "fox"})
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids[:4], "name": "deer-walk"})
    workbench.fakes.llm = _SecondLooksOdd
    held = []
    page.route("**/build/likeness", lambda route: held.append(route))
    open_stage(page, workbench, "pick")
    likeness = page.get_by_role("region", name="likeness")
    with page.expect_request("**/build/likeness"):
        likeness.get_by_role("button", name="check likeness of 4 frames").click()

    open_set_tab(page, "fox")
    answered = held[0].fetch()
    assert answered.ok, answered.text()
    with page.expect_response("**/build/likeness"):
        held[0].fulfill(response=answered)

    # Fox was never checked: nothing of it is tagged, and it can be.
    expect(likeness.get_by_role("button", name="check likeness of 4 frames")).to_be_enabled()
    expect(page.locator(".grid .cell:not(.hidden)")).to_have_count(4)
    expect(page.locator(".grid .flag")).to_have_count(0)


def test_with_three_or_more_picked_the_likeness_check_compares_only_those(workbench, page):
    ids = rendered(workbench)
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids[:5], "name": "deer-walk"})
    workbench.fakes.llm = _SecondLooksOdd
    open_stage(page, workbench, "pick")
    cells = page.locator(".grid .cell")
    expect(cells).to_have_count(5)
    # The page opens with the suggestions picked; start from none.
    page.get_by_role("button", name="deselect").click()
    expect(page.locator(".grid .cell.selected")).to_have_count(0)
    for at in (0, 2, 4):
        cells.nth(at).click()

    page.get_by_role("button", name="check likeness of 3 picked").click()

    # The second of the three checked is frame 3.
    card = page.get_by_role("region", name="likeness").get_by_role("group", name="frame 3")
    expect(card).to_contain_text("#3 looks different from the rest", timeout=15000)
    expect(card.get_by_role("button", name="unpick it")).to_be_enabled()


# ---- the hand-off ----------------------------------------------------------


def test_a_name_typed_before_the_suggestion_arrives_is_not_overwritten(workbench, page):
    rendered(workbench)
    held = []
    # Hold the list of existing sets back, so the suggested name arrives after typing.
    page.route("**/build/frames/sets", lambda route: held.append(route))

    open_assets(page, workbench)
    page.locator(".gallery-tile .thumb img").first.click()
    page.locator(".bulk-build").click()
    name = page.get_by_role("group", name="a frame set from the selection").get_by_label(
        "frame set name"
    )
    name.fill("deer-walk")
    # Route handlers only run while the page is being driven, so wait through it.
    page_until(page, lambda: held, 5)
    held[0].continue_()

    expect(page.locator(".handoff-free")).to_have_text("free")
    expect(name).to_have_value("deer-walk")


def test_the_bar_refuses_a_taken_name_until_add_or_replace_is_chosen(workbench, page):
    ids = rendered(workbench)
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids[:2], "name": "frames"})

    open_assets(page, workbench)
    page.locator(".gallery-tile .thumb img").nth(0).click()
    page.locator(".gallery-tile .thumb img").nth(2).click(modifiers=["Control"])
    page.locator(".bulk-build").click()

    bar = page.get_by_role("group", name="a frame set from the selection")
    name = bar.get_by_label("frame set name")
    build = bar.get_by_role("button", name="build the set")
    taken = bar.get_by_role("radiogroup", name="if the name is taken")
    # The suggestion steps past the taken name, and nothing asks about a taken one yet.
    expect(name).to_have_value("frames-2")
    expect(taken).to_have_count(0)
    # Typing the taken one is blocked until it is answered.
    name.fill("frames")
    expect(bar.locator(".handoff-free")).to_have_text("taken")
    expect(build).to_be_disabled()

    expect(taken.get_by_role("radio")).to_have_text(["add to it", "replace it", "new name"])
    taken.get_by_role("radio", name="add to it").click()
    expect(build).to_be_enabled()


def test_the_bar_numbers_the_pictures_in_the_order_selected_and_other_ways_opens_the_sheet(
    workbench, page
):
    rendered(workbench)
    open_assets(page, workbench)
    tiles = page.locator(".gallery-grid .gallery-tile")
    tiles.nth(2).locator(".thumb img").click()
    tiles.nth(0).locator(".thumb img").click(modifiers=["Control"])
    page.locator(".bulk-build").click()

    bar = page.get_by_role("group", name="a frame set from the selection")
    expect(bar).to_contain_text("2 pictures")
    expect(tiles.nth(2).locator(".tile-order")).to_have_text("1")
    expect(tiles.nth(0).locator(".tile-order")).to_have_text("2")
    # Another one selected comes last.
    tiles.nth(1).locator(".thumb img").click(modifiers=["Control"])
    expect(tiles.nth(1).locator(".tile-order")).to_have_text("3")
    expect(bar).to_contain_text("3 pictures")

    bar.get_by_role("button", name="other ways…").click()
    sheet = page.get_by_role("dialog", name="build sprites")
    expect(sheet.locator(".dialog-header")).to_contain_text("build sprites from 3 images")
    expect(bar).to_have_count(0)
    expect(page.locator(".tile-order")).to_have_count(0)


# ---- what is kept, and the history rail -------------------------------------------


def test_the_kinds_narrow_what_is_kept_and_a_sheet_leads_back_to_its_frame_set(workbench, page):
    built_and_saved(workbench)

    page.goto(f"{workbench.base}/#/assets?state=kept")
    kinds = page.get_by_role("radiogroup", name="kind")
    expect(kinds.get_by_role("radio", name=re.compile("^all"))).to_contain_text("2")
    expect(kinds.get_by_role("radio", name=re.compile("^animations"))).to_contain_text("1")

    kinds.get_by_role("radio", name=re.compile("^sheets")).click()
    expect(page.locator(".gallery-tile")).to_have_count(1)
    expect(page.locator(".kind-badge")).to_have_text("sheet")

    page.locator(".gallery-tile").get_by_role("button", name="enlarge and show details").click()
    viewer = page.get_by_role("region", name="image details", exact=True)
    viewer.get_by_role("tab", name="history").click()
    history = viewer.get_by_role("region", name="history")
    for step in ("packed from", "deer-walk", "1 frame of", "from the prompt"):
        expect(history).to_contain_text(step)

    history.locator(".hist-card-main").first.click()
    expect(page.locator(".build-scope .stage-title")).to_be_visible()
    expect(open_tab(page)).to_have_text("deer-walk")


def test_a_search_is_saved_with_a_live_count_and_applied_again(workbench, page):
    built_and_saved(workbench)

    page.goto(f"{workbench.base}/#/assets?state=kept&q=kind%3Asheet")
    expect(page.locator(".gallery-tile")).to_have_count(1)

    page.get_by_role("button", name="saved").click()
    page.get_by_role("menuitem", name="save this search…").click()
    dialog = page.get_by_role("dialog", name="save this search")
    dialog.get_by_label("name").fill("Sheets")
    dialog.get_by_role("button", name="save").click()

    page.goto(f"{workbench.base}/#/assets?state=kept")
    page.reload()  # a fresh page with nothing typed: both entries show
    expect(page.locator(".gallery-tile")).to_have_count(2)
    page.get_by_role("button", name="saved").click()
    expect(page.get_by_role("menuitem", name=re.compile("^Sheets"))).to_contain_text("1")
    page.get_by_role("menuitem", name=re.compile("^Sheets")).click()
    expect(page.locator(".gallery-tile")).to_have_count(1)
    page.wait_for_url(re.compile(r"q=kind"))


def test_the_history_rail_lists_the_build_saves_in_blue_and_filters_them(workbench, page):
    built_and_saved(workbench)

    open_stage(page, workbench, "pack")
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
    assert all(
        text.split()[0] in ("built", "packed", "animated") for text in labels.all_inner_texts()
    )


def test_the_history_bar_takes_no_width_while_closed_and_opens_over_the_stage(workbench, page):
    built_and_saved(workbench)

    # Generate keeps a stepper; the build places have none (build places rethink canvas).
    open_stage(page, workbench, "prompts")
    expect(page.locator(".rail")).to_have_count(0)
    stepper, stage = (page.locator(s).bounding_box() for s in (".stepper", ".work-main"))
    # The places rail takes the window's left edge; beside it the step bar and the stage have the rest.
    places = page.locator(".places").bounding_box()["width"]
    width = page.evaluate("document.documentElement.clientWidth")
    # Closed, the stage has all of that width and the step bar spans it.
    assert (
        stage["width"] == width - places
        and stepper["x"] == places
        and stepper["width"] == width - places
    )
    assert page.evaluate(
        "(() => { const s = document.querySelector('.stepper'); return s.scrollWidth <= s.clientWidth; })()"
    )

    open_activity(page)
    rail = page.locator(".rail").bounding_box()
    assert page.locator(".rail.rail-drawer").count() == 1  # the shared Drawer
    # A drawer on the right edge, hung from the title bar's foot, that does not move the stage.
    title = page.locator(".title-bar").bounding_box()
    assert rail["x"] + rail["width"] == width and rail["y"] == title["y"] + title["height"]
    assert page.locator(".rail-layer .drawer-scrim.closes").count() == 1
    assert page.locator(".work-main").bounding_box()["width"] == width - places

    page.keyboard.press("Escape")
    expect(page.locator(".rail")).to_have_count(0)
    page.get_by_role("button", name=re.compile(r"^history")).click()
    expect(page.locator(".rail")).to_be_visible()
    page.mouse.click(200, 400)  # outside the drawer
    expect(page.locator(".rail")).to_have_count(0)


def test_new_history_shows_a_count_on_the_button_until_the_bar_has_been_open(workbench, page):
    rendered(workbench)  # two events: the prompts and the render

    open_assets(page, workbench)
    button = page.get_by_role("button", name=re.compile(r"^history"))
    # A project opened for the first time starts at zero, not at its whole history. Wait for
    # the page to have recorded that, or the visit below would be a first visit as well.
    # (kept as a shared preference by the server, which a reload or another port reads back)
    page_until(
        page,
        lambda: (
            str(workbench.project)
            in (get_json(workbench.base, "/preferences.json")["global"].get("activity.seen") or {})
        ),
        5,
    )
    expect(button.locator(".activity-badge")).to_have_count(0)

    seed_prompts(workbench, 3, "a fox")
    page.reload()
    expect(button.locator(".activity-badge")).to_have_text("1")
    expect(button).to_have_attribute("aria-label", "history, 1 new")

    button.click()
    expect(page.locator(".rail")).to_be_visible()
    page.keyboard.press("Escape")
    expect(button.locator(".activity-badge")).to_have_count(0)
    page.reload()
    expect(
        page.get_by_role("button", name=re.compile(r"^history")).locator(".activity-badge")
    ).to_have_count(0)


def test_a_pinned_history_bar_docks_beside_the_stage_and_stays_pinned_after_a_reload(
    workbench, page
):
    built_and_saved(workbench)

    open_stage(page, workbench, "pack")
    open_activity(page)
    page.get_by_role("button", name="pin history beside the page").click()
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

    page.get_by_role("button", name="unpin history").click()
    expect(page.locator(".rail")).to_have_count(0)
    page.reload()
    expect(page.locator(".rail")).to_have_count(0)


# ---- starting from files, and the replace question --------------------------


def test_a_video_imports_from_the_page(workbench, page, tmp_path):
    make_video(tmp_path / "clip.mp4")

    open_stage(page, workbench, "pick")
    page.get_by_role("button", name="from a video").click()
    sheet = page.get_by_role("dialog", name="import frames")
    # In a browser the video's path is typed; the desktop window asks the system's window.
    sheet.get_by_label("path").fill(str(tmp_path / "clip.mp4"))
    expect(sheet.get_by_label("frame set name")).to_have_value("clip")
    sheet.locator(".dialog-footer .btn.filled").click()

    expect(page.locator(".build-scope .stage-title")).to_be_visible()
    expect(open_tab(page)).to_have_text("clip")


@pytest.mark.allow_problems
def test_a_refused_overwrite_asks_and_replace_sends_the_same_save_again(workbench, page):
    built_and_saved(workbench)  # a sheet and an animation are already on disk
    sheet = next((workbench.project / "out").rglob("deer-walk.png"))
    before = sheet.stat().st_mtime_ns

    open_stage(page, workbench, "pack")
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


def test_the_pipeline_dialog_lists_by_kind_and_the_choice_survives_a_reload(workbench, page):
    open_stage(page, workbench, "pipeline")
    dialog = page.locator(".dialog[aria-label='choose a pipeline']")
    expect(dialog).to_be_visible()
    image = dialog.get_by_role("region", name="image")
    expect(
        image.get_by_role("button", name=re.compile("flux.json")).locator(".where")
    ).to_have_text("everywhere")
    expect(
        image.get_by_role("button", name=re.compile("image_qwen_image_2_1_edit.json")).locator(
            ".where"
        )
    ).to_have_text("starter")
    expect(dialog.get_by_role("region", name="in use")).to_have_count(0)

    dialog.get_by_role("button", name=re.compile("flux.json")).click()
    dialog.get_by_role("button", name="use this pipeline").click()
    expect(dialog).to_have_count(0)
    eventually(
        lambda: get_json(workbench.base, "/generate/pipeline")["pipeline"] == "global:flux.json"
    )

    page.reload()
    expect(page.locator(".preset.on.static")).to_contain_text("flux.json")
    # The one in use stands first when the dialog opens again.
    page.get_by_role("button", name="change pipeline").click()
    expect(dialog.get_by_role("region", name="in use")).to_contain_text("flux.json")
    expect(dialog.get_by_role("region", name="image")).not_to_contain_text("flux.json")


def test_the_generate_page_shows_only_the_latest_runs_images_grouped_by_prompt(workbench, page):
    seed_prompts(workbench)
    put_status, _ = choose_pipeline(workbench)
    assert put_status == 200
    # An earlier run, so the project holds more images than the page should show.
    post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})

    open_stage(page, workbench, "generate")
    # The server remembers the newest run, so a fresh page shows that run, not the
    # whole project: the earlier 8 images are all there is to see.
    expect(page.locator(".rbox img")).to_have_count(8)
    expect(page.locator(".run-empty")).to_have_count(0)

    page.get_by_role("main").get_by_role("button", name=re.compile(r"^render \d+ images?$")).click()
    expect(page.locator(".job-title")).to_contain_text("Rendered 8 images from 8 prompts")
    expect(page.locator(".rprompt")).to_have_count(8)
    expect(page.locator(".rbox img")).to_have_count(8)
    assert len(get_json(workbench.base, "/generate/images.json")["images"]) == 16


def test_a_failed_tile_can_be_retried_and_joins_the_run(workbench, page):
    from conftest import FakeComfyClient

    seed_prompts(workbench)
    choose_pipeline(workbench)
    workbench.fakes.comfy = lambda: FakeComfyClient(fail={3})

    open_stage(page, workbench, "generate")
    page.get_by_role("main").get_by_role("button", name=re.compile(r"^render \d+ images?$")).click()
    expect(page.locator(".job-title")).to_contain_text("Rendered 7 of 8: 1 failed")
    expect(page.locator(".rbox.failed")).to_have_count(1)

    workbench.fakes.comfy = lambda: FakeComfyClient()
    page.get_by_role("button", name="render the failed one again").click()
    expect(page.locator(".job-title")).to_contain_text("Rendered 8 images from 8 prompts")
    expect(page.locator(".rbox.failed")).to_have_count(0)
    expect(page.locator(".rbox img")).to_have_count(8)


def test_writing_prompts_while_a_render_runs_leaves_the_render_and_its_result_alone(
    workbench, page
):
    import threading

    from conftest import FakeComfyClient, StreamingCompleter

    seed_prompts(workbench)
    choose_pipeline(workbench)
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

    open_stage(page, workbench, "generate")
    page.get_by_role("main").get_by_role("button", name=re.compile(r"^render \d+ images?$")).click()
    assert render_reached.wait(10)

    # Off to the prompts step, and write more while the render is held mid-way.
    page.locator(".step").filter(
        has=page.locator(".step-name", has_text=re.compile(r"^prompts$"))
    ).click()
    page.get_by_role("button", name=re.compile(r"^(add|write) \d+$")).click()
    assert prompts_reached.wait(10)

    # Both jobs are live and neither is on screen: the pill counts both, the bar lists both as running.
    page.locator(".step").filter(
        has=page.locator(".step-name", has_text=re.compile(r"^pipeline$"))
    ).click()
    expect(page.locator(".jobs-pill")).to_have_text("jobs · 2 running")
    bar = open_jobs(page)
    expect(bar.locator(".jstrip.at-running")).to_have_count(2)

    release_prompts.set()
    expect(bar.locator(".jstrip")).to_have_count(1)  # the prompts finished; the render goes on
    release_render.set()
    expect(page.locator(".jobs-pill")).to_have_text("jobs")
    close_jobs(page)
    page.locator(".step").filter(
        has=page.locator(".step-name", has_text=re.compile(r"^render$"))
    ).click()
    expect(page.locator(".job-title")).to_contain_text("Rendered 8 images from 8 prompts")
    expect(page.locator(".rbox img")).to_have_count(8)


def test_the_strip_reports_percent_time_left_and_a_slow_count_only_for_counted_jobs(
    workbench, page
):
    page.goto(f"{workbench.base}/")
    detail = lambda job, idle: page.evaluate(
        "([job, idle]) => import('/state/progress.js').then((m) => m.stripDetail(job, idle))",
        [job, idle],
    )
    measuring = {
        "running": True,
        "stalled": False,
        "items": [],
        "total": 1280,
        "done": 412,
        "elapsed_ms": 40000,
    }

    moving = detail(measuring, 1000)
    assert moving["detail"] == "412 / 1,280 · 32% · about 01:24 left"
    assert moving["slow"] is False

    stuck = detail(measuring, 21000)
    assert stuck["slow"] is True and stuck["detail"].endswith("nothing new for 21 s")

    # Too early to trust a rate: the count alone, and nothing is promised.
    assert detail({**measuring, "elapsed_ms": 1500}, 0)["detail"] == "412 / 1,280"
    assert detail({**measuring, "done": 0}, 0)["detail"] == "0 / 1,280"

    # A render legitimately spends longer than 20 s on one image, so it is never "slow".
    rendering = {
        **measuring,
        "total": 8,
        "done": 2,
        "items": [{"image_index": 0, "status": "running", "step": 7, "steps": 20}],
    }
    shown = detail(rendering, 60000)
    assert shown["slow"] is False and shown["detail"] == "image 3 / 8 · step 7 / 20"


def test_a_long_error_still_leaves_the_retry_button_inside_its_tile(workbench, page):
    from conftest import FakeComfyClient

    from comfy_batch.client import ComfyError

    class Wordy(FakeComfyClient):
        def await_prompt(self, prompt_id, on_progress=None, on_node=None, on_reach=None):
            if self.queued == 3:
                raise ComfyError(
                    "Prompt outputs failed validation: " + "KSampler: value not in list; " * 4
                )
            return super().await_prompt(prompt_id, on_progress, on_node)

    seed_prompts(workbench)
    choose_pipeline(workbench)
    workbench.fakes.comfy = lambda: Wordy()

    open_stage(page, workbench, "generate")
    page.get_by_role("main").get_by_role("button", name=re.compile(r"^render \d+ images?$")).click()
    tile = page.locator(".rbox.failed")
    expect(tile).to_have_count(1)
    # Measured once the tile has settled: it is laid out over a frame or two.
    tile.get_by_role("button", name=re.compile("Retry")).element_handle().wait_for_element_state(
        "stable"
    )
    tile.evaluate(
        "t => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)))"
    )
    box, retry = (
        tile.bounding_box(),
        tile.get_by_role("button", name=re.compile("Retry")).bounding_box(),
    )
    assert retry["y"] + retry["height"] <= box["y"] + box["height"] + 1


def test_a_page_opened_mid_render_waits_for_it_and_then_shows_its_result(workbench, page):
    import threading

    seed_prompts(workbench)
    choose_pipeline(workbench)
    reached, release = hold_comfy(workbench, at=2)
    # Started from elsewhere (another tab, say), so this page has no job of its own.
    threading.Thread(
        target=post_json,
        args=(workbench.base, "/generate/queue", {"workflow": "flux.json"}),
        daemon=True,
    ).start()
    assert reached.wait(10)

    open_stage(page, workbench, "generate")
    # Found in the project's render line and shown in full, as if this page had started it.
    expect(page.locator(".job-title")).to_contain_text("Rendering 8 images")
    # Pressing render during a render queues another; the button says so.
    expect(page.get_by_role("button", name="queue ")).to_be_enabled()

    release.set()
    expect(page.locator(".job-title")).to_contain_text(
        "Rendered 8 images from 8 prompts", timeout=15000
    )


def test_a_workflow_that_starts_from_a_picture_renders_once_one_is_chosen_from_the_gallery(
    workbench, page, tmp_path
):
    from conftest import FakeComfyClient
    from make.test_source_images import _first_image, _img2img

    ref = _img2img(workbench, tmp_path)
    _first_image(workbench)  # something in the gallery to start from
    post_json(workbench.base, "/generate/pipeline", {"pipeline": ref}, method="PUT")
    clients = []
    workbench.fakes.comfy = lambda: (clients.append(FakeComfyClient()), clients[-1])[1]

    open_stage(page, workbench, "generate")
    render = page.get_by_role("main").get_by_role(
        "button", name=re.compile(r"^render \d+ images?$")
    )
    expect(page.get_by_text("starts from a picture")).to_be_visible()
    expect(render).to_be_disabled()

    page.get_by_role("button", name="choose from assets").click()
    page.locator(".ptile-pick").first.click()
    expect(page.locator(".source-thumb img")).to_have_count(1)
    expect(render).to_be_enabled()

    render.click()
    expect(page.locator(".job-title")).to_contain_text("Rendered 8 images from 8 prompts")
    assert len(clients[-1].uploads) == 1


def test_a_source_image_can_be_chosen_for_each_prompt_and_switched_back_to_one_for_all(
    workbench, page, tmp_path
):
    from conftest import FakeComfyClient
    from make.test_source_images import _first_image, _img2img

    ref = _img2img(workbench, tmp_path)
    _first_image(workbench)  # eight images in the gallery, eight prompts
    post_json(workbench.base, "/generate/pipeline", {"pipeline": ref}, method="PUT")
    clients = []
    workbench.fakes.comfy = lambda: (clients.append(FakeComfyClient()), clients[-1])[1]

    open_stage(page, workbench, "generate")
    render = page.get_by_role("main").get_by_role(
        "button", name=re.compile(r"^render \d+ images?$")
    )
    page.get_by_role("radio", name="one per prompt").click()
    expect(page.locator(".source-list li")).to_have_count(8)
    expect(render).to_be_disabled()

    for n in range(8):  # an image for every prompt; the selection moves down by itself
        pick_on_filmstrip(page, n)
        if n < 7:
            expect(render).to_be_disabled()
    expect(render).to_be_enabled()

    # Back to one image for all: nothing chosen there yet, so it asks again.
    page.get_by_role("radio", name="same for every prompt").click()
    expect(render).to_be_disabled()
    page.get_by_role("radio", name="one per prompt").click()
    expect(render).to_be_enabled()  # the eight choices were kept

    render.click()
    expect(page.locator(".job-title")).to_contain_text("Rendered 8 images from 8 prompts")
    assert len(clients[-1].uploads) == 8


def test_the_render_bar_states_the_cost_and_why_it_cannot_be_pressed(workbench, page, tmp_path):
    from make.test_source_images import _first_image, _img2img

    ref = _img2img(workbench, tmp_path)
    _first_image(workbench)
    post_json(workbench.base, "/generate/pipeline", {"pipeline": ref}, method="PUT")

    open_stage(page, workbench, "generate")
    bar = page.get_by_role("region", name="render", exact=True)
    expect(bar).to_contain_text("8 prompts × 1 image = 8 renders")
    expect(bar).to_contain_text("choose a source image")

    page.get_by_label("images per prompt").fill("2")
    expect(bar).to_contain_text("8 prompts × 2 images = 16 renders")

    page.get_by_role("radio", name="one per prompt").click()
    for n in (0, 1, 2):
        pick_on_filmstrip(page, n)
    page.get_by_role("button", name=re.compile(r"^prompt 5:")).click()  # skip prompt 04
    for n in (4, 5, 6, 7):
        pick_on_filmstrip(page, n)
    expect(bar).to_contain_text("prompt 04 still needs a source image")
    expect(bar.get_by_role("button", name=re.compile(r"^render \d+ images$"))).to_be_disabled()

    pick_on_filmstrip(page, 3)  # the selection came back round to the empty row
    expect(bar).to_contain_text("ready")
    expect(bar.get_by_role("button", name="render 16 images")).to_be_enabled()


def test_the_cost_line_reads_plainly_and_only_guesses_a_time_from_earlier_images(workbench, page):
    page.goto(f"{workbench.base}/")
    cost = lambda *args: page.evaluate(
        "(args) => import('/stages/generate_bar.js').then((m) => m.costLine(...args))", list(args)
    )

    assert cost(8, 2, 14)["line"] == "8 prompts × 2 images = 16 renders"
    assert cost(8, 2, 14)["note"] == "about 4 min, from 14 s each so far"
    assert cost(1, 1, 20)["line"] == "1 prompt × 1 image = 1 render"
    assert cost(1, 1, 20)["note"] == "about 20 s, from 20 s each so far"
    assert cost(8, 2, None)["note"] == ""


def test_the_filmstrip_helpers_fill_the_rest_cycle_the_gallery_and_clear(workbench, page, tmp_path):
    from make.test_source_images import _first_image, _img2img

    ref = _img2img(workbench, tmp_path)
    _first_image(workbench)
    post_json(workbench.base, "/generate/pipeline", {"pipeline": ref}, method="PUT")
    open_stage(page, workbench, "generate")
    bar = page.get_by_role("region", name="render", exact=True)
    page.get_by_role("radio", name="one per prompt").click()
    states = page.locator(".source-state")

    pick_on_filmstrip(page, 0)
    page.get_by_role("button", name="fill the rest with this one").click()
    expect(states.filter(has_text="chosen")).to_have_count(8)
    expect(bar).to_contain_text("ready")

    page.get_by_role("button", name="clear all").click()
    expect(states.filter(has_text="chosen")).to_have_count(0)
    expect(bar).to_contain_text("still need a source image")

    page.get_by_role("button", name="cycle through the renders").click()
    expect(states.filter(has_text="chosen")).to_have_count(8)


def test_each_step_says_what_it_holds_and_a_failed_render_marks_the_render_step(workbench, page):
    from conftest import FakeComfyClient

    seed_prompts(workbench)
    choose_pipeline(workbench)
    workbench.fakes.comfy = lambda: FakeComfyClient(fail={3})
    post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})

    open_stage(page, workbench, "generate")
    note = lambda name: (
        page.locator(".step")
        .filter(has=page.locator(".step-name", has_text=re.compile(f"^{name}$")))
        .locator(".step-note")
    )
    expect(note("pipeline")).to_have_text("flux")
    expect(note("prompts")).to_have_text("8 prompts")
    expect(note("render")).to_have_text("1 failed, retry")
    expect(page.locator(".step.attention .step-name")).to_have_text("render")
    # Pick is compose's; generate's own hand-off says nothing waits there yet.
    expect(note("pick")).to_have_count(0)
    expect(page.locator(".step-handoff .step-note")).to_have_text("keep the good ones")

    workbench.fakes.comfy = lambda: FakeComfyClient()
    page.get_by_role("button", name="render the failed one again").click()
    expect(note("render")).to_have_text("8 images")
    expect(page.locator(".step.attention")).to_have_count(0)


def test_pipeline_rows_say_what_a_preset_needs_and_what_comfyui_lacks(workbench, page, tmp_path):
    from make.test_pipeline_cards import Installed
    from make.test_source_images import _img2img

    _img2img(workbench, tmp_path)
    Installed.lacking = {"VAEDecode"}
    workbench.fakes.comfy = lambda: Installed()

    open_stage(page, workbench, "pipeline")
    dialog = page.locator(".dialog[aria-label='choose a pipeline']")
    row = dialog.get_by_role("button", name=re.compile("img2img.json"))
    expect(row).to_contain_text("needs 1 source image")
    expect(row.locator(".badge.warn")).to_have_text("missing VAEDecode")
    expect(row.locator(".badge.warn")).to_have_attribute("title", "this ComfyUI lacks VAEDecode")
    expect(
        dialog.get_by_role("button", name=re.compile("image_qwen_image_2_1_edit.json"))
    ).to_contain_text("missing")


def test_the_search_narrows_the_renders_and_the_selection_exports_as_a_zip(workbench, page):
    import json
    import zipfile

    ids = rendered(workbench)
    post_json(workbench.base, "/generate/mark", {"ids": ids[:2], "add_tags": ["frost"]})

    open_assets(page, workbench)
    expect(page.locator(".gallery-tile")).to_have_count(8)
    search = page.get_by_role("combobox", name="search the assets")
    search.fill("frost")
    expect(page.locator(".gallery-tile")).to_have_count(2)

    search.fill("no such thing")
    expect(page.locator(".no-match")).to_be_visible()
    page.locator(".no-match").get_by_role("button").first.click()
    expect(page.locator(".gallery-tile")).to_have_count(8)

    search.fill("frost")
    page.locator(".gallery-tile .thumb img").nth(0).click()
    page.locator(".gallery-tile .thumb img").nth(1).click(modifiers=["Control"])
    page.get_by_role("button", name="export 2", exact=True).click()
    with page.expect_download() as download:
        page.get_by_role("menuitem", name=re.compile(r"^download a zip")).click()

    assert download.value.suggested_filename == "assets.zip"
    with zipfile.ZipFile(download.value.path()) as archive:
        manifest = json.loads(archive.read("manifest.json"))
    assert manifest["count"] == 2
    assert all("frost" in i["tags"] for i in manifest.get("images") or manifest["entries"])


def test_prompts_can_be_saved_to_the_library_and_inserted_or_swapped_back_in(workbench, page):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})

    open_stage(page, workbench, "prompts")
    rows = page.locator(".prow")
    expect(rows).to_have_count(8)
    first_text = rows.nth(0).locator(".ptext").inner_text()

    rows.nth(0).get_by_label("add to saved prompts").click()
    expect(page.get_by_role("button", name=re.compile(r"^saved prompts\s*1$"))).to_be_visible()
    # Saving the whole batch skips the one already there and says so.
    page.get_by_role("button", name="more for the prompts").click()
    page.get_by_role("menuitem", name="add all to saved prompts").click()
    expect(page.get_by_text("already there")).to_be_visible()
    expect(page.get_by_role("button", name=re.compile(r"^saved prompts\s*8$"))).to_be_visible()

    page.get_by_role("button", name=re.compile(r"^saved prompts")).click()
    drawer = page.get_by_label("saved prompts", exact=True)
    expect(drawer.locator(".plib-item")).to_have_count(8)
    drawer.get_by_label("search saved prompts").fill(first_text.split()[0] + " zzz-nothing")
    expect(drawer).to_contain_text("no saved prompt matches")
    drawer.get_by_label("search saved prompts").fill("")

    # Insert adds below the last prompt; replace needs one open for editing.
    expect(drawer.get_by_role("button", name="replace").first).to_be_disabled()
    drawer.get_by_role("button", name="insert").first.click()
    expect(rows).to_have_count(9)

    third_text = rows.nth(2).locator(".ptext").inner_text()
    assert third_text != first_text
    rows.nth(2).locator(".ptext").click()
    # The newest saved prompt is listed first, so the last one is the batch's first.
    drawer.get_by_role("button", name="replace").last.click()
    expect(rows.nth(2).locator(".ptext")).to_have_text(first_text)

    drawer.locator(".plib-item .item-menu button").first.click()
    page.get_by_role("menuitem", name="remove…").click()
    page.get_by_role("alertdialog").get_by_role("button", name="remove").click()
    expect(drawer.locator(".plib-item")).to_have_count(7)
    assert len(get_json(workbench.base, "/prompt-library.json")["entries"]) == 7


def test_variations_nest_under_their_prompt_in_the_library_and_make_a_root_takes_one_out(
    workbench, page
):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 2})
    _, root = post_json(
        workbench.base, "/prompt-library/add", {"prompts": [{"prompt": "a deer at dawn"}]}
    )
    parent = root["ids"][0]
    post_json(
        workbench.base,
        "/prompt-library/add",
        {"prompts": [{"prompt": "a deer at dusk", "parent_id": parent}]},
    )

    open_stage(page, workbench, "prompts")
    page.get_by_role("button", name=re.compile(r"^saved prompts")).click()
    drawer = page.get_by_label("saved prompts", exact=True)
    expect(drawer.locator(".plib-item")).to_have_count(1)
    drawer.get_by_role("button", name="1 variation").click()
    expect(drawer.locator(".plib-kids .plib-item")).to_have_count(1)
    expect(drawer.locator(".plib-kids")).to_contain_text("a deer at dusk")

    drawer.locator(".plib-kids").get_by_role("button", name=re.compile("^more for")).click()
    page.get_by_role("menuitem", name=re.compile("make a root")).click()
    expect(drawer.locator(".plib-kids")).to_have_count(0)
    expect(drawer.locator(".plib-item")).to_have_count(2)
    assert get_json(workbench.base, "/prompt-library.json?roots=true")["total"] == 2


def test_a_saved_prompt_can_be_edited_and_an_earlier_version_compared_and_restored(workbench, page):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 2})
    post_json(
        workbench.base, "/prompt-library/add", {"prompts": [{"prompt": "a deer in the snow"}]}
    )

    open_stage(page, workbench, "prompts")
    page.get_by_role("button", name=re.compile(r"^saved prompts")).click()
    drawer = page.get_by_label("saved prompts", exact=True)
    drawer.get_by_role("button", name=re.compile("^more for")).click()
    page.get_by_role("menuitem", name=re.compile("^edit")).click()
    drawer.get_by_label("edit the saved prompt").fill("a stag in the snow")
    drawer.get_by_role("button", name="save", exact=True).click()
    expect(drawer.locator(".plib-text")).to_have_text("a stag in the snow")

    drawer.get_by_role("button", name="v2").click()
    dialog = page.get_by_role("dialog", name="versions of a saved prompt")
    changes = dialog.get_by_label("what changed from this version to now")
    expect(changes.locator("del")).to_have_text("deer")
    expect(changes.locator("ins")).to_have_text("stag")
    dialog.get_by_role("button", name="restore this version").click()
    expect(dialog).to_have_count(0)
    expect(drawer.locator(".plib-text")).to_have_text("a deer in the snow")
    expect(drawer.get_by_role("button", name="v3")).to_be_visible()


def _pick_a_pipeline_from_its_list(page, tiles, long_name):
    """The assets' pipeline chip: its caption, its list (any pipeline first, then each pipeline's
    kind mark, name and count on one line, a long name cut), and a pick lit like a kind chip."""
    # The pipelines are one multiple choice under a caption: a pick ticks its row and the list
    # stays open.
    facets = page.locator(".assets-facets")
    expect(facets.locator(".hint", has_text=re.compile("^pipeline$"))).to_be_visible()
    pipeline = page.get_by_role("combobox", name="pipeline")
    expect(pipeline).to_have_text("any pipeline")
    pipeline.click()
    listbox = page.get_by_role("listbox")
    expect(listbox).to_have_attribute("aria-multiselectable", "true")
    # "any pipeline" first with the count of all; each pipeline its kind's mark, its name and its
    # count on one line; a long name is cut, and the list keeps its width.
    options = page.get_by_role("option")
    expect(options.first.locator(".dd-label")).to_have_text("any pipeline")
    expect(options.first.locator(".dd-desc")).to_have_text("16")
    long_row = page.get_by_role("option", name=re.compile("^character-turnaround"))
    expect(long_row.locator(".dd-icon .k-icon.k-image")).to_have_count(1)
    expect(long_row.locator(".dd-desc")).to_have_text("8")
    assert long_row.locator(".dd-detail").count() == 0
    label = long_row.locator(".dd-label").bounding_box()
    count = long_row.locator(".dd-desc").bounding_box()
    assert abs((label["y"] + label["height"] / 2) - (count["y"] + count["height"] / 2)) <= 2
    assert long_row.locator(".dd-label").evaluate("(el) => el.scrollWidth > el.clientWidth")
    assert page.locator(".dd-list").bounding_box()["width"] <= 320
    long_row.click()
    expect(tiles).to_have_count(8)
    expect(long_row).to_have_attribute("aria-selected", "true")
    # Chosen (and still open), it is lit as a kind chip is, with no ring of its own.
    lit_kind = page.get_by_role("radiogroup", name="kind").locator(".fchip.on").first
    lit_border = lit_kind.evaluate("(el) => getComputedStyle(el).borderTopColor")
    expect(pipeline).to_have_css("border-top-color", lit_border)
    expect(pipeline).to_have_css("outline-style", "none")
    page.keyboard.press("Escape")
    expect(pipeline).to_have_text(long_name)
    assert pipeline.locator(".dd-value").evaluate("(el) => el.scrollWidth > el.clientWidth")
    # An idle chip trigger is the chip alone: nothing drawn round it (the prompt rows' .chip
    # tag once put a raised square behind it).
    expect(page.locator(".dd", has=pipeline)).to_have_css("border-top-width", "0px")


def test_the_assets_narrow_by_pipeline_run_and_kept_and_copy_a_selection_to_a_folder(
    workbench, page, tmp_path
):
    import json

    rendered(workbench)
    # A long name: the list cuts it with … rather than growing past its width.
    long_name = "character-turnaround-qwen-image-edit-2511-lightning-four-steps-other.json"
    other = tmp_path / long_name
    # Another graph: the same one again would be refused (`pipeline.exists`).
    graph = json.loads((tmp_path / "workflows" / "flux.json").read_text(encoding="utf-8"))
    graph["7"]["inputs"]["text"] = "other"
    other.write_text(json.dumps(graph), encoding="utf-8")
    assert (
        post_json(workbench.base, "/generate/import", {"path": str(other), "scope": "global"})[0]
        == 200
    )
    assert (
        post_json(workbench.base, "/generate/queue", {"workflow": f"global:{long_name}"})[0] == 200
    )

    open_assets(page, workbench)
    tiles = page.locator(".gallery-tile")
    expect(tiles).to_have_count(16)

    _pick_a_pipeline_from_its_list(page, tiles, long_name)
    page.get_by_role("button", name=f"remove pipeline:{long_name}").click()
    expect(tiles).to_have_count(16)

    # A run is a term too, offered in the filters panel with its count.
    page.get_by_role("button", name=re.compile("^filters")).click()
    panel = page.get_by_role("dialog", name="filters")
    runs = panel.locator(
        ".assets-filter", has=page.locator(".cap", has_text=re.compile("^run$"))
    ).get_by_role("button")
    expect(runs).to_have_count(2)
    runs.nth(0).click()
    expect(tiles).to_have_count(8)
    runs.nth(0).click()
    expect(tiles).to_have_count(16)
    page.keyboard.press("Escape")

    tiles.nth(0).get_by_role("button", name="keep this render").click()
    tiles.nth(1).get_by_role("button", name="keep this render").click()
    page.get_by_role("group", name="review state").get_by_role(
        "button", name=re.compile(r"^kept\s*2$")
    ).click()
    expect(tiles).to_have_count(2)

    tiles.nth(0).locator(".thumb img").click()
    tiles.nth(1).locator(".thumb img").click(modifiers=["Control"])
    target = tmp_path / "exported"
    for expected in (["manifest.json"], ["manifest-2.json"]):
        # In a browser the folder is typed; the desktop window opens the system's own.
        page.get_by_role("button", name="export 2", exact=True).click()
        page.get_by_role("menuitem", name=re.compile(r"^copy to a folder…")).click()
        dialog = page.get_by_role("dialog", name="copy 2 images to a folder")
        dialog.get_by_label("folder").fill(str(target))
        dialog.get_by_role("button", name="copy", exact=True).click()
        expect(dialog).to_have_count(0)
        assert all(name in [p.name for p in target.iterdir()] for name in expected)

    names = sorted(p.name for p in target.iterdir())
    assert len([n for n in names if n.endswith(".png")]) == 4
    assert json.loads((target / "manifest.json").read_text())["count"] == 2


def test_a_prompt_can_be_tagged_and_the_tag_travels_into_the_library_where_it_filters(
    workbench, page
):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})

    open_stage(page, workbench, "prompts")
    first = page.locator(".prow").nth(0)
    first.locator(".ptext").click()
    tag_box = first.get_by_label("add a tag")
    tag_box.fill("Enemy")
    tag_box.press("Enter")
    expect(first.locator(".tagedit .tag-chip")).to_contain_text("enemy")
    first.get_by_role("button", name="done").click()

    first.get_by_label("add to saved prompts").click()
    expect(page.get_by_role("button", name=re.compile(r"^saved prompts\s*1$"))).to_be_visible()
    page.get_by_role("button", name=re.compile(r"^saved prompts")).click()
    drawer = page.get_by_label("saved prompts", exact=True)
    search = drawer.get_by_label("search saved prompts")
    search.fill("tag:enemy ")  # a finished term stands as a chip
    expect(drawer.get_by_role("button", name="remove tag:enemy")).to_be_visible()
    expect(drawer.locator(".plib-item")).to_have_count(1)
    expect(drawer.get_by_role("status")).to_have_text("1 match")

    # kept under a name, it comes back with one click
    drawer.get_by_role("button", name="+ save this search").click()
    drawer.get_by_label("name this search").fill("Enemies")
    drawer.get_by_role("button", name="save search").click()
    expect(drawer.get_by_role("button", name="Enemies", exact=True)).to_have_attribute(
        "aria-pressed", "true"
    )
    drawer.get_by_role("button", name="remove tag:enemy").click()
    expect(drawer.locator(".plib-item")).to_have_count(1)
    expect(drawer.get_by_role("button", name="Enemies", exact=True)).to_have_attribute(
        "aria-pressed", "false"
    )
    drawer.get_by_role("button", name="Enemies", exact=True).click()
    expect(drawer.get_by_role("button", name="remove tag:enemy")).to_be_visible()

    drawer.get_by_role("button", name="remove tag enemy").click()
    expect(drawer.get_by_text("no saved prompt matches “tag:enemy”")).to_be_visible()
    assert get_json(workbench.base, "/prompt-library.json")["entries"][0]["tags"] == []


def test_the_rules_can_be_saved_as_a_style_and_applied_to_the_rules_or_every_prompt_with_undo(
    workbench, page
):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})

    open_stage(page, workbench, "prompts")
    page.get_by_role("button", name=re.compile("^rules and axes")).click()
    rules = page.get_by_label("rules for the writer (optional)")
    rules.fill("flat white background")
    page.get_by_role("button", name=re.compile(r"^saved prompts")).click()
    drawer = page.get_by_label("saved prompts", exact=True)
    drawer.get_by_role("tab", name=re.compile(r"^styles")).click()

    drawer.get_by_label("style name").fill("Flat bg")
    drawer.get_by_role("button", name="save rules as style").click()
    expect(drawer.locator(".plib-item")).to_have_count(1)
    assert (
        get_json(workbench.base, "/prompt-styles.json")["styles"][0]["line"]
        == "flat white background"
    )

    before = page.locator(".prow .ptext").all_inner_texts()
    drawer.get_by_role("button", name="append to all").click()
    undo = page.locator(".toast", has_text="Added “Flat bg” to 8 prompts")
    expect(undo).to_be_visible()
    after = page.locator(".prow .ptext").all_inner_texts()
    assert all(a == b.rstrip(" .,;") + ", flat white background" for a, b in zip(after, before))

    # A second press changes nothing, so it says so rather than stacking the line twice.
    drawer.get_by_role("button", name="append to all").click()
    assert page.locator(".prow .ptext").all_inner_texts() == after

    undo.get_by_role("button", name="undo").click()
    assert page.locator(".prow .ptext").all_inner_texts() == before

    rules.fill("keep it short")
    drawer.get_by_role("button", name="add to rules").click()
    expect(rules).to_have_value("keep it short\nflat white background")

    drawer.get_by_role("button", name="remove the style Flat bg").click()
    page.get_by_role("alertdialog", name="remove the style “Flat bg”?").get_by_role(
        "button", name="remove"
    ).click()
    expect(drawer.locator(".plib-item")).to_have_count(0)


def test_the_history_button_has_no_dot_while_a_job_runs(workbench, page):
    seed_prompts(workbench)
    choose_pipeline(workbench)
    reached, release = hold_comfy(workbench, at=2)

    open_stage(page, workbench, "generate")
    button = page.get_by_role("button", name=re.compile(r"^history"))
    expect(button.locator(".jdot")).to_have_count(0)
    page.get_by_role("main").get_by_role("button", name=re.compile(r"^render \d+ images?$")).click()
    assert reached.wait(10)
    # History holds what has ended: what runs now is the jobs pill's to say.
    expect(button.locator(".jdot")).to_have_count(0)
    expect(button).to_have_attribute("aria-label", "history")

    release.set()


# ---- describing a picture ----------------------------------------------------


def test_a_picture_is_described_and_the_ticked_lines_land_in_the_anchor_and_the_rules(
    workbench, page
):
    rendered(workbench)

    open_stage(page, workbench, "prompts")
    anchor = page.get_by_label("anchor prompt (or a rough idea)")
    anchor.fill("a deer")
    page.get_by_role("button", name="from an image").click()
    dialog = page.get_by_role("dialog", name="describe an image")
    # Nothing is sent until a picture is chosen.
    expect(dialog.get_by_role("button", name="use this picture")).to_be_disabled()
    dialog.locator(".ptile-pick").first.click()
    dialog.get_by_role("button", name="use this picture").click()
    dialog.get_by_role("radio", name="Style only").click()
    expect(dialog.get_by_label("what should it look for?")).to_have_value(
        re.compile("^Look only at how this image is drawn")
    )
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
    expect(page.locator(".writer-from")).to_contain_text("made from")

    page.get_by_role("button", name="undo insert").click()
    expect(anchor).to_have_value("a deer")
    expect(page.get_by_label("rules for the writer (optional)")).to_have_value("")


def test_a_file_from_disk_can_be_described_and_a_question_saved_as_a_preset(
    workbench, page, tmp_path
):
    from conftest import PNG_1x1

    picture = tmp_path / "fox.png"
    picture.write_bytes(PNG_1x1)

    open_stage(page, workbench, "prompts")
    page.get_by_role("button", name="from an image").click()
    dialog = page.get_by_role("dialog", name="describe an image")
    dialog.get_by_label("choose an image file").set_input_files(str(picture))
    # A file from disk is final as soon as it is read, so the dialog moves on to the question.
    expect(dialog.locator(".dsc-picked")).to_contain_text("fox.png")

    dialog.get_by_label("what should it look for?").fill("only the hex colours")
    dialog.get_by_role("button", name="save as preset…").click()
    # Named in place, not in a browser prompt.
    dialog.get_by_label("preset name").fill("hex colours")
    dialog.get_by_role("button", name="save preset").click()
    expect(dialog.get_by_role("radio", name="hex colours")).to_be_visible()
    assert any(
        p["name"] == "hex colours" for p in get_json(workbench.base, "/describe.json")["presets"]
    )

    dialog.get_by_role("button", name="describe", exact=True).click()
    expect(dialog.locator(".dsc-row")).to_have_count(3)


def test_a_picture_can_be_found_by_search_enlarged_and_used_from_the_viewer(workbench, page):
    rendered(workbench)

    open_stage(page, workbench, "prompts")
    page.get_by_role("button", name="from an image").click()
    dialog = page.get_by_role("dialog", name="describe an image")
    tiles = dialog.locator(".ptile")
    expect(tiles).to_have_count(8)
    expect(dialog.locator(".pkr-grp").first).to_be_visible()

    dialog.get_by_label("search prompts, tags and seeds").fill("variation 3")
    # Every word has to match, and the seeds are searched too, so this leaves a couple rather than one.
    expect(tiles).not_to_have_count(8)
    # The picture is chosen but not final until it is used.
    expect(dialog.get_by_role("button", name="use this picture")).to_be_disabled()
    tiles.first.hover()
    tiles.first.get_by_label("enlarge").click()
    viewer = page.get_by_role("dialog", name="image details")
    expect(viewer).to_contain_text("a sprite variation")
    viewer.get_by_role("button", name="use this", exact=True).click()

    expect(dialog.locator(".dsc-picked")).to_contain_text("renders")
    expect(dialog.get_by_label("what should it look for?")).to_be_visible()


def test_a_picture_is_used_on_double_click_and_offered_again_next_time(workbench, page):
    rendered(workbench)

    open_stage(page, workbench, "prompts")
    page.get_by_role("button", name="from an image").click()
    dialog = page.get_by_role("dialog", name="describe an image")
    expect(dialog.locator(".pkr-recent")).to_have_count(0)
    dialog.locator(".ptile .ptile-pick").nth(2).dblclick()
    expect(dialog.locator(".dsc-picked")).to_be_visible()
    dialog.get_by_role("button", name="describe", exact=True).click()
    expect(dialog.locator(".dsc-row")).to_have_count(3)
    dialog.get_by_role("button", name="insert 3").click()

    page.get_by_role("button", name="from an image").click()
    dialog = page.get_by_role("dialog", name="describe an image")
    expect(dialog.locator(".pkr-recent .ptile-mini")).to_have_count(1)
    # Changing the picture goes back to the picker with the same list.
    dialog.locator(".pkr-recent .ptile-mini").click()
    dialog.get_by_role("button", name="use this picture").click()
    dialog.get_by_role("button", name="change picture").click()
    expect(dialog.locator(".ptile")).to_have_count(8)


# ---- prompts written by hand -------------------------------------------------


def own_prompts(page, text):
    """Adds `text` through "+ my own", as the dialog reads it."""
    page.get_by_role("button", name="my own").first.click()
    dialog = page.get_by_role("dialog", name="add your own prompts")
    dialog.get_by_label("your prompt").fill(text)
    dialog.get_by_label("your prompt").press("Control+Enter")
    expect(dialog).to_have_count(0)


def test_prompts_are_written_by_hand_and_saved_as_yours(workbench, page):
    open_stage(page, workbench, "prompts")
    own_prompts(page, "a deer with a lantern\na deer asleep")
    expect(page.locator(".prow")).to_have_count(2)
    expect(page.locator(".ptable-head")).to_contain_text("2 yours")
    # Saved as edited: no button to press.
    eventually(
        lambda: (
            [
                (p["prompt"], p.get("yours"))
                for p in get_json(workbench.base, "/prompts.json")["prompts"]
            ]
            == [("a deer with a lantern", True), ("a deer asleep", True)]
        )
    )
    # New this visit; back on the step later they read as yours.
    open_stage(page, workbench, "prompts")
    expect(page.locator(".prow").first.locator(".pstate")).to_have_text("yours")


def test_prompts_written_before_the_list_arrives_are_kept_after_it_and_saved(
    workbench, page, monkeypatch
):
    from asset_workbench.services.llm_service import LlmService

    seed_prompts(workbench)
    held = [p["prompt"] for p in get_json(workbench.base, "/prompts.json")["prompts"]]
    # The step's read of its list waits until the person has added their own.
    added = threading.Event()
    defaults = LlmService.defaults
    monkeypatch.setattr(LlmService, "defaults", lambda self: (added.wait(10), defaults(self))[1])
    open_stage(page, workbench, "prompts")
    own_prompts(page, "a deer with a lantern")
    added.set()

    expect(page.locator(".prow")).to_have_count(len(held) + 1)
    expect(page.locator(".prow").last.locator(".pstate")).to_have_text("new")
    eventually(
        lambda: (
            [p["prompt"] for p in get_json(workbench.base, "/prompts.json")["prompts"]]
            == [*held, "a deer with a lantern"]
        )
    )


def test_cancelling_the_dialog_adds_nothing(workbench, page):
    open_stage(page, workbench, "prompts")
    page.get_by_role("button", name="my own").first.click()
    dialog = page.get_by_role("dialog", name="add your own prompts")
    dialog.get_by_label("your prompt").fill("a half-typed idea")
    dialog.get_by_role("button", name="cancel").click()
    expect(dialog).to_have_count(0)
    expect(page.locator(".prow")).to_have_count(0)


def test_a_pasted_numbered_list_is_split_and_a_repeated_prompt_is_left_out(workbench, page):
    open_stage(page, workbench, "prompts")
    page.get_by_role("button", name="my own").first.click()
    dialog = page.get_by_role("dialog", name="add your own prompts")
    dialog.get_by_label("your prompt").fill(
        "1. a deer with a lantern\n2) a deer asleep\n3. a deer with a lantern\n4. deer"
    )

    expect(dialog.locator(".own-item")).to_have_count(4)
    expect(dialog).to_contain_text("a numbered list: one prompt per item")
    expect(dialog).to_contain_text("repeated above")
    dialog.get_by_role("button", name="add 3 prompts").click()
    expect(page.locator(".prow")).to_have_count(3)
    expect(page.locator(".prow .pstate")).to_have_text(["new", "new", "new"])

    # Pasting the same list again adds nothing: every prompt is already in the batch.
    page.get_by_role("button", name="my own").first.click()
    dialog.get_by_label("your prompt").fill("a deer asleep\n\na deer with a lantern")
    expect(dialog).to_contain_text("already in the batch")
    expect(dialog.get_by_role("button", name="add 0 prompts")).to_be_disabled()


def test_replace_all_warns_about_your_own_prompts_and_variations_start_from_one(workbench, page):
    open_stage(page, workbench, "prompts")
    page.get_by_label("anchor prompt (or a rough idea)").fill("a fox")
    page.get_by_role("button", name=re.compile(r"^write \d+$")).click()
    expect(page.locator(".prow")).to_have_count(8)
    own_prompts(page, "a fox in the snow")

    page.get_by_role("button", name="what generate does").click()
    replace = page.get_by_role("menuitem", name=re.compile("^replace all"))
    expect(replace).to_contain_text("including your 1 own")
    replace.click()
    expect(page.get_by_role("button", name="replace all 9")).to_be_visible()

    page.get_by_role("button", name="write variations of this one").click()
    expect(page.get_by_label("anchor prompt (or a rough idea)")).to_have_value("a fox in the snow")
    expect(page.locator(".writer-from")).to_contain_text("your prompt")
    page.get_by_role("button", name="undo insert").click()
    expect(page.get_by_label("anchor prompt (or a rough idea)")).to_have_value("a fox")


def _described_and_saved(workbench, page):
    """A batch with one prompt of your own, made from the first render by a question of your own, saved."""
    rendered(workbench)
    open_stage(page, workbench, "prompts")
    own_prompts(page, "a deer")
    page.get_by_role("button", name="from an image").click()
    dialog = page.get_by_role("dialog", name="describe an image")
    dialog.locator(".ptile-pick").first.click()
    dialog.get_by_role("button", name="use this picture").click()
    dialog.get_by_label("what should it look for?").fill("only the palette please")
    dialog.get_by_role("button", name="describe", exact=True).click()
    expect(dialog.locator(".dsc-row")).to_have_count(3)
    dialog.get_by_role("button", name="insert 3").click()
    expect(page.locator(".writer-from")).to_contain_text("made from")
    # Saved as edited: the picture goes to the server with the list.
    eventually(lambda: get_json(workbench.base, "/prompts.json")["request"].get("image"))


def test_the_picture_a_batch_was_made_from_comes_back_after_a_reload_is_asked_again_and_is_missed_once_gone(
    workbench, page, browser
):
    import shutil

    _described_and_saved(workbench, page)

    # After a reload the batch still says what it was made from, and the picture can be asked again.
    page.reload()
    made = page.locator(".writer-from")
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
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)

    # Writing variations of the anchor swaps the picture row for the prompt; undoing brings it back.
    page.get_by_role("button", name="write variations of this one").click()
    expect(made).to_contain_text("your prompt")
    expect(made.locator("img")).to_have_count(0)
    page.get_by_role("button", name="undo insert").click()
    expect(made).to_contain_text("made from")
    expect(made).not_to_contain_text("your prompt")

    # With the picture gone from the project, a fresh browser says so and offers no way back.
    shutil.rmtree(workbench.project / "references")
    # A fresh browser, as after a restart: this one has not cached the thumbnail.
    later = browser.new_context().new_page()
    open_stage(later, workbench, "prompts")
    gone = later.locator(".writer-from")
    expect(gone).to_contain_text("image no longer stored")
    expect(gone.get_by_role("button", name="ask again")).to_have_count(0)


def test_describing_a_picture_shows_in_the_history_bar_as_what_was_read(workbench, page):
    import base64

    from conftest import PNG_1x1

    post_json(
        workbench.base,
        "/prompts/describe",
        {
            "upload": {"name": "fox.png", "data": base64.b64encode(PNG_1x1).decode()},
            "question": "what is it?",
        },
    )

    open_stage(page, workbench, "prompts")
    open_activity(page)
    expect(page.locator(".rl-label").first).to_have_text(re.compile("^read 3 things off a picture"))


def test_the_gallery_is_reviewed_from_the_keyboard_and_kept_marks_survive_a_reload(workbench, page):
    rendered(workbench)
    open_assets(page, workbench)
    tiles = page.locator(".gallery-grid .gallery-tile")
    expect(tiles.first).to_be_visible()

    # Arrows move the cursor, k keeps, x selects, s stars.
    page.keyboard.press("ArrowRight")
    expect(tiles.nth(0)).to_have_class(re.compile(r"\bcursor\b"))
    page.keyboard.press("k")
    expect(tiles.nth(0)).to_have_class(re.compile(r"\bkept\b"))
    # Kept draws no green edge of its own (only the caption's mark), and no ring outside it either.
    assert tiles.nth(0).evaluate("e => getComputedStyle(e).outlineStyle") == "none"
    page.keyboard.press("ArrowRight")
    ok = page.evaluate("getComputedStyle(document.body).getPropertyValue('--accent-ok')").strip()
    assert ok not in tiles.nth(0).evaluate(
        "e => getComputedStyle(e).boxShadow + getComputedStyle(e).borderColor"
    )
    page.keyboard.press("ArrowLeft")
    page.keyboard.press("ArrowRight")
    page.keyboard.press("k")
    page.keyboard.press("x")
    expect(tiles.nth(1)).to_have_class(re.compile(r"\bpicked\b"))
    # Selected under the cursor, the tile keeps one edge: no second ring outside it.
    expect(tiles.nth(1)).to_have_class(re.compile(r"\bcursor\b"))
    assert tiles.nth(1).evaluate("e => getComputedStyle(e).outlineStyle") == "none"
    page.keyboard.press("s")
    expect(tiles.nth(1).locator(".star-btn")).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".page-head .count")).to_contain_text("· 2 kept")

    # The selected tile can be un-kept in bulk.
    page.get_by_role("group", name="selected images").get_by_role(
        "button", name="un-keep", exact=True
    ).click()
    expect(tiles.nth(1)).not_to_have_class(re.compile(r"\bkept\b"))
    expect(page.locator(".page-head .count")).to_contain_text("· 1 kept")

    # Esc clears the selection; a reload still shows the one kept.
    page.keyboard.press("Escape")
    expect(page.locator(".bulk")).to_have_count(0)
    page.reload()
    expect(page.locator(".page-head .count")).to_contain_text("· 1 kept")
    expect(page.locator(".gallery-grid .gallery-tile.kept")).to_have_count(1)

    # "keep shown" keeps every tile the filter shows.
    page.get_by_role("button", name=re.compile(r"keep shown \(\d+\)")).click()
    expect(page.locator(".gallery-grid .gallery-tile.kept")).to_have_count(tiles.count())


def test_more_like_this_in_the_viewer_adds_the_prompt_to_the_prompts_step_and_renders_from_there(
    workbench, page
):
    rendered(workbench)
    # The active tab is on flux, the pipeline that made the renders, so the row lands in it.
    choose_pipeline(workbench)
    before = len(get_json(workbench.base, "/generate/images.json")["images"])
    rows_before = len(get_json(workbench.base, "/prompts.json")["prompts"])
    open_assets(page, workbench)
    tiles = page.locator(".gallery-grid .gallery-tile")
    expect(tiles).to_have_count(before)

    # Open the first image; the viewer offers more like it, and m switches to the more like this tab and jumps to the button.
    page.keyboard.press("ArrowRight")
    page.keyboard.press("Enter")
    expect(page.locator(".pic-page")).to_be_visible()
    # The viewer's key handler is registered just after it paints, so a key pressed in that
    # instant is lost; press again until it has taken hold rather than racing it.
    add = page.get_by_role("button", name=re.compile("add to prompts"))
    for attempt in range(5):
        page.keyboard.press("m")
        try:
            expect(add).to_be_focused(timeout=400)
            break
        except AssertionError:
            if attempt == 4:
                raise

    expect(page.get_by_role("group", name="how many more")).to_have_count(0)
    add.click()

    # The prompts step opens with the prompt as a new row of the person's own; nothing renders yet.
    rows = page.locator(".prow")
    expect(rows).to_have_count(rows_before + 1)
    new = rows.last
    # Added this visit, so new; after a reload it reads yours.
    expect(new.locator(".pstate")).to_have_text("new")
    assert len(get_json(workbench.base, "/generate/images.json")["images"]) == before

    render = new.get_by_role("button", name=re.compile(r"render prompt .*?(\d+) images"))
    per = int(
        re.search(r"(\d+) images", render.get_attribute("aria-label") or render.inner_text()).group(
            1
        )
    )
    render.click()
    expect(new.locator(".pstate")).to_have_text("rendered")
    assert len(get_json(workbench.base, "/generate/images.json")["images"]) == before + per


def test_a_prompt_is_edited_and_rendered_from_its_row_without_leaving_the_list(workbench, page):
    rendered(workbench)
    before = len(get_json(workbench.base, "/generate/images.json")["images"])
    open_stage(page, workbench, "prompts")
    first = page.locator(".prow").first
    expect(first.locator(".pstate")).to_have_text("rendered")
    expect(page.locator(".stale-note")).to_have_count(0)

    # Editing the words puts the row, and a note above the list, out of date.
    first.locator(".ptext").click()
    first.locator("textarea").fill("a deer with silver fur")
    first.get_by_role("button", name="done").click()
    expect(first.locator(".pstate")).to_have_text("edited")
    expect(page.locator(".stale-note")).to_contain_text("1 prompt changed")

    # One click renders that prompt only, with the last run's settings.
    page.get_by_role("combobox", name="images for each prompt").click()
    page.get_by_role("option", name="2", exact=True).click()
    first.get_by_role("button", name=re.compile(r"render prompt 1")).click()
    expect(first.locator(".pstate")).to_have_text("rendered")
    expect(first.locator(".row-takes img")).to_have_count(2)
    expect(page.locator(".stale-note")).to_have_count(0)
    assert len(get_json(workbench.base, "/generate/images.json")["images"]) == before + 2


def test_the_gallery_can_be_laid_out_by_prompt_with_an_edited_prompts_earlier_take_folded(
    workbench, page
):
    rendered(workbench)
    rows = get_json(workbench.base, "/prompts.json")["prompts"]
    rows[0] = {**rows[0], "prompt": "a deer with silver fur"}
    post_json(workbench.base, "/prompts/edit", {"prompts": rows})
    post_json(workbench.base, "/generate/prompts", {"indices": [0], "count": 2})
    open_assets(page, workbench)
    tiles = page.locator(".gallery-tile")
    expect(tiles.first).to_be_visible()
    total = tiles.count()

    # The grid has no groups; "by prompt" puts the renders under their prompts.
    page.get_by_role("button", name="grid").click()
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


def test_the_frame_set_bar_offers_kept_renders_that_are_not_in_the_set_and_adds_them(
    workbench, page
):
    ids = rendered(workbench)
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids[:2], "name": "deer-walk"})
    post_json(workbench.base, "/assets/state", {"ids": ids[:4], "state": "kept"})
    open_stage(page, workbench, "pick")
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


def test_a_render_from_a_prompt_row_keeps_the_list_and_shows_its_progress_on_generate(
    workbench, page
):
    rendered(workbench)
    choose_pipeline(workbench)
    reached, release = hold_comfy(workbench, at=1)
    open_stage(page, workbench, "prompts")
    rows = page.locator(".prow")
    expect(rows.first.get_by_role("button", name=re.compile("render prompt 1"))).to_be_visible()
    count = rows.count()
    rows.first.get_by_role("button", name=re.compile("render prompt 1")).click()
    assert reached.wait(10)

    # The list stays while it renders, and the title bar's pill says a render is going.
    expect(page.locator(".prow")).to_have_count(count)
    expect(page.locator(".jobs-pill")).to_have_text("jobs · 1 running")

    # Generate shows it in full, as it does for a render started there.
    page.locator(".step").filter(
        has=page.locator(".step-name", has_text=re.compile(r"^render$"))
    ).click()
    expect(page.locator(".job-title")).to_be_visible()
    release.set()
    expect(page.locator(".jobs-pill")).to_have_text("jobs")


# ---- refining a prompt -------------------------------------------------------


def test_refine_is_a_tool_that_says_what_a_round_does_before_the_first(workbench, page):
    # Approved 2026-12-19, D23: the prompt and a round's three steps on the left, what you want
    # in the column, auto-run beside its number, and the foot close · start round 1.
    panel = open_refine(workbench, page)
    expect(panel).to_have_class(re.compile(r"\btool\b"))
    left = panel.locator(".two-pane-main")
    expect(left).to_contain_text("the prompt on the row")
    expect(left.locator(".rf-used")).to_have_text("a sprite variation 1")
    expect(left.locator(".rf-step")).to_have_count(3)
    expect(left).to_contain_text("round 1 shows here")
    side = panel.locator(".two-pane-side")
    expect(side.get_by_role("button", name="auto-run 3 rounds")).to_be_enabled()
    foot = panel.locator(".dialog-footer")
    expect(foot).to_contain_text("nothing on the row changes until you use a prompt")
    expect(foot.get_by_role("button")).to_have_count(2)


def test_a_round_renders_describes_and_proposes_and_the_proposal_can_be_used_on_the_row(
    workbench, page
):
    panel = open_refine(workbench, page)

    panel.get_by_role("button", name="start round 1").click()

    card = panel.get_by_label("round 1")
    expect(card).to_contain_text("a sprite variation 1", timeout=15000)
    expect(card).to_contain_text("a fox girl with orange hair")
    # Two images a round that say the same, so each line is shown once, for both.
    expect(card.locator(".rf-verdict.differs")).to_have_count(1)
    expect(card.get_by_role("row").filter(has_text="palette")).to_contain_text("both")
    expect(card.locator(".rf-w.add").filter(has_text="forest-green")).to_have_count(1)
    expect(panel.get_by_role("button", name="run round 2")).to_be_enabled()

    panel.get_by_role("button", name="use this proposal without rendering it").click()
    expect(panel).to_have_count(0)
    expect(page.locator(".ptext").first).to_have_text("a sprite variation 1, forest-green cloak")
    page.get_by_role("button", name="keep old").first.click()
    expect(page.locator(".ptext").first).to_have_text("a sprite variation 1")


def test_a_line_the_images_disagree_on_lists_what_each_said_and_rounds_head_the_left_pane(
    workbench, page
):
    import itertools

    from conftest import FakeComfyClient

    said = itertools.count()

    class Disagrees(FakeComfyClient):
        # Every other description puts her sitting, and only the first image mentions a lantern.
        @property
        def answer(self):
            n = next(said)
            pose = "standing" if n % 2 == 0 else "sitting"
            return (
                FakeComfyClient.answer
                + f"\npose: {pose}"
                + ("\nprop: a lantern" if n % 2 == 0 else "")
            )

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

    # The rounds head the left pane (approved 2026-12-19, D23), with what is still off.
    rounds = panel.locator(".two-pane-main .pane-bar").get_by_role("group", name="rounds")
    expect(rounds.get_by_role("button")).to_have_count(1)
    expect(rounds).to_contain_text("1 of 2 differ")
    expect(rounds).to_contain_text("palette still off")
    expect(panel).not_to_contain_text("rounds so far")


def test_auto_run_goes_round_again_and_stops_when_the_writer_has_nothing_new(workbench, page):
    panel = open_refine(workbench, page)

    panel.get_by_role("combobox", name="rounds to run unasked").click()
    page.get_by_role("option", name="3×").click()
    # The count sits with the round's settings, auto-run beside it (approved 2026-12-19, D23).
    expect(
        panel.locator(".rf-opts").get_by_role("combobox", name="rounds to run unasked")
    ).to_be_visible()
    expect(panel.locator(".dialog-footer .dd")).to_have_count(0)
    expect(panel.locator(".dialog-footer .btn.small")).to_have_count(0)
    expect(panel.locator(".dialog-footer")).not_to_contain_text("auto-run")
    panel.locator(".rf-opts").get_by_role("button", name="auto-run 3 rounds").click()

    # Round 1 proposes the forest-green prompt; round 2 renders it and gets the same proposal back,
    # so there is nothing new and the third round is not run.
    expect(panel.get_by_role("group", name="rounds").get_by_role("button")).to_have_count(
        2, timeout=20000
    )
    expect(panel.get_by_role("button", name="run round 3")).to_be_enabled()


def test_a_closed_refine_panel_reopens_on_its_rounds_and_they_are_saved_with_the_prompt(
    workbench, page
):
    import json

    panel = open_refine(workbench, page)
    panel.get_by_role("button", name="start round 1").click()
    expect(panel.get_by_label("round 1")).to_contain_text(
        "a fox girl with orange hair", timeout=15000
    )

    panel.locator(".dialog-footer").get_by_role("button", name="close", exact=True).click()
    expect(panel).to_have_count(0)
    page.get_by_role("button", name="refined · 1 round").click()
    reopened = page.get_by_role("dialog", name="refine a prompt")
    expect(reopened.get_by_label("what you want")).to_have_value("a deer with a forest-green cloak")
    expect(reopened.get_by_label("round 1")).to_contain_text("a fox girl with orange hair")
    expect(reopened.get_by_role("button", name="run round 2")).to_be_enabled()
    reopened.locator(".dialog-footer").get_by_role("button", name="close", exact=True).click()

    # The history goes into prompts.json with the prompt, and is there after a reload.
    on_disk = workbench.project / ".asset-workbench" / "prompts.json"
    eventually(lambda: "refine" in json.loads(on_disk.read_text(encoding="utf-8"))["prompts"][0])
    saved = json.loads(on_disk.read_text(encoding="utf-8"))
    assert (
        saved["prompts"][0]["refine"]["rounds"][0]["proposal"]
        == "a sprite variation 1, forest-green cloak"
    )
    assert "refine" not in saved["prompts"][1]
    open_stage(page, workbench, "prompts")
    page.get_by_role("button", name="refined · 1 round").click()
    expect(
        page.get_by_role("dialog", name="refine a prompt").get_by_label("what you want")
    ).to_have_value("a deer with a forest-green cloak")


def test_stopping_a_refine_round_that_is_waiting_for_the_queue_leaves_the_running_render_alone(
    workbench, page
):
    rendered(workbench)
    choose_pipeline(workbench)
    before = len(get_json(workbench.base, "/generate/images.json")["images"])
    reached, release = hold_comfy(workbench, at=2)
    workbench.fakes.llm = Proposes
    open_stage(page, workbench, "generate")
    page.get_by_role("main").get_by_role("button", name=re.compile(r"^render \d+ images?$")).click()
    assert reached.wait(10)

    # The batch render holds the line, so the refine render waits behind it.
    page.locator(".step").filter(
        has=page.locator(".step-name", has_text=re.compile(r"^prompts$"))
    ).click()
    page.get_by_role("button", name="refine this prompt").first.click()
    panel = page.get_by_role("dialog", name="refine a prompt")
    panel.get_by_label("what you want").fill("green cloak")
    panel.get_by_role("button", name="start round 1").click()
    expect(panel).to_contain_text("waiting for the render queue")

    panel.get_by_role("button", name="stop", exact=True).click()
    expect(panel.get_by_role("button", name="start round 1")).to_be_visible()

    # The batch render was not the one stopped, and the stopped round rendered nothing.
    release.set()
    eventually(
        lambda: len(get_json(workbench.base, "/generate/images.json")["images"]) == before + 8,
        seconds=20,
    )


def test_closing_the_refine_panel_hands_the_prompts_stage_its_jobs_back(workbench, page):
    import threading

    from conftest import StreamingCompleter

    panel = open_refine(workbench, page)
    panel.locator(".dialog-footer").get_by_role("button", name="close", exact=True).click()
    expect(panel).to_have_count(0)

    release, reached = threading.Event(), threading.Event()

    def hold_the_first_chunk(n):
        if n == 0:
            reached.set()
            release.wait(20)

    workbench.fakes.llm = lambda: StreamingCompleter(on_chunk=hold_the_first_chunk)
    page.get_by_role("button", name=re.compile(r"^(add|write) \d+$")).click()
    assert reached.wait(10)

    # The stage is on screen, so its panel shows the job and no toast says it; the pill counts it.
    # On the jobs page, the stage left, it runs on and is listed as running.
    expect(page.locator(".job-title, .jobpanel").first).to_be_visible()
    expect(page.locator(".toast.working")).to_have_count(0)
    expect(page.locator(".jobs-pill")).to_have_text("jobs · 1 running")
    bar = open_jobs(page)
    expect(bar.locator(".jstrip.at-running")).to_have_count(1)
    expect(page.locator(".toast.working")).to_have_count(0)
    close_jobs(page)
    release.set()


def test_a_refine_round_carries_on_with_its_panel_closed_and_its_proposal_waits_on_the_row(
    workbench, page
):
    panel = open_refine(workbench, page)
    reached, release = hold_the_refine_render(workbench)
    panel.get_by_role("button", name="start round 1").click()
    assert reached.wait(10)

    panel.locator(".dialog-footer").get_by_role("button", name="close", exact=True).click()
    expect(panel).to_have_count(0)
    row = page.locator(".prow").first
    expect(row.get_by_role("status", name="refining")).to_contain_text("refining · round 1")

    release.set()
    waiting = row.get_by_role("status", name="refine proposal")
    expect(waiting).to_contain_text("proposal ready · 1 round", timeout=15000)
    expect(waiting.locator(".rf-w.add").filter(has_text="forest-green")).to_have_count(1)
    expect(page.locator(".toast", has_text="V1: the writer has a new prompt")).to_be_visible()

    waiting.get_by_role("button", name="use this", exact=True).click()
    expect(row.locator(".ptext")).to_have_text("a sprite variation 1, forest-green cloak")
    expect(row.get_by_role("button", name="keep old")).to_be_visible()
    expect(row.get_by_role("status")).to_have_count(0)
    # The round went onto the row with the prompt, as one used from the panel does.
    expect(row.get_by_role("button", name="refined · 1 round")).to_be_visible()


def test_show_on_a_refine_notice_brings_back_the_prompts_step_with_the_round_open(workbench, page):
    panel = open_refine(workbench, page)
    reached, release = hold_the_refine_render(workbench)
    panel.get_by_role("button", name="start round 1").click()
    assert reached.wait(10)
    panel.get_by_role("button", name="close", exact=True).first.click()
    expect(panel).to_have_count(0)

    # Off to another step while it runs; the round ends there.
    page.locator(".step").filter(
        has=page.locator(".step-name", has_text=re.compile(r"^pipeline$"))
    ).click()
    expect(page.locator(".prow")).to_have_count(0)
    release.set()
    notice = page.locator(".toast", has_text="V1: the writer has a new prompt")
    expect(notice).to_be_visible(timeout=15000)

    notice.get_by_role("button", name="show").click()
    reopened = page.get_by_role("dialog", name="refine a prompt")
    expect(reopened.get_by_label("round 1")).to_contain_text("a fox girl with orange hair")
    expect(reopened.get_by_label("what you want")).to_have_value("a deer with a forest-green cloak")
    reopened.locator(".dialog-footer").get_by_role("button", name="close", exact=True).click()
    # Looked at in the panel, so the row no longer holds it out; its history is on the row.
    expect(page.locator(".prow").first.get_by_role("status")).to_have_count(0)
    expect(page.get_by_role("button", name="refined · 1 round")).to_be_visible()


def test_a_refine_round_stopped_from_its_row_leaves_the_row_as_it_was(workbench, page):
    panel = open_refine(workbench, page)
    reached, release = hold_the_refine_render(workbench)
    panel.get_by_role("button", name="start round 1").click()
    assert reached.wait(10)
    panel.locator(".dialog-footer").get_by_role("button", name="close", exact=True).click()

    row = page.locator(".prow").first
    status = row.get_by_role("status", name="refining")
    status.get_by_role("button", name="stop").click()
    expect(status.get_by_role("button", name="stopping…")).to_be_disabled()
    release.set()
    expect(row.get_by_role("status")).to_have_count(0, timeout=15000)
    expect(row.locator(".ptext")).to_have_text("a sprite variation 1")
    expect(page.locator(".toast", has_text="V1:")).to_have_count(0)
    expect(row.get_by_role("button", name=re.compile("^refined"))).to_have_count(0)


def test_refining_a_row_below_a_culled_one_stays_on_that_row(workbench, page):
    rendered(workbench)
    workbench.fakes.llm = Proposes
    open_stage(page, workbench, "prompts")
    # Culling is only committed by apply, which opening the panel does: the culled row leaves the list.
    page.get_by_title("keep / cull").first.click()
    page.get_by_role("button", name="refine this prompt").nth(2).click()
    panel = page.get_by_role("dialog", name="refine a prompt")
    expect(panel).to_contain_text("refine V3")
    panel.get_by_label("what you want").fill("green cloak")

    panel.get_by_role("button", name="start round 1").click()

    card = panel.get_by_label("round 1")
    expect(card).to_contain_text("a sprite variation 3", timeout=15000)
    expect(panel).to_contain_text("refine V3")


def test_refine_describes_with_the_pipeline_chosen_in_its_panel_and_remembers_it(
    workbench, page, tmp_path
):

    # A second describe pipeline in the project, which lists first and so is the default.
    starter = SRC / "starters/describe-qwen3vl.json"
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
    expect(panel.get_by_label("round 1")).to_contain_text(
        "a fox girl with orange hair", timeout=15000
    )

    # Both renders were described, and by the pipeline chosen, not the default.
    described = [
        e for e in get_json(workbench.base, "/events.json")["events"] if e["kind"] == "described"
    ]
    assert [e["workflow"] for e in described] == ["starter:describe-qwen3vl.json"] * 2

    panel.locator(".dialog-footer").get_by_role("button", name="close", exact=True).click()
    page.get_by_role("button", name="refined · 1 round").click()
    reopened = page.get_by_role("dialog", name="refine a prompt")
    expect(reopened.get_by_role("combobox", name="describe pipeline")).to_have_text(
        "describe-qwen3vl.json"
    )


def test_the_gallery_key_hints_stay_in_view_however_many_images_there_are(workbench, page):
    rendered(workbench)
    for _ in range(3):
        post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    page.set_viewport_size({"width": 1000, "height": 500})
    open_assets(page, workbench)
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

    choose_pipeline(workbench)
    page.goto(f"{workbench.base}/")
    expect(current_step(page)).to_have_text("prompts")

    seed_prompts(workbench, 3)
    page.goto(f"{workbench.base}/")
    expect(current_step(page)).to_have_text("render")

    post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    page.goto(f"{workbench.base}/")
    expect(current_step(page)).to_have_text("render")


def test_the_page_does_not_move_on_by_itself_once_it_has_opened(workbench, page):
    choose_pipeline(workbench)
    page.goto(f"{workbench.base}/")
    expect(current_step(page)).to_have_text("prompts")

    # Prompts are written from elsewhere; the open page keeps the step it is on.
    seed_prompts(workbench, 3)
    page.wait_for_timeout(800)
    expect(current_step(page)).to_have_text("prompts")
