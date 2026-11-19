"""Scoping the build pages' stylesheet (build.css) to them."""

from __future__ import annotations

import re

from asset_workbench.features.frames.routes.build_ui import BUILD_CSS
from asset_workbench.web.scopecss import _SPARE, scope

SAMPLE = """
/* a comment { with a brace */
:root { --a: 1; }
:root[data-theme="light"] { --a: 2; }
:root[data-theme="light"] .x { color: red; }
html, body { margin: 0; }
body .y { z: 1; }
* { box-sizing: border-box; }
.a, .b:hover { c: 1; }
.c > .d, .e[data-x="a,b"] { c: 2; }
.g:not(.h, .i) { c: 3; }
@media (max-width: 600px) { .f { c: 4; } }
@keyframes spin { from { a: 1; } to { a: 2; } }
@font-face { font-family: x; src: url("data:font/woff2;base64,AAAA"); }
.k::after { content: "}"; }
"""


def scoped(css: str = SAMPLE) -> str:
    """The scoped sheet without the islands clause, which a test of its own covers."""
    return scope(css).replace(_SPARE, "")


def test_ordinary_rules_gain_the_wrapper_and_tokens_stay_global_but_weigh_nothing():
    out = scoped()

    assert ":where(:root) {" in out and ':where(:root[data-theme="light"]) {' in out
    assert ':root[data-theme="light"] .build-scope .x {' in out
    assert ".build-scope .a, .build-scope .b:hover {" in out
    assert '.build-scope .c > .d, .build-scope .e[data-x="a,b"] {' in out
    assert ".build-scope .g:not(.h, .i) {" in out
    assert ".build-scope * {" in out


def test_rules_for_the_page_itself_are_dropped_but_descendants_of_body_are_kept():
    out = scoped()

    assert "margin: 0" not in out
    assert ".build-scope .y {" in out


def test_at_rules_are_handled_each_its_own_way():
    out = scoped()

    assert "@media (max-width: 600px) {\n.build-scope .f { c: 4; }\n}" in out
    assert "@keyframes spin { from { a: 1; } to { a: 2; } }" in out
    assert "@font-face { font-family: x;" in out


def test_a_brace_inside_a_string_does_not_end_the_rule():
    out = scoped()

    assert '.build-scope .k::after { content: "}"; }' in out


def test_every_rule_spares_the_hosts_islands_without_weight():
    out = scope(SAMPLE)

    assert _SPARE == (
        ":where(:not(.dialog-scrim, .dialog-scrim *, .lbx-scrim, .lbx-scrim *,"
        " .host-ui, .host-ui *),"
        " :is(.dialog-scrim, .lbx-scrim) .build-scope :not(.host-ui, .host-ui *))"
    )
    assert f".build-scope .a{_SPARE}, .build-scope .b:hover{_SPARE} {{" in out
    assert f':root[data-theme="light"] .build-scope .x{_SPARE} {{' in out
    # before a pseudo-element, which must stay last
    assert f".build-scope .k{_SPARE}::after {{" in out
    assert ":where(:root) {" in out


def test_comments_are_gone():
    assert "comment" not in scope(SAMPLE)


def test_every_rule_of_the_real_build_stylesheet_is_scoped():
    out = scope(BUILD_CSS.read_text(encoding="utf-8"))

    # Every rule line starts with the wrapper, a token block, an at-rule or a
    # keyframe step; nothing else may begin a line, or it would be unscoped.
    loose = [
        line
        for line in out.splitlines()
        if re.match(r"^[.#\[*a-zA-Z]", line)
        and not line.startswith((".build-scope", "from", "to"))
        and not re.match(r"^\d+%", line)
    ]
    assert loose == []
    assert out.count(".build-scope ") > 100
    # (a rule *for* the page, not a class that merely ends in "body")
    assert not re.search(r"(?m)^(html|body)\b", out)
