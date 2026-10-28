"""Every setting, described once: its default, its check, and where it is kept.

The settings file (``settings.py``), the service that validates a change
(``services/settings_service.py``) and the body ``POST /settings`` accepts all
read this list, so a new setting is one line here plus its words in the API
schema (a test fails until those agree).

A setting lives in one of two stores. ``file`` is ``settings.json`` in the
workbench home. ``keyring`` is the OS credential vault (``keystore.py``), for a
secret: it can be set and cleared but is never answered back, only whether one
is held. A keyring setting may be scoped by a file setting -- the LLM key is
kept once per provider, under the entry ``llm:<provider>``.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from prompt_forge.system import TARGET_MODELS
from sprite_workbench.web.errors import Invalid

from . import providers

# How often a newer release is asked for; services/updates.py reads it.
UPDATE_CHECKS = ("day", "start", "never")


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
    # field the settings answer reports which entries are held under.
    scope: str | None = None
    entry_prefix: str | None = None
    held_as: str | None = None

    @property
    def editable(self) -> bool:
        return self.check is not None

    def entry(self, scope_value: str) -> str:
        """The keyring entry this secret is kept under for one value of its scope."""
        return f"{self.entry_prefix or self.key}:{scope_value}"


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
    if value is None or value == "":
        return None
    path = Path(value)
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
    allowed = list(setting.choices())
    return None if value in allowed else ", ".join(allowed)


# A choice's refusal is spelled out per setting: each code is a literal (tests/core/test_error_codes.py).
def provider(setting: Setting, value) -> str:
    if allowed := _outside(setting, value):
        raise Invalid(
            "settings.provider_unknown", "llm_provider must be one of {allowed}", allowed=allowed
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


def preset(setting: Setting, value) -> str | None:
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise Invalid("settings.describe_not_preset", "describe_workflow must be a preset name")
    return value


SETTINGS: tuple[Setting, ...] = (
    # Where ComfyUI is.
    Setting("comfy_host", "http://127.0.0.1:8188", url),
    # Which LLM provider and endpoint the writer reaches, which model it serves, and its key.
    Setting(
        "llm_provider",
        providers.DEFAULT_PROVIDER,
        provider,
        choices=lambda: providers.PROVIDERS,
    ),
    Setting("llm_base_url", "http://127.0.0.1:11434/v1", url),
    Setting("llm_model", "", text),
    Setting(
        "llm_api_key",
        check=text,
        store="keyring",
        scope="llm_provider",
        entry_prefix="llm",
        held_as="keys_set",
    ),
    # Seconds one request to the writer's model may take before it is called unreachable.
    # Left to the SDK it is ten minutes, which a wrong URL spends entirely with a spinner on.
    # Not in the settings form; edit settings.json to change it.
    Setting("llm_timeout", 120),
    # Which model's formatting rules prompts are written for.
    Setting(
        "target_model",
        "qwen",
        target,
        choices=lambda: sorted(TARGET_MODELS),
    ),
    # The folder of workflow templates, and the library folder that collects kept images.
    Setting("workflow_dir", None, folder),
    Setting("library_path", None, folder),
    # The pipeline that reads a picture (a "text" preset ref); unset, the first one found.
    Setting("describe_workflow", None, preset),
    # Whether a launched workbench opens a browser tab.
    Setting("open_browser", True, flag),
    # The log dock's button in the title bar (settings › log); the trail is kept either way.
    Setting("show_log", False, flag),
    # How often the latest release is asked for (settings › updates): day, start or never.
    Setting(
        "update_check",
        "day",
        update_check,
        choices=lambda: UPDATE_CHECKS,
    ),
)

BY_KEY = {s.key: s for s in SETTINGS}
IN_FILE = tuple(s for s in SETTINGS if s.store == "file")
IN_KEYRING = tuple(s for s in SETTINGS if s.store == "keyring")
