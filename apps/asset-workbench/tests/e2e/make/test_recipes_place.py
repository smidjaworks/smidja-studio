"""The recipes place (recipes canvas, V2): turned on in settings › features it joins the rail; it
shows a recipe's steps as a strip across the top with the chosen step's form below, runs *asset
from a board* on the board, parks where the step needs you, and goes on."""

from __future__ import annotations

from conftest import post_json
from playwright.sync_api import expect

from e2e.core.test_features import turn

STEPS = ["read the board", "describe the pictures", "write prompts", "render", "you keep what fits"]


def _note(workbench, text):
    ops = [
        {
            "op": "put",
            "coll": "items",
            "id": "n1",
            "entity": {
                "id": "n1",
                "kind": "note",
                "x": 0,
                "y": 0,
                "w": 200,
                "h": 120,
                "text": text,
            },
        }
    ]
    status, _ = post_json(
        workbench.base,
        "/board/boards/1.json",
        {"v": 1, "client": "test", "seq": 1, "ops": ops},
        method="PATCH",
    )
    assert status == 200


def open_recipes(page, workbench):
    turn(workbench, recipes=True)
    page.goto(workbench.base + "/#/recipes")
    expect(page.locator(".place-recipes")).to_have_attribute("aria-current", "page")


def test_the_place_shows_a_recipe_s_steps_and_the_chosen_step_s_form(workbench, page):
    open_recipes(page, workbench)

    expect(page.locator(".stepper .step-name")).to_have_text(STEPS)
    expect(page.locator(".rc-form .card-label")).to_have_text("read the board")
    page.locator(".stepper .step", has_text="write prompts").click()
    expect(page.locator(".rc-form .card-label")).to_have_text("write prompts")
    # Its inputs come from the step's schema; the reading is a link from the step before.
    expect(page.locator(".rc-form").get_by_label("count")).to_have_value("4")
    expect(page.locator(".rc-form .fchip").first).to_contain_text("from step read")
    expect(page.locator(".rc-side")).to_contain_text("run the recipe to see what each step makes")


def test_a_run_from_the_place_parks_to_keep_and_goes_on(workbench, page):
    _note(workbench, "a shy fox girl with a lantern")
    open_recipes(page, workbench)

    page.get_by_role("button", name="run the recipe").click()

    parked = page.locator(".rc-parked")
    expect(parked).to_contain_text("waits for you", timeout=30000)
    expect(page.locator(".stepper .step.attention")).to_have_count(1)
    expect(page.locator(".stepper .step.done")).to_have_count(4)
    expect(page.locator(".rc-made")).to_have_count(4)
    expect(page.locator(".rc-made .rl-thumb").first).to_be_visible()

    parked.get_by_role("button", name="go on").click()

    expect(page.locator(".page-head .hint", has_text="done")).to_be_visible(timeout=30000)
    expect(page.locator(".stepper .step.done")).to_have_count(5)
    expect(page.locator(".rc-made").last).to_contain_text("kept")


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

    planner = page.get_by_role("region", name="the planner")
    planner.get_by_label("tell the planner").fill("two pictures of the fox")
    planner.get_by_role("button", name="send").click()

    expect(planner).to_contain_text("Two pictures from the board", timeout=15000)
    expect(planner.locator(".bd-chat-call")).to_have_count(4)
    expect(page.locator(".stepper .step-name")).to_have_text(
        ["read the board", "write prompts", "render", "you keep what fits"]
    )
    expect(page.locator(".page-head .hint", has_text="planned")).to_be_visible()
    page.locator(".stepper .step", has_text="write prompts").click()
    expect(page.locator(".rc-form").get_by_label("count")).to_have_value("2")

    page.get_by_role("button", name="save as a recipe…").click()
    dialog = page.get_by_role("dialog", name="save as a recipe")
    dialog.get_by_label("name").fill("two of the fox")
    dialog.get_by_role("button", name="save the recipe").click()

    expect(dialog).to_be_hidden()
    expect(page.locator(".page-head .hint", has_text="yours")).to_be_visible()
    expect(page.locator(".page-head .dd-value").first).to_have_text("two of the fox")


def test_assets_shows_a_band_while_a_run_waits_to_have_its_renders_kept(workbench, page):
    _note(workbench, "a fox")
    open_recipes(page, workbench)
    page.get_by_role("button", name="run the recipe").click()
    expect(page.locator(".rc-parked")).to_contain_text("waits for you", timeout=30000)

    page.goto(workbench.base + "/#/assets")
    band = page.locator(".run-ask")
    expect(band).to_contain_text("waits for you")
    expect(band).to_contain_text("keep what fits here, then go on")
    band.get_by_role("button", name="open recipes →").click()
    expect(page.locator(".place-recipes")).to_have_attribute("aria-current", "page")

    page.goto(workbench.base + "/#/assets")
    page.locator(".run-ask").get_by_role("button", name="go on").click()
    expect(page.locator(".run-ask")).to_have_count(0, timeout=30000)
