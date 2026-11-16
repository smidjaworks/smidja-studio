"""Clip prompts written from the picture a clip starts from: what the writer is told, and
what is made of its answer."""

from __future__ import annotations

import pytest
from conftest import FakeCompleter, post_json

from asset_workbench.features.make.motion_service import build_messages, write_motion
from asset_workbench.model_prompts import render


class Recording(FakeCompleter):
    def __init__(self, reply=None):
        self.reply = reply
        self.messages = None

    def complete(self, messages):
        self.messages = messages
        return super().complete(messages) if self.reply is None else self.reply


def test_the_writer_is_given_the_h3_contract_the_still_s_prompt_what_moves_and_the_rules():
    system, user = build_messages(
        still_prompt="a fox girl in a red cloak",
        note="she turns",
        rules="under 60 words",
        prompts=render,
    )

    assert (
        "MiniMax H3" in system["content"]
        and "integrated_multimodal_description" in system["content"]
    )
    assert "a fox girl in a red cloak" in user["content"]
    assert "she turns" in user["content"] and "under 60 words" in user["content"]
    assert "exactly 1 variation" in user["content"]


def test_without_a_note_or_rules_the_writer_is_not_told_about_either():
    _, user = build_messages(still_prompt="a fox girl", prompts=render)

    assert "from the user" not in user["content"]


def test_the_first_prompt_of_the_answer_is_the_clip_prompt():
    completer = Recording()

    made = write_motion(completer, still_prompt="a fox girl", note="she runs", prompts=render)

    assert made == {"label": "V1", "prompt": "a sprite variation 1"}
    assert completer.messages is not None


def test_a_picture_without_a_prompt_is_refused_before_the_writer_is_asked():
    completer = Recording()

    with pytest.raises(ValueError, match="no prompt"):
        write_motion(completer, still_prompt="  ", prompts=render)
    assert completer.messages is None


def test_an_answer_with_no_prompt_in_it_says_so():
    with pytest.raises(ValueError, match="answered with no prompt"):
        write_motion(Recording(reply="   "), still_prompt="a fox girl", prompts=render)


def test_too_long_a_note_is_refused():
    with pytest.raises(ValueError, match="what moves"):
        write_motion(Recording(), still_prompt="a fox girl", note="x" * 3000, prompts=render)


def test_what_the_clip_keeps_is_told_the_writer_one_a_line_in_a_part_of_its_own():
    _, user = build_messages(
        still_prompt="a fox girl",
        note="the character walks",
        keeps=["fixed camera that does not move", "  ", " plain white background "],
        prompts=render,
    )

    content = user["content"]
    assert "- fixed camera that does not move\n- plain white background" in content
    assert "never drop one" in content
    # The keeps come after what moves and before how many prompts are wanted.
    assert content.index("walks") < content.index("fixed camera") < content.index("exactly 1")


def test_without_keeps_the_writer_is_told_of_none():
    _, user = build_messages(still_prompt="a fox girl", keeps=["", " "], prompts=render)

    assert "never drop one" not in user["content"]


class _Asked(FakeCompleter):
    """The writer's model as the server calls it, keeping what it was sent."""

    sent: list[list[dict[str, str]]] = []

    def complete(self, messages):
        _Asked.sent.append(messages)
        return super().complete(messages)


def test_the_motion_route_hands_the_writer_the_words_the_move_and_the_keeps(workbench):
    _Asked.sent = []
    workbench.fakes.llm = _Asked

    status, made = post_json(
        workbench.base,
        "/prompts/motion",
        {
            "still": "a fox-eared girl in a frost-blue robe, seen from the side, facing right",
            "note": "the character walks to the right",
            "keeps": ["fixed camera that does not move", "plain white background"],
        },
    )

    assert status == 200, made
    user = _Asked.sent[-1][-1]["content"]
    assert "a fox-eared girl in a frost-blue robe, seen from the side, facing right" in user
    assert "the character walks to the right" in user
    assert "- fixed camera that does not move\n- plain white background" in user
    too_many = {"still": "a fox girl", "keeps": ["x"] * 9}
    assert post_json(workbench.base, "/prompts/motion", too_many)[0] == 400
