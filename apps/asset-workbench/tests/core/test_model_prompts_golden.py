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

from asset_workbench.model_prompts import render
from asset_workbench.prompts_stage import PromptsStage
from asset_workbench.services import (
    board_writer,
    motion_service,
    palette_use,
    prompt_chat,
    story_writer,
)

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


def _cases(tmp_path: Path) -> dict[str, object]:
    stage = {
        "anchor": "a deer",
        "idea": None,
        "count": 3,
        "target_model": "qwen",
        "axes": [],
    }
    return {
        "board.plain": board_writer.build_messages("a cozy platformer about a fox", prompts=render),
        "board.context": board_writer.build_messages(
            "a cozy platformer", "NOTE hero: a fox\npalette: #aabbcc, #112233", prompts=render
        ),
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
    }


def test_every_builder_sends_what_it_sent_before(tmp_path):
    cases = _cases(tmp_path)
    if os.environ.get("AW_GOLDEN_WRITE"):
        text = json.dumps(cases, indent=2, ensure_ascii=False) + "\n"
        GOLDEN.write_text(text, encoding="utf-8", newline="\n")
    golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
    assert sorted(cases) == sorted(golden), "a case was added or dropped; rewrite the golden file"
    for name, sent in cases.items():
        assert sent == golden[name], f"{name} changed"
