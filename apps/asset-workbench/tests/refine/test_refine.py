"""The refine loop's server steps: improving a prompt from what its renders showed, and
rendering a proposal under a row without rewriting the row."""

import json

import pytest
from conftest import Answers, get_json, post_json, render

from asset_workbench.features.make.refine_service import build_messages, improve
from asset_workbench.model_prompts import render as model_prompt

SEEN = [[{"label": "palette", "text": "teal and grey"}, {"label": "pose", "text": "side view"}]]


def _json(**fields):
    return json.dumps({"prompt": "a deer, green cloak", "reason": "cloak was teal", **fields})


def test_an_answer_in_the_requested_format_gives_the_prompt_the_reason_and_a_verdict_per_line():
    answers = Answers(
        _json(
            lines=[
                {"label": "palette", "verdict": "differs"},
                {"label": "pose", "verdict": "matches"},
            ]
        )
    )

    result = improve(
        answers, target="green cloak", prompt="a deer, teal cloak", seen=SEEN, prompts=model_prompt
    )

    assert result["prompt"] == "a deer, green cloak" and result["reason"] == "cloak was teal"
    assert [(x["label"], x["verdict"]) for x in result["lines"]] == [
        ("palette", "differs"),
        ("pose", "matches"),
    ]
    assert result["unchanged"] is False and result["note"] == ""


def test_a_reply_wrapped_in_a_code_fence_or_a_lead_in_is_still_read():
    fenced = Answers("```json\n" + _json() + "\n```")
    led = Answers("Sure! Here you go: " + _json())

    assert (
        improve(fenced, target="x", prompt="p", seen=SEEN, prompts=model_prompt)["prompt"]
        == "a deer, green cloak"
    )
    assert (
        improve(led, target="x", prompt="p", seen=SEEN, prompts=model_prompt)["prompt"]
        == "a deer, green cloak"
    )


def test_a_reply_that_ignores_the_format_becomes_the_proposal_with_a_note():
    result = improve(
        Answers("a deer in a green cloak"), target="x", prompt="p", seen=SEEN, prompts=model_prompt
    )

    assert result["prompt"] == "a deer in a green cloak" and result["lines"] == []
    assert "requested format" in result["note"]


def test_a_proposal_equal_to_the_prompt_is_reported_as_unchanged():
    result = improve(
        Answers(_json(prompt="  A  deer,   green cloak ")),
        target="x",
        prompt="a deer, green cloak",
        seen=SEEN,
        prompts=model_prompt,
    )

    assert result["unchanged"] is True


def test_the_writer_is_told_what_is_wanted_what_was_seen_and_what_to_keep():
    answers = Answers(_json())

    improve(
        answers,
        target="green cloak",
        prompt="a deer",
        seen=SEEN,
        keep=["side view"],
        rules="under 40 words",
        prompts=model_prompt,
    )

    system, user = answers.messages
    assert "JSON" in system["content"]
    for text in (
        "WANTED:\ngreen cloak",
        "PROMPT USED:\na deer",
        "teal and grey",
        "- side view",
        "under 40 words",
    ):
        assert text in user["content"]


def test_a_picture_to_match_stands_in_for_the_text_target():
    messages = build_messages(
        target="",
        prompt="p",
        seen=SEEN,
        keep=[],
        reference=[{"label": "palette", "text": "green"}],
        prompts=model_prompt,
    )

    assert (
        "described by the vision model" in messages[1]["content"]
        and "palette: green" in messages[1]["content"]
    )


@pytest.mark.parametrize(
    "fields, message",
    [
        ({"target": "  "}, "say what you want"),
        ({"prompt": " "}, "no prompt to improve"),
        ({"seen": [[]]}, "nothing to compare"),
    ],
)
def test_missing_pieces_are_refused_by_name(fields, message):
    given = {"target": "x", "prompt": "p", "seen": SEEN, **fields}

    with pytest.raises(ValueError, match=message):
        improve(Answers(_json()), **given, prompts=model_prompt)


def test_the_route_returns_the_proposal(workbench):
    workbench.fakes.llm = lambda: Answers(_json(lines=[{"label": "palette", "verdict": "differs"}]))

    status, data = post_json(
        workbench.base,
        "/prompts/refine",
        {"target": "green cloak", "prompt": "a deer", "seen": SEEN, "keep": ["pose"]},
    )

    assert status == 200, data
    assert data["prompt"] == "a deer, green cloak" and data["lines"][0]["verdict"] == "differs"


def test_the_route_refuses_a_request_with_nothing_seen(workbench):
    status, data = post_json(
        workbench.base, "/prompts/refine", {"target": "x", "prompt": "a deer", "seen": []}
    )

    assert status == 400 and "nothing to compare" in json.dumps(data)


def _rendered(workbench):
    render(workbench, 3)


def test_a_proposal_is_rendered_under_the_row_with_the_seed_asked_for_and_the_row_left_alone(
    workbench,
):
    _rendered(workbench)
    before = get_json(workbench.base, "/prompts.json")["prompts"][0]["prompt"]

    status, data = post_json(
        workbench.base,
        "/generate/prompts",
        {"indices": [0], "count": 2, "text": "a deer, green cloak", "seed": 41},
    )

    assert status == 200, data
    made = [i for i in data["images"] if i["id"] in data["run_image_ids"]]
    assert sorted(i["seed"] for i in made) == [41, 42]
    assert {i["prompt"] for i in made} == {"a deer, green cloak"} and {
        i["prompt_index"] for i in made
    } == {0}
    assert get_json(workbench.base, "/prompts.json")["prompts"][0]["prompt"] == before


def test_replacement_words_need_exactly_one_prompt(workbench):
    _rendered(workbench)

    status, data = post_json(workbench.base, "/generate/prompts", {"indices": [0, 1], "text": "x"})

    assert status == 400 and "exactly one prompt" in json.dumps(data)


def test_a_seen_line_without_a_label_is_a_bad_request_and_not_a_missing_item(workbench):
    status, data = post_json(
        workbench.base,
        "/prompts/refine",
        {"target": "x", "prompt": "a deer", "seen": [[{"text": "teal"}]]},
    )

    assert status == 400 and "label is required" in json.dumps(data)


@pytest.mark.parametrize(
    "fields, message",
    [
        ({"seen": [[{"label": "a", "text": "b"}]] * 17}, "at most 16 described renders"),
        ({"seen": [[{"label": "a", "text": "b" * 2001}]]}, "too long"),
        ({"seen": [[{"label": "a", "text": "b"}] * 41]}, "at most 40 lines"),
        ({"keep": ["k"] * 21}, "keep takes at most 20"),
        ({"keep": ["k" * 501]}, "keep takes at most 20"),
        ({"rules": "r" * 2001}, "rules are longer"),
        ({"reference": [{"label": "a", "text": "b" * 2001}]}, "too long"),
    ],
)
def test_oversized_refine_inputs_are_refused_by_name(workbench, fields, message):
    body = {"target": "x", "prompt": "a deer", "seen": SEEN, **fields}

    status, data = post_json(workbench.base, "/prompts/refine", body)

    assert status == 400 and message in json.dumps(data)


def test_a_pinned_seed_that_would_run_past_the_seed_range_is_refused(workbench):
    _rendered(workbench)

    status, data = post_json(
        workbench.base,
        "/generate/prompts",
        {"indices": list(range(8)), "count": 16, "seed": 2**32 - 100},
    )

    assert status == 400 and "seed is too high for 128 images" in json.dumps(data)


def test_a_pinned_seed_that_fits_gives_every_image_a_seed_inside_the_range(workbench):
    _rendered(workbench)

    status, data = post_json(
        workbench.base,
        "/generate/prompts",
        {"indices": list(range(8)), "count": 16, "seed": 2**32 - 128},
    )

    assert status == 200, data
    made = [i for i in data["images"] if i["id"] in data["run_image_ids"]]
    assert len(made) == 128 and max(i["seed"] for i in made) == 2**32 - 1
