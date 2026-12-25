"""Likeness on held renders, before they become a frame set.

``/generate/likeness`` names the renders that do not look like the same character as the
rest (the build hand-off sheet's "check they match"), and ``/gallery/looks`` sorts
renders into groups that each show one character (the gallery's "by look" layout). Both
describe each render with the describe pipeline, the way the pick page's check does
(``/build/likeness``), and both share the studio's description cache, so a render is
described once however often it is checked.

Grouping also tags each group's renders (``look-a`` unless renamed, and the tags the writer
picked for the look): every route that changes the groups -- group, merge, rename, edit (a
look's name, its kept and struck tags) -- moves the tags with them, and answers with
the renders whose marks changed (``images``) and any that could not take a tag because
they already have the most allowed (``untagged``).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from sprite_workbench.web.errors import Invalid
from workbench_events import Grouped, Likeness

from .... import model_prompts
from ....services.comfy_service import ComfyService
from ....services.describe_service import DescribeService
from ....services.llm_service import LlmService
from ....services.progress import ProgressBoard
from ....services.settings_service import SettingsService
from ....studio import Studio
from ....web.deps import (
    get_comfy,
    get_describe,
    get_llm,
    get_progress_board,
    get_settings,
    get_studio,
    progress_id,
)
from .. import looks, looks_service
from ..likeness_service import (
    MAX_FRAMES,
    MIN_FRAMES,
    add_to_looks,
    compare,
    group_looks,
)

router = APIRouter()


class RendersBody(BaseModel):
    ids: list[str]
    # A describe pipeline's ref to use instead of the saved one.
    workflow: str | None = None


class GroupBody(RendersBody):
    # File the renders under the looks already made instead of grouping them afresh.
    add: bool = False


class MergeBody(BaseModel):
    # Groups by their place in the saved list, counted from 0.
    group: int
    into: int


class RenameBody(BaseModel):
    group: int
    tag: str


class EditBody(BaseModel):
    group: int
    # Each left out leaves it as it is; a name blank or null is back to "look A".
    name: str | None = Field(default=None, max_length=200)
    tags: list[str] | None = Field(default=None, max_length=50)
    struck: list[str] | None = Field(default=None, max_length=50)


def _held(studio: Studio) -> set[str]:
    return studio.generate.held_ids()


def _answer(saved: dict, changed: list[dict], untagged: list[str]) -> dict:
    return {"looks": looks.public(saved), "images": changed, "untagged": untagged}


def _ids(raw: list[str], minimum: int = MIN_FRAMES) -> list[str]:
    """The renders a likeness check reads: in the order given, each once."""
    ids = list(dict.fromkeys(raw))
    if not minimum <= len(ids) <= MAX_FRAMES:
        raise Invalid(
            "looks.count",
            "check between {low} and {high} images at a time",
            low=minimum,
            high=MAX_FRAMES,
        )
    return ids


@router.post("/generate/likeness")
def renders_likeness(
    body: RendersBody,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
    settings: SettingsService = Depends(get_settings),
    describe: DescribeService = Depends(get_describe),
    llm: LlmService = Depends(get_llm),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    """Which of these renders do not look like the same character as the rest, and why.

    Watchable and stoppable between images; a stop answers ``{"cancelled": true}``.
    """
    ids = _ids(body.ids)
    completer = llm.completer(use="looks.likeness")
    with board.job(watch, "checking likeness", total=len(ids)) as job:
        why = "a likeness check reads pictures"
        described, ref = looks_service.describe_renders(
            studio, ids, why, comfy, settings, describe, body.workflow, job, board, watch
        )
        if described is None:
            return {"cancelled": True}
        job.phase("comparing the images")
        with llm.explaining():
            verdict = compare(completer, described, prompts=model_prompts.render)
    odd = [{"id": ids[o["frame"]], "reason": o["reason"]} for o in verdict["odd"]]
    studio.events.record(Likeness(scope="renders", checked=len(ids), odd=len(odd), workflow=ref))
    return {"checked": ids, "odd": odd, "agree": verdict["agree"], "workflow": ref}


@router.get("/gallery/looks")
def saved_looks(studio: Studio = Depends(get_studio)) -> dict:
    return {"looks": looks.public(looks.read(studio.folder, _held(studio)))}


@router.post("/gallery/looks")
def group_by_look(
    body: GroupBody,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
    settings: SettingsService = Depends(get_settings),
    describe: DescribeService = Depends(get_describe),
    llm: LlmService = Depends(get_llm),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    """Sort these renders into groups that each show one character, and keep the result.

    Any number of renders up to ``MAX_GROUPED``, described ``BATCH`` at a time and grouped
    together once all are described. Watchable and stoppable between images; a stop answers
    ``{"cancelled": true}`` and leaves the saved groups as they were (what was described is
    kept in the description cache, so a second run picks up where it stopped). With ``add``
    the renders are filed under the looks
    already made (a new look only for a character none shows) and those looks keep their
    place, tag and name.
    """
    if body.add:
        return _add_to_looks(body, studio, comfy, settings, describe, llm, board, watch)
    ids = looks_service.grouped_ids(body.ids)
    completer = llm.completer(use="looks.group")
    with board.job(watch, "grouping by look", total=len(ids)) as job:
        why = "grouping by look reads pictures"
        described, ref = looks_service.describe_renders(
            studio, ids, why, comfy, settings, describe, body.workflow, job, board, watch
        )
        if described is None:
            return {"cancelled": True}
        job.phase("grouping the images")
        with llm.explaining():
            grouped = group_looks(completer, described, prompts=model_prompts.render)
    before = (looks.read(studio.folder, _held(studio)) or {"groups": []})["groups"]
    after = looks_service.new_looks(ids, grouped)
    changed, untagged = looks_service.apply_moves(studio, before, after)
    saved = looks.save(studio.folder, ref, after)
    studio.events.record(Grouped(count=len(ids), groups=len(grouped), workflow=ref))
    return _answer(saved, changed, untagged)


def _add_to_looks(
    body: GroupBody,
    studio: Studio,
    comfy: ComfyService,
    settings: SettingsService,
    describe: DescribeService,
    llm: LlmService,
    board: ProgressBoard,
    watch: str | None,
) -> dict[str, object]:
    current = _saved(studio)
    groups = current["groups"]
    is_unplaced = [looks_service.is_unplaced(g) for g in groups]
    ids = looks_service.unfiled(body.ids, groups, is_unplaced)
    # The unplaced group is not a character, so it is not offered as a look to file under.
    offered = [at for at, unplaced in enumerate(is_unplaced) if not unplaced]
    completer = llm.completer(use="looks.add")
    with board.job(watch, "adding to the looks", total=len(ids)) as job:
        why = "adding to the looks reads pictures"
        described, ref = looks_service.describe_renders(
            studio, ids, why, comfy, settings, describe, body.workflow, job, board, watch
        )
        if described is None:
            return {"cancelled": True}
        known = looks_service.known_looks(studio, groups, offered, ref)
        job.phase("filing the images")
        with llm.explaining():
            filing = add_to_looks(completer, known, described, prompts=model_prompts.render)
    # Describing and filing take minutes, and a look may be renamed, merged or tagged meanwhile:
    # the pictures go into the looks as they are now.
    now = looks.read(studio.folder, _held(studio)) or {**current, "groups": []}
    places = looks_service.places_now([groups[at]["id"] for at in offered], now["groups"])
    after = looks_service.filed_looks(now, places, ids, filing)
    changed, untagged = looks_service.apply_moves(studio, now["groups"], after)
    saved = looks.save(studio.folder, now["workflow"], after, now["made"])
    studio.events.record(Grouped(count=len(ids), groups=len(after), workflow=ref, added=True))
    return _answer(saved, changed, untagged)


def _saved(studio: Studio) -> dict:
    found = looks.read(studio.folder, _held(studio))
    if found is None:
        raise Invalid("looks.nothing_grouped", "nothing is grouped by look yet")
    return found


@router.post("/gallery/looks/merge")
def merge_looks(body: MergeBody, studio: Studio = Depends(get_studio)) -> dict:
    """Fold one group into another; its renders take the other group's tag."""
    current = _saved(studio)
    after = looks.merged(current, body.group, body.into)
    changed, untagged = looks_service.apply_moves(studio, current["groups"], after)
    return _answer(
        looks.save(studio.folder, current["workflow"], after, current["made"]), changed, untagged
    )


@router.post("/gallery/looks/rename")
def rename_look(body: RenameBody, studio: Studio = Depends(get_studio)) -> dict:
    """Give a group's tag another name, on the group and on its renders."""
    current = _saved(studio)
    after = looks.renamed(current, body.group, body.tag)
    changed, untagged = looks_service.apply_moves(studio, current["groups"], after)
    return _answer(
        looks.save(studio.folder, current["workflow"], after, current["made"]), changed, untagged
    )


@router.post("/gallery/looks/edit")
def edit_look(body: EditBody, studio: Studio = Depends(get_studio)) -> dict:
    """A look's name, the tags it keeps and the ones struck from it; its renders take the kept
    tags and lose the ones no longer kept. The pictures the model could not place are no look,
    so they take no tags."""
    current = _saved(studio)
    groups = current["groups"]
    at = body.group
    unplaced = 0 <= at < len(groups) and looks_service.is_unplaced(groups[at])
    if unplaced and (body.tags or body.struck):
        raise Invalid(
            "looks.unplaced",
            "the pictures the model could not place are no look, so they take no tags",
        )
    change = body.model_dump(include=body.model_fields_set - {"group"})
    after = looks.edited(current, at, change)
    changed, untagged = looks_service.apply_moves(studio, groups, after)
    return _answer(
        looks.save(studio.folder, current["workflow"], after, current["made"]), changed, untagged
    )
