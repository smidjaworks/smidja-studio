"""Every language the page speaks has a sentence for each of the server's codes, with the params
that code is registered with, and one for each English sentence the page passes to t(), tn() or
tx() (or tc(), keyed "context|english"), or reads from a file and draws with tw() (the rail, the
settings rows, the agent tools, the guide's help lines, the built-in forges' descriptions), with
the same {names}; a catalog holds no sentence nothing asks for (docs/spec/i18n.md)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from asset_workbench.agent_tools import described as agent_tools
from asset_workbench.feature_registry import FEATURES
from asset_workbench.features.catalog.voice_speakers import SPEAKERS
from asset_workbench.features.core.routes.guide import guide_root
from asset_workbench.features.core.routes.static import STATIC
from asset_workbench.settings_registry import SETTINGS, described
from asset_workbench.ui.pagebuild import page_modules
from asset_workbench.web.errors import CODES
from prompt_forge import builtin_forges

LOCALES = STATIC / "lib" / "locales"
LANGUAGES = ("cs",)

_STRING = r'"((?:[^"\\]|\\.)*)"'
_ENTRY = re.compile(r"^\s*" + _STRING + r":\s*(.+?),?\s*$")
_FORM = re.compile(r"(\w+):\s*" + _STRING)
_NAME = re.compile(r"\{(\w+)\}")
_IMPORTS_T = re.compile(
    r"import\s*\{[^}]*\b(t|tn|tx|tc|w)\b[^}]*\}\s*from\s*\"[./]*(?:lib/)?i18n\.js\""
)
# t, tx, tc and w (a word a list keeps, drawn with tw) take their English as a literal; tc takes
# its context first, a literal too, and the catalog keys it "context|english".
_T = re.compile(r"(?<![\w.$])(t|tx|tc|w)\(\s*(\S)")
_T_LITERAL = re.compile(r"(?<![\w.$])(?:t|tx|w)\(\s*" + _STRING)
_TC = re.compile(r"(?<![\w.$])tc\(\s*" + _STRING + r"\s*,\s*" + _STRING)
_TN = re.compile(r"(?<![\w.$])tn\([^\"]*?" + _STRING + r"\s*,\s*" + _STRING)
# Words a module draws with tw() from a file rather than a w() in the code: the rail's places,
# and the settings rows the server's registry describes (settings.described).
NAV = STATIC / "lib" / "nav.json"


def _text(raw: str) -> str:
    return json.loads(f'"{raw}"')


def catalog(path) -> dict[str, str | dict[str, str] | None]:
    """A locale module's entries, one per line: "key": "words" | null | { one: "…", other: "…" }."""
    return entries_of(path.read_text(encoding="utf-8"))


def entries_of(text: str) -> dict[str, str | dict[str, str] | None]:
    """The entries of a locale module's text (catalog)."""
    entries = {}
    for line in text.splitlines():
        match = _ENTRY.match(line)
        if not match:
            continue
        key, value = _text(match.group(1)), match.group(2)
        if value == "null":
            entries[key] = None
        elif value.startswith("{"):
            entries[key] = {form: _text(words) for form, words in _FORM.findall(value)}
        else:
            entries[key] = _text(re.fullmatch(_STRING, value).group(1))
    return entries


_IMPORT = re.compile(r'^import\s+(\w+)\s+from\s+"\./(\w+)/(\w+)\.js";', re.M)
_SPREAD = re.compile(r"\.\.\.(\w+)")


def modules(language: str) -> list[Path]:
    """The ui modules of a language, in the order its <language>.js spreads them (a later one
    would win a key both define, which the test forbids)."""
    text = (LOCALES / f"{language}.js").read_text(encoding="utf-8")
    files = {name: LOCALES / folder / f"{stem}.js" for name, folder, stem in _IMPORT.findall(text)}
    ui = text[text.index("ui:") :]
    return [files[name] for name in _SPREAD.findall(ui)]


def ui_catalog(language: str) -> dict:
    words = {}
    for path in modules(language):
        words.update(catalog(path))
    return words


def names(text: str) -> set[str]:
    return set(_NAME.findall(text))


def sentences() -> tuple[dict[str, set[str]], list[str]]:
    """Each English sentence the page asks for, with the {names} its translation must use, and
    the calls whose sentence is not a literal."""
    asked: dict[str, set[str]] = {}
    problems: list[str] = []
    for path in page_modules():
        if "locales" not in path.parts:
            _asked_in_module(path, asked, problems)
    _asked_by_nav(asked)
    _asked_by_settings(asked)
    _asked_by_features(asked)
    # What a call to an agent tool is called (a chat's row): the tool's own sentence.
    for tool in agent_tools():
        for line in tool["says"]["lines"]:
            counted = names(line.get("one", "")) | ({"n"} if "one" in line else set())
            asked.setdefault(line["say"], names(line["say"]) | counted)
    # What a built-in forge writes (lib/target_models.ts draws it with tw; an imported one's own
    # words are read as written).
    for forge in builtin_forges():
        asked.setdefault(forge.description, names(forge.description))
    # What a built-in speaker sounds like (panels/sound/voices/cast_voices.tsx draws it with tw).
    for speaker in SPEAKERS:
        asked.setdefault(speaker["sounds"], names(speaker["sounds"]))
    # What a "?" says (ui/help_tip.tsx, drawn with tw): the guide's help lines.
    for line in help_lines().values():
        asked.setdefault(line, names(line))
    return asked, problems


def _asked_in_module(path: Path, asked: dict[str, set[str]], problems: list[str]) -> None:
    """The sentences one page module asks for with t(), tc() and tn(); a call whose English is
    no literal is a problem."""
    text = path.read_text(encoding="utf-8")
    if not _IMPORTS_T.search(text):
        return
    where = path.relative_to(STATIC).as_posix()
    for match in _T.finditer(text):
        if match.group(2) != '"':
            line = text.count("\n", 0, match.start()) + 1
            problems.append(f'{where}:{line}: {match.group(1)}() takes its English as a "literal"')
    for raw in _T_LITERAL.findall(text):
        asked[_text(raw)] = names(_text(raw))
    for context, raw in _TC.findall(text):
        asked[f"{_text(context)}|{_text(raw)}"] = names(_text(raw))
    for one, other in _TN.findall(text):
        asked[_text(other)] = names(_text(other)) | names(_text(one)) | {"n"}


def _asked_by_nav(asked: dict[str, set[str]]) -> None:
    """The words of nav.json's places."""
    for item in json.loads(NAV.read_text(encoding="utf-8")):
        for key in ("label", "title", "heading"):
            if item.get(key):
                asked.setdefault(item[key], names(item[key]))


def _asked_by_settings(asked: dict[str, set[str]]) -> None:
    """The words of the settings rows, and a row's hint while a feature is on (the ComfyUI
    host's, with Comfy Cloud)."""
    for row in described():
        for words in [
            row["label"],
            row.get("hint"),
            row.get("group"),
            *(o["label"] for key in ("options", "rows", "columns") for o in row.get(key, [])),
        ]:
            if words:
                asked.setdefault(words, names(words))
    for setting in SETTINGS:
        if setting.hint_with:
            asked.setdefault(setting.hint_with[1], names(setting.hint_with[1]))


def _asked_by_features(asked: dict[str, set[str]]) -> None:
    """A part of a place (settings › features) is shown in its own words; a place in nav.json's."""
    for feature in FEATURES:
        if feature.kind != "place":
            for words in (feature.label, feature.hint):
                if words:
                    asked.setdefault(words, names(words))


def help_lines() -> dict[str, str]:
    """The built guide's help lines by "<page>#<heading id>" (docs/guide/html/help.json)."""
    root = guide_root()
    assert root is not None, "no built guide (docs/guide/html/, docs/guide/README.md)"
    return json.loads((root / "help.json").read_text(encoding="utf-8"))


@pytest.mark.guard  # a code added with no Czech, wherever it is raised
def test_every_code_has_a_sentence_with_its_params():
    for language in LANGUAGES:
        errors = catalog(LOCALES / language / "errors.js")
        assert sorted(errors) == sorted(CODES), f"{language}: codes differ from CODES"
        for code, words in errors.items():
            if words is None:
                continue
            assert names(words) <= set(CODES[code]) | {"message"}, (
                f"{language} {code}: {sorted(names(words))}"
            )


def test_t_is_given_its_english_as_a_literal():
    _, problems = sentences()
    assert not problems, "\n".join(problems)


def test_every_sentence_the_page_asks_for_is_translated_with_its_names():
    asked, _ = sentences()
    for language in LANGUAGES:
        words = ui_catalog(language)
        missing = sorted(set(asked) - set(words))
        assert not missing, f"{language} lacks:\n" + "\n".join(missing)
        for english, wanted in asked.items():
            forms = words[english]
            for form in forms.values() if isinstance(forms, dict) else [forms]:
                assert names(form) <= wanted, (
                    f"{language} {english!r}: {sorted(names(form) - wanted)}"
                )


def test_a_catalog_holds_no_sentence_nothing_asks_for():
    asked, _ = sentences()
    for language in LANGUAGES:
        stale = sorted(set(ui_catalog(language)) - set(asked))
        assert not stale, f"{language} has unused:\n" + "\n".join(stale)


def test_every_module_is_merged_once_and_no_key_is_defined_twice():
    for language in LANGUAGES:
        merged = modules(language)
        folder = sorted(p.name for p in (LOCALES / language).glob("*.js") if p.name != "errors.js")
        assert sorted(p.name for p in merged) == folder, (
            f"{language}.js does not spread every module once"
        )
        seen: dict[str, str] = {}
        twice = []
        for path in merged:
            for key in catalog(path):
                if key in seen:
                    twice.append(f"{key!r}: {seen[key]} and {path.name}")
                seen[key] = path.name
        assert not twice, f"{language}: a key in two modules (the later wins):\n" + "\n".join(twice)


def test_every_entry_is_on_one_line():
    """An entry over several lines reads as nothing here: a plural is { one: …, few: …, other: … }
    on its key's line."""
    for language in LANGUAGES:
        for path in sorted((LOCALES / language).glob("*.js")):
            text = path.read_text(encoding="utf-8")
            body = text[text.index("export default {") :]
            for line in body.splitlines()[1:]:
                stripped = line.strip()
                if stripped in ("", "};") or stripped.startswith("//"):
                    continue
                assert _ENTRY.match(line) and line.rstrip().endswith(","), (
                    f"{path.name}: {line.strip()[:60]!r} is not one entry on one line"
                )
