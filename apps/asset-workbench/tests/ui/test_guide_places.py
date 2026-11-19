"""The page's places in the guide are there (docs/guide/README.md): every `{ page, anchor }` the
page's modules name (a HelpTip's section, the palette's "open the guide") is a page of the built
guide, docs/guide/html/docs/, with a heading of that id; a HelpTip names its section as a literal,
and that section has a help line (docs/guide/html/help.json); and the Czech help lines in
lib/locales/cs/help.js are exactly the guide's, so neither can change without the other. Every
place of the rail (nav.json's `guide`) and every step (app/steps.ts) names the page, and the
section where one tells of it, that a place's "?" and F1 open."""

from __future__ import annotations

import json
import re

from asset_workbench.features.core.routes.guide import guide_root
from asset_workbench.features.core.routes.static import STATIC
from asset_workbench.ui.pagebuild import page_modules
from ui.test_i18n import entries_of, help_lines

# `{ page: "app-generate", anchor: "seed-scope" }` or `{ page: "index" }`, as the modules write a place.
PLACE = re.compile(r'\{\s*page:\s*"([\w-]+)"\s*(?:,\s*anchor:\s*"([\w-]+)"\s*)?\}')
HELP_TIP = re.compile(r"<HelpTip\b")
HELP_TIP_SECTION = re.compile(
    r'<HelpTip\b[^>]*?\bguide=\{\{\s*page:\s*"([\w-]+)"\s*,\s*anchor:\s*"([\w-]+)"\s*\}\}'
)
# Where cs/help.js starts its help lines: below it, exactly the guide's.
HELP_MARK = "// ---- the guide's help lines"


def modules() -> list[tuple[str, str]]:
    return [
        (path.relative_to(STATIC).as_posix(), path.read_text(encoding="utf-8"))
        for path in page_modules()
        if "locales" not in path.parts
    ]


def built_ids(page: str) -> set[str] | None:
    """The heading ids of a built page, or None when the guide has no such page."""
    root = guide_root()
    assert root is not None, "no built guide (docs/guide/html/)"
    built = root / "docs" / f"{page}.html"
    if not built.is_file():
        return None
    return set(re.findall(r'\bid="([^"]+)"', built.read_text(encoding="utf-8")))


def test_every_place_the_page_names_is_a_page_and_heading_of_the_guide():
    problems = []
    places = [(where, *found) for where, text in modules() for found in PLACE.findall(text)]
    assert places, "no { page, anchor } found in the page's modules"
    for where, page, anchor in places:
        ids = built_ids(page)
        if ids is None:
            problems.append(f"{where}: no page {page}.html in the guide")
        elif anchor and anchor not in ids:
            problems.append(f"{where}: {page}.html has no heading #{anchor}")
    assert not problems, "\n".join(problems)


def test_a_help_tip_names_its_section_as_a_literal_with_a_help_line():
    lines = help_lines()
    problems = []
    for where, text in modules():
        named = HELP_TIP_SECTION.findall(text)
        if len(named) != len(HELP_TIP.findall(text)):
            problems.append(f'{where}: a <HelpTip> takes guide={{{{ page: "…", anchor: "…" }}}}')
        problems += [
            f"{where}: {page}#{anchor} has no help line (> help: under its heading)"
            for page, anchor in named
            if f"{page}#{anchor}" not in lines
        ]
    assert not problems, "\n".join(problems)


def test_the_czech_help_lines_are_the_guide_s():
    text = (STATIC / "lib" / "locales" / "cs" / "help.js").read_text(encoding="utf-8")
    assert HELP_MARK in text, f"cs/help.js lacks its mark: {HELP_MARK}"
    czech = set(entries_of(text.split(HELP_MARK, 1)[1]))
    english = set(help_lines().values())
    assert not english - czech, "cs/help.js lacks:\n" + "\n".join(sorted(english - czech))
    assert not czech - english, (
        "cs/help.js has, below its mark, what the guide no longer says:\n"
        + ("\n".join(sorted(czech - english)))
    )


def test_every_place_of_the_rail_names_its_page_of_the_guide():
    # A place's "?" and F1 open the guide at the page nav.json names for it (canvas 2026-11-17,
    # T2). A step's section is a `{ page, anchor }` in app/steps.ts, held by the first test.
    problems = []
    for item in json.loads((STATIC / "lib" / "nav.json").read_text(encoding="utf-8")):
        guide = item.get("guide")
        if not isinstance(guide, dict) or "page" not in guide or set(guide) - {"page", "anchor"}:
            problems.append(f'{item["id"]}: no "guide": {{"page": …, "anchor"?: …}}')
            continue
        ids = built_ids(guide["page"])
        if ids is None:
            problems.append(f"{item['id']}: no page {guide['page']}.html in the guide")
        elif guide.get("anchor") and guide["anchor"] not in ids:
            problems.append(f"{item['id']}: {guide['page']}.html has no heading #{guide['anchor']}")
    assert not problems, "\n".join(problems)


def test_every_step_names_its_section_of_the_guide():
    steps = (STATIC / "app" / "steps.ts").read_text(encoding="utf-8")
    listed = steps.split("export const STEPS", 1)[1].split("];", 1)[0]
    named = re.findall(r'\{ id: "(\w+)",', listed)
    guided = re.findall(r'\{ id: "(\w+)",[^\n]*\bguide: \{ page: "[\w-]+"', listed)
    assert named and guided == named, "every step of STEPS names its guide: { page, anchor? }"


def test_every_place_a_step_of_the_guide_opens_is_a_place_of_the_rail():
    """A step's "open <place> →" (docs/guide/build.py's place_button) names a nav.json place or
    settings: lib/guide_link.ts's takeTo does nothing for any other."""
    root = guide_root()
    assert root is not None, "no built guide (docs/guide/html/)"
    built = (root / "docs" / "guide.html").read_text(encoding="utf-8")
    asked = set(re.findall(r'data-place="([^"]+)"', built))
    assert asked, "no step of the guide names a place"
    nav = json.loads((STATIC / "lib" / "nav.json").read_text(encoding="utf-8"))
    known = {"settings"} | set(re.findall(r'"id":\s*"([\w-]+)"', json.dumps(nav)))
    assert asked <= known, (
        f"the guide's steps open places the rail has not: {sorted(asked - known)}"
    )
