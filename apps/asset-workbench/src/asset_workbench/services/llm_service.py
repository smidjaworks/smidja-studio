"""Hands out the writer's model from the settings (docs/adr/0001).

The board chat's turn takes a PydanticAI model (``model``); every other call (prompts, tags, looks,
story, build) a :class:`~.llm_models.Completer` over the same model (``completer``), prompt-forge's
``complete``/``stream`` duck type. Both are audited per request and name their *use*.

Built on each call rather than held, so a settings change (a new model, a new base URL) takes
effect on the next generation without a restart. The active provider's key is fetched from the
keyring (through the settings) and handed to the builder as ``llm_api_key``, and the use as
``llm_use`` -- the builder never sees the keyring, so a test builder that ignores the key still
works, and may answer each use with its own fake. Tests pass their own builder to keep off the
network, and settings with their own keystore to keep off the OS vault.
"""

from __future__ import annotations

import re
import time
import types
from contextlib import contextmanager

from sprite_workbench.web.errors import Invalid, error_body

from .. import clock, providers, saved_connections
from .llm_models import TEMPERATURE, USES, AuditedModel, Builder, Completer, built
from .model_service import ModelService
from .settings_service import SettingsService


def _elapsed_ms(started: float) -> int:
    return round((time.perf_counter() - started) * 1000)


# A reachability check should answer in seconds, not wait out the SDK's
# ten-minute timeout and two retries against a host that isn't there.
TEST_TIMEOUT_S = 20
TEST_MAX_RETRIES = 0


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


def _sdks() -> list[types.ModuleType]:
    """The model SDKs the app speaks through (OpenAI's, Anthropic's): their errors share names."""
    found: list[types.ModuleType] = []
    for name in ("openai", "anthropic"):
        try:
            found.append(__import__(name))
        except ImportError:  # a hard dependency, but never mask the real error
            continue
    return found


def _is(exc: BaseException, name: str) -> bool:
    """Whether ``exc`` is the error any SDK calls ``name`` (``APITimeoutError``, ...)."""
    return any(isinstance(exc, getattr(sdk, name)) for sdk in _sdks() if hasattr(sdk, name))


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
    openai_style = providers.api_of(provider) == "openai"
    exc = _sdk_error(exc)  # type: ignore[assignment] -- an exception all the same

    if _is(exc, "APITimeoutError"):
        return (
            f"No reply from {base_url} within {timeout:g}s",
            "The server may still be loading the model, or the URL is wrong.",
        )
    if _is(exc, "APIConnectionError"):
        cause = _cause(exc)
        return (
            f"Couldn't reach {base_url}" + (f" ({cause})" if cause else ""),
            "Is the server running? Check the host and port"
            + ("; OpenAI-style endpoints usually end in /v1." if openai_style else "."),
        )
    if _is(exc, "AuthenticationError") or _is(exc, "PermissionDeniedError"):
        return (
            f"{label} rejected the API key (HTTP {getattr(exc, 'status_code', '?')})",
            "Check the key is current and belongs to this provider, then type it again.",
        )
    if _is(exc, "NotFoundError"):
        return _not_found(model, base_url, openai_style)
    if _is(exc, "RateLimitError"):
        return (
            f"{label} is rate limiting this key or it is out of quota (HTTP 429)",
            "Wait a moment, or check the plan and billing for the account.",
        )
    if _is(exc, "APIStatusError"):
        detail = (getattr(exc, "message", "") or "").strip()
        status = getattr(exc, "status_code", "?")
        return f"HTTP {status}: {detail or 'the server refused the request'}", ""
    return _described_by_pydantic_ai(exc, label, base_url, model, timeout, openai_style)


def _not_found(model: str, base_url: str, openai_style: bool) -> tuple[str, str]:
    return (
        f"Model '{model}' or the endpoint wasn't found at {base_url} (HTTP 404)",
        "Check the model name against what the server offers"
        + (", and that the base URL ends in /v1." if openai_style else "."),
    )


def _described_by_pydantic_ai(
    exc: BaseException,
    label: str,
    base_url: str,
    model: str,
    timeout: float,
    openai_style: bool = True,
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
        return _not_found(model, base_url, openai_style)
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

    return isinstance(exc, ModelAPIError) or _is(exc, "OpenAIError") or _is(exc, "AnthropicError")


# How a provider says a model takes no tools, beside the word "tool": Ollama's "does not support
# tools", OpenAI-compatible servers' "tools are not supported", "tool use is not available".
NO_TOOLS = re.compile(r"not supported|does not support|doesn't support|unsupported|not available")


def refuses_tools(exc: BaseException) -> bool:
    """Whether a model's request failed because the model will not be offered tools: a 400
    that names tools and says they are not supported, from any provider. A 400 that only names
    a tool (a malformed history: "role 'tool' must follow 'tool_calls'") is not one."""
    from pydantic_ai.exceptions import ModelHTTPError

    if not isinstance(exc, ModelHTTPError) or exc.status_code != 400:
        return False
    said = f"{exc.body} {exc.message}".lower()
    return "tool" in said and NO_TOOLS.search(said) is not None


class LlmService:
    """Hands out the writer's model, built from the current settings."""

    def __init__(self, settings: SettingsService, builder: Builder | None = None) -> None:
        self._settings = settings
        self._builder = builder or built

    def model(
        self, provider: str | None = None, model: str | None = None, *, use: str
    ) -> AuditedModel:
        """A PydanticAI model on the settings' model, or on ``model`` of ``provider`` (picked as
        :meth:`completer` picks it), each request a line in the audit trail filed under ``use``
        (which part of the workbench asked: ``board.chat``)."""
        if use not in USES:
            raise ValueError(f"{use!r} is not a use of a model (llm_models.USES)")
        current = self._resolved(provider, model)
        built_model = self._builder({**current, "llm_use": use})
        return AuditedModel(built_model, current["llm_model"], current["llm_provider"], use)

    def completer(
        self, provider: str | None = None, model: str | None = None, *, use: str
    ) -> Completer:
        """prompt-forge's ``complete``/``stream`` on the settings' model (or ``model`` of
        ``provider``), audited as :meth:`model` is, under ``use``. A model that refuses
        sampling settings (the catalog's ``temperature: no``) is sent none."""
        audited = self.model(provider, model, use=use)
        return Completer(audited, self._temperature(audited.provider_id, audited.model))

    def _temperature(self, provider: str, model: str) -> float | None:
        sampling = ModelService(self._settings).capabilities(provider, model).sampling
        return TEMPERATURE if sampling else None

    def _resolved(self, provider: str | None, model: str | None) -> dict:
        """The settings with ``provider`` and ``model`` in place, and that provider's key.
        Another provider than the settings' is reached at its saved connection's base URL, else
        at its own, never the one in use, so its key goes only where it belongs."""
        current = dict(self._settings.get())
        if provider and provider != current["llm_provider"]:
            saved = saved_connections.connection_of(current, provider)
            current["llm_provider"] = provider
            current["llm_base_url"] = (saved["base_url"] if saved else "") or (
                providers.base_url_of(provider)
            )
            if saved and saved["model"] and not model:
                current["llm_model"] = saved["model"]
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
        current["llm_api_key"] = self._settings.llm_key(
            current["llm_provider"], current["llm_base_url"]
        )
        return current

    @contextmanager
    def explaining(self, provider: str | None = None, model: str | None = None):
        """Run a call to the model so that an SDK failure reaches the page as a sentence.

        Without it a dead host is "internal error: APIConnectionError: Connection error." with
        a 500; with it, the same words the settings test gives ("Couldn't reach ...", and what
        to check). ``provider`` and ``model`` are the ones the call was made on, picked as
        :meth:`model` picks them (none: the settings'). Anything that is not the SDK's (a bad request of ours) passes through as it was.
        """
        try:
            yield
        except Exception as exc:
            if refuses_tools(exc):
                raise Invalid(
                    "llm.no_tools",
                    "{model} cannot call tools; choose a model that can (Qwen 3, Llama 3.1 or "
                    "newer, GPT-4.1) in settings",
                    model=self._resolved(provider, model)["llm_model"],
                ) from None
            if not _from_the_sdk(exc):
                raise
            current = self._resolved(provider, model)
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

        A reachability check for the settings page, so a failure here is a
        result the page shows rather than a server error -- it never raises,
        returning ``{"ok": False, "error": {code, message, ...}}`` instead. ``overrides`` carries
        whatever the form holds (base URL, model, provider), so a user can test
        before saving; the key resolves to a freshly typed one when the form has
        one, else the keyring key for the provider, matching the save rule that a
        blank key keeps the stored one.
        """
        overrides = dict(overrides or {})
        current = dict(self._settings.get())
        # A saved connection named (its row's *test*): its fields, under what the form sent.
        connection_id = overrides.pop("llm_connection", None)
        if connection_id:
            saved = saved_connections.connection(current, connection_id)
            current["llm_provider"] = saved["provider"]
            current["llm_base_url"] = saved["base_url"]
            current["llm_model"] = saved["model"]
        for key, value in overrides.items():
            if key != "llm_api_key" and value is not None:
                current[key] = value
        provider = current.get("llm_provider") or ""
        typed = overrides.get("llm_api_key")
        stored = self._settings.llm_key(provider, current.get("llm_base_url") or "")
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
            # Not audited: a check of the settings, not a use of the model.
            completer = Completer(
                self._builder({**current, "llm_use": ""}),
                self._temperature(provider, current["llm_model"]),
            )
            completer.complete([{"role": "user", "content": "ping"}])
        except Exception as exc:  # noqa: BLE001 -- any failure is the test's result
            self._remember_test(provider, current, connection_id, ok=False)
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
        self._remember_test(provider, current, connection_id, ok=True)
        return {"ok": True, "model": current["llm_model"], "ms": _elapsed_ms(started)}

    def _remember_test(
        self, provider: str, current: dict[str, object], connection: str | None, *, ok: bool
    ) -> None:
        """What an attempt showed of ``connection`` (else of ``provider``'s), kept in
        ``llm_tested`` for the board chat's picker and the connection's row: whether it answered,
        when, which model, and at which URL (the form's). Only an attempt is kept; a refusal
        before one (no model, no key) leaves the record alone."""
        base_url = str(current.get("llm_base_url") or "")
        if connection is None and not self._is_its_connection(provider, base_url):
            return  # values typed for a connection not saved yet: nobody's record
        record = {
            "ok": ok,
            "at": clock.now(),
            "model": current["llm_model"],
            "base_url": base_url,
        }
        ModelService(self._settings).remember_test(provider, record, connection)

    def _is_its_connection(self, provider: str, base_url: str) -> bool:
        """Whether a test of ``provider`` at ``base_url`` belongs to the connection it is kept
        under (``saved_connections.tested_key``): one at that URL, or none of it is saved."""
        saved = saved_connections.connection_of(self._settings.get(), provider)
        return saved is None or saved["base_url"].rstrip("/") == base_url.rstrip("/")

    def _trusts(self, provider: str, base_url: str) -> bool:
        """Whether a stored key may go to ``base_url``: the provider's own, or one a saved
        connection of it is at (saving it there trusted it with the key). A key kept by address
        (``providers.key_scope``) was found under this one, so it was given for it."""
        if providers.takes_key(provider):
            return True
        saved = self._settings.get()
        known = {providers.base_url_of(provider)}
        if saved["llm_provider"] == provider:
            known.add(saved["llm_base_url"])
        known |= {
            c["base_url"] for c in saved_connections.connections(saved) if c["provider"] == provider
        }
        return base_url.rstrip("/") in {u.rstrip("/") for u in known if u}

    def defaults(self) -> dict:
        """The model/target/url the prompts stage should default its form to."""
        current = self._settings.get()
        return {
            "model": current["llm_model"],
            "base_url": current["llm_base_url"],
            "target_model": current["target_model"],
        }
