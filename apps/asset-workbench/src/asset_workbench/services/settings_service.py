"""The settings behind the routes: reads, validated updates, secrets.

What each setting is, how it is checked and where it is kept is
``settings_registry.py``; this service keeps them. File settings are one
settings.json on disk, answered fresh on every call -- the disk, not memory, is
the truth, so a file edited by hand is honoured without a restart. A change starts from a strict
read (``settings.read``): with the file held by another program it fails and leaves the file as it
is, where ``get`` would answer the defaults. Secrets (the
LLM key) are in the OS keyring (``keystore.py``) and are never answered back.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path

from sprite_workbench.web.errors import Invalid

from .. import providers, settings
from ..keystore import KeyringStore, KeyStore
from ..settings_registry import BY_KEY, IN_KEYRING


class SettingsService:
    """The workbench's settings, read fresh and written atomically."""

    def __init__(self, path: Path, key_store: KeyStore | None = None) -> None:
        self.path = path
        self.key_store = key_store or KeyringStore()
        self._lock = threading.Lock()  # an update reads, folds, then writes

    def get(self) -> dict:
        """The file settings; no secret is ever among them."""
        return settings.load(self.path)

    def library_root(self) -> Path | None:
        library = self.get()["library_path"]
        return Path(library) if library else None

    def workflow_dir(self) -> Path | None:
        directory = self.get()["workflow_dir"]
        return Path(directory) if directory else None

    def secret(self, key: str, scope_value: str | None = None) -> str:
        """One secret for one value of its scope (the LLM key for one provider), or ""."""
        return self.key_store.get(BY_KEY[key].entry(scope_value)) or ""

    def llm_key(self, provider: str, base_url: str) -> str:
        """The key kept for ``provider`` at ``base_url``, or ""."""
        return self.secret("llm_api_key", providers.key_scope(provider, base_url))

    def held(self) -> dict:
        """Which secrets are held, never what they are: ``{"keys_set": {provider: bool}}``, and
        for a secret with no scope a bool (``"search_key_set": true``). One scoped by a value
        typed freely (the ComfyUI key, per host) is a bool too: whether the value in force
        (the host kept now) has one."""
        answer: dict = {}
        current = self.get()
        for setting in IN_KEYRING:
            if setting.scope is None:
                answer[setting.held_as] = bool(self.key_store.get(setting.entry()))
                continue
            if BY_KEY[setting.scope].choices is None:
                entry = setting.entry(current[setting.scope])
                answer[setting.held_as] = bool(self.key_store.get(entry))
                continue
            answer[setting.held_as] = {
                value: bool(self.key_store.get(setting.entry(value)))
                for value in BY_KEY[setting.scope].allowed()
            }
        return answer

    def update(self, patch: dict) -> dict:
        """Check every value in ``patch``, write the file's, then the keyring's.

        A blank secret leaves the stored one alone. A secret is kept under the
        scope the save lands on (a key sent with a new provider goes to that one, a Custom one's
        to its address).
        If the keyring refuses, the file is put back, so a failed save changes nothing.
        """
        with self._lock:
            previous = settings.read(self.path)
            updated = dict(previous)
            secrets = {}
            for key, value in patch.items():
                setting = BY_KEY.get(key)
                if setting is None or not setting.editable:
                    raise Invalid("settings.unknown", "unknown setting: {key}", key=key)
                if setting.store == "keyring":
                    if value:
                        secrets[setting] = setting.check(setting, value)
                    continue
                updated[key] = setting.check(setting, value)
            settings.save(updated, self.path)
            try:
                for setting, value in secrets.items():
                    self.key_store.set(setting.entry(setting.scope_in(updated)), value)
            except Exception:
                settings.save(previous, self.path)
                raise
            # Read back: a flat setting changed is the saved host or connection in use changed
            # with it (saved_connections.settle).
            return self.get()

    def put(self, key: str, change: Callable[[object], object]) -> dict:
        """Write one file setting a service of its own keeps (``features``), as ``change``
        makes it from the value kept now, under the same lock as ``update``.

        Not checked here: the setting is not on the form, and its own service checked what
        ``change`` answers. Answers the settings as written.
        """
        if BY_KEY[key].store != "file":
            raise ValueError(f"{key} is not kept in the settings file")
        with self._lock:
            updated = settings.read(self.path)
            updated[key] = change(updated[key])
            settings.save(updated, self.path)
            return updated

    def rewrite(self, change: Callable[[dict[str, object]], object]) -> dict[str, object]:
        """Change several file settings at once (a saved host and the flat ``comfy_host`` it
        puts in use), as ``change`` does to a copy of the settings kept now, under the same lock
        as ``update``; what it raises leaves the file as it was. Answers the settings as written.
        Not checked here: ``change`` checks what it writes (saved_connections.py)."""
        with self._lock:
            updated = settings.read(self.path)
            change(updated)
            settings.save(updated, self.path)
            return self.get()

    def keep_secret(self, key: str, scope_value: str, value: str) -> None:
        """Store one secret for one value of its scope (a saved host's key, ``comfy:<url>``),
        checked as ``POST /settings`` checks it; a blank one leaves the stored one alone."""
        setting = BY_KEY[key]
        if value and setting.check is not None:
            self.key_store.set(setting.entry(scope_value), str(setting.check(setting, value)))

    def forget(self, key: str, scope_value: str | None = None) -> None:
        """Remove one secret for one value of its scope; a blank field can only keep or replace."""
        self.key_store.delete(BY_KEY[key].entry(scope_value))
