"""The ComfyUI hosts and LLM connections kept in the settings, exactly one of each in use.

``comfy_hosts`` (``[{id, name, url}]``) and ``llm_connections`` (``[{id, name, provider,
base_url, model}]``) are what settings › ComfyUI and › LLM list; ``comfy_host_id`` and
``llm_connection_id`` name the one in use. Everything that renders or asks a model still reads
the flat settings (``comfy_host``; ``llm_provider``, ``llm_base_url``, ``llm_model``): choosing
an entry writes them from it (:func:`use_host`, :func:`use_connection`), and the flat settings are
the truth for the entry in use. So a file written before the lists, or a flat setting changed
through ``POST /settings``, is read as the entry in use (:func:`settle`): a flat value another
entry already holds puts that one in use, any other is written into the one in use.

``pipeline_hosts`` names the saved host a pipeline runs on when that is not simply the one in
use (:func:`pipeline_host`); a pipeline it does not name follows the host in use, as all did.

Keys stay where they were: a host's in the keyring under ``comfy:<url>``, a provider's under
``llm:<provider>``. Two connections of one provider share its key; a second account of one
provider is a connection of ``custom`` at that provider's address, whose key is kept for that
address alone (``llm:custom@<base url>``, ``providers.key_scope``).

Pure: a settings dict in, changed in place; settings.py settles each load, the routes change one
under the settings service's lock (``SettingsService.rewrite``).
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import TypedDict, cast
from urllib.parse import urlsplit

from sprite_workbench.web.errors import Conflict, Exists, Invalid, Missing

from . import providers

HOSTS = "comfy_hosts"
HOST_IN_USE = "comfy_host_id"
PIPELINE_HOSTS = "pipeline_hosts"
CONNECTIONS = "llm_connections"
CONNECTION_IN_USE = "llm_connection_id"
# The id of the host a file written before the list had; a connection seeded from such a file is
# named by its provider, so what that file's ``llm_tested`` kept per provider is its record.
FIRST_HOST = "comfy-1"


class ComfyHost(TypedDict):
    id: str
    name: str
    url: str


class LlmConnection(TypedDict):
    id: str
    name: str
    provider: str
    base_url: str
    model: str


HOST_FIELDS = ("id", "name", "url")
CONNECTION_FIELDS = ("id", "name", "provider", "base_url", "model")


def new_id() -> str:
    return uuid.uuid4().hex[:8]


def is_here(url: str) -> bool:
    """Whether a host is on this computer, by its address."""
    return urlsplit(url).hostname in ("127.0.0.1", "localhost", "0.0.0.0", "::1")


def host_name(url: str) -> str:
    """A host's first name: *this PC* for one on this computer, *Comfy Cloud*, else its address."""
    if is_here(url):
        return "this PC"
    netloc = urlsplit(url).netloc
    return "Comfy Cloud" if netloc == "cloud.comfy.org" else netloc or url


def _entries(value: object, fields: tuple[str, ...]) -> list[dict[str, str]]:
    """The well-formed entries of a hand-edited list, each id once; the rest is dropped."""
    kept: list[dict[str, str]] = []
    for entry in value if isinstance(value, list) else []:
        if not isinstance(entry, Mapping) or not all(isinstance(entry.get(f), str) for f in fields):
            continue
        if entry["id"] and all(other["id"] != entry["id"] for other in kept):
            kept.append({f: str(entry[f]) for f in fields})
    return kept


def hosts(settings: Mapping[str, object]) -> list[ComfyHost]:
    return cast("list[ComfyHost]", settings[HOSTS])


def connections(settings: Mapping[str, object]) -> list[LlmConnection]:
    return cast("list[LlmConnection]", settings[CONNECTIONS])


def _seed_connections(settings: dict[str, object]) -> list[dict[str, str]]:
    """A file written before the list: the connection in use, and one for each other provider
    whose test it kept (at the address and model tested), each named by its provider."""
    active = str(settings["llm_provider"])
    seeded = [
        {
            "id": active,
            "name": providers.label_of(active) or active,
            "provider": active,
            "base_url": str(settings["llm_base_url"]),
            "model": str(settings["llm_model"]),
        }
    ]
    tested = settings.get("llm_tested")
    for provider, record in (tested if isinstance(tested, Mapping) else {}).items():
        if (
            provider == active
            or not providers.is_known(provider)
            or not isinstance(record, Mapping)
        ):
            continue
        seeded.append(
            {
                "id": provider,
                "name": providers.label_of(provider),
                "provider": provider,
                "base_url": str(record.get("base_url") or providers.base_url_of(provider)),
                "model": str(record.get("model") or ""),
            }
        )
    return seeded


def settle(settings: dict[str, object], data: Mapping[str, object]) -> None:
    """The lists as ``data`` (the file) holds them, seeded when it has none, and the flat
    settings in ``settings`` read as the entries in use."""
    found_hosts = _entries(data.get(HOSTS), HOST_FIELDS)
    url = str(settings["comfy_host"])
    settings[HOSTS] = found_hosts or [{"id": FIRST_HOST, "name": host_name(url), "url": url}]
    settings[HOST_IN_USE] = _in_use(settings[HOSTS], data.get(HOST_IN_USE))
    _follow_host(settings)
    _settle_pipeline_hosts(settings)
    found = _entries(data.get(CONNECTIONS), CONNECTION_FIELDS)
    settings[CONNECTIONS] = found or _seed_connections(settings)
    settings[CONNECTION_IN_USE] = _in_use(settings[CONNECTIONS], data.get(CONNECTION_IN_USE))
    _follow_connection(settings)


def _in_use(entries: object, chosen: object) -> str:
    listed = cast("list[dict[str, str]]", entries)
    return chosen if any(e["id"] == chosen for e in listed) else listed[0]["id"]  # type: ignore[return-value] -- a str when listed


def _settle_pipeline_hosts(settings: dict[str, object]) -> None:
    """Only pipelines named by a text, each on a host that is saved."""
    saved = {h["id"] for h in hosts(settings)}
    held = settings.get(PIPELINE_HOSTS)
    settings[PIPELINE_HOSTS] = {
        key: host_id
        for key, host_id in (held.items() if isinstance(held, Mapping) else ())
        if isinstance(key, str) and host_id in saved
    }


def _follow_host(settings: dict[str, object]) -> None:
    url = str(settings["comfy_host"])
    listed = hosts(settings)
    in_use = next(h for h in listed if h["id"] == settings[HOST_IN_USE])
    if in_use["url"] == url:
        return
    other = next((h for h in listed if h["url"] == url), None)
    if other is not None:
        settings[HOST_IN_USE] = other["id"]
    else:
        in_use["url"] = url


def _flat(connection: LlmConnection) -> tuple[str, str, str]:
    return connection["provider"], connection["base_url"], connection["model"]


def _follow_connection(settings: dict[str, object]) -> None:
    flat = (
        str(settings["llm_provider"]),
        str(settings["llm_base_url"]),
        str(settings["llm_model"]),
    )
    listed = connections(settings)
    in_use = next(c for c in listed if c["id"] == settings[CONNECTION_IN_USE])
    if _flat(in_use) == flat:
        return
    other = next((c for c in listed if _flat(c) == flat), None)
    if other is not None:
        settings[CONNECTION_IN_USE] = other["id"]
        return
    # Named after its provider, it is named after the one it is now.
    if flat[0] != in_use["provider"] and in_use["name"] == providers.label_of(in_use["provider"]):
        in_use["name"] = providers.label_of(flat[0]) or flat[0]
    in_use["provider"], in_use["base_url"], in_use["model"] = flat


# -- changes: each checks what it is sent, or says no with the code it always has.


def checked_name(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise Invalid("settings.name_empty", "a saved host or connection needs a name")
    return value.strip()


def host(settings: Mapping[str, object], host_id: str) -> ComfyHost:
    found = next((h for h in hosts(settings) if h["id"] == host_id), None)
    if found is None:
        raise Missing("settings.host_unknown", "there is no saved host {id}", id=host_id)
    return found


def host_called(settings: Mapping[str, object], said: str) -> ComfyHost:
    """The saved host ``said`` names, by its id, else by its name in any case. A name several
    have is refused with their ids: the first may be the one that costs money."""
    asked = said.strip()
    listed = hosts(settings)
    if any(h["id"] == asked for h in listed):
        return host(settings, asked)
    named = [h for h in listed if h["name"].casefold() == asked.casefold()]
    if len(named) > 1:
        raise Invalid(
            "settings.host_ambiguous",
            "several saved hosts are called {name}; name one by its id: {ids}",
            name=asked,
            ids=", ".join(h["id"] for h in named),
        )
    return named[0] if named else host(settings, asked)


def connection(settings: Mapping[str, object], connection_id: str) -> LlmConnection:
    found = next((c for c in connections(settings) if c["id"] == connection_id), None)
    if found is None:
        raise Missing(
            "settings.connection_unknown", "there is no saved connection {id}", id=connection_id
        )
    return found


def _unique_url(settings: Mapping[str, object], url: str, but: str = "") -> None:
    if any(h["url"] == url and h["id"] != but for h in hosts(settings)):
        raise Exists("settings.host_exists", "a host at {url} is saved already", url=url)


def add_host(settings: dict[str, object], name: str, url: str) -> ComfyHost:
    _unique_url(settings, url)
    added: ComfyHost = {"id": new_id(), "name": name, "url": url}
    hosts(settings).append(added)
    return added


def edit_host(
    settings: dict[str, object], host_id: str, name: str | None, url: str | None
) -> ComfyHost:
    """A host renamed or moved; the one in use moved is where renders go from now on."""
    changed = host(settings, host_id)
    if url is not None:
        _unique_url(settings, url, but=host_id)
        changed["url"] = url
    if name is not None:
        changed["name"] = name
    if settings[HOST_IN_USE] == host_id:
        settings["comfy_host"] = changed["url"]
    return changed


def remove_host(settings: dict[str, object], host_id: str) -> ComfyHost:
    gone = host(settings, host_id)
    if settings[HOST_IN_USE] == host_id:
        raise Conflict(
            "settings.host_in_use",
            "{name} is in use; use another host before removing it",
            name=gone["name"],
        )
    settings[HOSTS] = [h for h in hosts(settings) if h["id"] != host_id]
    # A pipeline that ran on it follows the host in use again.
    _settle_pipeline_hosts(settings)
    return gone


def pipeline_host(settings: Mapping[str, object], pipeline: str) -> str | None:
    """The saved host the pipeline named ``pipeline`` runs on; None for the one in use."""
    return cast("Mapping[str, str]", settings.get(PIPELINE_HOSTS) or {}).get(pipeline)


def run_pipeline_on(settings: dict[str, object], pipeline: str, host_id: str | None) -> None:
    """The pipeline named ``pipeline`` runs on a saved host from now on, or, with None, on the
    one in use."""
    kept = dict(cast("Mapping[str, str]", settings.get(PIPELINE_HOSTS) or {}))
    kept.pop(pipeline, None)
    if host_id is not None:
        kept[pipeline] = host(settings, host_id)["id"]
    settings[PIPELINE_HOSTS] = kept


def use_host(settings: dict[str, object], host_id: str) -> ComfyHost:
    chosen = host(settings, host_id)
    settings[HOST_IN_USE] = host_id
    settings["comfy_host"] = chosen["url"]
    return chosen


def add_connection(
    settings: dict[str, object], name: str, provider: str, base_url: str, model: str
) -> LlmConnection:
    added: LlmConnection = {
        "id": new_id(),
        "name": name,
        "provider": provider,
        "base_url": base_url,
        "model": model,
    }
    connections(settings).append(added)
    return added


def edit_connection(
    settings: dict[str, object], connection_id: str, changes: Mapping[str, str]
) -> LlmConnection:
    """A connection's fields that ``changes`` holds, changed; the one in use changed is what
    every prompt is written with from now on."""
    changed = connection(settings, connection_id)
    for field in ("name", "provider", "base_url", "model"):
        if field in changes:
            changed[field] = changes[field]  # type: ignore[literal-required] -- one of its fields
    if settings[CONNECTION_IN_USE] == connection_id:
        _write_flat(settings, changed)
    return changed


def remove_connection(settings: dict[str, object], connection_id: str) -> LlmConnection:
    gone = connection(settings, connection_id)
    if settings[CONNECTION_IN_USE] == connection_id:
        raise Conflict(
            "settings.connection_in_use",
            "{name} is in use; use another connection before removing it",
            name=gone["name"],
        )
    settings[CONNECTIONS] = [c for c in connections(settings) if c["id"] != connection_id]
    return gone


def use_connection(settings: dict[str, object], connection_id: str) -> LlmConnection:
    chosen = connection(settings, connection_id)
    settings[CONNECTION_IN_USE] = connection_id
    _write_flat(settings, chosen)
    return chosen


def _write_flat(settings: dict[str, object], chosen: LlmConnection) -> None:
    settings["llm_provider"] = chosen["provider"]
    settings["llm_base_url"] = chosen["base_url"]
    settings["llm_model"] = chosen["model"]


def connection_of(settings: Mapping[str, object], provider: str) -> LlmConnection | None:
    """Where ``provider`` is asked: the connection in use when it is that provider's, else the
    first saved one of it; None when none is saved."""
    listed = connections(settings)
    in_use = next((c for c in listed if c["id"] == settings.get(CONNECTION_IN_USE)), None)
    if in_use is not None and in_use["provider"] == provider:
        return in_use
    return next((c for c in listed if c["provider"] == provider), None)


def tested_key(settings: Mapping[str, object], provider: str) -> str:
    """The ``llm_tested`` entry a provider's test is kept under: its connection's id (one
    seeded from an older file is named by its provider), else the provider's own."""
    found = connection_of(settings, provider)
    return found["id"] if found else provider
