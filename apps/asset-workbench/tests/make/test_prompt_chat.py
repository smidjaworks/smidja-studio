"""Editing one prompt by talking to the writer: the service and its route."""

import json

import pytest
from conftest import Answers, post_json

from asset_workbench.features.make.prompt_chat import edit
from asset_workbench.model_prompts import render

PROMPT = "chibi fox girl, black kimono, small golden crown, nine fluffy tails, white background"


def _json(prompt, note="swapped the crown"):
    return json.dumps({"prompt": prompt, "note": note})


def test_an_answer_in_the_requested_format_gives_the_edited_prompt_and_the_note():
    answers = Answers(
        _json(
            "chibi fox girl, black kimono, small deer antlers, nine fluffy tails, white background"
        )
    )

    result = edit(
        answers, prompt=PROMPT, ask="antlers instead of the crown", target="qwen", prompts=render
    )

    assert result["prompt"].endswith("small deer antlers, nine fluffy tails, white background")
    assert (
        result["note"] == "swapped the crown"
        and result["unchanged"] is False
        and result["format_note"] == ""
    )


def test_the_writer_is_told_the_prompt_the_thread_so_far_and_the_change_asked_now():
    answers = Answers(_json("x"))
    turns = [{"ask": "antlers instead of the crown", "prompt": "fox girl, antlers"}]

    edit(
        answers,
        prompt=PROMPT,
        ask="three tails",
        turns=turns,
        target="h3",
        rules="under 40 words",
        prompts=render,
    )

    system, user = answers.messages
    assert (
        "h3, a video generator" in system["content"]
        and "Change only what the user asks" in system["content"]
    )
    for text in (
        f"PROMPT:\n{PROMPT}",
        "CHANGE 1 ASKED:\nantlers instead of the crown",
        "PROMPT AFTER CHANGE 1:\nfox girl, antlers",
        "under 40 words",
        "CHANGE ASKED NOW:\nthree tails",
    ):
        assert text in user["content"]
    assert user["content"].endswith("CHANGE ASKED NOW:\nthree tails")


def test_unchanged_compares_with_the_latest_prompt_of_the_thread():
    turns = [{"ask": "antlers", "prompt": "fox girl, antlers"}]

    result = edit(
        Answers(_json("  Fox girl,   antlers ")),
        prompt=PROMPT,
        ask="already antlers?",
        turns=turns,
        prompts=render,
    )

    assert result["unchanged"] is True


def test_a_reply_that_ignores_the_format_becomes_the_prompt_with_a_note():
    result = edit(Answers("fox girl with antlers"), prompt=PROMPT, ask="antlers", prompts=render)

    assert (
        result["prompt"] == "fox girl with antlers" and "requested format" in result["format_note"]
    )


@pytest.mark.parametrize(
    "fields, message",
    [
        ({"prompt": " "}, "no prompt to edit"),
        ({"ask": ""}, "say what should change"),
        ({"ask": "a" * 1001}, "longer than 1000"),
        ({"turns": [{"ask": "a", "prompt": "b"}] * 13}, "at most 12 changes"),
        ({"turns": [{"ask": "a"}]}, "needs what was asked"),
    ],
)
def test_the_service_refuses_what_it_cannot_send(fields, message):
    with pytest.raises(ValueError, match=message):
        edit(Answers(_json("x")), **{"prompt": PROMPT, "ask": "antlers", **fields}, prompts=render)


def test_the_route_returns_the_edit_and_falls_back_to_the_default_target(workbench):
    answers = Answers(_json("fox girl, antlers"))
    workbench.fakes.llm = lambda: answers

    status, data = post_json(
        workbench.base,
        "/prompts/chat-edit",
        {
            "prompt": PROMPT,
            "ask": "three tails",
            "turns": [{"ask": "antlers", "prompt": "fox girl, antlers"}],
        },
    )

    assert status == 200, data
    assert data["prompt"] == "fox girl, antlers" and data["unchanged"] is True
    assert "qwen" in answers.messages[0]["content"]


def test_the_route_refuses_an_empty_ask(workbench):
    status, data = post_json(workbench.base, "/prompts/chat-edit", {"prompt": PROMPT, "ask": "  "})

    assert status == 400 and "say what should change" in json.dumps(data)
