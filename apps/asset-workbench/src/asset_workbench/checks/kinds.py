"""The workbench's own checks: ComfyUI, the writer's LLM, the board chat's web search and the voice
server, one provider each on a :class:`~asset_workbench.checks.CheckRegistry` (docs/spec/checks.md).

Each asks what settings › connections' *test* asks, the same way, so a check and a test say the
same thing and leave the same record: the LLM's is ``LlmService.test`` on the saved settings
(one tiny completion, kept in ``llm_tested``, which the page's model state reads), ComfyUI's its
health asked afresh (the answer the title bar's mark reads), the web search's the provider's
own health (kept in ``search_tested``). A check's id is its section's in settings, and
``check_every`` keeps the person's interval for it, only where it differs from the default.
Each is asked once as the server starts, when it has the model, key or address it needs; then:

- ComfyUI every minute (it is on this computer, and asking costs nothing);
- the LLM every 5 minutes when it is asked with no key (a local server), not again when its
  provider needs one or a Custom connection was given one (a hosted provider: each check is a
  request that may be billed);
- the web search every 15 minutes for smidja-search (your own service), not again for
  Tavily (a hosted search on a key);
- the voice server every 5 minutes, and at the start only once it was given its folder or another
  address (until then nobody said there is one).

A new kind is one more provider added in :func:`app_checks`.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping

from workbench_voice import ADDRESS as VOICE_ADDRESS

from sprite_workbench.web.errors import error_body
from workbench_websearch import PROVIDERS as SEARCH_PROVIDERS
from workbench_websearch import UnknownProvider

from .. import providers, saved_connections
from ..feature_registry import VOICES
from ..services.comfy_service import ComfyService
from ..services.feature_service import FeatureService
from ..services.llm_service import LlmService
from ..services.search_check import ask_search, configured
from ..services.settings_service import SettingsService
from ..services.voice_server import VoiceServer
from . import INTERVALS, Check, CheckRegistry, Outcome

# The setting the person's intervals are kept in (settings_registry.py).
EVERY = "check_every"

# The defaults, in minutes (the module's docstring says why).
COMFY_EVERY = 1
LOCAL_LLM_EVERY = 5
OWN_SEARCH_EVERY = 15
VOICE_EVERY = 5


def every_of(settings: SettingsService) -> Callable[[Check], int]:
    """The interval in force for a check: the person's (``check_every``), else its default."""

    def every(check: Check) -> int:
        kept = settings.get().get(EVERY)
        chosen = kept.get(check.id) if isinstance(kept, Mapping) else None
        return chosen if isinstance(chosen, int) and chosen in INTERVALS else check.every

    return every


def app_checks(
    settings: SettingsService,
    llm: LlmService,
    comfy: ComfyService,
    features: FeatureService,
    voice: VoiceServer,
) -> CheckRegistry:
    """The registry of the workbench's checks."""
    registry = CheckRegistry()
    registry.add(lambda: _comfy(comfy))
    registry.add(lambda: _llm(settings, llm))
    registry.add(lambda: _web_search(settings, features))
    registry.add(lambda: _voice_server(settings, features, voice))
    return registry


def _comfy(comfy: ComfyService) -> Iterator[Check]:
    def run() -> Outcome:
        answer = comfy.health(force=True)
        if answer["ok"]:
            return Outcome(True, f"ComfyUI {answer.get('version') or ''}".strip())
        error = answer["error"]
        return Outcome(False, str(error.get("message") or ""), error)

    yield Check("comfyui", "comfy", "ComfyUI", run, every=COMFY_EVERY, what="asks for its version")


def _llm(settings: SettingsService, llm: LlmService) -> Iterator[Check]:
    """The saved connection in use, named by its provider and its name when that says more."""
    current = settings.get()
    provider = current["llm_provider"]
    needs_key = providers.needs_key(provider)

    def has_key() -> bool:
        return bool(settings.llm_key(provider, current["llm_base_url"]))

    paid = needs_key or (providers.takes_key(provider) and has_key())
    label = providers.label_of(provider) or provider
    in_use = saved_connections.connection(current, current[saved_connections.CONNECTION_IN_USE])
    if in_use["name"] and in_use["name"] != label:
        label = f"{label} · {in_use['name']}"

    def run() -> Outcome:
        answer = llm.test()
        if answer["ok"]:
            return Outcome(True, str(answer.get("model") or ""))
        error = answer["error"]
        said = str(error.get("message") or "")
        hint = answer.get("hint")
        return Outcome(False, f"{said}. {hint}" if hint else said, error)

    def is_set_up() -> bool:
        return bool(current["llm_model"]) and (not needs_key or has_key())

    yield Check(
        "llm",
        "llm",
        f"LLM · {label}",
        run,
        every=0 if paid else LOCAL_LLM_EVERY,
        what="asks the model for one short word",
        paid=paid,
        is_set_up=is_set_up,
    )


def _web_search(settings: SettingsService, features: FeatureService) -> Iterator[Check]:
    if not features.state().is_enabled("web-search"):
        return
    try:
        provider = SEARCH_PROVIDERS.get(settings.get()["search_provider"])
    except UnknownProvider:
        return

    def run() -> Outcome:
        _, health = ask_search(settings, provider)
        if health.status == "down":
            why = health.detail or "no answer"
            error = error_body(
                "web.search_down",
                f"{provider.label} does not answer: {why}",
                {"provider": provider.label, "why": why},
            )
            return Outcome(False, str(error["message"]), error)
        return Outcome(True, health.detail or health.status)

    def is_set_up() -> bool:
        _, key, address = configured(settings, provider)
        return bool(key or not provider.needs_key) and bool(address or not provider.needs_address)

    yield Check(
        "web_search",
        "websearch",
        f"web search · {provider.label}",
        run,
        every=0 if provider.sends_queries_away else OWN_SEARCH_EVERY,
        what="asks whether it answers; searches nothing",
        is_set_up=is_set_up,
    )


def _voice_server(
    settings: SettingsService, features: FeatureService, voice: VoiceServer
) -> Iterator[Check]:
    if not features.state().is_enabled(VOICES):
        return

    def run() -> Outcome:
        health = voice.health()
        if health.status == "ok":
            return Outcome(True, "")
        error = error_body(
            "voice.server_down",
            f"the voice server cannot be used: {health.detail}",
            {"why": health.detail},
        )
        return Outcome(False, str(error["message"]), error)

    def is_set_up() -> bool:
        saved = settings.get()
        return bool(saved["voice_folder"]) or saved["voice_address"] != VOICE_ADDRESS

    yield Check(
        "voice_server",
        "voice",
        "voice server",
        run,
        every=VOICE_EVERY,
        what="asks whether it answers; makes no sound",
        is_set_up=is_set_up,
    )
