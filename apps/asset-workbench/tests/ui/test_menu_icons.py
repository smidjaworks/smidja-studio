"""A menu's rows all carry an icon or none does, and a dialog's footer buttons carry none
(docs/design/patterns.md, Menus and Dialogs).

Read from the source: within one top-level declaration of a page module, the object literals
that are menu rows (an `id` and a `label` of their own) either all have an `icon` or none has.
A tick row (`check: true`) is left out: its box stands where an icon would. So is a row whose
icon is a swatch of its own colour (`dot(...)`), which is the row's value, not a picture of
the action. What this cannot see is a menu put together from two declarations (a place's rows
after the make list): the board takes the make list's icons off for that reason
(panels/board/board_menus.ts `becomes`), and a new mix of that kind is for the reviewer."""

from __future__ import annotations

import re

from asset_workbench.features.core.routes.static import STATIC
from asset_workbench.ui.pagebuild import page_modules

# file -> why its declarations may hold rows of both kinds
MIXED_ON_PURPOSE = {
    # one registry holds what can be added (drawn with icons in the + add list) and each kind's
    # own menu lines (text, as the board's right-click menus are)
    "panels/board/kinds.tsx",
    # the assets' right-click menu: only an action that is an icon on the page wears it, the rest
    # keep its room (assets menu canvas 2026-12-16, 1B)
    "stages/assets/asset_menu.tsx",
}

_TOP = re.compile(r"^(?:export\s+)?(?:async\s+)?(?:function|const|let|class)\b", re.M)
_OWN_KEY = r"(?:^|[,{]\s*)%s\s*%s"
_COMMENT = re.compile(r"^\s*//.*$", re.M)


def _chunks(text: str) -> list[str]:
    starts = [m.start() for m in _TOP.finditer(text)] or [0]
    return [text[a:b] for a, b in zip(starts, [*starts[1:], len(text)], strict=True)]


def _objects(text: str) -> list[str]:
    """Every brace-balanced `{...}` in `text`, nested ones too."""
    found, stack = [], []
    for at, char in enumerate(text):
        if char == "{":
            stack.append(at)
        elif char == "}" and stack:
            found.append(text[stack.pop() : at + 1])
    return found


def _own(body: str) -> str:
    """An object literal's own level: what is nested in braces, brackets or parentheses cut out."""
    out, depth = [], 0
    for char in body[1:-1]:
        if char in "{[(":
            depth += 1
        elif char in "}])":
            depth -= 1
        elif depth == 0:
            out.append(char)
    return "{" + "".join(out) + "}"


def _has(own: str, key: str, written: str = ":") -> bool:
    """Whether the literal has `key` itself; `written` is what may follow it (a row's id and
    label are written out, `id: ...`, so a destructuring `{ id, label }` is no row)."""
    return re.search(_OWN_KEY % (key, written), own) is not None


def rows_of(chunk: str) -> list[tuple[str, bool]]:
    """The menu rows of a declaration: (its label's source, whether it has an icon)."""
    rows = []
    for body in _objects(chunk):
        own = _own(body)
        if not (_has(own, "id") and _has(own, "label")):
            continue
        if re.search(r"check\s*:\s*true", own) or re.search(r"icon:\s*dot\(", body):
            continue
        label = re.search(r"label\s*:?\s*([^,}]*)", body)
        rows.append(((label.group(1) if label else body)[:60].strip(), _has(own, "icon", "[:,}]")))
    return rows


def test_a_menus_rows_all_have_an_icon_or_none_has():
    mixed = []
    for path in page_modules():
        module = path.relative_to(STATIC).as_posix()
        if module in MIXED_ON_PURPOSE or path.suffix not in {".ts", ".tsx"}:
            continue
        for chunk in _chunks(_COMMENT.sub("", path.read_text(encoding="utf-8"))):
            rows = rows_of(chunk)
            bare = [label for label, has_icon in rows if not has_icon]
            if bare and len(bare) < len(rows):
                mixed.append(f"{module}: without an icon among rows that have one: {bare}")
    assert not mixed, "\n".join(mixed)


def test_the_rule_reads_rows_as_meant():
    both = 'const a = [{ id: "x", label: t("x"), icon: <IconX /> }, { id: "y", label: t("y") }];'
    assert [has for _, has in rows_of(both)] == [True, False]
    ticks = 'const a = [{ id: "x", label: "x", check: true }, { id: "y", label: "y", icon }];'
    assert [has for _, has in rows_of(ticks)] == [True]
    nested = 'const a = [{ id: "x", label: t("{n}", { icon: 1 }), run: () => go({ id: 1 }) }];'
    assert [has for _, has in rows_of(nested)] == [False]


def test_a_dialogs_footer_buttons_carry_no_icon():
    found = []
    for path in page_modules():
        module = path.relative_to(STATIC).as_posix()
        if path.suffix != ".tsx":
            continue
        text = path.read_text(encoding="utf-8")
        for footer in re.finditer(r'class="dialog-footer[^"]*"', text):
            block = text[footer.end() : footer.end() + 2500]
            block = block[: block.find("</Dialog>")] if "</Dialog>" in block else block
            for button in re.finditer(r"<button\b.*?</button>", block, re.S):
                if re.search(r"<Icon[A-Z]", button.group(0)) and "icon-btn" not in button.group(0):
                    line = text.count("\n", 0, footer.start()) + 1
                    found.append(f"{module}:{line}")
    assert not found, "a footer button with an icon: " + ", ".join(sorted(set(found)))
