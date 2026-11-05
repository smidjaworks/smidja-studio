"""The page's own pieces of what a model reads (a side's view, a move, an edit preset, the board's
describe question) are model prompts the page reads from `GET /model-prompts`. Each renders word for
word what the page wrote in its code before they moved, so moving them changed nothing a model
reads; a change meant to alter one changes its line here on purpose."""

from __future__ import annotations

import pytest
from conftest import get_json

from asset_workbench.model_prompts import render

CAMERA = ", in a flat side view, the camera level with the character"

PAGE = [
    ("view.front", {}, None, "seen from the front"),
    (
        "view.front_right",
        {},
        None,
        "in a three-quarter view from the front, turned to face right",
    ),
    ("view.right", {}, None, "seen from the side, facing right"),
    ("view.back_right", {}, None, "in a three-quarter view from behind, turned to face right"),
    ("view.back", {}, None, "seen from behind"),
    ("view.back_left", {}, None, "in a three-quarter view from behind, turned to face left"),
    ("view.left", {}, None, "seen from the side, facing left"),
    ("view.front_left", {}, None, "in a three-quarter view from the front, turned to face left"),
    (
        "view.instruction",
        {"view": "seen from behind", "keep": "colours and proportions"},
        None,
        "the same character seen from behind, same pose, same outfit, colours and proportions, "
        "plain white background",
    ),
    (
        "view.instruction",
        {"view": "seen from behind", "keep": "colours and pixel size", "camera": CAMERA},
        None,
        "the same character seen from behind, in a flat side view, the camera level with the "
        "character, same pose, same outfit, colours and pixel size, plain white background",
    ),
    ("view.keep", {}, None, "colours and proportions"),
    ("view.keep_pixels", {}, None, "colours and pixel size"),
    ("view.camera.side", {}, None, "in a flat side view, the camera level with the character"),
    ("view.camera.top_down", {}, None, "in a top-down view, the camera high above looking down"),
    (
        "view.camera.isometric",
        {},
        None,
        "in an isometric view, the camera above at a 30 degree angle",
    ),
    (
        "edit.back",
        {},
        None,
        "the same character seen from behind, same pose, same outfit, colours and pixel size, "
        "plain white background",
    ),
    (
        "edit.front",
        {},
        None,
        "the same character seen from the front, same pose, same outfit, colours and pixel size, "
        "plain white background",
    ),
    (
        "edit.three_quarter",
        {},
        None,
        "the same character in a three-quarter view, same pose, same outfit, colours and pixel "
        "size, plain white background",
    ),
    (
        "edit.holds",
        {},
        None,
        "the same character holding a , same pose, same outfit and colours, plain white background",
    ),
    ("edit.recolour", {}, None, "recolour the "),
    ("edit.remove", {}, None, "remove the "),
    ("edit.fix_hands", {}, None, "fix the hands so each has five fingers; change nothing else"),
    ("move.idle", {}, None, "stands still, breathes slowly and blinks once; ends as it began"),
    (
        "move.walk",
        {"way": "to the right"},
        None,
        "walks to the right at an easy pace, two full steps, arms swinging",
    ),
    (
        "move.run",
        {"way": "to the left"},
        None,
        "runs to the left, leaning forward, a steady stride",
    ),
    ("move.jump", {}, None, "crouches, jumps straight up and lands where it started"),
    (
        "move.attack",
        {"way": "towards the camera"},
        None,
        "strikes towards the camera in one quick motion, then stands again",
    ),
    ("move.hurt", {}, None, "flinches back from a hit, then recovers"),
    ("move.death", {}, None, "staggers, sinks down and falls to the side"),
    ("move.other", {"name": "dance"}, None, "does its dance move"),
    ("move.way.up", {}, None, "away from the camera"),
    ("move.way.down", {}, None, "towards the camera"),
    ("move.way.left", {}, None, "to the left"),
    ("move.way.right", {}, None, "to the right"),
    ("move.way.up_left", {}, None, "away from the camera and to the left"),
    ("move.way.up_right", {}, None, "away from the camera and to the right"),
    ("move.way.down_left", {}, None, "towards the camera and to the left"),
    ("move.way.down_right", {}, None, "towards the camera and to the right"),
    ("move.keep.camera", {}, None, "fixed camera that does not move"),
    (
        "move.keep.place",
        {},
        None,
        "the character moves in place and stays where it is in the frame",
    ),
    ("move.keep.whole", {}, None, "the whole body stays in the frame"),
    ("move.keep.plain", {}, None, "plain white background"),
    ("move.character", {"motion": "runs"}, None, "the character runs"),
    (
        "move.note",
        {"name": "walk", "way": "to the left"},
        None,
        "walk, to the left, in place; static camera, plain white background",
    ),
    (
        "move.note",
        {"name": "walk", "way": "to the left"},
        "loop",
        "walk, to the left, in place, a steady loop; static camera, plain white background",
    ),
    ("rotate.still", {"name": "fox", "view": "seen from behind"}, None, "fox, seen from behind"),
    (
        "rotate.still",
        {"name": "fox", "view": "seen from behind", "camera": CAMERA},
        None,
        "fox, seen from behind, in a flat side view, the camera level with the character",
    ),
    (
        "board.describe",
        {},
        None,
        "Describe this picture for an image prompt: the subject, its look, colours and art style. "
        "One short paragraph. Leave out the background unless it is the subject.",
    ),
    (
        "make.kind_line",
        {"kinds": ["character", "prop"]},
        None,
        'Then, on a last line of its own, write "kind:" and the one word from this list that fits '
        "it best: character, prop.",
    ),
    ("nudge.shorter", {}, None, "shorter"),
    ("nudge.pose", {}, None, "different pose"),
    ("nudge.detail", {}, None, "more detail"),
    ("nudge.element", {}, None, "change the element"),
]


@pytest.mark.parametrize(("prompt_id", "values", "variant", "text"), PAGE)
def test_a_page_prompt_says_what_the_page_said(prompt_id, values, variant, text):
    assert render(prompt_id, variant, **values) == text


def test_the_page_reads_every_prompt_with_its_variables(workbench):
    answer = get_json(workbench.base, "/model-prompts")["prompts"]
    by_key = {(p["id"], p["variant"]): p for p in answer}
    instruction = by_key[("view.instruction", None)]
    assert instruction["text"] == (
        "the same character $view$camera, same pose, same outfit, $keep, plain white background"
    )
    assert {v["name"]: v["required"] for v in instruction["vars"]} == {
        "view": True,
        "keep": True,
        "camera": False,
    }
    assert ("move.note", "loop") in by_key
    assert {p["id"] for p in answer} >= {prompt_id for prompt_id, *_ in PAGE}
