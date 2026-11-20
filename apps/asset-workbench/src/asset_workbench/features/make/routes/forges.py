"""The forges the writer writes for: listed, a file checked before it is added, added, removed.

A forge is prompt-forge's per-model translator, one Markdown file (``forges.py`` in the base,
tools/prompt-forge/README.md#forges). The built-in ones (qwen, h3, music) stay; one the person
imports (settings › LLM › forges) is kept in the home's ``forges/`` and offered wherever the
target model is chosen. A file is checked as a forge file by ``uploads.FORGE_FILES`` (ADR 0002),
and what prompt-forge's reader says of it is said in its own ``forge.*`` code.
"""

from __future__ import annotations

import base64
import binascii
from collections.abc import Callable
from typing import TypedDict

from fastapi import APIRouter, Depends
from pydantic import Field

from prompt_forge.forges import Forge, ForgeError, gathered, parse_forge_bytes
from sprite_workbench.refusals import invalid_from
from sprite_workbench.web.errors import Invalid, Missing, Refusal
from workbench_files import Reason, Refused

from .... import uploads
from ....forges import ForgeRow, ForgeStore, row
from ....services.settings_service import SettingsService
from ....settings_registry import BY_KEY
from ....web.deps import get_forges, get_settings
from ....web.wire import Upload, base64_length

router = APIRouter()


class ForgeFile(Upload):
    data: str = Field(max_length=base64_length(uploads.FORGE.max_bytes or 0))


class ForgesAnswer(TypedDict):
    forges: list[ForgeRow]


class ForgePreview(ForgeRow):
    """A forge file read, not yet added: what it says, and its contract to read through."""

    contract: str


class RemovedAnswer(TypedDict):
    removed: str


def _not_a_forge(body: ForgeFile) -> Callable[[Refused], Refusal]:
    """Why a file is no forge file, in the API's codes: prompt-forge's own when its reader
    refused it."""

    def said(refused: Refused) -> Refusal:
        if refused.reason is Reason.UNREADABLE:
            return Invalid("forge.import_unreadable", "{name} could not be read", name=refused.name)
        if refused.reason is Reason.TOO_LARGE:
            return Invalid(
                "forge.import_too_large",
                "{name} is larger than {kb} KB",
                name=refused.name,
                kb=(refused.limit or 0) // 1024,
            )
        if refused.reason is Reason.PROBE_FAILED:
            return _why_not(body)
        return Invalid(
            "forge.import_not_markdown",
            "{name} is not a forge file; a forge is a .md file",
            name=refused.name,
        )

    return said


def _why_not(body: ForgeFile) -> Refusal:
    """What prompt-forge's reader says of a file its probe turned down."""
    try:
        parse_forge_bytes(base64.b64decode(body.data), body.name)
    except ForgeError as error:
        return invalid_from(error)
    except binascii.Error:
        pass
    return Invalid("forge.import_unreadable", "{name} could not be read", name=body.name)


def _read(body: ForgeFile, store: ForgeStore) -> tuple[Forge, bytes]:
    """The forge a file holds, refused when it is none or its id is a forge's already."""
    checked = uploads.read(uploads.FORGE_FILES, body.name, body.data, _not_a_forge(body))
    try:
        forge = parse_forge_bytes(checked.data, body.name)
        gathered([*store.loaded().values(), forge])
    except ForgeError as error:
        raise invalid_from(error) from None
    return forge, checked.data


@router.get("/forges.json", response_model=None)
def listed(store: ForgeStore = Depends(get_forges)) -> ForgesAnswer:
    """Every forge the writer can write for: the built-in ones, then the imported."""
    return {"forges": [row(forge) for forge in store.loaded().values()]}


@router.post("/forges/check", response_model=None)
def check(body: ForgeFile, store: ForgeStore = Depends(get_forges)) -> ForgePreview:
    """A forge file read as it would be added, nothing kept: the preview before "add forge"."""
    forge, _ = _read(body, store)
    return {**row(forge), "imported": True, "contract": forge.contract}


@router.post("/forges/import", response_model=None)
def import_file(body: ForgeFile, store: ForgeStore = Depends(get_forges)) -> ForgeRow:
    """A forge file kept in the home's ``forges/``, offered as a target model from now on."""
    forge, data = _read(body, store)
    try:
        return row(store.add(forge, data))
    except ForgeError as error:
        raise invalid_from(error) from None


@router.delete("/forges/{forge_id}", response_model=None)
def remove(
    forge_id: str,
    store: ForgeStore = Depends(get_forges),
    settings: SettingsService = Depends(get_settings),
) -> RemovedAnswer:
    """An imported forge forgotten; the target model falls back to the default if it was this."""
    forge = store.loaded().get(forge_id)
    if forge is None:
        raise Missing("forge.missing", "no forge is called {id}", id=forge_id)
    if forge.builtin:
        raise Invalid(
            "forge.builtin", "{id} comes with the workbench and cannot be removed", id=forge_id
        )
    store.remove(forge_id)
    if settings.get().get("target_model") == forge_id:
        settings.put("target_model", lambda _: BY_KEY["target_model"].default)
    return {"removed": forge_id}
