"""What the server sends a model is a model prompt, a file under ``model_prompts/``, never a
literal in the code (docs/spec/model-prompts.md). Each pattern below is the mark of a prompt
written inline; a module that holds one has hard-coded a prompt. The modules not moved yet are
listed with why, by name, so the list only shrinks: one that no longer holds a pattern must come
off it."""

from __future__ import annotations

import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "asset_workbench"

# what an inline prompt looks like -> the pattern
PATTERNS = {
    "a system prompt constant": r"\b\w*SYSTEM\s*=\s*\(",
    "a system message with a literal": r'"role":\s*"system",\s*"content":\s*f?["\']',
    "a JSON reply contract": r"Answer with one JSON object",
    "a model told what it is": r"\bYou are a\b",
    "a vision question constant": r"\b\w*QUESTION\s*=\s*\(",
}

# modules (by name, wherever they sit: the areas are moving into features/) not migrated yet
NOT_YET = {
    "likeness_service": "gallery area, moving to features/ now; its prompts follow the move",
    "tag_suggest": "gallery area, moving to features/ now; its prompts follow the move",
    "refine_service": "the refine loop's improve step, moving with the refine area",
    "refine_runner": "refine area, moving to features/ now; its fallback question follows",
}


def _modules() -> dict[str, list[Path]]:
    found: dict[str, list[Path]] = {}
    for file in sorted(SRC.rglob("*.py")):
        if "__pycache__" not in file.parts:
            found.setdefault(file.stem, []).append(file)
    return found


def _hits(file: Path) -> list[str]:
    text = file.read_text(encoding="utf-8")
    hits = []
    for what, pattern in PATTERNS.items():
        for match in re.finditer(pattern, text):
            line = text.count("\n", 0, match.start()) + 1
            hits.append(f"{file.relative_to(SRC).as_posix()}:{line} {what}")
    return hits


def test_no_module_writes_a_model_prompt_inline():
    wrong = [
        hit
        for stem, files in _modules().items()
        if stem not in NOT_YET
        for file in files
        for hit in _hits(file)
    ]
    assert not wrong, (
        "a model prompt is a file under model_prompts/ rendered through a Render, never a literal"
        " (docs/spec/model-prompts.md):\n" + "\n".join(wrong)
    )


def test_the_list_of_modules_not_moved_yet_only_shrinks():
    modules = _modules()
    gone = sorted(stem for stem in NOT_YET if stem not in modules)
    clean = sorted(
        stem for stem in NOT_YET if stem in modules and not any(map(_hits, modules[stem]))
    )
    assert not gone, f"NOT_YET names a module that is not there: {gone}"
    assert not clean, f"these hold no inline prompt any more; take them off NOT_YET: {clean}"
