"""No new English the reader sees bypasses t() (docs/spec/i18n.md). test_i18n reads only the
modules that import t(); this one reads every .tsx for words drawn as they are: text between
tags, a string an expression between tags answers ({isFresh ? "add" : "save"}), and the title,
aria-label, placeholder, label, alt and hint written as a plain string or as a template
(label={`on ${sheet} ›`}).

The modules not swept yet keep a count each in untranslated.json: a module may not draw more
than its count, and once it draws fewer the count comes down with it, until the file is empty.
`python tests/ui/test_untranslated.py` rewrites the file from the page as it is."""

from __future__ import annotations

import json
import re
from pathlib import Path

from asset_workbench.features.core.routes.static import STATIC
from asset_workbench.ui.pagebuild import page_modules

BASELINE = Path(__file__).with_name("untranslated.json")

# Text between tags that holds at least a word; what a <code>, <kbd> or <pre> holds is not words.
_JSX_TEXT = re.compile(r">([^<>{}]*[A-Za-z]{2,}[^<>{}]*)<")
_VERBATIM = re.compile(r"<(code|kbd|pre)\b[^>]*>[^<]*</\1>")
_ATTR = re.compile(r'\b(?:title|aria-label|placeholder|label|alt|hint)="([^"]*[A-Za-z]{2,}[^"]*)"')
# What a type's <…> leaves between its brackets (Promise<X>, Set<Y>): code, not words.
_CODE = re.compile(
    r"[=|&]|=>|;\s*$|^\s*;|\b(?:let|if)\b|\?\.|\w\(|\)\s*[:{]|^[,)(:?]|:\s*[A-Z]\w*$|\b(?:return|void|const|Promise|Set|Map)\b"
)
# An expression between tags, and the strings it holds: {isTaken ? "taken" : "free"}.
_CHILD = re.compile(r">\s*\{([^{}<>]*)\}\s*<")
_STRING = re.compile(r'"((?:[^"\\]|\\.)*)"')
# A string that is an argument, a key or one side of a comparison is not drawn.
_NOT_DRAWN_AFTER = ("(", "[", ",", "===", "!==")
_NOT_DRAWN_BEFORE = ("===", "!==", "]")
# An attribute written as a template; what its ${…} hold (one {…} deep) is code.
_TEMPLATE = re.compile(r"(?:title|aria-label|placeholder|label|alt|hint)=\{`([^`]*)`\}")
_HOLE = re.compile(r"\$\{(?:[^{}]|\{[^{}]*\})*\}")
_COMMENT = re.compile(r"/\*.*?\*/", re.S)
_LINE_COMMENT = re.compile(r"^\s*//.*$", re.M)

# Strings no language changes, and why.
NOT_WORDS = {
    "smidja studio",  # the name
    "esc",  # a key's name, as the keyboard prints it
    "WxH",  # the size's notation
    "**bold**",  # markdown the page reads
    "[[thing]]",  # the page's link syntax
    "ComfyUI",  # its name
    "px",  # a unit
    "ms",  # a unit
}


def _drawn_strings(expression: str) -> list[str]:
    """The plain strings an expression between tags would draw."""
    found = []
    for match in _STRING.finditer(expression):
        before = expression[: match.start()].rstrip()
        after = expression[match.end() :].lstrip()
        is_code = before.endswith(_NOT_DRAWN_AFTER) or after.startswith(_NOT_DRAWN_BEFORE)
        if not is_code and re.search(r"[A-Za-z]{2,}", match.group(1)):
            found.append(match.group(1))
    return found


def _template_words(text: str) -> list[str]:
    """What the templates among the attributes say between their ${…}."""
    said = (_HOLE.sub("", match.group(1)).strip(" ·,:") for match in _TEMPLATE.finditer(text))
    return [words for words in said if re.search(r"[A-Za-z]{2,}", words)]


def untranslated(text: str) -> list[str]:
    """The words a .tsx draws without t()."""
    text = _VERBATIM.sub("", _LINE_COMMENT.sub("", _COMMENT.sub("", text)))
    between = (match.group(1).strip() for match in _JSX_TEXT.finditer(text))
    found = [
        words
        for words in between
        if not _CODE.search(words) and not re.fullmatch(r"[A-Z]\w*", words)
    ]
    found += [match.group(1) for match in _ATTR.finditer(text)]
    for match in _CHILD.finditer(text):
        found += _drawn_strings(match.group(1))
    found += _template_words(text)
    return [words for words in found if words not in NOT_WORDS]


def counts() -> dict[str, int]:
    found = {}
    for path in page_modules():
        if path.suffix != ".tsx":
            continue
        words = untranslated(path.read_text(encoding="utf-8"))
        if words:
            found[path.relative_to(STATIC).as_posix()] = len(words)
    return found


def test_no_module_draws_more_english_than_its_count():
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    problems = []
    for name, count in counts().items():
        allowed = baseline.get(name, 0)
        if count > allowed:
            words = untranslated((STATIC / name).read_text(encoding="utf-8"))
            problems.append(f"{name}: {count} > {allowed}, pass these through t(): {words}")
    assert not problems, "\n".join(problems)


def test_a_count_comes_down_with_the_module():
    found = counts()
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    stale = [
        f"{name}: {count} -> {found.get(name, 0)}"
        for name, count in baseline.items()
        if found.get(name, 0) < count
    ]
    assert not stale, (
        "lower untranslated.json (python tests/ui/test_untranslated.py):\n" + "\n".join(stale)
    )


if __name__ == "__main__":
    BASELINE.write_text(
        json.dumps(counts(), indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
