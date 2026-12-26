"""What the looks routes do between a request and ``looks.py``'s file: describe the renders,
turn the writer's answer into looks, and move the look tags on the renders' rows.

``looks.py`` keeps the groups and works out what changes; this asks the describe pipeline and
the studio, so the routes (``routes/looks.py``) only check a body and answer.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import cast

from sprite_workbench.web.errors import Invalid

from ... import model_prompts
from ...services.comfy_service import ComfyService
from ...services.describe_service import DescribeService, describe_pipeline
from ...services.progress import Job, ProgressBoard
from ...services.settings_service import SettingsService
from ...studio import Studio
from . import looks
from .likeness_service import MAX_GROUPED, MIN_FRAMES, describe_each, describer
from .likeness_service import UNPLACED as looks_unplaced

# A look as ``looks.py`` keeps it, or a group as the writer answers it.
Group = dict[str, object]
# A render's descriptions, one list of characteristics per render.
Described = list[list[dict[str, object]]]


def describe_renders(
    studio: Studio,
    ids: list[str],
    why: str,
    comfy: ComfyService,
    settings: SettingsService,
    describe: DescribeService,
    workflow: str | None,
    job: Job,
    board: ProgressBoard,
    watch: str | None,
) -> tuple[Described | None, str]:
    """The renders' descriptions (or None when stopped) and the ref of the pipeline that made
    them, each render described in its turn on the render line."""
    renders = [studio.generate.picture(i, why) for i in ids]
    chosen, graph = describe_pipeline(comfy, settings, studio, workflow)
    pictures = [
        ((render["id"], chosen["ref"]), lambda f=Path(render["file"]): (f.read_bytes(), f.suffix))
        for render in renders
    ]
    described = describe_each(
        describe,
        describer(studio, comfy, board, watch, job, pipeline=chosen["ref"]),
        graph,
        pictures,
        job,
        "image",
        studio.descriptions,
        prompts=model_prompts.render,
    )
    return described, str(chosen["ref"])


def apply_moves(
    studio: Studio, before: list[Group], after: list[Group]
) -> tuple[list[Group], list[str]]:
    """Move the look tags from the groups ``before`` to ``after`` on the renders' rows, as the
    app's (``source="app"``): the renders whose marks changed, and the ones that could not take
    all their new tags.

    One render at a time, so one no longer held does not stop the rest. A render that cannot take
    all its new tags still loses its old ones, takes what fits (its look tag first), never at
    the cost of a tag a person typed, and is named in the second list.
    """
    changed: list[Group] = []
    untagged: list[str] = []
    for render, (add, remove) in looks.tag_moves(before, after).items():
        try:
            write = studio.generate.retag(
                [render], add=add, remove=remove, source="app", strict=False
            )[render]
            image = studio.generate.image(render)
        except KeyError:
            continue  # no longer held
        changed.append({**image, "tags": write.tags})
        if write.cut:
            untagged.append(render)
    return changed, untagged


def _members(group: Mapping[str, object], key: str) -> list[int]:
    """A writer's group's pictures, by their place in what it was asked."""
    return cast("list[int]", group[key])


def new_looks(ids: list[str], grouped: list[Group]) -> list[Group]:
    """The writer's groups (pictures by their place in ``ids``) as looks, each with its tag."""
    return [
        {
            "summary": group["summary"],
            "ids": [ids[at] for at in _members(group, "pictures")],
            # The pictures the model could not place are not one character, so they get no tag.
            "tag": None if group["summary"] == looks_unplaced else looks.default_tag(at),
            "name": group.get("name"),
            "tags": group.get("tags") or [],
        }
        for at, group in enumerate(grouped)
    ]


def known_looks(studio: Studio, groups: list[Group], offered: list[int], ref: str) -> list[Group]:
    """Each look offered to file under: its summary, and one of its pictures' descriptions
    (enough to show what the summary means) when one was described with ``ref``."""
    known: list[Group] = []
    for at in offered:
        sample = next(
            (
                studio.descriptions[(image_id, ref)]
                for image_id in cast("list[str]", groups[at]["ids"])
                if (image_id, ref) in studio.descriptions
            ),
            [],
        )
        known.append({"summary": groups[at]["summary"], "sample": sample})
    return known


def places_now(offered: list[object], groups: list[Group]) -> list[int | None]:
    """Where each look offered to the writer (by its ``id``) is in ``groups`` now: None for one
    merged away or gone while it answered."""
    places = {group["id"]: at for at, group in enumerate(groups)}
    return [places.get(look) for look in offered]


def filed_looks(
    current: Group, offered: list[int | None], ids: list[str], filing: Group
) -> list[Group]:
    """The looks with the writer's filing applied (pictures by their place in ``ids``). ``offered``
    is each look's place in ``current``; the pictures of one with none stay out of every look."""
    into = cast("dict[int, list[int]]", filing["into"])
    return looks.added(
        current,
        {
            place: [ids[at] for at in members]
            for look, members in into.items()
            if (place := offered[look]) is not None
        },
        [
            {
                "summary": group["summary"],
                "ids": [ids[at] for at in _members(group, "pictures")],
                "name": group.get("name"),
                "tags": group.get("tags") or [],
            }
            for group in cast("list[Group]", filing["new"])
        ],
        [ids[at] for at in cast("list[int]", filing["left"])],
        looks_unplaced,
    )


def grouped_ids(raw: list[str], minimum: int = MIN_FRAMES) -> list[str]:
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


def is_unplaced(group: Mapping[str, object]) -> bool:
    """Whether ``group`` is the pictures the model could not place: no look, so no tags."""
    return group.get("tag") is None and group["summary"] == looks_unplaced


def unfiled(asked: list[str], groups: list[Group], unplaced: list[bool]) -> list[str]:
    """The renders asked for that are in no look yet (the unplaced group is no look)."""
    filed = {
        image_id
        for group, is_it in zip(groups, unplaced, strict=True)
        if not is_it
        for image_id in cast("list[str]", group["ids"])
    }
    ids = [image_id for image_id in dict.fromkeys(asked) if image_id not in filed]
    if not ids:
        raise Invalid("looks.all_placed", "these renders are all in a look already")
    return grouped_ids(ids, minimum=1)
