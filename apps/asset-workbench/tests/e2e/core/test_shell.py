"""The shell around the steps: the landing page, project tabs, the library with nothing
open, the settings dialog and the theme. One behaviour per test, as in test_page_smoke.py."""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import expect

from conftest import FakeComfyClient, get_json, post_json, problems_beyond_no_project
from e2e.conftest import open_stage, seed_prompts


def add_project(workbench, folder, *, prompts: bool = False) -> str:
    """Put a folder on the projects list (and optionally give it a saved batch); returns its id."""
    folder.mkdir(exist_ok=True)
    _, entry = post_json(workbench.base, "/projects/add", {"path": str(folder)})
    if prompts:
        post_json(workbench.base, "/projects/open", {"id": entry["id"]})
        seed_prompts(workbench)
    return entry["id"]


def tab(page, label):
    return page.locator(".tabs .tab").filter(has=page.locator(".label", has_text=re.compile(rf"^{label}$")))


# ---- projects ----------------------------------------------------------------


@pytest.mark.allow_problems
def test_closing_the_open_projects_tab_lands_on_a_card_for_the_other_which_opens_it(bare_workbench, page, tmp_path):
    wb = bare_workbench
    add_project(wb, tmp_path / "forest", prompts=True)
    meadow = add_project(wb, tmp_path / "meadow")
    post_json(wb.base, "/projects/open", {"id": meadow})
    page.goto(f"{wb.base}/")
    expect(tab(page, "meadow")).to_have_class(re.compile(r"\bon\b"))
    expect(tab(page, "forest")).to_be_visible()
    # A project with no pipeline opens with the chooser up; put it aside to reach the tabs.
    page.locator(".dialog[aria-label='choose a pipeline']").get_by_role("button", name="cancel").click()

    # Closing a tab takes the project off the list; with none open, the landing page shows the rest.
    tab(page, "meadow").get_by_title("close").click()
    expect(page.get_by_role("heading", name="pick up where you left off")).to_be_visible()
    card = page.locator(".proj-card").filter(has_text="forest")
    expect(page.locator(".proj-card:not(.new)")).to_have_count(1)
    expect(card.locator(".proj-counts")).to_contain_text("8prompts")
    assert (tmp_path / "meadow").is_dir()  # forgotten, not deleted

    card.click()
    expect(tab(page, "forest")).to_have_class(re.compile(r"\bon\b"))
    # It holds prompts but no pipeline, so it opens on the first unfinished step.
    expect(page.locator(".step.on .step-name")).to_have_text("pipeline")
    assert [e["label"] for e in get_json(wb.base, "/projects.json")["entries"]] == ["forest"]
    assert problems_beyond_no_project(page) == []


@pytest.mark.allow_problems
def test_the_footage_door_opens_a_folder_straight_onto_the_build_start_page(bare_workbench, page):
    wb = bare_workbench
    page.goto(f"{wb.base}/")
    page.get_by_role("button", name=re.compile("from footage")).click()

    expect(page.locator(".browse-list li").first).to_be_visible()
    path = page.get_by_title("type or paste a path, then press Enter")
    path.fill(str(wb.project))
    path.press("Enter")
    expect(page.locator(".dialog .open-path")).to_have_text(str(wb.project))
    # From footage, skipping the make steps is the main button.
    start = page.get_by_role("button", name="open on frames or video")
    expect(start).to_have_class(re.compile(r"\bfilled\b"))
    start.click()

    expect(page.locator(".step.on .step-name")).to_have_text("pick")
    expect(page.locator(".start-build")).to_be_visible()
    expect(page.get_by_role("button", name="from a video")).to_be_visible()
    assert problems_beyond_no_project(page) == []


def test_the_open_menu_offers_a_folder_in_a_dialog_and_cancelling_it_leaves_the_project_as_it_was(workbench, page):
    open_stage(page, workbench, "prompts")
    # The chain starts at the pipeline; opening a project is not a step of it.
    expect(page.locator(".step .step-name").first).to_have_text("pipeline")
    page.get_by_title("open a project").click()
    page.get_by_role("menuitem", name=re.compile("open a folder")).click()

    dialog = page.locator(".dialog[aria-label='open a project']")
    expect(dialog).to_be_visible()
    dialog.get_by_role("button", name="cancel").click()

    expect(dialog).to_have_count(0)
    expect(page.locator(".tabs .tab")).to_have_count(1)
    expect(page.locator(".step.on .step-name")).to_have_text("prompts")


def test_a_project_closed_from_its_tab_comes_back_from_the_open_menu(workbench, page, tmp_path):
    forest = add_project(workbench, tmp_path / "forest")
    meadow = add_project(workbench, tmp_path / "meadow")
    post_json(workbench.base, "/projects/open", {"id": forest})
    page.goto(f"{workbench.base}/")
    page.locator(".dialog[aria-label='choose a pipeline']").get_by_role("button", name="cancel").click()
    expect(tab(page, "meadow")).to_be_visible()
    tab(page, "meadow").get_by_title("close").click()
    expect(tab(page, "meadow")).to_have_count(0)

    page.get_by_title("open a project").click()
    page.get_by_role("menuitem", name=re.compile("^meadow")).click()

    expect(tab(page, "meadow")).to_have_class(re.compile(r"\bon\b"))
    assert get_json(workbench.base, "/projects/closed.json")["entries"] == []
    assert meadow  # added again under a new id, from the folder it had


def test_the_open_menu_is_in_every_place(workbench, page):
    open_stage(page, workbench, "prompts")
    button = page.get_by_title("open a project")
    expect(button).to_be_visible()
    # A tonal button centred in the bar, not text pinned to its top.
    page.wait_for_function("""() => {
      const b = document.querySelector(".tab-open button").getBoundingClientRect();
      const bar = document.querySelector(".tabs-bar").getBoundingClientRect();
      return Math.abs((b.top + b.bottom) / 2 - (bar.top + bar.bottom) / 2) <= 2;
    }""")
    page.locator(".places").get_by_role("button", name="catalog").click()
    expect(page.locator(".tabs .tab")).to_have_count(1)
    expect(page.get_by_title("open a project")).to_be_visible()


def test_the_rail_names_its_runs(workbench, page):
    page.goto(workbench.base + "/#/prompts")
    expect(page.locator(".places .place-head")).to_have_text(["make", "kept", "plan"])
    labels = page.locator(".places .place-label")
    expect(labels).to_have_text(["board", "generate", "compose", "prompts", "library", "frame sets", "catalog", "levels", "game"])


@pytest.mark.allow_problems
def test_with_no_game_open_a_library_link_lands_on_the_games_with_no_rail(bare_workbench, page):
    page.goto(f"{bare_workbench.base}/#/library")

    expect(page.get_by_role("heading", name="make something worth animating")).to_be_visible()
    expect(page.locator(".places")).to_have_count(0)
    expect(page.locator(".tabs-bar")).to_have_count(0)
    expect(page.get_by_text("start a new game")).to_be_visible()
    assert problems_beyond_no_project(page) == []


@pytest.mark.allow_problems
def test_the_landing_page_lists_the_games_and_opening_one_brings_the_rail(bare_workbench, page, tmp_path):
    add_project(bare_workbench, tmp_path / "forest")
    page.goto(f"{bare_workbench.base}/")
    expect(page.get_by_text("your games")).to_be_visible()
    expect(page.locator(".places")).to_have_count(0)

    page.locator(".proj-card", has_text="forest").click()
    expect(page.locator(".places")).to_be_visible()
    expect(page.locator(".tabs-bar")).to_be_visible()


def test_the_tabs_stay_lit_in_every_place_and_going_back_finds_the_step_as_left(workbench, page):
    open_stage(page, workbench, "prompts")
    expect(page.locator(".tabs-bar")).to_be_visible()
    expect(page.locator(".tabs .tab.on")).to_have_count(1)
    expect(page.locator(".place-generate")).to_have_attribute("aria-current", "page")

    page.locator(".place-library").click()
    expect(page.locator(".tabs .tab.on")).to_have_count(1)
    expect(page.locator(".stepper")).to_have_count(0)
    # The project's activity is there in every place, not only beside its steps.
    expect(page.get_by_role("button", name=re.compile(r"^activity"))).to_be_visible()

    page.locator(".place-prompts").click()
    expect(page.locator(".tabs .tab.on")).to_have_count(1)
    expect(page.locator(".place-prompts")).to_have_attribute("aria-current", "page")

    page.locator(".place-generate").click()
    expect(page.locator(".step.on .step-name")).to_have_text("prompts")


def test_choosing_a_tab_keeps_the_place_shown(workbench, page, tmp_path):
    other = add_project(workbench, tmp_path / "meadow")
    post_json(workbench.base, "/projects/open", {"id": get_json(workbench.base, "/projects.json")["entries"][0]["id"]})
    open_stage(page, workbench, "prompts")
    page.locator(".place-library").click()
    expect(page.locator(".place-library")).to_have_attribute("aria-current", "page")

    tab(page, "meadow").click()
    expect(tab(page, "meadow")).to_have_class(re.compile(r"\bon\b"))
    expect(page.locator(".place-library")).to_have_attribute("aria-current", "page")
    assert next(e for e in get_json(workbench.base, "/projects.json")["entries"] if e["id"] == other)["is_active"]


def test_generate_and_compose_each_show_their_half_of_the_steps_and_come_back_to_the_step_left(workbench, page):
    open_stage(page, workbench, "prompts")
    stages = page.get_by_role("navigation", name="stages")
    expect(stages.locator(".step-group")).to_have_text("generate")
    expect(stages.locator(".step .step-name")).to_have_text(["pipeline", "prompts", "render", "gallery"])
    expect(page).to_have_url(re.compile(r"#/projects/(?:[^/]+/)?generate/prompts$"))

    page.locator(".place-compose").click()
    expect(page.locator(".place-compose")).to_have_attribute("aria-current", "page")
    expect(stages.locator(".step-group")).to_have_text("compose")
    expect(stages.locator(".step .step-name")).to_have_text(["pick", "edit", "sheet", "scene"])
    expect(page.locator(".step.on .step-name")).to_have_text("pick")
    expect(page).to_have_url(re.compile(r"#/projects/(?:[^/]+/)?compose/pick$"))

    page.locator(".place-generate").click()
    expect(page.locator(".step.on .step-name")).to_have_text("prompts")


def test_generate_ends_on_a_hand_off_to_compose_that_counts_the_sets_waiting(workbench, page):
    from e2e.conftest import rendered
    ids = rendered(workbench)
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids[:3], "name": "deer-walk"})
    open_stage(page, workbench, "gallery")
    handoff = page.locator(".step-handoff")
    expect(handoff).to_contain_text("1 frame set waiting")
    expect(page.locator(".place-compose .place-badge")).to_have_text("1")

    handoff.click()
    expect(page.locator(".place-compose")).to_have_attribute("aria-current", "page")
    expect(page.locator(".step.on .step-name")).to_have_text("pick")


def test_old_workflow_links_and_the_old_step_names_still_open_their_step(workbench, page):
    page.goto(f"{workbench.base}/#/projects/workflow/prompts")
    expect(page.locator(".step.on .step-name")).to_have_text("prompts")
    page.goto(f"{workbench.base}/#/projects/compose")
    expect(page.locator(".step.on .step-name")).to_have_text("pick")
    page.goto(f"{workbench.base}/#/projects/compose/compose")
    expect(page.locator(".step.on .step-name")).to_have_text("scene")


def test_the_tabs_span_the_window_between_the_title_bar_and_the_rail(workbench, page):
    open_stage(page, workbench, "prompts")
    expect(page.locator(".tabs .tab.on")).to_be_visible()  # measured once the tabs are in
    title, tabs, places = (page.locator(s).bounding_box() for s in (".title-bar", ".tabs-bar", ".places"))
    width = page.evaluate("document.documentElement.clientWidth")

    assert tabs["x"] == 0 and tabs["width"] == width
    assert tabs["y"] == title["y"] + title["height"]
    assert places["y"] == tabs["y"] + tabs["height"]


def test_the_prompts_place_lists_saved_prompts_without_insert_and_removes_one(workbench, page):
    post_json(workbench.base, "/prompt-library/add", {"prompts": [
        {"prompt": "a deer in a misty forest", "label": "deer", "tags": ["animals"]},
        {"prompt": "a stone bridge at dawn", "label": "bridge", "tags": []},
    ]})
    open_stage(page, workbench, "prompts")
    page.locator(".place-prompts").click()

    items = page.locator(".plib-page .pitem")
    expect(items).to_have_count(2)
    expect(page.get_by_role("button", name="insert")).to_have_count(0)
    expect(page.get_by_role("button", name="replace")).to_have_count(0)
    # The list is newest first; the prompt picked shows in full on the right.
    items.filter(has_text="stone bridge").click()
    detail = page.locator(".pdetail")
    expect(detail).to_contain_text("a stone bridge at dawn")
    detail.locator(".item-menu button").click()
    page.get_by_role("menuitem", name="remove…").click()
    page.get_by_role("alertdialog").get_by_role("button", name="remove").click()
    expect(items).to_have_count(1)
    expect(items.first).to_contain_text("misty forest")
    expect(detail).to_contain_text("a deer in a misty forest")


def test_the_prompts_place_edits_a_prompt_and_compares_its_versions(workbench, page):
    post_json(workbench.base, "/prompt-library/add", {"prompts": [{"prompt": "a deer in a misty forest", "label": "deer", "tags": []}]})
    open_stage(page, workbench, "prompts")
    page.locator(".place-prompts").click()
    detail = page.locator(".pdetail")
    expect(detail.get_by_role("heading", name="deer")).to_be_visible()
    detail.get_by_role("button", name="edit the text").click()
    detail.get_by_label("edit the saved prompt").fill("a deer in a snowy forest")
    detail.get_by_role("button", name="save", exact=True).click()
    expect(detail.locator(".pdetail-text")).to_have_text("a deer in a snowy forest")
    expect(detail.get_by_label("what changed from this version to now")).to_contain_text("misty")
    detail.get_by_role("button", name="restore this version").click()
    expect(detail.locator(".pdetail-text")).to_have_text("a deer in a misty forest")
    detail.get_by_label("add a tag").fill("animals")
    detail.get_by_label("add a tag").press("Enter")
    expect(detail.locator(".tag-chip")).to_have_text(re.compile("animals"))


@pytest.mark.allow_problems
def test_the_prompts_place_copies_prompts_from_another_game(bare_workbench, page, tmp_path):
    wb = bare_workbench
    meadow = add_project(wb, tmp_path / "meadow")
    post_json(wb.base, "/projects/open", {"id": meadow})
    post_json(wb.base, "/prompt-library/add", {"prompts": [{"prompt": "a meadow at noon", "label": "noon", "tags": []}]})
    forest = add_project(wb, tmp_path / "forest")
    post_json(wb.base, "/projects/open", {"id": forest})
    page.goto(f"{wb.base}/#/prompts")
    expect(page.get_by_text("saved in forest")).to_be_visible()
    expect(page.locator(".plib-page .pitem")).to_have_count(0)

    page.get_by_role("button", name="copy from another game…").click()
    dialog = page.get_by_role("dialog", name="copy prompts from another game")
    expect(dialog.get_by_role("combobox", name="game")).to_have_text("meadow")
    dialog.get_by_role("checkbox", name="noon").check()
    dialog.get_by_role("button", name="copy 1 prompt").click()

    expect(dialog).to_have_count(0)
    expect(page.locator(".plib-page .pitem")).to_have_count(1)
    expect(page.locator(".plib-page .pitem")).to_contain_text("a meadow at noon")


# ---- settings ----------------------------------------------------------------


def open_settings(page):
    page.get_by_title("settings", exact=True).click()
    dialog = page.locator(".dialog").filter(has=page.locator(".dialog-header", has_text="settings"))
    expect(dialog).to_be_visible()
    return dialog


def test_a_setting_is_kept_when_its_field_is_left_and_shown_again_after_a_reload(workbench, page):
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page)
    expect(dialog.get_by_label("ComfyUI host")).to_have_value("http://fake:8188")
    expect(dialog.get_by_role("button", name="save", exact=True)).to_have_count(0)

    dialog.get_by_label("ComfyUI host").fill("http://render-box:8188")
    dialog.get_by_label("ComfyUI host").press("Tab")
    expect(dialog.locator(".field-saved")).to_have_count(1)
    dialog.get_by_role("tab", name="llm").click()
    dialog.get_by_label("LLM model").fill("qwen3-writer")
    dialog.get_by_label("LLM model").press("Enter")
    expect(dialog.locator(".field-saved")).to_have_count(1)

    saved = get_json(workbench.base, "/settings.json")
    assert saved["comfy_host"] == "http://render-box:8188" and saved["llm_model"] == "qwen3-writer"
    page.reload()
    dialog = open_settings(page)
    expect(dialog.get_by_label("ComfyUI host")).to_have_value("http://render-box:8188")
    dialog.get_by_role("tab", name="llm").click()
    expect(dialog.get_by_label("LLM model")).to_have_value("qwen3-writer")


def test_closing_settings_straight_from_a_field_keeps_what_was_typed(workbench, page):
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page)
    dialog.get_by_role("tab", name="llm").click()
    dialog.get_by_label("LLM model").fill("typed-then-closed")
    page.keyboard.press("Escape")

    expect(dialog).to_have_count(0)
    for _ in range(50):  # the save goes out as the dialog closes
        if get_json(workbench.base, "/settings.json")["llm_model"] == "typed-then-closed":
            break
        page.wait_for_timeout(100)
    assert get_json(workbench.base, "/settings.json")["llm_model"] == "typed-then-closed"
    reopened = open_settings(page)
    reopened.get_by_role("tab", name="llm").click()
    expect(reopened.get_by_label("LLM model")).to_have_value("typed-then-closed")


def test_settings_are_split_into_tabs_and_arrow_keys_move_between_them(workbench, page):
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page)
    tabs = dialog.get_by_role("tab")
    expect(tabs).to_have_text(["comfyui", "llm", "library", "programs", "appearance", "log"])
    expect(dialog.get_by_role("tab", name="comfyui")).to_have_attribute("aria-selected", "true")
    expect(dialog.get_by_label("LLM model")).to_have_count(0)

    dialog.get_by_role("tab", name="comfyui").focus()
    page.keyboard.press("ArrowRight")
    expect(dialog.get_by_role("tab", name="llm")).to_have_attribute("aria-selected", "true")
    expect(dialog.get_by_label("LLM model")).to_be_visible()
    expect(dialog.get_by_label("ComfyUI host")).to_have_count(0)


def test_a_field_left_for_another_tab_is_kept_and_no_tab_has_a_save(workbench, page):
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page)
    dialog.get_by_label("ComfyUI host").fill("http://other:8188")
    dialog.get_by_role("tab", name="library").click()
    dialog.get_by_label("library folder").fill("kept-images")
    dialog.get_by_label("library folder").press("Enter")
    expect(dialog.locator(".field-saved")).to_have_count(1)

    for name in ["comfyui", "llm", "library", "programs", "appearance", "log"]:
        dialog.get_by_role("tab", name=name).click()
        expect(dialog.locator(".tabstrip-dot")).to_have_count(0)
        expect(dialog.get_by_role("button", name="save", exact=True)).to_have_count(0)
    saved = get_json(workbench.base, "/settings.json")
    assert saved["comfy_host"] == "http://other:8188" and saved["library_path"].endswith("kept-images")


def test_the_settings_card_keeps_one_size_on_every_tab(workbench, page):
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page)
    sizes = []
    for name in ["comfyui", "llm", "library", "programs", "appearance", "log"]:
        dialog.get_by_role("tab", name=name).click()
        expect(dialog.get_by_role("tab", name=name)).to_have_attribute("aria-selected", "true")
        box = dialog.bounding_box()
        sizes.append((round(box["width"]), round(box["height"])))
        # The llm tab is the tallest, so it sets the height and fits without scrolling.
        body = dialog.locator(".dialog-body")
        if name == "llm":
            assert body.evaluate("e => e.scrollHeight <= e.clientHeight + 1"), "the llm tab should fit without scrolling"
    assert len(set(sizes)) == 1, sizes


def test_the_connection_test_tries_the_typed_values_and_says_it_connected(workbench, page):
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page)
    dialog.get_by_role("tab", name="llm").click()
    dialog.get_by_role("button", name="test connection").click()

    expect(dialog.locator(".test-result.ok")).to_contain_text("connected")
    expect(dialog.locator(".test-result.ok")).to_contain_text("stub-model")

    # An empty model is caught before anything is sent.
    dialog.get_by_label("LLM model").fill("")
    dialog.get_by_role("button", name="test connection").click()
    expect(dialog.locator(".test-result.err")).to_contain_text("no LLM model set")


def test_the_comfyui_test_keeps_a_typed_host_and_says_whether_it_answered(workbench, page):
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page)
    dialog.get_by_label("ComfyUI host").fill("http://render-box:8188")
    dialog.get_by_role("button", name="test connection").click()

    expect(dialog.locator(".test-result.ok")).to_contain_text("ComfyUI 0.3.99")
    assert get_json(workbench.base, "/settings.json")["comfy_host"] == "http://render-box:8188"

    class Down(FakeComfyClient):
        down = True

    workbench.fakes.comfy = lambda: Down()
    dialog.get_by_role("button", name="test connection").click()
    expect(dialog.locator(".test-result.err")).to_contain_text("could not reach ComfyUI")
    expect(dialog.locator(".test-result.err")).to_contain_text("host: http://render-box:8188")


def test_an_api_key_is_kept_in_the_keyring_never_shown_back_and_can_be_removed(workbench, page):
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page)
    dialog.get_by_role("tab", name="llm").click()

    dialog.get_by_role("combobox", name="LLM provider").click()
    page.get_by_role("option", name=re.compile("^OpenAI")).click()
    expect(dialog).to_contain_text("openai needs an API key; enter one above.")
    dialog.get_by_role("button", name="test connection").click()
    expect(dialog.locator(".test-result.err")).to_contain_text("needs an API key, and none is typed or stored")

    dialog.get_by_label(re.compile("^LLM API key")).fill("sk-test-123")
    dialog.get_by_label(re.compile("^LLM API key")).press("Tab")
    assert workbench.key_store.get("openai") in (None, "")  # a key waits for "store key"
    dialog.get_by_role("button", name="store key").click()
    expect(page.locator(".toast", has_text="key stored")).to_be_visible()
    expect(dialog.get_by_label(re.compile("^LLM API key"))).to_have_value("")
    assert workbench.key_store.get("openai") == "sk-test-123"
    shown = get_json(workbench.base, "/settings.json")
    assert shown["keys_set"]["openai"] is True and "sk-test-123" not in str(shown)

    # Reopened, the field is empty and says a key is stored; removing it forgets it.
    page.keyboard.press("Escape")
    dialog = open_settings(page)
    dialog.get_by_role("tab", name="llm").click()
    expect(dialog.get_by_label(re.compile("^LLM API key"))).to_have_value("")
    expect(dialog).to_contain_text("LLM API key (write-only) (set)")
    dialog.get_by_role("button", name="remove stored openai key…").click()
    page.get_by_role("alertdialog", name="remove the stored openai key?").get_by_role("button", name="remove").click()
    expect(page.locator(".toast", has_text="key removed")).to_be_visible()
    assert workbench.key_store.get("openai") in (None, "")


# ---- theme -------------------------------------------------------------------


def theme(page):
    return page.evaluate("document.documentElement.dataset.theme")


def test_the_page_starts_on_plum_dusk_and_the_moon_turns_dark_mode_on_and_off(workbench, page):
    open_stage(page, workbench, "prompts")
    assert theme(page) == "dusk"
    moon = page.locator(".title-bar").get_by_role("button", name="dark mode")
    expect(moon).to_have_attribute("aria-pressed", "false")
    # The page's own background follows the theme, not just the attribute.
    dusk = page.evaluate("getComputedStyle(document.body).backgroundColor")

    moon.click()
    expect(moon).to_have_attribute("aria-pressed", "true")
    assert theme(page) == "dark"
    assert page.evaluate("getComputedStyle(document.body).backgroundColor") != dusk

    page.reload()
    expect(moon).to_have_attribute("aria-pressed", "true")
    assert theme(page) == "dark"
    moon.click()
    assert theme(page) == "dusk"
    assert page.evaluate("getComputedStyle(document.body).backgroundColor") == dusk


def test_light_is_picked_in_settings_and_the_moon_then_flips_between_light_and_dark(workbench, page):
    open_stage(page, workbench, "prompts")
    moon = page.locator(".title-bar").get_by_role("button", name="dark mode")
    moon.click()
    dialog = open_settings(page)
    dialog.get_by_role("tab", name="appearance").click()
    expect(dialog.get_by_role("button", name="save")).to_have_count(0)  # it takes effect as it is picked
    themes = dialog.get_by_role("group", name="theme")
    expect(themes.get_by_role("button", name="plum dusk")).to_have_attribute("aria-pressed", "true")

    themes.get_by_role("button", name="light").click()
    # Picking a theme shows it, so dark mode goes off.
    assert theme(page) == "light"
    expect(moon).to_have_attribute("aria-pressed", "false")
    dialog.locator(".dialog-footer").get_by_role("button", name="close").click()

    page.reload()
    assert theme(page) == "light"
    moon.click()
    assert theme(page) == "dark"
    moon.click()
    assert theme(page) == "light"


def test_a_dark_theme_saved_before_plum_dusk_comes_back_as_dark_mode_on(workbench, page):
    post_json(workbench.base, "/preferences", {"values": {"theme": "dark"}, "scope": "global"})
    open_stage(page, workbench, "prompts")
    page.wait_for_function("document.documentElement.dataset.theme === 'dark'")
    moon = page.locator(".title-bar").get_by_role("button", name="dark mode")
    expect(moon).to_have_attribute("aria-pressed", "true")
    moon.click()
    assert theme(page) == "dusk"


def test_the_title_bar_groups_activity_then_comfyui_then_theme_and_settings(workbench, page):
    open_stage(page, workbench, "prompts")
    bar = page.locator(".title-bar")
    names = ["activity", "ComfyUI: running", "dark mode", "settings"]
    xs = [bar.get_by_role("button", name=re.compile("^" + re.escape(n))).bounding_box()["x"] for n in names]
    assert xs == sorted(xs)
    expect(bar.locator(".bar-rule")).to_have_count(2)
