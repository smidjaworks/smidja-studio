"""The open game's tags (``services/tag_service.py``): the vocabulary the game place's tags tab lists,
renaming, merging and removing a tag in every store, and describe's tag suggestions for one
picture (``features/gallery/tag_suggest.py``).

Every change answers the vocabulary as it is now, with how many items of each store changed.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlmodel import Session

from comfy_batch import media_of
from sprite_workbench.web.errors import Invalid, Missing, Refusal

from .... import model_prompts
from ....jobs.comfy_turn import DESCRIBE, in_turn, taken_off
from ....services.comfy_service import ComfyService
from ....services.describe_service import DescribeService, describe_pipeline
from ....services.gallery_service import GalleryService
from ....services.llm_service import LlmError, LlmService
from ....services.progress import ProgressBoard
from ....services.settings_service import SettingsService
from ....services.tag_service import Done, TagService
from ....services.tag_service import vocabulary as tag_vocabulary
from ....studio import Studio
from ....web.deps import (
    get_comfy,
    get_describe,
    get_gallery,
    get_llm,
    get_progress_board,
    get_read_session,
    get_settings,
    get_studio,
    get_write_session,
    progress_id,
)
from .. import looks, tag_suggest
from ..assets import AssetsService

router = APIRouter()

TAG = Field(max_length=200)


class NewTagBody(BaseModel):
    tag: str = TAG


class RenameTagBody(BaseModel):
    tag: str = TAG
    to: str = TAG


class MergeTagsBody(BaseModel):
    # The tags that go; each becomes an old spelling of ``into``.
    tags: list[str] = Field(min_length=1, max_length=50)
    into: str = TAG


class OneTagBody(BaseModel):
    tag: str = TAG


class TagListBody(BaseModel):
    tags: list[str] = Field(min_length=2, max_length=50)


class SuggestTagsBody(BaseModel):
    # The picture: a render held in the game, or an asset (any state) by its id.
    render_id: str | None = None
    library_id: str | None = None
    # A describe pipeline's ref to use instead of the saved one.
    workflow: str | None = None


def settled(studio: Studio = Depends(get_studio)) -> Studio:
    """The open game, an older ``looks.json`` of it brought up to date first (``looks.settle``):
    a look's tags are rows then, which a rename, merge or remove reaches. Before the change's own
    session, which holds the catalog's write lock."""
    looks.settle(studio.folder)
    return studio


def synced(request: Request, studio: Studio = Depends(get_studio)) -> Studio:
    """The open game, its assets' rows brought up to its renders first (``AssetsService.sync``),
    so a render made since the assets were last read is counted as an asset too. Only for a read:
    sync writes, and a change's own session holds the catalog's write lock."""
    assets: AssetsService = request.app.state.assets
    assets.sync(studio)
    return studio


@router.get("/tags.json")
def vocabulary(
    studio: Studio = Depends(synced),
    session: Session | None = Depends(get_read_session, scope="function"),
) -> dict:
    """Every tag of the open game, most used first, with how many catalog items, assets, saved
    prompts and renders carry it and its old spellings; and the tags that look alike."""
    return dict(tag_vocabulary(session, studio.folder))


def _answer(done: Done, session: Session, studio: Studio) -> dict:
    session.flush()
    return {**tag_vocabulary(session, studio.folder), "done": done}


@router.post("/tags/new")
def new_tag(
    body: NewTagBody,
    studio: Studio = Depends(settled),
    session: Session = Depends(get_write_session, scope="function"),
) -> dict:
    return _answer(TagService(session).new(studio.folder, body.tag), session, studio)


@router.post("/tags/rename")
def rename_tag(
    body: RenameTagBody,
    studio: Studio = Depends(settled),
    session: Session = Depends(get_write_session, scope="function"),
) -> dict:
    """The tag is called ``to`` on everything that carries it; the old name is kept as an old
    spelling, so typed later it saves as ``to``."""
    return _answer(TagService(session).rename(studio.folder, body.tag, body.to), session, studio)


@router.post("/tags/merge")
def merge_tags(
    body: MergeTagsBody,
    studio: Studio = Depends(settled),
    session: Session = Depends(get_write_session, scope="function"),
) -> dict:
    """Each of ``tags`` becomes ``into`` on everything that carries it, and an old spelling of it."""
    return _answer(TagService(session).merge(studio.folder, body.tags, body.into), session, studio)


@router.post("/tags/remove")
def remove_tag(
    body: OneTagBody,
    studio: Studio = Depends(settled),
    session: Session = Depends(get_write_session, scope="function"),
) -> dict:
    """The tag off everything; its old spellings and the auto-tag rules that add it go too."""
    return _answer(TagService(session).remove(studio.folder, body.tag), session, studio)


@router.post("/tags/apart")
def keep_apart(
    body: TagListBody,
    studio: Studio = Depends(settled),
    session: Session = Depends(get_write_session, scope="function"),
) -> dict:
    """These tags look alike but are not the same: they are no longer offered for a merge."""
    return _answer(TagService(session).apart(studio.folder, body.tags), session, studio)


def _picture(body: SuggestTagsBody, studio: Studio, gallery: GalleryService) -> Path:
    if len([x for x in (body.render_id, body.library_id) if x]) != 1:
        raise Invalid("describe.choose_one", "choose one image to describe")
    if body.render_id:
        try:
            file = Path(studio.generate.image(body.render_id)["file"])
        except KeyError:
            raise Missing("render.gone", "that render is no longer held") from None
    else:
        entry = gallery.entry(body.library_id)
        if entry is None:
            raise Missing("library.image_gone", "no such image in the library")
        file = Path(entry["file"])
    if media_of(file.name) != "image":
        raise Invalid(
            "describe.not_a_picture",
            "describe reads a picture, and that is a video clip or an audio track",
        )
    if not file.is_file():
        raise Invalid("source.file_gone", "that image's file is gone")
    return file


def _sorted(raw: str, vocabulary: list[str], aliases: dict[str, str], llm: LlmService) -> dict:
    """The answer sorted with the writer's model when it is set up and answers; without it (no
    model chosen, no key, the host down) by spelling alone, since the suggestions still help."""
    try:
        completer = llm.completer(use="tags.sort")
    except Refusal:
        return tag_suggest.sort_answer(raw, vocabulary, aliases, prompts=model_prompts.render)
    try:
        with llm.explaining():
            return tag_suggest.sort_answer(
                raw, vocabulary, aliases, completer, prompts=model_prompts.render
            )
    except LlmError:
        return tag_suggest.sort_answer(raw, vocabulary, aliases, prompts=model_prompts.render)


@router.post("/tags/suggest")
def suggest_tags(
    body: SuggestTagsBody,
    studio: Studio = Depends(synced),
    session: Session | None = Depends(get_read_session, scope="function"),
    comfy: ComfyService = Depends(get_comfy),
    gallery: GalleryService = Depends(get_gallery),
    settings: SettingsService = Depends(get_settings),
    describe: DescribeService = Depends(get_describe),
    llm: LlmService = Depends(get_llm),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    """The describe model looks at the picture with the game's tags in the question; its words
    come back sorted into the game's tags (``listed``), the ones it said another way
    (``said_as``) and the new ones (``new``). Nothing is put on the picture. With the writer's
    model set up, it places the words spelling could not (``sorted_by``: ``writer``)."""
    file = _picture(body, studio, gallery)
    known = tag_vocabulary(session, studio.folder)
    vocabulary = [row["tag"] for row in known["tags"]]
    chosen, graph = describe_pipeline(comfy, settings, studio, body.workflow)
    comfy.require_reachable()
    question = tag_suggest.question(vocabulary, prompts=model_prompts.render)

    def run(client, job) -> dict:
        job.phase("uploading")
        return describe.describe(
            client,
            graph,
            file.read_bytes(),
            f"asset-workbench-tags{file.suffix.lower() or '.png'}",
            question,
            shape="free",
            detail="short",
            temperature=0.2,
            on_node=lambda node: job.phase(
                f"running {graph.get(node, {}).get('class_type', 'node')}"
            ),
        )

    with board.job(watch, "suggesting tags", total=1) as job:
        # In its turn on the render line, under this request's id.
        answer = in_turn(
            studio,
            comfy,
            board,
            run,
            kind=DESCRIBE,
            label=f"describe · {file.name}"[:80],
            body={"picture": file.name},
            entry_id=watch,
            job=job,
        )
        if answer is None:
            raise taken_off()
        job.phase("sorting the tags")
        found = _sorted(answer["raw"], vocabulary, known["aliases"], llm)
    return {**found, "raw": answer["raw"], "workflow": chosen["ref"]}
