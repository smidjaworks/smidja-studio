"""The saved ComfyUI hosts and LLM connections: add, change, remove one, or put one in use.

Settings › ComfyUI and › LLM list them, and the status bar switches between them; one
of each is in use at a time (saved_connections.py). Each change answers the settings as
``GET /settings.json`` does. Putting another one in use, or moving the one in use, writes the
flat settings everything reads (``comfy_host``; ``llm_provider``, ``llm_base_url``,
``llm_model``) and drops what was asked of the one before: ComfyUI's health and node info, and
the connection check's answers. A host's key is kept for its address (``comfy:<url>``), a
connection's for its provider (``llm:<provider>``; a Custom one's for its address,
``providers.key_scope``), as ``POST /settings`` keeps them.
"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict

from .... import providers
from .... import saved_connections as saved
from ....checks import Scheduler
from ....services.comfy_service import ComfyService
from ....services.settings_answer import settings_answer
from ....services.settings_service import SettingsService
from ....settings_registry import BY_KEY
from ....web.deps import get_checks, get_comfy, get_settings

router = APIRouter()

# The checks that ask the host and the connection in use (checks/kinds.py).
COMFY_CHECK = "comfyui"
LLM_CHECK = "llm"


class HostBody(BaseModel):
    """A ComfyUI to keep: its name, its address, and the key a hosted one asks for."""

    model_config = ConfigDict(extra="forbid")

    name: str
    url: str
    key: str | None = None


class HostChange(BaseModel):
    """What changes of a saved host; a field left out stays. A key sent is kept for the
    address the host has after the change."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    url: str | None = None
    key: str | None = None


class ConnectionBody(BaseModel):
    """An LLM connection to keep: its name, provider, base URL, model, and the provider's key."""

    model_config = ConfigDict(extra="forbid")

    name: str
    provider: str
    base_url: str
    model: str = ""
    key: str | None = None


class ConnectionChange(BaseModel):
    """What changes of a saved connection; a field left out stays. A key sent is kept for the
    provider the connection has after the change."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    provider: str | None = None
    base_url: str | None = None
    model: str | None = None
    key: str | None = None


def _checked(key: str, value: object) -> str:
    """A value checked as the flat setting it becomes is (``comfy_host``, ``llm_base_url``)."""
    setting = BY_KEY[key]
    assert setting.check is not None  # every flat setting of a saved entry is on the form's list
    return str(setting.check(setting, value))


class _Moved:
    """Whether a change moved the host or connection in use, so what was asked of it is
    dropped once the change is written."""

    def __init__(self, settings: SettingsService, comfy: ComfyService, checks: Scheduler) -> None:
        self.settings, self.comfy, self.checks = settings, comfy, checks

    def write(self, change: Callable[[dict[str, object]], object]) -> dict[str, object]:
        before = self.settings.get()
        after = self.settings.rewrite(change)
        if before["comfy_host"] != after["comfy_host"]:
            self.comfy.forget()
            self.checks.forget(COMFY_CHECK)
        if any(before[k] != after[k] for k in ("llm_provider", "llm_base_url", "llm_model")):
            self.checks.forget(LLM_CHECK)
        return settings_answer(self.settings, after)


def _moved(
    settings: SettingsService = Depends(get_settings),
    comfy: ComfyService = Depends(get_comfy),
    checks: Scheduler = Depends(get_checks),
) -> _Moved:
    return _Moved(settings, comfy, checks)


# -- ComfyUI hosts


@router.post("/settings/comfy-hosts")
def add_host(body: HostBody, moved: _Moved = Depends(_moved)) -> dict[str, object]:
    name, url = saved.checked_name(body.name), _checked("comfy_host", body.url)
    moved.write(lambda s: saved.add_host(s, name, url))
    moved.settings.keep_secret("comfy_api_key", url, body.key or "")
    return settings_answer(moved.settings)


@router.put("/settings/comfy-hosts/{host_id}")
def edit_host(host_id: str, body: HostChange, moved: _Moved = Depends(_moved)) -> dict[str, object]:
    name = saved.checked_name(body.name) if body.name is not None else None
    url = _checked("comfy_host", body.url) if body.url is not None else None
    moved.write(lambda s: saved.edit_host(s, host_id, name, url))
    moved.settings.keep_secret(
        "comfy_api_key", saved.host(moved.settings.get(), host_id)["url"], body.key or ""
    )
    return settings_answer(moved.settings)


@router.delete("/settings/comfy-hosts/{host_id}")
def remove_host(host_id: str, moved: _Moved = Depends(_moved)) -> dict[str, object]:
    """A host not in use, and the key kept for its address."""
    url = saved.host(moved.settings.get(), host_id)["url"]
    moved.write(lambda s: saved.remove_host(s, host_id))
    moved.settings.forget("comfy_api_key", url)
    return settings_answer(moved.settings)


@router.post("/settings/comfy-hosts/{host_id}/use")
def use_host(host_id: str, moved: _Moved = Depends(_moved)) -> dict[str, object]:
    return moved.write(lambda s: saved.use_host(s, host_id))


@router.post("/settings/comfy-hosts/{host_id}/test")
def test_host(
    host_id: str,
    settings: SettingsService = Depends(get_settings),
    comfy: ComfyService = Depends(get_comfy),
) -> dict[str, object]:
    """Whether a saved host answers, as ``GET /comfy/health`` says it: the one in use asked
    afresh (the title bar follows), another one asked now and kept nowhere."""
    current = settings.get()
    url = saved.host(current, host_id)["url"]
    if current[saved.HOST_IN_USE] == host_id:
        return comfy.health(force=True)
    return comfy.probe(url)


# -- LLM connections


def _connection_fields(body: ConnectionBody | ConnectionChange) -> dict[str, str]:
    """The fields sent, each checked as the flat setting it becomes."""
    fields: dict[str, str] = {}
    if body.name is not None:
        fields["name"] = saved.checked_name(body.name)
    if body.provider is not None:
        fields["provider"] = _checked("llm_provider", body.provider)
    if body.base_url is not None:
        fields["base_url"] = _checked("llm_base_url", body.base_url)
    if body.model is not None:
        fields["model"] = _checked("llm_model", body.model)
    return fields


@router.post("/settings/llm-connections")
def add_connection(body: ConnectionBody, moved: _Moved = Depends(_moved)) -> dict[str, object]:
    f = _connection_fields(body)
    moved.write(
        lambda s: saved.add_connection(s, f["name"], f["provider"], f["base_url"], f["model"])
    )
    scope = providers.key_scope(f["provider"], f["base_url"])
    moved.settings.keep_secret("llm_api_key", scope, body.key or "")
    return settings_answer(moved.settings)


@router.put("/settings/llm-connections/{connection_id}")
def edit_connection(
    connection_id: str, body: ConnectionChange, moved: _Moved = Depends(_moved)
) -> dict[str, object]:
    fields = _connection_fields(body)
    moved.write(lambda s: saved.edit_connection(s, connection_id, fields))
    kept = saved.connection(moved.settings.get(), connection_id)
    scope = providers.key_scope(kept["provider"], kept["base_url"])
    moved.settings.keep_secret("llm_api_key", scope, body.key or "")
    return settings_answer(moved.settings)


@router.delete("/settings/llm-connections/{connection_id}")
def remove_connection(connection_id: str, moved: _Moved = Depends(_moved)) -> dict[str, object]:
    """A connection not in use, and its test; its provider's key stays (another may share it),
    a Custom one's goes with the last connection at its address."""
    gone = saved.connection(moved.settings.get(), connection_id)
    scope = providers.key_scope(gone["provider"], gone["base_url"])

    def change(s: dict[str, object]) -> None:
        saved.remove_connection(s, connection_id)
        tested = s.get("llm_tested")
        if isinstance(tested, dict):
            s["llm_tested"] = {k: v for k, v in tested.items() if k != connection_id}

    moved.write(change)
    left = saved.connections(moved.settings.get())
    if providers.takes_key(gone["provider"]) and all(
        providers.key_scope(c["provider"], c["base_url"]) != scope for c in left
    ):
        moved.settings.forget("llm_api_key", scope)
    return settings_answer(moved.settings)


@router.post("/settings/llm-connections/{connection_id}/use")
def use_connection(connection_id: str, moved: _Moved = Depends(_moved)) -> dict[str, object]:
    return moved.write(lambda s: saved.use_connection(s, connection_id))
