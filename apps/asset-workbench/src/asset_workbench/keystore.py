"""Where the settings' secrets live: the OS keyring, one entry each.

A secret never touches ``settings.json`` -- it goes to the platform credential
store (Windows Credential Manager, macOS Keychain, the Secret Service on Linux)
under this service, by the entry name its setting gives (``llm:<provider>`` for
the LLM key, see ``settings_registry.py``). The page can still set it; it just
can't read it back, and a copied settings file carries no secret.

:class:`KeyringStore` is the real thing; :class:`InMemoryKeyStore` is the fake
the tests inject, so the suite stays off the OS store entirely. ``keyring`` is
imported lazily, matching the client's lazy ``openai`` import, so the package
loads even where no keyring backend is configured.
"""

from __future__ import annotations

from typing import Protocol

from sprite_workbench.web.errors import Invalid

SERVICE = "asset-workbench"


class KeyStore(Protocol):
    """Get, set, and forget one entry's secret."""

    def get(self, entry: str) -> str | None: ...
    def set(self, entry: str, secret: str) -> None: ...
    def delete(self, entry: str) -> None: ...


class KeyringStore:
    """The real store, backed by the operating system's credential vault.

    Where no backend is usable (a headless box, a stripped container) a read
    answers "no secret" so the settings page still loads, and a write raises a
    ``ValueError`` the server turns into a readable 400 instead of a bare 500.
    """

    def get(self, entry: str) -> str | None:
        import keyring
        from keyring.errors import KeyringError

        try:
            return keyring.get_password(SERVICE, entry)
        except KeyringError:
            return None

    def set(self, entry: str, secret: str) -> None:
        import keyring
        from keyring.errors import KeyringError

        try:
            keyring.set_password(SERVICE, entry, secret)
        except KeyringError as exc:
            raise Invalid(
                "settings.keyring_store",
                "could not store the key in the OS keyring: {reason}",
                reason=str(exc),
            ) from exc

    def delete(self, entry: str) -> None:
        import keyring
        from keyring.errors import KeyringError, PasswordDeleteError

        try:
            keyring.delete_password(SERVICE, entry)
        except PasswordDeleteError:
            pass  # already absent is success enough
        except KeyringError as exc:
            raise Invalid(
                "settings.keyring_remove",
                "could not remove the key from the OS keyring: {reason}",
                reason=str(exc),
            ) from exc


class InMemoryKeyStore:
    """A keyring stand-in for the tests: nothing leaves the process."""

    def __init__(self) -> None:
        self._secrets: dict[str, str] = {}

    def get(self, entry: str) -> str | None:
        return self._secrets.get(entry)

    def set(self, entry: str, secret: str) -> None:
        self._secrets[entry] = secret

    def delete(self, entry: str) -> None:
        self._secrets.pop(entry, None)
