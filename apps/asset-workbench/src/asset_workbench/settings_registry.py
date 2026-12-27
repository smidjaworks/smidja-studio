"""Every setting, described once: its default, its check, and where it is kept.

The settings file (``settings.py``), the service that validates a change
(``services/settings_service.py``) and the body ``POST /settings`` accepts all
read this list, so a new setting is one line here plus its words in the API
schema (a test fails until those agree).

A setting with a ``section`` is also on the settings page: the page is sent
``described()`` and draws a row for each, in this list's order, with the shared
control its ``kind`` names (``panels/settings/settings.tsx``). ``label``, ``hint`` and the
options' names are English the page translates (their Czech is in
``ui/static/lib/locales/cs/``; ``tests/ui/test_i18n.py`` asks for it).

A setting lives in one of two stores. ``file`` is ``settings.json`` in the
workbench home. ``keyring`` is the OS credential vault (``keystore.py``), for a
secret: it can be set and cleared but is never answered back, only whether one
is held. A keyring setting may be scoped by a file setting -- the LLM key is
kept once per provider, under the entry ``llm:<provider>`` (a Custom provider's once per address,
``llm:custom@<base url>``), and the ComfyUI key once per host
(``comfy:<host>``); one with no scope (the web search key) is one entry, its prefix or its key.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal
from urllib.parse import urlsplit

import workbench_voice as voice

import workbench_websearch as websearch
from sprite_workbench.web.errors import Invalid
from workbench_fs import current

from . import backdrops, forges, model_licences, providers

if TYPE_CHECKING:
    from workbench_flags import FeatureState

# How often a newer release is asked for, and what the page calls each.
UPDATE_CHECK_OPTIONS = (("day", "once a day"), ("start", "each time it starts"), ("never", "never"))
# The values alone; services/updates.py reads them.
UPDATE_CHECKS = tuple(value for value, _ in UPDATE_CHECK_OPTIONS)

# Where the studio is, for the model licences (model_licences.REGIONS, the one list of them), and
# what the page calls each.
_REGION_WORDS = {"eu": "in the EU", "elsewhere": "elsewhere"}
STUDIO_REGIONS = tuple((region, _REGION_WORDS[region]) for region in model_licences.REGIONS)

# The shared control a row on the settings page draws.
Kind = Literal["text", "folder", "choice", "chips", "switch", "secret", "check grid", "backdrop"]

# What import into the assets may take (settings › assets › import): each chip's word and the
# media of the files it switches. features/gallery/importing.py reads it; which files those are
# is uploads.MEDIA's.
IMPORT_MEDIA = {"pictures": "image", "sounds": "audio"}
IMPORT_KINDS = tuple((chip, chip) for chip in IMPORT_MEDIA)

# What a tile shows and what the viewer has, per place (settings › tiles and viewer; assets canvas
# 2026-10-31, 6A). The page has the same lists (ui/static/lib/show_parts.js).
SHOW_PLACES = (("assets", "assets"), ("pickers", "pickers"))
TILE_PARTS = (
    ("title", "title"),
    ("seed", "seed"),
    ("kind", "kind"),
    ("date", "date"),
    ("size", "size (px)"),
    ("file_size", "file size"),
    ("pipeline", "pipeline"),
    ("tab", "tab"),
    ("marks", "kept and star"),
)
VIEWER_SECTIONS = (
    ("make", "make from this"),
    ("file", "file"),
    ("metadata", "metadata"),
    ("tags", "tags"),
    ("prompt", "prompt"),
    ("negative", "negative prompt"),
    ("parameters", "parameters"),
    ("history", "history"),
    ("made_from", "made from"),
    ("more", "more like this"),
)
VIEWER_DEFAULT = [
    "make",
    "file",
    "metadata",
    "tags",
    "prompt",
    "parameters",
    "history",
    "made_from",
    "more",
]
# The viewer's sections that fold (viewer folds canvas 2026-12-20, A2), and those open when it opens.
VIEWER_FOLDS = tuple(
    row
    for row in VIEWER_SECTIONS
    if row[0] in ("file", "metadata", "tags", "prompt", "negative", "parameters")
)
VIEWER_OPEN_DEFAULT = ["file", "tags"]


@dataclass(frozen=True)
class Setting:
    key: str
    default: object = None
    # Takes the setting and a value sent to change it; answers the value to keep or raises
    # Invalid. None for a setting the page cannot change (it is edited in settings.json by hand).
    check: Callable[[Setting, object], object] | None = None
    # The values a choice may take, asked for when needed (the providers can grow).
    choices: Callable[[], Iterable[str]] | None = None
    store: Literal["file", "keyring"] = "file"
    # Keyring only: the file setting whose value names the entry, the entry's prefix, and the
    # field the settings answer reports which entries are held under (for a scope with choices,
    # each choice; for one typed freely, a host, only whether the value in force has one).
    scope: str | None = None
    # The scope's value read from the settings, where the file setting alone does not name the
    # entry (the LLM key of a provider at any address is that address's).
    scoped_by: Callable[[Mapping[str, object]], str] | None = None
    entry_prefix: str | None = None
    held_as: str | None = None
    # On the settings page: which section, the row's words, its control, and whether the control
    # takes the whole width under the words. No section, not on the page.
    section: str | None = None
    label: str | None = None
    hint: str | None = None
    kind: Kind | None = None
    # The titled group of rows it stands in within its section (English, as the label); None,
    # the section's first, untitled group.
    group: str | None = None
    # A choice's values and names, when the page draws them from here; a chips row's, of which
    # any number are on.
    options: tuple[tuple[str, str], ...] = ()
    # A chips row that may have every chip off; otherwise the last one on stays on.
    none_ok: bool = False
    wide: bool = False
    # A check grid's rows and columns (value, English name): the value maps each column to
    # the rows ticked in it.
    rows: tuple[tuple[str, str], ...] = ()
    columns: tuple[tuple[str, str], ...] = ()
    # The feature (feature_registry.py) the row belongs to: while it is off, the page is not
    # sent the row, and while it is experimental the row says so. None, always there.
    feature: str | None = None
    # (feature, hint): the hint said in place of ``hint`` while that feature is enabled, for a
    # row that is always there but tells of more with it (the ComfyUI host, of Comfy Cloud).
    hint_with: tuple[str, str] | None = None

    def allowed(self) -> list[str]:
        """The values a choice may take: its ``choices``, else its options' values."""
        return list(self.choices()) if self.choices else [value for value, _ in self.options]

    def described(self, features: FeatureState | None = None) -> dict[str, object]:
        """What the page draws this setting's row from, with ``features`` switched as they are:
        the hint for what is enabled, and the mark of an experimental feature it belongs to."""
        shown = {"key": self.key, "section": self.section, "label": self.label, "kind": self.kind}
        hint = self.hint
        if self.hint_with and features and features.is_enabled(self.hint_with[0]):
            hint = self.hint_with[1]
        if hint:
            shown["hint"] = hint
        if self.feature and features and features.registry.get(self.feature).experimental:
            shown["experimental"] = True
            shown["added_in"] = features.registry.get(self.feature).added_in
        if self.group:
            shown["group"] = self.group
        if self.options:
            shown["options"] = [{"value": v, "label": name} for v, name in self.options]
        if self.none_ok:
            shown["none_ok"] = True
        if self.wide:
            shown["wide"] = True
        if self.rows:
            shown["rows"] = [{"value": v, "label": name} for v, name in self.rows]
            shown["columns"] = [{"value": v, "label": name} for v, name in self.columns]
        return shown

    @property
    def editable(self) -> bool:
        return self.check is not None

    def entry(self, scope_value: str | None = None) -> str:
        """The keyring entry this secret is kept under for one value of its scope (a secret
        with no scope: the one entry)."""
        name = self.entry_prefix or self.key
        return f"{name}:{scope_value}" if self.scope else name

    def scope_in(self, settings: Mapping[str, object]) -> str | None:
        """The value of its scope these settings are on; None for a secret with no scope."""
        if self.scoped_by is not None:
            return self.scoped_by(settings)
        return str(settings[self.scope]) if self.scope else None


# -- checks: each answers the value to keep, or says no with the code it always has.


def url(setting: Setting, value) -> str:
    if not isinstance(value, str) or not value.strip():
        raise Invalid("settings.url_empty", "{key} must be a non-empty URL", key=setting.key)
    parts = urlsplit(value.strip())
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise Invalid(
            "settings.url_scheme", "{key} must be an http:// or https:// URL", key=setting.key
        )
    return value.strip()


def folder(setting: Setting, value) -> str | None:
    if value is None:
        return None
    typed = text(setting, value)
    if not typed.strip():
        return None
    path = current().typed(typed)
    if path.exists() and not path.is_dir():
        raise Invalid(
            "settings.not_a_folder",
            "{key} is not a directory: {path}",
            key=setting.key,
            path=value,
        )
    return str(path.resolve())


def text(setting: Setting, value) -> str:
    if not isinstance(value, str):
        raise Invalid("settings.not_text", "{key} must be a string", key=setting.key)
    return value


def flag(setting: Setting, value) -> bool:
    if not isinstance(value, bool):
        raise Invalid("settings.not_bool", "{key} must be true or false", key=setting.key)
    return value


def _outside(setting: Setting, value) -> str | None:
    """The allowed values, spelled out, when ``value`` is not among the setting's choices."""
    allowed = setting.allowed()
    return None if value in allowed else ", ".join(allowed)


# A choice's refusal is spelled out per setting: each code is a literal (tests/core/test_error_codes.py).
def provider(setting: Setting, value) -> str:
    if allowed := _outside(setting, value):
        raise Invalid(
            "settings.provider_unknown", "llm_provider must be one of {allowed}", allowed=allowed
        )
    return value


# The setting each web search provider's key is kept under (Tavily's came first).
SEARCH_KEYS = {"tavily": "search_api_key", "smidja-search": "search_service_key"}


def search_provider(setting: Setting, value) -> str:
    if allowed := _outside(setting, value):
        raise Invalid(
            "settings.search_provider_unknown",
            "search_provider must be one of {allowed}",
            allowed=allowed,
        )
    return value


def target(setting: Setting, value) -> str:
    if allowed := _outside(setting, value):
        raise Invalid(
            "settings.target_unknown", "target_model must be one of {allowed}", allowed=allowed
        )
    return value


def update_check(setting: Setting, value) -> str:
    if allowed := _outside(setting, value):
        raise Invalid(
            "settings.update_check_unknown",
            "update_check must be one of {allowed}",
            allowed=allowed,
        )
    return value


def studio_region(setting: Setting, value: object) -> str:
    if allowed := _outside(setting, value):
        raise Invalid(
            "settings.studio_region_unknown",
            "studio_region must be one of {allowed}",
            allowed=allowed,
        )
    return str(value)


def backdrop(setting: Setting, value: object) -> str:
    kept = backdrops.cleaned(value)
    if kept is None:
        raise Invalid(
            "settings.backdrop_unknown",
            "{key} must be magenta, green, white, none or a colour like #ff00ff",
            key=setting.key,
        )
    return kept


def check_grid(setting: Setting, value) -> dict[str, list[str]]:
    """Each column the grid has, with the rows ticked in it, in the rows' order; a column left
    out keeps nothing ticked."""
    rows = [v for v, _ in setting.rows]
    columns = {v for v, _ in setting.columns}
    if not isinstance(value, dict) or any(not isinstance(v, list) for v in value.values()):
        raise Invalid("settings.not_a_grid", "{key} must map places to lists", key=setting.key)
    unknown = sorted(
        {str(c) for c in value if c not in columns}
        | {str(r) for ticked in value.values() for r in ticked if r not in rows}
    )
    if unknown:
        raise Invalid(
            "settings.grid_unknown",
            "{key} has no {unknown}",
            key=setting.key,
            unknown=", ".join(unknown),
        )
    return {c: [r for r in rows if r in value.get(c, [])] for c, _ in setting.columns}


def some_of(setting: Setting, value) -> list[str]:
    """A chips row: the options switched on, in the options' order; at least one stays on, unless
    the row says none may (``none_ok``)."""
    allowed = setting.allowed()
    if not isinstance(value, list) or any(v not in allowed for v in value):
        raise Invalid(
            "settings.not_among",
            "{key} takes any of {allowed}",
            key=setting.key,
            allowed=", ".join(allowed),
        )
    if not value and not setting.none_ok:
        raise Invalid("settings.none_on", "{key} keeps at least one switched on", key=setting.key)
    return [v for v in allowed if v in value]


def preset(setting: Setting, value) -> str | None:
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise Invalid("settings.describe_not_preset", "describe_workflow must be a preset name")
    return value


# In the settings page's order: a section draws its settings in this order, a search lists them so.
SETTINGS: tuple[Setting, ...] = (
    # Where ComfyUI is, and the folder of workflow templates.
    Setting(
        "comfy_host",
        "http://127.0.0.1:8188",
        url,
        section="comfyui",
        label="ComfyUI host",
        hint="the address ComfyUI serves on",
        kind="text",
        hint_with=(
            "comfy-cloud",
            "the address ComfyUI serves on; https://cloud.comfy.org renders on Comfy Cloud",
        ),
    ),
    # The key a hosted ComfyUI asks for (Comfy Cloud); one of your own takes none. Kept once
    # per host (``comfy:<host>``) and sent only to the host it was stored for: a host changed
    # to another address, a mistyped one too, is never sent a key stored for the first. Only
    # while Comfy Cloud is on (experimental): off, the row is not sent and no key goes out
    # (services/comfy_service.py), though one stored stays in the keyring.
    Setting(
        "comfy_api_key",
        check=text,
        store="keyring",
        scope="comfy_host",
        entry_prefix="comfy",
        held_as="comfy_key_set",
        section="comfyui",
        label="API key",
        hint="only for a hosted ComfyUI such as Comfy Cloud · kept in the OS keyring, never shown back",
        kind="secret",
        feature="comfy-cloud",
    ),
    Setting(
        "workflow_dir",
        None,
        folder,
        section="comfyui",
        label="workflow folder",
        hint="where imported pipelines are kept",
        kind="folder",
        wide=True,
    ),
    # The ComfyUI hosts and LLM connections kept, each list with the one in use
    # (saved_connections.py; settings › ComfyUI and › LLM list them). Not on the form: changed
    # through /settings/comfy-hosts and /settings/llm-connections (features/core/routes/
    # saved_connections.py), and the flat settings beside them (comfy_host, llm_*) are written
    # from the entry in use, so whatever renders or asks a model reads those alone.
    Setting("comfy_hosts", []),
    Setting("comfy_host_id", ""),
    # The saved host a pipeline runs on when it is not the one in use, {pipeline: host id}
    # (ComfyService.set_host); changed through /generate/workflows/host.
    Setting("pipeline_hosts", {}),
    Setting("llm_connections", []),
    Setting("llm_connection_id", ""),
    # Which LLM provider and endpoint the writer reaches, which model it serves, and its key: the
    # connection in use's. Not rows of their own: settings › LLM edits a connection in a dialog.
    Setting("llm_provider", providers.DEFAULT_PROVIDER, provider, choices=providers.PROVIDERS.ids),
    Setting("llm_base_url", "http://127.0.0.1:11434/v1", url),
    Setting("llm_model", "", text),
    # Kept once per provider (``llm:<provider>``): connections of one provider share it; a
    # Custom one's is kept per address (``llm:custom@<base url>``, providers.key_scope).
    Setting(
        "llm_api_key",
        check=text,
        store="keyring",
        scope="llm_provider",
        scoped_by=lambda s: providers.key_scope(str(s["llm_provider"]), str(s["llm_base_url"])),
        entry_prefix="llm",
        held_as="keys_set",
    ),
    # Who answers the board chat's web search (workbench_websearch.PROVIDERS): Tavily, or a
    # smidja-search service at search_address with its own key. A section of their own (settings
    # › web search; settings canvas 2026-11-14, 2A): cards, then the chosen provider's rows under
    # its name; the page hides the other one's rows. A row names its provider, since a search
    # shows it without its section.
    Setting(
        "search_provider",
        websearch.PROVIDERS.default.id,
        search_provider,
        choices=websearch.PROVIDERS.ids,
        section="web_search",
        label="searches through",
        hint="one provider answers; the other keeps its key",
        kind="choice",
        wide=True,
        feature="web-search",
    ),
    # The board chat's web search (docs/adr/0001, phase 8): Tavily's key, one for every game.
    Setting(
        "search_api_key",
        check=text,
        store="keyring",
        entry_prefix="tavily",
        held_as="search_key_set",
        section="web_search",
        label="Tavily key",
        hint="kept in the OS keyring, never shown back",
        kind="secret",
        feature="web-search",
    ),
    Setting(
        "search_address",
        websearch.smidja.ADDRESS,
        url,
        section="web_search",
        label="smidja-search address",
        hint="where your service answers",
        kind="text",
        feature="web-search",
    ),
    Setting(
        "search_service_key",
        check=text,
        store="keyring",
        entry_prefix="smidja-search",
        held_as="search_service_key_set",
        section="web_search",
        label="smidja-search key",
        hint="only when your service asks for one · kept in the OS keyring, never shown back",
        kind="secret",
        feature="web-search",
    ),
    # The voice server (smidja-voice, ADR 0014): where it answers, and the copy of it the
    # workbench may start there (services/voice_server.py).
    Setting(
        "voice_address",
        voice.ADDRESS,
        url,
        section="voice_server",
        label="voice server address",
        hint="where smidja-voice answers",
        kind="text",
        feature="voices",
    ),
    Setting(
        "voice_folder",
        None,
        folder,
        section="voice_server",
        label="smidja-voice folder",
        hint="the copy on this computer, so the workbench can start it",
        kind="folder",
        wide=True,
        feature="voices",
    ),
    # Seconds one request to the writer's model may take before it is called unreachable.
    # Left to the SDK it is ten minutes, which a wrong URL spends entirely with a spinner on.
    # Not in the settings form; edit settings.json to change it.
    Setting("llm_timeout", 120),
    # What is known of each provider's models over its listing ({provider: {model: {label?,
    # tools?}}}): written when a model refuses tools (services/model_service.py), so the board
    # chat has it write its calls at once; edit settings.json to correct one or add a model.
    Setting("llm_models", {}),
    # Each LLM connection's last connection test ({connection id: {ok, at, model, base_url}};
    # a connection seeded from an older file is named by its provider, so that file's records
    # stay its own), written by settings › LLM's *test* (services/llm_service.py). The board
    # chat offers only providers whose connection's test passed at the URL they are asked at
    # (services/model_service.py); removing a provider's key forgets its connections' tests.
    Setting("llm_tested", {}),
    # Each web search provider's last test ({provider: {ok, at, reads, address, detail}}), written
    # by settings › web search's *test* (routes/settings.py), so the page says whether it works
    # after a reload; removing a provider's key forgets its test.
    Setting("search_tested", {}),
    # How often each connection is asked whether it still answers ({check id: minutes}, 0 never;
    # checks/), only what differs from a check's default. Not on the form: settings ›
    # connections changes it, through PUT /checks/{id} (features/core/routes/checks.py).
    Setting("check_every", {}),
    # Which forge's formatting rules prompts are written for: a built-in one or one imported
    # (forges.py). The page names them from /forges.json, as the prompts stage does
    # (ui/static/lib/target_models.ts).
    Setting(
        "target_model",
        "qwen",
        target,
        choices=lambda: sorted(forges.loaded()),
        section="llm",
        label="writes prompts for",
        hint="the model the prompts are shaped to: a forge, built in or imported",
        kind="choice",
    ),
    # The library folder that collects kept images.
    Setting(
        "library_path",
        None,
        folder,
        section="library",
        label="assets folder",
        hint="where kept pictures land, for every game",
        kind="folder",
        wide=True,
    ),
    # Import into the assets (import canvas 2026-11-15): which kinds of file it takes, and
    # whether a dialog lists the files before anything is taken.
    Setting(
        "import_kinds",
        ["pictures", "sounds"],
        some_of,
        options=IMPORT_KINDS,
        section="library",
        group="import",
        label="import takes",
        hint="which files import… and a drop on assets accept; another kind is refused by name",
        kind="chips",
    ),
    Setting(
        "import_list_first",
        False,
        flag,
        section="library",
        group="import",
        label="list the files first",
        hint="show what will be imported before anything is taken; off, files go straight in",
        kind="switch",
    ),
    # What tiles and the viewer show in each place (settings › tiles and viewer); a place's show… menu
    # changes it there.
    Setting(
        "tile_parts",
        {"assets": ["seed", "pipeline", "marks"], "pickers": ["title", "kind", "marks"]},
        check_grid,
        section="gallery",
        label="on tiles",
        hint="what a tile says under its picture, in each place",
        kind="check grid",
        rows=TILE_PARTS,
        columns=SHOW_PLACES,
        wide=True,
    ),
    Setting(
        "viewer_sections",
        {"assets": VIEWER_DEFAULT, "pickers": VIEWER_DEFAULT},
        check_grid,
        section="gallery",
        label="in the viewer",
        hint="the viewer's sections and tabs, in each place",
        kind="check grid",
        rows=VIEWER_SECTIONS,
        columns=SHOW_PLACES,
        wide=True,
    ),
    # Which of the viewer's sections are open when it opens; one folded or opened there stays so
    # until the viewer closes (viewer folds canvas 2026-12-20, S2).
    Setting(
        "viewer_open",
        VIEWER_OPEN_DEFAULT,
        some_of,
        options=VIEWER_FOLDS,
        none_ok=True,
        section="gallery",
        label="open at first",
        hint="the viewer's sections open when it opens; one you fold or open there stays so until it closes",
        kind="chips",
    ),
    # The rows each check grid had when the file was last written ({setting: [row, ...]}), so a
    # row added since is switched on where it is on by default instead of reading as switched off
    # (settings.py, `load`). Not on the form.
    Setting(
        "grid_rows",
        {
            "tile_parts": [v for v, _ in TILE_PARTS],
            "viewer_sections": [v for v, _ in VIEWER_SECTIONS],
        },
    ),
    # The pipeline that reads a picture (a "text" preset ref); unset, the first one found.
    Setting("describe_workflow", None, preset),
    # The features switched away from their defaults ({id: bool}; feature_registry.py). Not on
    # the settings page's form: settings › features changes it, through POST /features
    # (services/feature_service.py), which checks each switch against the registry.
    Setting("features", {}),
    # The user's edits to the model prompts ({id or id@variant: text}; model_prompts/). Not on the
    # form either: settings › model prompts changes it, through POST /model-prompts
    # (services/prompt_service.py), which checks each text against the registry.
    Setting("model_prompts", {}),
    # Whether a launched workbench opens a browser tab.
    Setting("open_browser", True, flag),
    # The background a sprite's render asks for when neither the prompt nor the person says one
    # (features/make/backdrop.py); its own row, a choice with a colour of one's own.
    Setting(
        "render_backdrop",
        backdrops.DEFAULT,
        backdrop,
        section="comfyui",
        label="background colour for sprites",
        hint=(
            "asked for behind a new sprite, view, look or variation, so the background is easy to "
            "remove; a prompt that names its own background keeps it"
        ),
        kind="backdrop",
    ),
    # Where the studio is, for what a model's licence lets it do there (settings › appearance;
    # game › licences and model_licences.py read it). The EU by default: of the two, the one
    # more licences leave out.
    Setting(
        "studio_region",
        "eu",
        studio_region,
        options=STUDIO_REGIONS,
        section="appearance",
        label="where your studio is",
        hint="some model licences leave the EU out; game › licences reads this",
        kind="choice",
    ),
    # How often the latest release is asked for (settings › updates).
    Setting(
        "update_check",
        "day",
        update_check,
        options=UPDATE_CHECK_OPTIONS,
        section="updates",
        label="check for a new version",
        hint="asks GitHub for the latest release; nothing about you or your games is sent",
        kind="choice",
    ),
    # The log dock's button in the title bar (settings › log); the trail is kept either way.
    Setting(
        "show_log",
        False,
        flag,
        section="log",
        label="log button in the title bar",
        hint=(
            "every change, each call to ComfyUI and the LLM, the renders and the server's"
            " warnings; kept 30 days in audit.sqlite3 either way"
        ),
        kind="switch",
    ),
    # Whether an agent's turn keeps what was said to its model and back (settings › log; the log
    # dock's sessions). Off, a turn keeps its line, calls and tokens only; what was kept stays.
    Setting(
        "keep_transcripts",
        True,
        flag,
        section="log",
        label="keep what agents said",
        hint=(
            "each turn of the board chat with its model, word for word, in audit.sqlite3;"
            " off, only its line, calls and tokens are kept"
        ),
        kind="switch",
    ),
)

BY_KEY = {s.key: s for s in SETTINGS}
IN_FILE = tuple(s for s in SETTINGS if s.store == "file")
IN_KEYRING = tuple(s for s in SETTINGS if s.store == "keyring")


def described(features: FeatureState | None = None) -> list[dict]:
    """The settings on the settings page, in its order, as the page draws them; with the
    ``features`` switched as they are, only the rows of features that are enabled."""
    shown = [s for s in SETTINGS if s.section]
    return [s.described(features) for s in (features.filter(shown) if features else shown)]
