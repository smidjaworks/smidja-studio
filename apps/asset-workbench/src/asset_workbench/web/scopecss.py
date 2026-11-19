"""Scope a stylesheet to one subtree, so its generic class names stay inside it.

sprite-workbench's stylesheet styles `.card`, `.btn`, `.tab`, `.count` and so on
globally; so does this app's, differently. The build pages are sprite-workbench's
own, so rather than rename 87 selectors in either, its stylesheet is served with
every rule prefixed by a wrapper class the build pages are mounted inside.

This is a small parser for the plain CSS that stylesheet is (no nesting, no
preprocessor). It prefixes ordinary rules, recurses into ``@media`` and
``@supports``, copies ``@keyframes``, ``@font-face`` and ``@import`` as they
are, keeps the ``:root`` token blocks global but wraps them in ``:where()`` so
they weigh nothing (this stylesheet loads after the host's, and the host's
tokens must win; tokens only this sheet defines still apply), and drops rules
for ``html`` and ``body``, which would restyle the host page.

The host also draws its own pieces inside the wrapper (its dialogs and viewers,
a toolbar or menu handed to a stage). Those are islands the stylesheet must not
reach: every scoped rule skips anything inside an `ISLANDS` element, through a
``:where(:not(...))`` that adds no weight, so the stage's own `.badge` or `.hint`
no longer restyles the host's. The other way round, a stage page the host mounts
inside one of its dialogs sits in a wrapper of its own there, and what is inside
that wrapper is the stage's again (`_MOUNTED`).
"""

from __future__ import annotations

import re

_NESTING_AT_RULES = ("@media", "@supports", "@container", "@layer")
_ROOT_WITH_TAIL = re.compile(r"^(:root(?:\[[^\]]*\])*)\s+(.+)$", re.S)

# The host's own pieces inside the wrapper: its dialogs, its viewers, and `.host-ui`, the
# box the host puts round a toolbar or menu it hands a stage.
ISLANDS = (".dialog-scrim", ".lbx-scrim", ".host-ui")
# A stage page the host mounts inside one of its own dialogs (assets' "pick frames…" holds the
# pick page): a wrapper of its own in there, whose insides are the stage's again.
_MOUNTED = ":is(.dialog-scrim, .lbx-scrim) .build-scope :not(.host-ui, .host-ui *)"
_SPARE = (
    ":where(:not("
    + ", ".join(part for island in ISLANDS for part in (island, island + " *"))
    + "), "
    + _MOUNTED
    + ")"
)


def scope(css: str, wrapper: str = ".build-scope") -> str:
    """`css` with every rule's selectors confined under `wrapper`."""
    return "".join(_rules(_strip_comments(css), wrapper)).strip() + "\n"


def _strip_comments(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def _rules(css: str, wrapper: str):
    position = 0
    while True:
        start = _skip_space(css, position)
        if start >= len(css):
            return
        stop = _find_any(css, start, "{;")
        if stop < 0:
            return
        if css[stop] == ";":  # @import, @charset
            yield css[start : stop + 1] + "\n"
            position = stop + 1
            continue
        prelude = css[start:stop].strip()
        end = _matching_brace(css, stop)
        body = css[stop + 1 : end]
        position = end + 1
        if prelude.startswith("@"):
            if prelude.lower().startswith(_NESTING_AT_RULES):
                inner = "".join(_rules(body, wrapper))
                yield f"{prelude} {{\n{inner}}}\n"
            else:  # @keyframes, @font-face, @page: nothing to prefix
                yield f"{prelude} {{{body}}}\n"
            continue
        selectors = [s for s in (_scoped(s, wrapper) for s in _split(prelude)) if s]
        if selectors:
            yield f"{', '.join(selectors)} {{{body}}}\n"


def _scoped(selector: str, wrapper: str) -> str | None:
    selector = selector.strip()
    if not selector:
        return None
    if selector.startswith(":root"):
        tail = _ROOT_WITH_TAIL.match(selector)
        # Tokens stay global but yield to the host's; a theme-qualified rule
        # keeps its theme and gains the wrapper.
        return (
            f"{tail.group(1)} {wrapper} {_spared(tail.group(2))}" if tail else f":where({selector})"
        )
    if re.match(r"^(html|body)(?![\w-])", selector):
        # Rules for the page itself: dropped, the host owns them. A descendant
        # of body is just that descendant.
        rest = re.sub(r"^(html|body)(\[[^\]]*\])*\s*", "", selector)
        return f"{wrapper} {_spared(rest)}" if rest else None
    return f"{wrapper} {_spared(selector)}"


def _spared(selector: str) -> str:
    """`selector` that no longer matches inside the host's islands (before any pseudo-element)."""
    cut = selector.find("::")
    return selector + _SPARE if cut < 0 else selector[:cut] + _SPARE + selector[cut:]


def _split(prelude: str) -> list[str]:
    """Split a selector list on the commas that are not inside () or []."""
    parts, depth, current = [], 0, []
    for char in prelude:
        if char in "([":
            depth += 1
        elif char in ")]":
            depth -= 1
        if char == "," and depth == 0:
            parts.append("".join(current))
            current = []
        else:
            current.append(char)
    parts.append("".join(current))
    return parts


def _skip_space(css: str, position: int) -> int:
    while position < len(css) and css[position].isspace():
        position += 1
    return position


def _find_any(css: str, position: int, chars: str) -> int:
    quote = None
    while position < len(css):
        char = css[position]
        if quote:
            if char == quote and css[position - 1] != "\\":
                quote = None
        elif char in "\"'":
            quote = char
        elif char in chars:
            return position
        position += 1
    return -1


def _matching_brace(css: str, opening: int) -> int:
    depth, quote, position = 0, None, opening
    while position < len(css):
        char = css[position]
        if quote:
            if char == quote and css[position - 1] != "\\":
                quote = None
        elif char in "\"'":
            quote = char
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return position
        position += 1
    return len(css)
