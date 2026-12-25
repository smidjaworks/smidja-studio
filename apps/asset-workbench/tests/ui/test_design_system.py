"""The design system's documents keep up with the stylesheets (docs/design/README.md, Where the truth lives).
tokens.json is regenerated when a token moves, colour.md names every token, and typography.md lists
every font size, so a new one is argued for there before it lands."""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path
from types import ModuleType

from asset_workbench.features.core.routes.static import STATIC

REPO = Path(__file__).resolve().parents[4]
DESIGN = REPO / "docs" / "design"
SHEETS = {"app": STATIC / "style.css", "build": STATIC / "build.css"}


def _css(name: str) -> str:
    return SHEETS[name].read_text(encoding="utf-8")


def test_every_rule_opens_and_closes():
    """A stray `}` or half a deleted rule makes the browser drop the rule after it, and nothing says so."""
    for name in SHEETS:
        css = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group().count("\n"), _css(name), flags=re.S)
        depth = 0
        for number, line in enumerate(css.split("\n"), 1):
            for char in line:
                depth += (char == "{") - (char == "}")
                assert depth >= 0, f"{SHEETS[name].name}:{number} closes a rule nothing opened"
        assert depth == 0, f"{SHEETS[name].name} ends inside a rule"


def test_tokens_json_is_up_to_date():
    done = subprocess.run(
        [sys.executable, "-I", str(REPO / "scripts" / "design-tokens.py"), "--check"],
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stderr


def _artifact_script() -> ModuleType:
    path = REPO / "scripts" / "design-system-artifact.py"
    spec = importlib.util.spec_from_file_location("design_system_artifact", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_design_system_artifact_defines_every_token_its_stylesheet_reads():
    """Written with no --previous, as a first sync is: nothing may hang on what was there before."""
    script = _artifact_script()
    skipped: list[str] = []
    made = script.tokens_json({}, "main", skipped)
    listed = {t["name"]: t for family in script.LISTED for t in made[family]["tokens"]}
    named = {*listed, *(f"font-{face}" for face in made["type"]["families"])}

    tokens = json.loads((DESIGN / "tokens.json").read_text(encoding="utf-8"))
    ours = {name[2:] for part in ("shared", "stage") for name in tokens[part]["dusk"]}
    assert ours - named == set(skipped) == {"checker-ground", "checker-panel"}  # gradients
    assert "radius-md" in set(re.findall(r"var\(--([\w-]+)\)", script.bundle_css())) & named
    assert [name for name, token in listed.items() if not token["usage"]] == []
    colours = [token["value"] for token in made["color"]["tokens"]]
    assert not [value for value in colours if any(v.endswith("px") for v in value.values())]


def test_what_the_artifact_has_and_no_stylesheet_holds_is_carried_over():
    script = _artifact_script()
    kept = {"name": "size-rail", "value": "56px", "usage": "The places rail."}
    old = {"name": "control-md", "value": "1px", "usage": "My words."}
    before = {
        "size": {"tokens": [kept, old]},
        "spacing": {"tokens": [{"name": "space-4", "value": "16px"}]},
        "type": {"groups": ["the styles"], "families": {"title": "Serif"}},
    }
    made = script.tokens_json(before, "main", [])
    sizes = {token["name"]: token for token in made["size"]["tokens"]}
    assert sizes["size-rail"] == kept
    assert sizes["control-md"] == {"name": "control-md", "value": "34px", "usage": "My words."}
    assert made["spacing"] == before["spacing"] and made["type"]["groups"] == ["the styles"]
    assert set(made["type"]["families"]) == {"title", "ui", "mono"}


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


# A dialog's box takes one of Dialog's sizes, and `wide` (docs/design/patterns.md, A dialog).
# The few that set a width or a height of their own, each with why; the list only shrinks.
DIALOG_OWN_SIZES = {
    "cmdk": "the ctrl+K palette: a search field over a list, near the top of the window",
    "review-shell": "the review takes the whole window, as a place does",
    "cmp-shell": "compare takes the whole window, as a place does",
}
_SIZES = {"question", "rows", "chooser", "tool", "page", "wide"}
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


# A dialog's foot is words (docs/design/patterns.md, A dialog): a quiet extra, then `.grow`, then
# cancel or close as `.btn.text`, the yes last. A tick, a choice or a field is the body's. The
# feet that still hold one, by "module:Function", each with why; the list only shrinks.
FOOT_CONTROLS_KEPT = {
    "stages/prompts/describe_dialog.tsx:AnswerFoot": "the style name, typed where save style as… "
    "was pressed",
}
_FOOT_CONTROL = re.compile(r"<(Check|Switch|SelectBox|Select|Combo|TextField|TextArea)\b")
_FOOT_FUNCTION = re.compile(r"^(?:export\s+)?function\s+([A-Z]\w*)\b", re.M)
_TOP_LEVEL = re.compile(r"^(?:export\s+)?(?:async\s+)?(?:function|const|let|class|type)\b", re.M)
_CANCEL = re.compile(r'\s*\{[^}<]*?\bt\("(?:cancel|close)"\)')


def _div_at(source: str, start: int) -> str:
    """The `<div` that starts at `start`, to the `</div>` that closes it."""
    depth = 0
    for match in re.finditer(r"<div\b|</div>", source[start:]):
        depth += 1 if match.group(0) == "<div" else -1
        if depth == 0:
            return source[start : start + match.end()]
    return source[start:]


def _functions(source: str) -> dict[str, str]:
    """Each top-level component of a module, by name: its source to the next declaration."""
    starts = [m.start() for m in _TOP_LEVEL.finditer(source)] + [len(source)]
    return {
        match.group(1): source[match.start() : next(s for s in starts if s > match.start())]
        for match in _FOOT_FUNCTION.finditer(source)
    }


def _feet() -> list[tuple[str, str]]:
    """Every dialog foot of the page, ("module:line" or "module:Function", its source): each
    `.dialog-footer` written out, each of the module's own components drawn in one, and each
    named *Foot in or for a module that draws one (change view's steps hand theirs to the shell
    as `foot`)."""
    sources = {
        module.relative_to(STATIC).as_posix(): module.read_text(encoding="utf-8")
        for module in STATIC.rglob("*.tsx")
        if "vendor" not in module.parts
    }
    drawing = [source for source in sources.values() if "dialog-footer" in source]
    feet = []
    for module, source in sources.items():
        named: set[str] = set()
        for match in re.finditer(r'<div class="dialog-footer', source):
            block = _div_at(source, match.start())
            feet.append((f"{module}:{source.count(chr(10), 0, match.start()) + 1}", block))
            named |= set(re.findall(r"<([A-Z]\w*)\b", block))
        for name, body in _functions(source).items():
            is_foot = name.endswith(("Foot", "Footer")) and any(name in s for s in drawing)
            if name in named or is_foot:
                feet.append((f"{module}:{name}", body))
    return feet


def foot_faults(block: str) -> list[str]:
    """What a foot holds that it should not: a form control, a cancel or close that is tonal."""
    faults = [f"a {control} in the foot" for control in _FOOT_CONTROL.findall(block)]
    for button in re.finditer(r"<button\b", block):
        tag = _tag_at(block, button.start())
        if re.search(r"\btonal\b", tag) and _CANCEL.match(block, button.start() + len(tag) + 1):
            faults.append("a tonal cancel or close")
    return faults


def test_a_dialogs_foot_holds_no_field_and_no_tonal_cancel():
    found = []
    for where, block in _feet():
        if where in FOOT_CONTROLS_KEPT:
            continue
        found += [f"{where}: {fault}" for fault in foot_faults(block)]
    assert found == []


# Every dialog's foot is DialogFoot (ui/dialog_foot.tsx; "Dialogs, one set", approved 2026-12-19).
# The modules that still write a `.dialog-footer` by hand, each with why (docs/design/drift.md); the
# list only shrinks.
HAND_FEET_KEPT = {
    "ui/dialog_foot.tsx": "DialogFoot itself",
    "stages/build/moves.tsx": "make moves' step feet (moves_*.tsx) hand the shell markup",
    "stages/prompts/describe_dialog.tsx": "AnswerFoot holds the style name's field and two tonal ways",
}


def _hand_feet() -> set[str]:
    return {
        module.relative_to(STATIC).as_posix()
        for module in STATIC.rglob("*.tsx")
        if "vendor" not in module.parts
        and 'class="dialog-footer' in module.read_text(encoding="utf-8")
    }


def test_every_dialog_foot_is_dialog_foot():
    assert sorted(_hand_feet() - set(HAND_FEET_KEPT)) == []


def test_every_kept_hand_foot_is_still_there():
    assert sorted(set(HAND_FEET_KEPT) - _hand_feet()) == []


# A footer's buttons are words: no icon, except a direction arrow that is part of the words
# (docs/design/patterns.md, A dialog). Every foot, a kept one too.
_FOOT_ICON = re.compile(r"<(Icon(?!Arrow)\w+)\b")


def test_a_dialogs_foot_holds_no_icon():
    found = [f"{where}: {icon}" for where, block in _feet() for icon in _FOOT_ICON.findall(block)]
    assert found == []


def test_the_foot_icon_rule_reads_as_meant():
    assert _FOOT_ICON.findall(
        '<button class="btn tonal"><IconCheck size="sm" /> save</button>'
    ) == ["IconCheck"]
    assert _FOOT_ICON.findall('<button class="btn text"><IconArrowLeft size="sm" /></button>') == []


def test_every_kept_foot_control_is_still_there():
    feet = dict(_feet())
    gone = [where for where in FOOT_CONTROLS_KEPT if not foot_faults(feet.get(where, ""))]
    assert gone == []


def test_the_foot_rule_reads_feet_as_meant():
    tonal = '<button class="btn tonal small" onClick={() => go()}>{t("close")}</button>'
    assert foot_faults(tonal) == ["a tonal cancel or close"]
    either = '<button class="btn tonal" onClick={x}>{busy ? t("close") : t("cancel")}</button>'
    assert foot_faults(either) == ["a tonal cancel or close"]
    fine = '<button class="btn text" onClick={x}>{t("cancel")}</button><button class="btn tonal">{t("stay")}</button>'
    assert foot_faults(fine) == []
    assert foot_faults('<Check label={t("also")} /><SelectBox value={v} />') == [
        "a Check in the foot",
        "a SelectBox in the foot",
    ]


STILL = re.compile(r"@media \(prefers-reduced-motion: reduce\) \{((?:[^{}]*\{[^{}]*\})*)\s*\}")
RULE = re.compile(r"([^{};]+)\{([^{}]*)\}")


def _animated(css: str) -> dict[str, int]:
    """Each selector set in motion outside reduced motion, and where the last such rule stands."""
    moving: dict[str, int] = {}
    for rule in RULE.finditer(STILL.sub(lambda m: " " * len(m.group()), css)):
        if re.search(r"\banimation:(?!\s*none)", rule.group(2)):
            for selector in rule.group(1).split(","):
                moving[" ".join(selector.split())] = rule.start()
    return moving


def _stilled(css: str) -> dict[str, int]:
    """Each selector reduced motion stops, and where the last such rule stands."""
    stopped: dict[str, int] = {}
    for block in STILL.finditer(css):
        for rule in RULE.finditer(block.group(1)):
            if re.search(r"\banimation:\s*none", rule.group(2)):
                for selector in rule.group(1).split(","):
                    stopped[" ".join(selector.split())] = block.start()
    return stopped


def test_reduced_motion_stops_what_it_names_and_every_bar_that_rises():
    """A rule of the same selector later in the sheet sets the motion going again."""
    for name in SHEETS:
        css = re.sub(r"/\*.*?\*/", lambda m: " " * len(m.group()), _css(name), flags=re.S)
        moving, stopped = _animated(css), _stilled(css)
        assert stopped, name
        undone = [s for s, at in stopped.items() if moving.get(s, -1) > at]
        assert undone == [], f"{SHEETS[name].name}: put the stop after the rule that moves it"
    css = _css("app")
    rising = [r.group(1) for r in RULE.finditer(css) if "animation: bulk-rise" in r.group(2)]
    names = {" ".join(s.split()) for group in rising for s in group.split(",")}
    assert names and names <= set(_stilled(css))


def _luminance(colour: str) -> float:
    parts = [int(colour[at : at + 2], 16) / 255 for at in (1, 3, 5)]
    linear = [p / 12.92 if p <= 0.04045 else ((p + 0.055) / 1.055) ** 2.4 for p in parts]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast(one: str, other: str) -> float:
    light, dark = sorted((_luminance(one), _luminance(other)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def test_quiet_text_and_orange_text_can_be_read_on_a_panel():
    """interaction.md, Accessibility floor: 4.5:1 for small text on a panel, in every theme."""
    themes = json.loads((DESIGN / "tokens.json").read_text(encoding="utf-8"))["shared"]
    for theme, tokens in themes.items():
        for name in ("--text-secondary", "--text-tertiary", "--accent-brand-ink"):
            reached = _contrast(tokens[name], tokens["--bg-panel"])
            assert reached >= 4.5, f"{name} reaches {reached:.2f}:1 on a panel in {theme}"


def test_orange_text_takes_its_own_token():
    """The fill's orange cannot be read as text in light; only a star over a picture keeps it."""
    for name in SHEETS:
        found = [
            line
            for line in _css(name).splitlines()
            if re.search(r"(?<![\w-])color:\s*var\(--accent-brand\)", line)
        ]
        assert [line for line in found if ".ptile-star" not in line] == []


def test_the_catalogues_tables_are_not_padded():
    """One long cell would realign its whole table, and a diff of one row would show hundreds."""
    for path in (REPO / "docs" / "spec" / "component-catalog.md", DESIGN / "components.md"):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            words = re.sub(r"`[^`]*`", "``", line)
            assert not (line.startswith("|") and "  " in words), f"{path.name}:{number} is padded"
