"""What the registries refuse. Each names what it is about, so a host can say no in its own words
and codes; the English here is for a traceback, not for a person."""

from __future__ import annotations


class LlmRegistryError(Exception):
    """Anything the provider or model registry refuses."""


class UnknownProvider(LlmRegistryError, KeyError):
    """A provider the registry does not list."""

    def __init__(self, provider: str) -> None:
        super().__init__(f"no provider {provider!r}")
        self.provider = provider

    def __str__(self) -> str:  # KeyError would quote the message again
        return self.args[0]


class BadRegistry(LlmRegistryError, ValueError):
    """The providers listed do not hold together (an id twice, an empty id)."""


class ListingFailed(LlmRegistryError, RuntimeError):
    """A provider's models could not be listed: not reachable, refused, or an answer of another
    shape. ``reason`` says what happened, in English."""

    def __init__(self, provider: str, reason: str) -> None:
        super().__init__(f"{provider}: {reason}")
        self.provider = provider
        self.reason = reason
