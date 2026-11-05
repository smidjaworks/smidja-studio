"""Clip prompts written from the picture a clip starts from: what the writer is told, and
what is made of its answer."""

from __future__ import annotations

import pytest
from conftest import FakeCompleter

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
