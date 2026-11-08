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
