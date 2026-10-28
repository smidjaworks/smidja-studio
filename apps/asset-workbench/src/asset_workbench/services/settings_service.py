"""The settings behind the routes: reads, validated updates.

One settings.json on disk, answered fresh on every call -- the disk, not
memory, is the truth, so a file edited by hand is honoured without a restart.
The LLM key is not a setting: it lives in the OS keyring (see keystore.py).
"""

from __future__ import annotations

import threading
from pathlib import Path
from urllib.parse import urlsplit

from prompt_forge.system import TARGET_MODELS
from sprite_workbench.web.errors import Invalid

from .. import providers, settings

# How often a newer release is asked for; services/updates.py reads it.
UPDATE_CHECKS = ("day", "start", "never")


class SettingsService:
    """The workbench's settings, read fresh and written atomically."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()  # an update reads, folds, then writes

    def get(self) -> dict:
        return settings.load(self.path)

    def library_root(self) -> Path | None:
        library = self.get()["library_path"]
        return Path(library) if library else None

    def workflow_dir(self) -> Path | None:
        directory = self.get()["workflow_dir"]
        return Path(directory) if directory else None

    def update(self, patch: dict) -> dict:
        """Fold ``patch`` into the settings and write the result."""
        with self._lock:
            updated = dict(self.get())
            for key, value in patch.items():
                if key not in settings.DEFAULTS:
                    raise Invalid("settings.unknown", "unknown setting: {key}", key=key)
                updated[key] = _validated(key, value)
            settings.save(updated, self.path)
            return updated

    def restore(self, previous: dict) -> None:
        """Put back what ``get`` returned before an update, unvalidated.

        For undoing a save whose other half failed; ``previous`` was already on
        disk, so it needs no second look.
        """
        with self._lock:
            settings.save(previous, self.path)


def _dir_setting(value, name: str) -> str | None:
    if value is None or value == "":
        return None
    path = Path(value)
    if path.exists() and not path.is_dir():
        raise Invalid(
            "settings.not_a_folder", "{key} is not a directory: {path}", key=name, path=value
        )
    return str(path.resolve())


def _validated(key: str, value) -> object:
    if key in ("library_path", "workflow_dir"):
        return _dir_setting(value, key)
    if key in ("comfy_host", "llm_base_url"):
        if not isinstance(value, str) or not value.strip():
            raise Invalid("settings.url_empty", "{key} must be a non-empty URL", key=key)
        parts = urlsplit(value.strip())
        if parts.scheme not in ("http", "https") or not parts.netloc:
            raise Invalid(
                "settings.url_scheme", "{key} must be an http:// or https:// URL", key=key
            )
        return value.strip()
    if key == "llm_provider":
        if not providers.is_known(value):
            known = ", ".join(providers.PROVIDERS)
            raise Invalid(
                "settings.provider_unknown", "llm_provider must be one of {allowed}", allowed=known
            )
        return value
    if key == "describe_workflow":
        if value is None or value == "":
            return None
        if not isinstance(value, str):
            raise Invalid("settings.describe_not_preset", "describe_workflow must be a preset name")
        return value
    if key == "llm_model":
        if not isinstance(value, str):
            raise Invalid("settings.not_text", "{key} must be a string", key=key)
        return value
    if key == "target_model":
        if value not in TARGET_MODELS:
            raise Invalid(
                "settings.target_unknown",
                "target_model must be one of {allowed}",
                allowed=", ".join(sorted(TARGET_MODELS)),
            )
        return value
    if key in ("open_browser", "show_log"):
        if not isinstance(value, bool):
            raise Invalid("settings.not_bool", "{key} must be true or false", key=key)
        return value
    if key == "update_check":
        if value not in UPDATE_CHECKS:
            raise Invalid(
                "settings.update_check_unknown",
                "update_check must be one of {allowed}",
                allowed=", ".join(UPDATE_CHECKS),
            )
        return value
    raise Invalid("settings.unknown", "unknown setting: {key}", key=key)
