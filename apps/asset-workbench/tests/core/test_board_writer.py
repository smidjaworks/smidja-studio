"""Starting a board from a sentence: the writer's reply becomes notes and a palette, or is refused."""

from __future__ import annotations

import json

import pytest
from conftest import Answers, post_json

from asset_workbench.features.core.board_writer import MAX_NOTES, start_from_sentence
from asset_workbench.model_prompts import render


def _reply(notes, colours=()):
    return json.dumps({"notes": notes, "colours": list(colours)})


def test_the_sentence_becomes_notes_and_a_palette():
    answers = Answers(
        "Here you go:\n```json\n"
        + _reply(
            [
                {"title": "The hero", "text": "A shy fox who carries a lantern."},
                {"title": "", "text": "  Dusk forests. "},
                {"title": "no text"},
                "nope",
            ],
            ["#C84B2C", "#c84b2c", "#f0bb5a", "red", "#12345"],
        )
        + "\n```"
    )

    started = start_from_sentence(answers, "  a cozy   platformer about a fox ", prompts=render)

    assert started == {
        "notes": [
            {"title": "The hero", "text": "A shy fox who carries a lantern."},
            {"title": "", "text": "Dusk forests."},
        ],
        "colours": ["#c84b2c", "#f0bb5a"],
    }
    assert answers.messages[1] == {"role": "user", "content": "a cozy platformer about a fox"}


def test_at_most_a_few_notes_are_kept():
    many = [{"title": str(i), "text": "x"} for i in range(MAX_NOTES + 4)]
    assert (
        len(start_from_sentence(Answers(_reply(many)), "a game", prompts=render)["notes"])
        == MAX_NOTES
    )


@pytest.mark.parametrize(
    "reply", ["not json at all", _reply([]), json.dumps({"colours": ["#000000"]})]
)
def test_a_reply_with_no_notes_is_refused(reply):
    with pytest.raises(ValueError, match="writer"):
        start_from_sentence(Answers(reply), "a game", prompts=render)


def test_an_empty_sentence_is_refused_before_the_writer_is_asked():
    answers = Answers(_reply([{"title": "t", "text": "x"}]))
    with pytest.raises(ValueError, match="sentence"):
        start_from_sentence(answers, "   ", prompts=render)
    assert answers.messages is None


def test_the_route_hands_back_what_the_writer_made(workbench):
    workbench.fakes.llm = lambda: Answers(
        _reply([{"title": "World", "text": "Mossy ruins."}], ["#2e5c46"])
    )
    status, started = post_json(
        workbench.base, "/board/from-sentence", {"sentence": "ruins at dusk"}
    )
    assert status == 200, started
    assert started == {
        "notes": [{"title": "World", "text": "Mossy ruins."}],
        "colours": ["#2e5c46"],
    }
    assert post_json(workbench.base, "/board/from-sentence", {"sentence": ""})[0] == 400


def test_what_the_board_holds_is_read_and_its_colours_not_offered_again():
    answers = Answers(
        _reply([{"title": "Moths", "text": "They follow the lantern."}], ["#F0BB5A", "#7a9cf5"])
    )

    started = start_from_sentence(
        answers,
        "a fox with a lantern",
        "Notes:\nshy, brave when it counts\n\nPalette: lantern #f0bb5a",
        prompts=render,
    )

    assert started["colours"] == ["#7a9cf5"]
    said = answers.messages[1]["content"]
    assert said.startswith("a fox with a lantern\n\nThe board already holds")
    assert said.endswith("Palette: lantern #f0bb5a")


def test_the_route_takes_the_board_s_context(workbench):
    answers = Answers(_reply([{"title": "Moths", "text": "x"}]))
    workbench.fakes.llm = lambda: answers
    status, _ = post_json(
        workbench.base, "/board/from-sentence", {"sentence": "a fox", "context": "Notes:\nshy"}
    )
    assert status == 200
    assert answers.messages[1]["content"].endswith("Notes:\nshy")
    too_long = {"sentence": "a fox", "context": "x" * 12001}
    assert post_json(workbench.base, "/board/from-sentence", too_long)[0] == 400
