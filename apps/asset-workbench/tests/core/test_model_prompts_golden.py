"""What the server sends the writer's model, byte for byte, for fixed inputs.

The model prompts moved out of the code into files (``src/asset_workbench/model_prompts/``);
this pins every builder that moved, so a move (or a later change of the loader) that alters a
single character fails here. The expected messages are ``model_prompts_golden.json`` beside this
file, written before the move and never edited by hand. A change meant to alter what the model
reads rewrites it on purpose:

    AW_GOLDEN_WRITE=1 uv run pytest tests/core/test_model_prompts_golden.py

and the diff of the JSON is the review.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from asset_workbench.features.catalog import story_writer, voice_jobs, voice_lines
from asset_workbench.features.core import board_chat
from asset_workbench.features.gallery import likeness_service, tag_suggest
from asset_workbench.features.make import (
    motion_service,
    palette_use,
    prompt_chat,
    refine_service,
    variant_service,
)
from asset_workbench.features.make.prompts_stage import PromptsStage
from asset_workbench.model_prompts import render
from asset_workbench.services import describe_service

GOLDEN = Path(__file__).with_name("model_prompts_golden.json")


class _Sent(Exception):
    """Raised by the recorder once the messages are in, so nothing parses a reply."""


class _Recorder:
    def __init__(self) -> None:
        self.messages: list[dict[str, str]] = []

    def complete(self, messages):
        self.messages = messages
        raise _Sent


def _stage_messages(tmp_path: Path, **asked) -> list[dict[str, str]]:
    recorder = _Recorder()
    with pytest.raises(_Sent):
        PromptsStage(tmp_path).generate(
            recorder,
            model="stub",
            base_url="http://x/v1",
            temperature=0.9,
            prompts=render,
            **asked,
        )
    return recorder.messages


TURNS = [
    {"ask": " make it red ", "prompt": "a red deer in a meadow"},
    {"ask": "add antlers", "prompt": "a red deer with antlers in a meadow"},
]
STORY_CONTEXT = {
    "quest": "the miller's key",
    "steps": ["find the miller", "cross the bridge"],
    "characters": ["Ana", "the miller"],
    "areas": ["mill", "bridge"],
    "flags": ["imps cleared"],
}


SEEN = [
    [{"label": "cloak", "text": "teal"}, {"label": "pose", "text": "standing"}],
    [],
]
PICTURE = [{"label": "hair", "text": "red"}, {"label": "outfit", "text": "black kimono"}]
KNOWN = [{"summary": "the fox girl", "sample": PICTURE}, {"summary": "", "sample": None}]


class _Job:
    def should_stop(self) -> bool:
        return False

    def counts(self, done: int, total: int) -> None:
        pass

    def phase(self, text: str) -> None:
        pass


class _Describe:
    """Records the question the likeness check asks each picture."""

    def __init__(self) -> None:
        self.asked: list[str] = []

    def describe(self, client, graph, data, filename, question, **knobs):
        self.asked.append(question)
        return {"items": []}


def _likeness_question() -> str:
    describe = _Describe()
    likeness_service.describe_each(
        describe,
        lambda run, _name: run(None, _Job()),
        {},
        [(None, lambda: (b"", ".png"))],
        _Job(),
        prompts=render,
    )
    return describe.asked[0]


def _moved_cases() -> dict[str, object]:
    """The refine loop's, the gallery's and describe's (migrated after those areas moved)."""
    return {
        "refine.plain": refine_service.build_messages(
            target=" a green cloak ",
            prompt=" a deer, teal cloak ",
            seen=SEEN,
            keep=[],
            prompts=render,
        ),
        "refine.all": refine_service.build_messages(
            target="a green cloak",
            prompt="a deer, teal cloak",
            seen=SEEN,
            keep=["a deer", "pixel art"],
            rules=" under 40 words ",
            reference=PICTURE,
            prompts=render,
        ),
        "likeness.compare": likeness_service.build_messages([PICTURE, [], PICTURE], prompts=render),
        "likeness.groups": likeness_service.build_group_messages([PICTURE, []], prompts=render),
        "likeness.add": likeness_service.build_add_messages(KNOWN, [PICTURE, []], prompts=render),
        "likeness.question": _likeness_question(),
        "tags.question": tag_suggest.question(["fox-girl", "castle"], prompts=render),
        "tags.question_bare": tag_suggest.question([], prompts=render),
        "tags.map": tag_suggest.map_messages(
            ["kimono", "sword"], ["robe", "blade"], prompts=render
        ),
        "describe.presets": describe_service.builtin_presets(),
        "describe.labelled": describe_service.build_instruction("list the palette", "labelled"),
        **_chat_cases(),
    }


BOARD_TEXT = (
    'board 1 · "ideas" · 2 things, 0 relations\n\nnote a1:\n    # Fox Girl\nnote b2:\n    # Lantern'
)
CHAT_SO_FAR = [
    {"role": "you", "text": "add a note about her lantern", "at": 1},
    {"role": "model", "text": "I added a note about the lantern.", "calls": [], "at": 2},
    {"role": "model", "text": "", "calls": [], "at": 3},
]


WRITTEN_TOOL = '{"tool": "add_note", "description": "Add a note.", "args": {"type": "object"}}'


def _chat_cases() -> dict[str, object]:
    """The board's chat: a turn, a turn with a selection, what a call that did not run says, and
    what a model that writes its calls is told."""
    written = board_chat.written_words(render)
    return {
        "board.chat.turn": board_chat.build_messages(
            BOARD_TEXT, CHAT_SO_FAR, "add a note about the moths", "", prompts=render
        ),
        "board.chat.selection": board_chat.build_messages(
            BOARD_TEXT, [], "relate these two", "a1 (Fox Girl)\nb2 (Lantern)", prompts=render
        ),
        "board.chat.proposing": board_chat.build_messages(
            BOARD_TEXT, [], "look up luna moths", "", prompts=render, proposing=True
        ),
        "board.chat.web_on": board_chat.build_messages(
            BOARD_TEXT, [], "look up luna moths", "", prompts=render, proposing=True, web=True
        ),
        "board.chat.web_off": board_chat.build_messages(
            BOARD_TEXT, [], "look up luna moths", "", prompts=render, web=False
        ),
        "board.chat.told": [
            render("board.chat.refused", why="no thing a9 on board 1 (agent.no_thing)"),
            render("board.chat.stopped"),
            render("board.chat.limited", max_calls=board_chat.MAX_CALLS),
            render("board.chat.calls_left", left=2),
        ],
        "board.chat.written": [
            written.how(WRITTEN_TOOL),
            written.answered("add_note", '{"id": "c3"}'),
        ],
    }


def _cases(tmp_path: Path) -> dict[str, object]:
    stage = {
        "anchor": "a deer",
        "idea": None,
        "count": 3,
        "target_model": "qwen",
        "axes": [],
    }
    return {
        "chat.first": prompt_chat.build_messages(
            prompt=" a deer ", ask=" make it red ", turns=[], target="qwen", prompts=render
        ),
        "chat.turns_rules_h3": prompt_chat.build_messages(
            prompt="a deer runs",
            ask="slower",
            turns=TURNS,
            target="h3",
            rules="under 40 words",
            prompts=render,
        ),
        "chat.music": prompt_chat.build_messages(
            prompt="a calm song", ask="add drums", turns=[], target="music", prompts=render
        ),
        "chat.no_target": prompt_chat.build_messages(
            prompt="a deer", ask="bigger", turns=[], target="", prompts=render
        ),
        "story.plain": story_writer.build_messages("the hero finds a key", {}, prompts=render),
        "story.context": story_writer.build_messages(
            "the hero finds a key", STORY_CONTEXT, prompts=render
        ),
        "motion.plain": motion_service.build_messages(still_prompt=" a fox girl ", prompts=render),
        "motion.note_rules": motion_service.build_messages(
            still_prompt="a fox girl", note=" she runs ", rules=" no wings ", prompts=render
        ),
        "motion.keeps": motion_service.build_messages(
            still_prompt="a fox girl, seen from the side, facing right",
            note="the character walks to the right",
            keeps=[
                " fixed camera that does not move ",
                "",
                "plain background in the colour of the first frame",
            ],
            prompts=render,
        ),
        "variant.plain": variant_service.build_messages(
            original=" a mossy brick tile ", prompts=render
        ),
        "palette.clause": palette_use.palette_clause(
            ["#b3262e", "#000000", "#aabbcc"], prompts=render
        ),
        "stage.qwen_rules_nudge": _stage_messages(
            tmp_path / "a",
            **{**stage, "axes": ["element"]},
            rules="no wings",
            nudge=" shorter ",
        ),
        "stage.qwen_idea_existing": _stage_messages(
            tmp_path / "b",
            **{**stage, "anchor": None, "idea": "a forest guardian"},
            existing=[{"label": "one", "prompt": "a deer in snow", "axes": []}],
        ),
        "stage.h3": _stage_messages(tmp_path / "c", **{**stage, "target_model": "h3"}),
        "stage.music_idea": _stage_messages(
            tmp_path / "d", **{**stage, "target_model": "music"}, song="idea"
        ),
        "stage.music_lyrics": _stage_messages(
            tmp_path / "e", **{**stage, "target_model": "music"}, song="lyrics", rules="short"
        ),
        "stage.music_instrumental": _stage_messages(
            tmp_path / "f", **{**stage, "target_model": "music"}, song="instrumental"
        ),
        "sound.effect": render("sound.effect", action="jump"),
        "voice.direction": voice_lines.direction_of(render, "furious", "wants him gone"),
        "voice.direction.emotion": voice_lines.direction_of(render, "furious", ""),
        "voice.direction.intent": voice_lines.direction_of(render, "", "wants him gone."),
        "voice.samples": [render(prompt) for prompt in voice_jobs.SAMPLE_WORDS.values()],
    }


def test_every_builder_sends_what_it_sent_before(tmp_path):
    cases = {**_cases(tmp_path), **_moved_cases()}
    if os.environ.get("AW_GOLDEN_WRITE"):
        text = json.dumps(cases, indent=2, ensure_ascii=False) + "\n"
        GOLDEN.write_text(text, encoding="utf-8", newline="\n")
    golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
    assert sorted(cases) == sorted(golden), "a case was added or dropped; rewrite the golden file"
    for name, sent in cases.items():
        assert sent == golden[name], f"{name} changed"
