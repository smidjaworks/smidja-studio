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

from pathlib import Path

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from sprite_workbench.web.errors import Invalid
from workbench_events import Grouped, Likeness

from .... import model_prompts
from ....services.comfy_service import ComfyService
from ....services.describe_service import DescribeService, describe_pipeline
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
from .. import looks
from ..likeness_service import (
    MAX_FRAMES,
    MAX_GROUPED,
    MIN_FRAMES,
    add_to_looks,
    compare,
    describe_each,
    describer,
    group_looks,
)
from ..likeness_service import UNPLACED as looks_unplaced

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
    return {image["id"] for image in studio.generate.snapshot()}


def _describe(studio, ids, why, comfy, settings, describe, workflow, job, board, watch):
    """The renders' descriptions (or None when stopped) and the pipeline that made them, each
    render described in its turn on the render line."""
    renders = [studio.generate.picture(i, why) for i in ids]
    chosen, graph = describe_pipeline(comfy, settings, studio, workflow)
    pictures = [
        ((render["id"], chosen["ref"]), lambda f=Path(render["file"]): (f.read_bytes(), f.suffix))
        for render in renders
    ]
    described = describe_each(
        describe,
        describer(studio, comfy, board, watch, job),
        graph,
        pictures,
        job,
        "image",
        studio.descriptions,
        prompts=model_prompts.render,
    )
    return described, chosen


def _apply(studio: Studio, before: list[dict], after: list[dict]) -> tuple[list[dict], list[str]]:
    """Move the look tags from the groups ``before`` to ``after`` on the renders themselves.

    One render at a time: ``mark`` refuses a whole batch for one render that is full, and
    one full render must not stop the rest being tagged. A render that cannot take all its
    new tags still loses its old ones, takes what fits (its look tag first), and is named in
    the second list.
    """
    changed: list[dict] = []
    untagged: list[str] = []
    for render, (add, remove) in looks.retag(before, after).items():
        try:
            changed += studio.generate.mark(
                [render], add_tags=add or None, remove_tags=remove or None
            )
        except KeyError:
            continue  # no longer held
        except ValueError:
            changed += _fit(studio, render, add, remove)
            untagged.append(render)
    return changed, untagged


def _fit(studio: Studio, render: str, add: list[str], remove: list[str]) -> list[dict]:
    """A full render's old look tags off, then as many of its new ones as it has room for."""
    changed = studio.generate.mark([render], remove_tags=remove) if remove else []
    for tag in add:
        try:
            changed = studio.generate.mark([render], add_tags=[tag])
        except ValueError:
            break
    return changed


def _answer(saved: dict, changed: list[dict], untagged: list[str]) -> dict:
    return {"looks": saved, "images": changed, "untagged": untagged}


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


def _grouped_ids(raw: list[str], minimum: int = MIN_FRAMES) -> list[str]:
    """The renders a grouping (or an adding to the looks) reads, any number of them up to what
    the writer reads in one message (``MAX_GROUPED``); they are described ``BATCH`` at a time."""
    ids = list(dict.fromkeys(raw))
    if not minimum <= len(ids) <= MAX_GROUPED:
        raise Invalid(
            "looks.group_count",
            "group between {low} and {high} images at a time; "
            "the writer's model reads all their descriptions at once",
            low=minimum,
            high=MAX_GROUPED,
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
        described, chosen = _describe(
            studio, ids, why, comfy, settings, describe, body.workflow, job, board, watch
        )
        if described is None:
            return {"cancelled": True}
        job.phase("comparing the images")
        with llm.explaining():
            verdict = compare(completer, described, prompts=model_prompts.render)
    odd = [{"id": ids[o["frame"]], "reason": o["reason"]} for o in verdict["odd"]]
    studio.events.record(
        Likeness(scope="renders", checked=len(ids), odd=len(odd), workflow=chosen["ref"])
    )
    return {"checked": ids, "odd": odd, "agree": verdict["agree"], "workflow": chosen["ref"]}


@router.get("/gallery/looks")
def saved_looks(studio: Studio = Depends(get_studio)) -> dict:
    return {"looks": looks.read(studio.folder, _held(studio))}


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
    ids = _grouped_ids(body.ids)
    completer = llm.completer(use="looks.group")
    with board.job(watch, "grouping by look", total=len(ids)) as job:
        why = "grouping by look reads pictures"
        described, chosen = _describe(
            studio, ids, why, comfy, settings, describe, body.workflow, job, board, watch
        )
        if described is None:
            return {"cancelled": True}
        job.phase("grouping the images")
        with llm.explaining():
            grouped = group_looks(completer, described, prompts=model_prompts.render)
    before = (looks.read(studio.folder, _held(studio)) or {"groups": []})["groups"]
    after = _new_looks(ids, grouped)
    changed, untagged = _apply(studio, before, after)
    saved = looks.save(studio.folder, chosen["ref"], after)
    studio.events.record(Grouped(count=len(ids), groups=len(grouped), workflow=chosen["ref"]))
    return _answer(saved, changed, untagged)


def _new_looks(ids: list[str], grouped: list[dict]) -> list[dict]:
    """The writer's groups (pictures by their place in ``ids``) as looks, each with its tag."""
    return [
        {
            "summary": group["summary"],
            "ids": [ids[at] for at in group["pictures"]],
            # The pictures the model could not place are not one character, so they get no tag.
            "tag": None if group["summary"] == looks_unplaced else looks.default_tag(at),
            "name": group.get("name"),
            "tags": group.get("tags") or [],
        }
        for at, group in enumerate(grouped)
    ]


def _known_looks(studio: Studio, groups: list[dict], offered: list[int], ref: str) -> list[dict]:
    """Each look offered to file under: its summary, and one of its pictures' descriptions
    (enough to show what the summary means) when one was described with ``ref``."""
    known = []
    for at in offered:
        sample = next(
            (
                studio.descriptions[(image_id, ref)]
                for image_id in groups[at]["ids"]
                if (image_id, ref) in studio.descriptions
            ),
            [],
        )
        known.append({"summary": groups[at]["summary"], "sample": sample})
    return known


def _filed_looks(current: dict, offered: list[int], ids: list[str], filing: dict) -> list[dict]:
    """The looks with the writer's filing applied (pictures by their place in ``ids``)."""
    return looks.added(
        current,
        {offered[look]: [ids[at] for at in members] for look, members in filing["into"].items()},
        [
            {
                "summary": group["summary"],
                "ids": [ids[at] for at in group["pictures"]],
                "name": group.get("name"),
                "tags": group.get("tags") or [],
            }
            for group in filing["new"]
        ],
        [ids[at] for at in filing["left"]],
        looks_unplaced,
    )


def _unfiled(asked: list[str], groups: list[dict], is_unplaced: list[bool]) -> list[str]:
    """The renders asked for that are in no look yet (the unplaced group is no look)."""
    filed = {
        image_id
        for group, unplaced in zip(groups, is_unplaced)
        if not unplaced
        for image_id in group["ids"]
    }
    ids = [image_id for image_id in dict.fromkeys(asked) if image_id not in filed]
    if not ids:
        raise Invalid("looks.all_placed", "these renders are all in a look already")
    return _grouped_ids(ids, minimum=1)


def _is_unplaced(group: dict) -> bool:
    return group.get("tag") is None and group["summary"] == looks_unplaced


def _add_to_looks(body, studio, comfy, settings, describe, llm, board, watch) -> dict:
    current = _saved(studio)
    groups = current["groups"]
    is_unplaced = [_is_unplaced(g) for g in groups]
    ids = _unfiled(body.ids, groups, is_unplaced)
    # The unplaced group is not a character, so it is not offered as a look to file under.
    offered = [at for at, unplaced in enumerate(is_unplaced) if not unplaced]
    completer = llm.completer(use="looks.add")
    with board.job(watch, "adding to the looks", total=len(ids)) as job:
        why = "adding to the looks reads pictures"
        described, chosen = _describe(
            studio, ids, why, comfy, settings, describe, body.workflow, job, board, watch
        )
        if described is None:
            return {"cancelled": True}
        known = _known_looks(studio, groups, offered, chosen["ref"])
        job.phase("filing the images")
        with llm.explaining():
            filing = add_to_looks(completer, known, described, prompts=model_prompts.render)
    after = _filed_looks(current, offered, ids, filing)
    changed, untagged = _apply(studio, groups, after)
    saved = looks.save(studio.folder, current["workflow"], after, current["made"])
    studio.events.record(
        Grouped(count=len(ids), groups=len(after), workflow=chosen["ref"], added=True)
    )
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
    changed, untagged = _apply(studio, current["groups"], after)
    return _answer(
        looks.save(studio.folder, current["workflow"], after, current["made"]), changed, untagged
    )


@router.post("/gallery/looks/rename")
def rename_look(body: RenameBody, studio: Studio = Depends(get_studio)) -> dict:
    """Give a group's tag another name, on the group and on its renders."""
    current = _saved(studio)
    after = looks.renamed(current, body.group, body.tag)
    changed, untagged = _apply(studio, current["groups"], after)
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
    unplaced = 0 <= at < len(groups) and _is_unplaced(groups[at])
    if unplaced and (body.tags or body.struck):
        raise Invalid(
            "looks.unplaced",
            "the pictures the model could not place are no look, so they take no tags",
        )
    change = body.model_dump(include=body.model_fields_set - {"group"})
    after = looks.edited(current, at, change)
    changed, untagged = _apply(studio, groups, after)
    return _answer(
        looks.save(studio.folder, current["workflow"], after, current["made"]), changed, untagged
    )
