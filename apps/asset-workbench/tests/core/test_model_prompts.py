"""The model prompts as files: every one loads and renders, each is used, the reply contracts are
locked, and the ``forge.*`` copies say what prompt-forge's own resources say.

The registry itself checks a body against its variables and renders every sample when it loads
(workbench-prompts), so importing ``model_prompts`` is the first test.
"""

from __future__ import annotations

import re
from importlib import resources
from pathlib import Path

import pytest

from asset_workbench.model_prompts import PROMPTS, forge_parts, json_reply, render
from prompt_forge import builtin_forges
from prompt_forge.system import PARTS, SHARED_PARTS

SRC = Path(__file__).resolve().parents[2] / "src" / "asset_workbench"
FILES = SRC / "model_prompts"


PAGE = SRC / "ui" / "static"


def _source() -> str:
    """The server's code and the page's: its own pieces (a view, a move, an edit preset) are model
    prompts too, which lib/model_prompts.ts reads."""
    server = [p for p in SRC.rglob("*.py") if "__pycache__" not in p.parts]
    page = [
        p
        for p in PAGE.rglob("*")
        if p.suffix in {".ts", ".tsx"} and not {"compiled", "vendor"} & set(p.parts)
    ]
    return "\n".join(p.read_text(encoding="utf-8") for p in [*server, *page])


def test_every_prompt_is_a_file_named_after_it_under_a_group():
    files = sorted(p.relative_to(FILES).as_posix() for p in FILES.rglob("*.md"))
    assert files == sorted(f"{spec.source.split('/', 1)[1]}" for spec in PROMPTS)
    assert all("/" in name for name in files), "each file sits in its group's folder"


def test_every_prompt_renders_with_its_samples():
    for spec in PROMPTS:
        assert isinstance(render(spec.id, spec.variant, **spec.samples()), str), spec.key


@pytest.mark.guard
@pytest.mark.page
def test_every_prompt_is_used_by_the_code():
    source = _source()
    unused = [
        prompt_id
        for prompt_id in PROMPTS.ids()
        if not prompt_id.startswith("forge.") and f'"{prompt_id}"' not in source
    ]
    assert not unused, (
        f"model prompts nothing renders (an orphan, or an id built at run time): {unused}"
    )


def test_the_forge_prompts_are_prompt_forges_parts():
    assert sorted(i for i in PROMPTS.ids() if i.startswith("forge.")) == sorted(
        f"forge.{name}" for name in PARTS
    )


def _prompt_forges(name: str) -> str:
    """prompt-forge's own words for a part: a shared piece's file, or a built-in forge's
    contract (its file after the front matter)."""
    if name in SHARED_PARTS:
        return resources.files("prompt_forge.resources").joinpath(f"{name}.md").read_text("utf-8")
    return next(forge.contract for forge in builtin_forges() if forge.id == name)


@pytest.mark.parametrize("name", PARTS)
def test_a_forge_prompt_says_what_prompt_forge_says(name):
    said = forge_parts(render)[name]
    if name == "qwen":  # and what only the app can say: the background is asked for later
        said = said.removesuffix("\n\n" + render("writer.backdrop"))
    assert said == _prompt_forges(name), (
        f"forge.{name} has drifted from prompt-forge's resources/{name}.md; copy one into the"
        " other (doubling each $)"
    )


def test_a_reply_contract_is_locked_and_only_a_contract_is():
    for spec in PROMPTS:
        assert (spec.kind == "contract") == (not spec.editable), spec.key


def test_every_json_reply_shares_the_lead_in():
    reply = json_reply(render, "board.chat.written.reply")
    assert reply.startswith("Answer with one JSON object and nothing else: {")
    assert not [
        spec.key
        for spec in PROMPTS
        if spec.id != "writer.answer_json" and re.search(r"Answer with one JSON", spec.body)
    ]


def test_a_variant_falls_back_to_its_prompt():
    assert render("chat.kind", "h3") == "a video"
    assert render("chat.kind", "qwen") == render("chat.kind") == "an image"
    assert render("song.rules") == render("song.rules", "idea") == ""
