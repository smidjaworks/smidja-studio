"""No new English the reader sees bypasses t() (docs/spec/i18n.md). test_i18n reads only the
modules that import t(); this one reads every .tsx for words drawn as they are: text between
tags, words beside a {…} in that text ({count} selected), a string an expression between tags
answers ({isFresh ? "add" : "save"}), and the title, aria-label, placeholder, label, alt and hint
written as a plain string or as a template (label={`on ${sheet} ›`}). In every .ts and .tsx it
reads a `head:` or `section:` written as a string or a template (a picker's or the palette's
heading).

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
# A string or a template in the code: t("…{n}…")'s braces are not JSX's.
_LITERAL = re.compile(r'"(?:[^"\\\n]|\\.)*"|`(?:[^`\\]|\\.)*`')
# Text after a tag or a `}` and before a tag or a `{`, with a brace on at least one side:
# `{count} selected`, `and {n} more`.
_BESIDE = re.compile(r"(?<=[>}])([^<>{}]*[A-Za-z]{2,}[^<>{}]*)(?=[<{])")
# What the code between two braces looks like: a call, an index, a path, a keyword, a type.
_BESIDE_CODE = re.compile(
    r"[()\[\]/_$\"]|^\.|\w\.\w|^[a-z]+[A-Z]\w*$"
    r"|^(?:catch|else|try|finally|satisfies|while|export|type|function|as [A-Z]\w*)\b"
)
# A heading written as a string: `{ head: "everything" }`, or a template: `on ${label}`.
_KEY = re.compile(
    r"(?<![\w\"'.-])(?:head|section):\s*([\"'`])((?:(?!\1).)*?[A-Za-z]{2,}(?:(?!\1).)*?)\1"
)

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
    "fps",  # a unit
}

# Settings sections' ids, written as `section:` in their rows; their names are drawn with tw().
SECTION_IDS = {"features", "keys", "behaviour", "sound", "programs", "appearance", "updates", "llm",
               "window"}  # fmt: skip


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


def _beside(text: str) -> list[str]:
    """The words JSX text holds beside a {…}."""
    text = _LITERAL.sub('""', text)
    found = []
    for match in _BESIDE.finditer(text):
        if text[match.start() - 1] != "}" and text[match.end()] != "{":
            continue  # between two tags: _JSX_TEXT reads it
        words = match.group(1).strip().strip("·").strip()
        if "\n" in words or _CODE.search(words) or _BESIDE_CODE.search(words):
            continue
        if not re.fullmatch(r"[A-Z]\w*", words):
            found.append(words)
    return found


def _headings(text: str) -> list[str]:
    """The `head:` and `section:` written as a string, but for a settings section's id."""
    return [match.group(2) for match in _KEY.finditer(text) if match.group(2) not in SECTION_IDS]


def _jsx_words(text: str) -> list[str]:
    """What a .tsx's markup draws as it is: text, attributes, an expression's strings."""
    between = (match.group(1).strip() for match in _JSX_TEXT.finditer(text))
    found = [
        words
        for words in between
        if not _CODE.search(words) and not re.fullmatch(r"[A-Z]\w*", words)
    ]
    found += [match.group(1) for match in _ATTR.finditer(text)]
    for match in _CHILD.finditer(text):
        found += _drawn_strings(match.group(1))
    return found + _template_words(text) + _beside(text)


def untranslated(text: str, *, is_jsx: bool = True) -> list[str]:
    """The words a module draws without t(): any module's headings, a .tsx's markup."""
    text = _VERBATIM.sub("", _LINE_COMMENT.sub("", _COMMENT.sub("", text)))
    found = _headings(text) + (_jsx_words(text) if is_jsx else [])
    return [words for words in found if words not in NOT_WORDS]


def _read(path: Path) -> list[str]:
    return untranslated(path.read_text(encoding="utf-8"), is_jsx=path.suffix == ".tsx")


def counts() -> dict[str, int]:
    found = {}
    for path in page_modules():
        if path.suffix not in (".ts", ".tsx"):
            continue
        words = _read(path)
        if words:
            found[path.relative_to(STATIC).as_posix()] = len(words)
    return found


def test_no_module_draws_more_english_than_its_count():
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    problems = []
    for name, count in counts().items():
        allowed = baseline.get(name, 0)
        if count > allowed:
            words = _read(STATIC / name)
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
