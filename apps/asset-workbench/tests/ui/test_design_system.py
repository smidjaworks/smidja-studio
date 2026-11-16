"""The design system's documents keep up with the stylesheets (docs/design/README.md, Where the truth lives).
tokens.json is regenerated when a token moves, colour.md names every token, and typography.md lists
every font size, so a new one is argued for there before it lands."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

from asset_workbench.features.core.routes.static import STATIC

REPO = Path(__file__).resolve().parents[4]
DESIGN = REPO / "docs" / "design"
SHEETS = {"app": STATIC / "style.css", "build": STATIC / "build.css"}


def _css(name: str) -> str:
    return SHEETS[name].read_text(encoding="utf-8")


def test_tokens_json_is_up_to_date():
    done = subprocess.run(
        [sys.executable, "-I", str(REPO / "scripts" / "design-tokens.py"), "--check"],
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stderr


def test_colour_names_every_token():
    named = set(
        re.findall(
            r"`(--[\w-]+)`", (DESIGN / "foundations" / "colour.md").read_text(encoding="utf-8")
        )
    )
    defined = set()
    for name in SHEETS:
        for block in re.findall(r":root[^{]*\{([^}]*)\}", _css(name)):
            defined |= set(re.findall(r"(--[\w-]+)\s*:", block))
    # --id-0 … --id-5 are named as a run.
    missing = sorted(t for t in defined - named if not re.fullmatch(r"--id-\d", t))
    assert missing == []


def test_the_reference_page_draws_every_colour():
    tokens = json.loads((DESIGN / "tokens.json").read_text(encoding="utf-8"))["shared"]["dusk"]
    colours = {name for name, value in tokens.items() if value.startswith(("#", "rgb"))}
    page = (
        (DESIGN / "reference.html")
        .read_text(encoding="utf-8")
        .split("const TOKENS = [", 1)[1]
        .split("];", 1)[0]
    )
    assert sorted(colours - set(re.findall(r'"(--[\w-]+)"', page))) == []


def test_typography_lists_every_font_size():
    listed = set(
        re.findall(
            r"^\| (\d+(?:\.\d+)?px)\s",
            (DESIGN / "foundations" / "typography.md").read_text(encoding="utf-8"),
            re.M,
        )
    )
    used = {
        size
        for name in SHEETS
        for size in re.findall(r"font-size:\s*(\d+(?:\.\d+)?px)", _css(name))
    }
    used |= {
        size
        for name in SHEETS
        for size in re.findall(r"\bfont:\s*(?:\d+\s+)?(\d+(?:\.\d+)?px)", _css(name))
    }
    assert sorted(used - listed, key=lambda s: float(s[:-2])) == []


# The odd spacings drift.md counts (Spacing): a 1px hairline, the 2px grid and 18 are the scale.
ODD_SPACING = {"3", "5", "7", "9", "11", "13", "15", "17", "19", "21", "22", "23", "25", "26", "27"}


def _odd_spacings(css: str) -> dict[str, int]:
    body = re.sub(r":root[^{]*\{[^}]*\}", "", css)
    found: dict[str, int] = {}
    for value in re.findall(
        r"\b(?:gap|row-gap|column-gap|padding[\w-]*|margin[\w-]*)\s*:\s*([^;}]+)", body
    ):
        for n in re.findall(r"(?<![\d.])(\d+)px", value):
            if n in ODD_SPACING:
                found[n] = found.get(n, 0) + 1
    return found


def test_odd_spacings_do_not_grow():
    """drift.md's spacing table is a ceiling: a count may fall (lower it there), never rise."""
    drift = (DESIGN / "drift.md").read_text(encoding="utf-8").split("## Spacing", 1)[1]
    drift = drift.split("\n## ", 1)[0]
    counted = {
        (sheet, size): int(n)
        for size, cell in re.findall(r"^\| (\d+)px\s*\| ([^|]+)\|", drift, re.M)
        for sheet, n in re.findall(r"(aw|bw) (\d+)", cell)
    }
    grown = []
    for name, sheet in (("app", "aw"), ("build", "bw")):
        for size, n in sorted(_odd_spacings(_css(name)).items(), key=lambda kv: int(kv[0])):
            if n > counted.get((sheet, size), 0):
                grown.append(
                    f"{sheet} {size}px: {n}, drift.md says {counted.get((sheet, size), 0)}"
                )
    assert grown == []


# A dialog's box takes one of Dialog's three sizes, and `wide` (docs/design/patterns.md, A dialog).
# The few that set a width or a height of their own, each with why; the list only shrinks.
DIALOG_OWN_SIZES = {
    "confirm-dialog": "a question (ConfirmDialog, RemoveDialog): narrower than small",
    "cmdk": "the ctrl+K palette: a search field over a list, near the top of the window",
    "pipe-dialog": "the pipeline chooser: one field and a list under it",
    "bd-make-dialog": "the board's make dialogs: one field and a list under it",
    "bd-export": "the board's export: the make dialogs' width",
    "bd-cast-dialog": "the board's character dialog: three character tiles to a row, no taller",
    "import-dialog": "import into assets: the make dialogs' width",
    "review-shell": "the review takes the whole window, as a place does",
    "cmp-shell": "compare takes the whole window, as a place does",
}
_SIZES = {"small", "medium", "large", "wide"}
_SIZING = re.compile(r"(?:^|;)\s*(?:min-|max-)?(?:width|height)\s*:")


def _tag_at(source: str, start: int) -> str:
    """The opening tag that starts at `start`, to the `>` that closes it (not one inside braces)."""
    depth = 0
    for at in range(start, len(source)):
        char = source[at]
        depth += (char == "{") - (char == "}")
        if char == ">" and depth == 0 and source[at - 1] != "=":
            return source[start:at]
    return source[start:]


def _dialog_classes() -> set[str]:
    """Every class a page module puts on a `Dialog`'s box through `className`."""
    classes: set[str] = set()
    for module in STATIC.rglob("*.tsx"):
        if "vendor" in module.parts:
            continue
        source = module.read_text(encoding="utf-8")
        for match in re.finditer(r"<Dialog\b", source):
            named = re.search(
                r'\bclassName=(?:"([^"]*)"|\{([^}]*)\})', _tag_at(source, match.start())
            )
            if not named:
                continue
            words = named.group(1) or " ".join(re.findall(r'"([^"]*)"', named.group(2) or ""))
            classes |= set(words.split())
    return classes


def _box_rules(css: str, boxes: set[str]):
    """Each rule that styles a dialog's box: (selector, the box's classes, its declarations)."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        for selector in selectors.split(","):
            compounds = re.split(r"\s*[>+~]\s*|\s+", selector.strip())
            subject = set(re.findall(r"\.([\w-]+)", compounds[-1].split(":")[0]))
            if "dialog" in subject or subject & boxes:
                yield selector.strip(), subject, body


def test_no_dialog_sets_its_own_size():
    """A new dialog picks a size (and `wide`); it does not write a width or a height for its box."""
    boxes = _dialog_classes()
    assert {"confirm-dialog", "picker", "settings"} <= boxes, "the Dialog tags were not read"
    own = []
    for name in SHEETS:
        for selector, subject, body in _box_rules(_css(name), boxes):
            if not _SIZING.search(body):
                continue
            named = subject - {"dialog"}
            if named <= _SIZES or named & set(DIALOG_OWN_SIZES):
                continue
            own.append(f"{name}: {selector}")
    assert own == []


def test_every_listed_dialog_size_is_still_there():
    boxes = _dialog_classes()
    assert sorted(set(DIALOG_OWN_SIZES) - boxes) == []
