"""Where the LLM keys live: the OS keyring, one entry per provider.

A key never touches ``settings.json`` -- it goes to the platform credential
store (Windows Credential Manager, macOS Keychain, the Secret Service on Linux)
under this service, keyed by provider. The page can still set it; it just can't
read it back, and a copied settings file carries no secret.

:class:`KeyringStore` is the real thing; :class:`InMemoryKeyStore` is the fake
the tests inject, so the suite stays off the OS store entirely. ``keyring`` is
imported lazily, matching the client's lazy ``openai`` import, so the package
loads even where no keyring backend is configured.
"""

from __future__ import annotations

from typing import Protocol

SERVICE = "asset-workbench"


def _username(provider: str) -> str:
    return f"llm:{provider}"


class KeyStore(Protocol):
    """Get, set, and forget a provider's key."""

    def get(self, provider: str) -> str | None: ...
    def set(self, provider: str, key: str) -> None: ...
    def delete(self, provider: str) -> None: ...


class KeyringStore:
    """The real store, backed by the operating system's credential vault."""

    def get(self, provider: str) -> str | None:
        import keyring

        return keyring.get_password(SERVICE, _username(provider))

    def set(self, provider: str, key: str) -> None:
        import keyring

        keyring.set_password(SERVICE, _username(provider), key)

    def delete(self, provider: str) -> None:
        import keyring
        from keyring.errors import PasswordDeleteError

        try:
            keyring.delete_password(SERVICE, _username(provider))
        except PasswordDeleteError:
            pass  # already absent is success enough


class InMemoryKeyStore:
    """A keyring stand-in for the tests: nothing leaves the process."""

    def __init__(self) -> None:
        self._keys: dict[str, str] = {}

    def get(self, provider: str) -> str | None:
        return self._keys.get(provider)

    def set(self, provider: str, key: str) -> None:
        self._keys[provider] = key

    def delete(self, provider: str) -> None:
        self._keys.pop(provider, None)
