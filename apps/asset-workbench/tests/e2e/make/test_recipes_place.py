"""The recipes place (recipes canvas, V2; its start page, empty-state canvas C): turned on in
settings › features it joins the rail; it opens on a start page (the planner's line, the recipes to
open) unless a run is going; the runs are tabs, all runs first (4A3); a recipe shows its steps as a strip across the top with the chosen
step's form below, runs *asset from a board* on the board, parks where the step needs you, and
goes on."""

from __future__ import annotations

import re

from conftest import get_json, post_json, put_note, wait_run
from playwright.sync_api import expect

from e2e.core.test_features import turn

STEPS = ["read the board", "describe the pictures", "write prompts", "render", "you keep what fits"]


def open_recipes(page, workbench):
    turn(workbench, recipes=True)
    page.goto(workbench.base + "/#/recipes")
    expect(page.locator(".place-recipes")).to_have_attribute("aria-current", "page")


def open_recipe(page, workbench, name="asset from a board"):
    open_recipes(page, workbench)
    page.locator(".rc-start .list-row", has_text=name).click()
    expect(page.locator(".page-head .dd-value").first).to_have_text(name)


def test_the_place_opens_on_its_start_page_and_a_recipe_opens_from_it(workbench, page):
    put_note(workbench.base, "a fox")
    open_recipes(page, workbench)

    start = page.locator(".rc-start")
    expect(start).to_contain_text("what should the board become?")
    row = start.locator(".list-row", has_text="asset from a board")
    expect(row).to_contain_text("read the board · describe the pictures")
    expect(row).to_contain_text("on a board · 5 steps")
    # A start line goes into the planner's box, to send or change.
    start.get_by_role("button", name="a walk cycle of the hero").click()
    expect(start.get_by_label("tell the planner")).to_have_value("a walk cycle of the hero")

    row.click()
    expect(page.locator(".stepper .step-name")).to_have_text(STEPS)
    expect(page.locator(".stepper .step-note").first).to_have_text("gives reading")
    expect(page.locator(".rc-form .fact", has_text="notes")).to_contain_text("1")
    expect(page.locator(".rc-side .empty-inline")).to_contain_text("nothing run yet")

    page.get_by_role("combobox", name="recipe").click()
    page.locator(".dd-opt", has_text="start over").click()
    expect(page.locator(".rc-start")).to_be_visible()


def test_the_place_shows_a_recipe_s_steps_and_the_chosen_step_s_form(workbench, page):
    open_recipe(page, workbench)

    expect(page.locator(".stepper .step-name")).to_have_text(STEPS)
    expect(page.locator(".rc-form .card-label")).to_have_text("read the board")
    page.locator(".stepper .step", has_text="write prompts").click()
    expect(page.locator(".rc-form .card-label")).to_have_text("write prompts")
    # Its inputs come from the step's schema; the reading is a link from the step before.
    expect(page.locator(".rc-form").get_by_label("count")).to_have_value("4")
    expect(page.locator(".rc-form .chip.info").first).to_contain_text("from step read")
    expect(page.locator(".rc-side")).to_contain_text("each step's answer lands here as it runs")


def test_a_run_from_the_place_parks_to_keep_and_goes_on(workbench, page):
    put_note(workbench.base, "a shy fox girl with a lantern")
    open_recipe(page, workbench)

    page.get_by_role("button", name="run the recipe").click()

    parked = page.locator(".rc-parked")
    expect(parked).to_contain_text("waits for you", timeout=30000)
    expect(page.locator(".stepper .step.attention")).to_have_count(1)
    expect(page.locator(".stepper .step.done")).to_have_count(4)
    expect(page.locator(".rc-made")).to_have_count(4)
    expect(page.locator(".rc-made .rl-thumb").first).to_be_visible()

    parked.get_by_role("button", name="go on").click()

    expect(page.locator(".rc-tabs .run-tab.on")).to_contain_text("done", timeout=30000)
    expect(page.locator(".stepper .step.done")).to_have_count(5)
    expect(page.locator(".rc-made").last).to_contain_text("kept")


def test_a_run_that_waits_for_you_opens_the_place_on_it(workbench, page):
    put_note(workbench.base, "a fox")
    open_recipe(page, workbench)
    page.get_by_role("button", name="run the recipe").click()
    expect(page.locator(".rc-parked")).to_contain_text("waits for you", timeout=30000)

    page.goto(workbench.base + "/#/board")
    page.locator(".place-recipes").click()

    expect(page.locator(".rc-parked")).to_contain_text("waits for you")
    expect(page.locator(".rc-start")).to_have_count(0)


def test_the_planner_writes_a_plan_that_shows_as_the_draft_and_can_be_saved(workbench, page):
    from conftest import ScriptedModel

    from prompt_forge.client import Reply, ToolCall

    def call(call_id, tool_name, **args):
        return ToolCall(call_id, tool_name, args, raw="{}")

    workbench.fakes.chat = lambda: ScriptedModel(
        Reply(
            "",
            [
                call("c1", "read_board"),
                call("c2", "write_prompts", reading={"from": "s1"}, kind="image", count=2),
                call("c3", "render", prompts={"from": "s2"}),
                call("c4", "keep", renders={"from": "s3"}),
            ],
        ),
        Reply("Two pictures from the board; you keep what fits."),
    )
    open_recipes(page, workbench)

    # Asked on the start page, the plan opens the place as its draft; the band tells the exchange.
    page.locator(".rc-start").get_by_label("tell the planner").fill("two pictures of the fox")
    page.get_by_role("button", name="plan it").click()

    planner = page.get_by_role("region", name="the planner")

    expect(planner).to_contain_text("Two pictures from the board", timeout=15000)
    expect(planner.locator(".agent-call")).to_have_count(4)
    expect(page.locator(".stepper .step-name")).to_have_text(
        ["read the board", "write prompts", "render", "you keep what fits"]
    )
    expect(page.locator(".page-head .hint", has_text="planned")).to_be_visible()
    page.locator(".stepper .step", has_text="write prompts").click()
    expect(page.locator(".rc-form").get_by_label("count")).to_have_value("2")
    page.locator(".rc-form").get_by_label("count").fill("3")

    page.get_by_role("button", name="save as a recipe…").click()
    dialog = page.get_by_role("dialog", name="save as a recipe")
    dialog.get_by_label("name").fill("two of the fox")
    dialog.get_by_role("button", name="save the recipe").click()

    expect(dialog).to_be_hidden()
    expect(page.locator(".page-head .hint", has_text="yours")).to_be_visible()
    expect(page.locator(".page-head .dd-value").first).to_have_text("two of the fox")
    # Saved as the place showed it: with the count changed by hand.
    saved = get_json(workbench.base, "/recipes")["recipes"][-1]
    write = next(s for s in saved["steps"] if s["step"] == "write_prompts")
    assert write["args"]["count"] == 3


def test_assets_shows_a_band_while_a_run_waits_to_have_its_renders_kept(workbench, page):
    put_note(workbench.base, "a fox")
    open_recipe(page, workbench)
    page.get_by_role("button", name="run the recipe").click()
    expect(page.locator(".rc-parked")).to_contain_text("waits for you", timeout=30000)

    page.goto(workbench.base + "/#/assets")
    band = page.locator(".run-ask")
    expect(band).to_contain_text("waits for you")
    expect(band).to_contain_text("keep what fits in assets, then go on")
    band.get_by_role("button", name="open recipes →").click()
    expect(page.locator(".place-recipes")).to_have_attribute("aria-current", "page")

    # The address is written after the place is drawn: going to the address it still has is no move.
    page.wait_for_url("**/#/recipes")
    page.goto(workbench.base + "/#/assets")
    page.locator(".run-ask").get_by_role("button", name="go on").click()
    expect(page.locator(".run-ask")).to_have_count(0, timeout=30000)


def test_a_double_press_on_run_starts_one_run(workbench, page):
    # Code review 2026-11-10, FE-G1: the run's buttons wait while their action is asked.
    put_note(workbench.base, "a fox")
    open_recipe(page, workbench)
    page.get_by_role("button", name="run the recipe").dblclick()
    expect(page.locator(".rc-parked")).to_contain_text("waits for you", timeout=30000)
    assert len(get_json(workbench.base, "/recipe-runs")["entries"]) == 1


def test_a_cleared_number_runs_the_step_s_own_value(workbench, page):
    # FE-D4: an emptied number field is no knob, not a 0.
    open_recipe(page, workbench)
    page.locator(".stepper .step", has_text="write prompts").click()
    count = page.locator(".rc-form").get_by_label("count")
    count.fill("")
    expect(count).to_have_value("")


def test_runs_are_tabs_and_all_runs_lists_them(workbench, page):
    # Recipes canvas 2026-11-10, 4A3: a run's tab says the step it is on and that it waits for
    # you; all runs lists it; a closed tab leaves the run in all runs, and open brings it back.
    put_note(workbench.base, "a fox")
    open_recipe(page, workbench)
    page.get_by_role("button", name="run the recipe").click()

    tab = page.locator(".rc-tabs .run-tab.on")
    expect(tab).to_contain_text("waits for you", timeout=30000)
    expect(tab).to_contain_text("you keep what fits")
    expect(tab).to_have_class(re.compile("k-wait"))

    page.locator(".rc-tabs .run-tab", has_text="all runs").get_by_role("button").first.click()
    runs = page.locator(".rc-runs")
    row = runs.locator(".list-row", has_text="asset from a board")
    expect(row).to_contain_text("run 1")
    expect(row).to_contain_text("step 5 of 5, you keep what fits")
    expect(runs.locator(".card-label").first).to_have_text("waits for you")

    page.locator(".rc-tabs .run-tab", has_text="asset from a board").get_by_role(
        "button", name="close asset from a board"
    ).click()
    expect(page.locator(".rc-tabs .run-tab")).to_have_count(1)
    row.get_by_role("button", name="open").click()
    expect(page.locator(".rc-parked")).to_contain_text("waits for you")
    expect(page.locator(".rc-tabs .run-tab")).to_have_count(2)


def test_new_run_opens_a_recipe_or_the_planner_s_line(workbench, page):
    open_recipes(page, workbench)
    page.get_by_role("button", name="new run", exact=True).click()
    page.locator(".dd-opt", has_text="asset from a board").click()
    expect(page.locator(".rc-tabs .run-tab.on")).to_contain_text("asset from a board")
    expect(page.locator(".stepper .step-name")).to_have_text(STEPS)

    page.get_by_role("button", name="new run", exact=True).click()
    page.locator(".dd-opt", has_text="plan it from a line").click()
    expect(page.locator(".rc-start")).to_be_visible()


def test_a_loop_s_round_offers_another_round_finishing_the_loop_and_a_stop(workbench, page):
    turn(workbench, recipes=True)
    inner = [{"id": "s1", "step": "read_board", "args": {}}]
    steps = [{"id": "l1", "loop": {"steps": inner, "until": "you", "max": 3}}]
    _, started = post_json(workbench.base, "/recipe-runs", {"name": "rounds", "steps": steps})
    run_id = started["run"]["id"]
    wait_run(workbench.base, run_id, "parked", "failed")

    page.goto(workbench.base + "/#/recipes")
    parked = page.locator(".rc-parked")
    expect(parked).to_contain_text("round 1 is done; go round again, or finish the loop")
    # A run that waits for you can be stopped where it stands.
    expect(page.locator(".page-head").get_by_role("button", name="stop the run")).to_be_visible()
    parked.get_by_role("button", name="another round").click()
    expect(parked).to_contain_text("round 2 is done", timeout=30000)

    parked.get_by_role("button", name="finish the loop").click()

    expect(page.locator(".rc-tabs .run-tab.on")).to_contain_text("done", timeout=30000)
    done = wait_run(workbench.base, run_id, "done", "failed")
    assert len(done["plan"]["answers"]["l1"]["rounds"]) == 2
