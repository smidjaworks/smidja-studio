"""Builds a prompt-forge client from the settings.

The board chat's turn takes a PydanticAI model instead (``model``, built by ``llm_models``;
docs/adr/0001), audited the same way.

A factory rather than a held client, so a settings change (a new model, a new
base URL) takes effect on the next generation without a restart. The active
provider's key is fetched from the keyring (through the settings) and handed
to the factory as ``llm_api_key`` -- the factory never sees the keyring, so a
test factory that ignores the key still works. Tests pass their own factory to
keep off the network, and settings with their own keystore to keep off the OS vault.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from contextlib import contextmanager

from sprite_workbench.web.errors import Invalid, error_body
from workbench_audit import audited_calls

from .. import providers
from .llm_models import AuditedModel, Builder, built
from .settings_service import SettingsService


def _elapsed_ms(started: float) -> int:
    return round((time.perf_counter() - started) * 1000)


# A reachability check should answer in seconds, not wait out the SDK's
# ten-minute timeout and two retries against a host that isn't there.
TEST_TIMEOUT_S = 20
TEST_MAX_RETRIES = 0


def _default_factory(settings: dict):
    from prompt_forge import Client

    return Client(
        model=settings["llm_model"],
        base_url=settings["llm_base_url"],
        api_key=settings["llm_api_key"] or None,
        timeout=settings.get("llm_timeout"),
        max_retries=settings.get("llm_max_retries"),
    )


def _cause(exc: BaseException) -> str:
    """The most specific message down an exception's cause chain."""
    inner = exc
    while inner.__cause__ is not None:
        inner = inner.__cause__
    text = str(inner).strip()
    return text if inner is not exc and text else ""


def _sdk_error(exc: BaseException) -> BaseException:
    """The SDK's own error under PydanticAI's, when there is one: it says more."""
    from pydantic_ai.exceptions import ModelAPIError

    inner = exc
    while isinstance(inner, ModelAPIError) and inner.__cause__ is not None:
        inner = inner.__cause__
    return inner


def describe_failure(
    exc: Exception, *, provider: str, base_url: str, model: str, timeout: float
) -> tuple[str, str]:
    """Turn what the SDK (or PydanticAI over it) raised into ``(headline, hint)`` a person can
    act on.

    The SDK's own text is terse ("Connection error.") or raw JSON, so classify
    by exception type and say what was tried and what to check. Anything not
    recognised falls back to its type and message rather than being hidden.
    """
    label = providers.label_of(provider) or provider or "the provider"
    try:
        import openai
    except ImportError:  # the SDK is a hard dependency, but never mask the real error
        return f"{type(exc).__name__}: {exc}", ""
    exc = _sdk_error(exc)  # type: ignore[assignment] -- an exception all the same

    if isinstance(exc, openai.APITimeoutError):
        return (
            f"No reply from {base_url} within {timeout:g}s",
            "The server may still be loading the model, or the URL is wrong.",
        )
    if isinstance(exc, openai.APIConnectionError):
        cause = _cause(exc)
        return (
            f"Couldn't reach {base_url}" + (f" ({cause})" if cause else ""),
            "Is the server running? Check the host and port; OpenAI-style "
            "endpoints usually end in /v1.",
        )
    if isinstance(exc, (openai.AuthenticationError, openai.PermissionDeniedError)):
        return (
            f"{label} rejected the API key (HTTP {exc.status_code})",
            "Check the key is current and belongs to this provider, then type it again.",
        )
    if isinstance(exc, openai.NotFoundError):
        return (
            f"Model '{model}' or the endpoint wasn't found at {base_url} (HTTP 404)",
            "Check the model name against what the server offers, and that the base URL ends in /v1.",
        )
    if isinstance(exc, openai.RateLimitError):
        return (
            f"{label} is rate limiting this key or it is out of quota (HTTP 429)",
            "Wait a moment, or check the plan and billing for the account.",
        )
    if isinstance(exc, openai.APIStatusError):
        detail = (exc.message or "").strip()
        return f"HTTP {exc.status_code}: {detail or 'the server refused the request'}", ""
    return _described_by_pydantic_ai(exc, label, base_url, model, timeout)


def _described_by_pydantic_ai(
    exc: BaseException, label: str, base_url: str, model: str, timeout: float
) -> tuple[str, str]:
    """PydanticAI's own errors, when no SDK error lies under them."""
    from pydantic_ai.exceptions import ModelHTTPError, ModelTimeoutError

    if isinstance(exc, ModelTimeoutError):
        return (
            f"No reply from {base_url} within {timeout:g}s",
            "The server may still be loading the model, or the URL is wrong.",
        )
    if not isinstance(exc, ModelHTTPError):
        return f"{type(exc).__name__}: {exc}", ""
    if exc.status_code in (401, 403):
        return (
            f"{label} rejected the API key (HTTP {exc.status_code})",
            "Check the key is current and belongs to this provider, then type it again.",
        )
    if exc.status_code == 404:
        return (
            f"Model '{model}' or the endpoint wasn't found at {base_url} (HTTP 404)",
            "Check the model name against what the server offers, and that the base URL "
            "ends in /v1.",
        )
    return f"HTTP {exc.status_code}: {_said_by(exc.body)}", ""


def _said_by(body: object) -> str:
    """What an error's body says, as a line."""
    if isinstance(body, dict):
        inner = body.get("error")
        message = body.get("message") or (inner.get("message") if isinstance(inner, dict) else None)
        if isinstance(message, str) and message.strip():
            return message.strip()
    return "the server refused the request"


class LlmError(RuntimeError):
    """The writer's model could not be used; the message says what was tried and what to check."""


def _from_the_sdk(exc: BaseException) -> bool:
    """Whether the model's client (the SDK, or PydanticAI over it) raised this."""
    from pydantic_ai.exceptions import ModelAPIError

    try:
        import openai
    except ImportError:
        return isinstance(exc, ModelAPIError)
    return isinstance(exc, (openai.OpenAIError, ModelAPIError))


def refuses_tools(exc: BaseException) -> bool:
    """Whether a model's request failed because the model will not be offered tools: a 400
    that names them, from any provider."""
    from pydantic_ai.exceptions import ModelHTTPError

    if not isinstance(exc, ModelHTTPError) or exc.status_code != 400:
        return False
    return "tool" in f"{exc.body} {exc.message}".lower()


class LlmService:
    """Hands out a completer built from the current settings."""

    def __init__(
        self,
        settings: SettingsService,
        factory: Callable[[dict], object] | None = None,
        builder: Builder | None = None,
    ) -> None:
        self._settings = settings
        self._factory = factory or _default_factory
        self._builder = builder or built

    def model(
        self, provider: str | None = None, model: str | None = None, *, use: str
    ) -> AuditedModel:
        """A PydanticAI model on the settings' model, or on ``model`` of ``provider`` (picked as
        :meth:`completer` picks it), each request a line in the audit trail filed under ``use``
        (which part of the workbench asked: ``board.chat``)."""
        current = self._resolved(provider, model)
        built_model = self._builder(current)
        return AuditedModel(built_model, current["llm_model"], current["llm_provider"], use)

    def completer(self, provider: str | None = None, model: str | None = None):
        """A client on the settings' model, or on ``model`` of ``provider``."""
        current = self._resolved(provider, model)
        return self._audited(self._factory(current), current)

    def _resolved(self, provider: str | None, model: str | None) -> dict:
        """The settings with ``provider`` and ``model`` in place, and that provider's key.
        Another provider than the settings' is reached at its own base URL, never the saved
        one, so its key goes only where it belongs."""
        current = dict(self._settings.get())
        if provider and provider != current["llm_provider"]:
            current["llm_provider"] = provider
            current["llm_base_url"] = providers.base_url_of(provider)
            if not current["llm_base_url"]:
                raise Invalid(
                    "llm.no_base_url",
                    "{provider} has no base URL of its own; choose it in settings first",
                    provider=providers.label_of(provider) or provider,
                )
        if model:
            current["llm_model"] = model
        if not current["llm_model"]:
            raise Invalid("llm.no_model_set", "no LLM model set; choose one in settings")
        current["llm_api_key"] = self._settings.secret("llm_api_key", current["llm_provider"])
        return current

    def _audited(self, client, current: dict):

        # Every call to the writer's model is audited: which model, how much was sent, how long,
        # and the tokens it took when the server says (the trail adds them to its counters).
        def said(messages, *_, **__) -> str:
            sent = sum(
                len(m.get("content") or "") for m in messages if isinstance(m.get("content"), str)
            )
            return f"{current['llm_model']} · {sent} chars in"

        def tokens() -> dict:
            usage = getattr(client, "usage", None)
            if not isinstance(usage, dict):
                return {"model": current["llm_model"]}
            return {
                "model": current["llm_model"],
                "tokens_in": usage.get("prompt_tokens") or 0,
                "tokens_out": usage.get("completion_tokens") or 0,
            }

        def replied(reply) -> str:
            out = tokens().get("tokens_out")
            return f"{out} tokens out" if out is not None else f"{len(reply or '')} chars out"

        def called(reply) -> str:
            asked = ", ".join(call.name for call in reply.calls) or "no tools"
            return f"{replied(reply.text)} · {asked}"

        return audited_calls(
            client,
            "llm",
            {
                "complete": {"target": said, "outcome": replied, "after": tokens},
                "stream": {"target": said, "streams": True, "after": tokens},
                "complete_tools": {"target": said, "outcome": called, "after": tokens},
            },
        )

    @contextmanager
    def explaining(self):
        """Run a call to the model so that an SDK failure reaches the page as a sentence.

        Without it a dead host is "internal error: APIConnectionError: Connection error." with
        a 500; with it, the same words the settings test gives ("Couldn't reach ...", and what
        to check). Anything that is not the SDK's (a bad request of ours) passes through as it was.
        """
        from prompt_forge import ToolsRefused

        try:
            yield
        except Exception as exc:
            if isinstance(exc, ToolsRefused) or refuses_tools(exc):
                raise Invalid(
                    "llm.no_tools",
                    "{model} cannot call tools; choose a model that can (Qwen 3, Llama 3.1 or "
                    "newer, GPT-4.1) in settings",
                    model=self._settings.get()["llm_model"],
                ) from None
            if not _from_the_sdk(exc):
                raise
            current = self._settings.get()
            error, hint = describe_failure(
                exc,
                provider=current["llm_provider"],
                base_url=current["llm_base_url"],
                model=current["llm_model"],
                timeout=current["llm_timeout"],
            )
            raise LlmError(f"{error}. {hint}" if hint else error) from exc

    def test(self, overrides: dict | None = None) -> dict:
        """Try one tiny completion against the given (or saved) settings.

        A reachability check for the settings dialog, so a failure here is a
        result the page shows rather than a server error -- it never raises,
        returning ``{"ok": False, "error": {code, message, ...}}`` instead. ``overrides`` carries
        whatever the form holds (base URL, model, provider), so a user can test
        before saving; the key resolves to a freshly typed one when the form has
        one, else the keyring key for the provider, matching the save rule that a
        blank key keeps the stored one.
        """
        overrides = overrides or {}
        current = dict(self._settings.get())
        for key, value in overrides.items():
            if key != "llm_api_key" and value is not None:
                current[key] = value
        provider = current.get("llm_provider") or ""
        typed = overrides.get("llm_api_key")
        stored = self._settings.secret("llm_api_key", provider)
        # A stored key goes only to a URL the user already trusted with it: the
        # saved one or the provider's own. Otherwise a form value pointing at
        # some other host would carry the key off the machine.
        withheld = bool(
            stored and not typed and not self._trusts(provider, current.get("llm_base_url") or "")
        )
        current["llm_api_key"] = typed or ("" if withheld else stored)
        if not current.get("llm_model"):
            return {
                "ok": False,
                "error": error_body("llm.no_model", "no LLM model set; choose one above"),
            }
        if withheld:
            return {
                "ok": False,
                "error": error_body(
                    "llm.key_withheld",
                    "The stored key is not sent to a base URL that hasn't been saved",
                ),
                "hint": "Save the settings first, or type the key above to test this URL.",
            }
        if providers.needs_key(provider) and not current["llm_api_key"]:
            label = providers.label_of(provider)
            return {
                "ok": False,
                "error": error_body(
                    "llm.no_key",
                    f"{label} needs an API key, and none is typed or stored",
                    {"provider": label},
                ),
                "hint": "Enter the key above, then test again.",
            }
        # Answer fast: a dead host should fail in seconds, not minutes.
        current["llm_timeout"] = TEST_TIMEOUT_S
        current["llm_max_retries"] = TEST_MAX_RETRIES

        started = time.perf_counter()
        try:
            completer = self._factory(current)
            completer.complete([{"role": "user", "content": "ping"}])
        except Exception as exc:  # noqa: BLE001 -- any failure is the test's result
            error, hint = describe_failure(
                exc,
                provider=provider,
                base_url=current.get("llm_base_url") or "",
                model=current["llm_model"],
                timeout=TEST_TIMEOUT_S,
            )
            result = {
                "ok": False,
                "error": error_body("upstream.llm", error),
                "ms": _elapsed_ms(started),
            }
            if hint:
                result["hint"] = hint
            return result
        return {"ok": True, "model": current["llm_model"], "ms": _elapsed_ms(started)}

    def _trusts(self, provider: str, base_url: str) -> bool:
        saved = self._settings.get()
        known = {providers.base_url_of(provider)}
        if saved["llm_provider"] == provider:
            known.add(saved["llm_base_url"])
        return base_url.rstrip("/") in {u.rstrip("/") for u in known if u}

    def defaults(self) -> dict:
        """The model/target/url the prompts stage should default its form to."""
        current = self._settings.get()
        return {
            "model": current["llm_model"],
            "base_url": current["llm_base_url"],
            "target_model": current["target_model"],
        }
