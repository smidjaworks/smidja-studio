"""The board place: the open game's boards, each read and written whole, and the pictures put on them.

A board is ``board.py``'s: items (pictures, markdown notes, colour swatches, groups) and the
relations drawn between them. Only the server writes it: the page sends changes (``PATCH``,
workbench_sync operations), applied to the board as it is then, and every page showing it hears of
the change on ``/sync/stream`` (docs/spec/sync.md). A game has one or more (``Boards``): listed, made, renamed, removed
and brought back here; ``board.json`` is the active one, ``boards/{id}.json`` any one. A picture
put on a board is a library entry pointed at, or a file of the
board's own: a dropped or pasted file, or a render copied so the gallery can let go of it.
Each board has a chat (``board_chat.py``): the writer's model changes the board with the agent
tools, at once or, with ask first on, as a proposal the person applies.
A board is exported as a zip (``exports/board/``, a module per format: the board and its pictures,
or Markdown), and
a board zip brought back as a new board.
"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager
from functools import partial
from pathlib import Path

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from sprite_workbench.web.errors import Invalid, Refusal
from workbench_export import zip_files
from workbench_files import Reason, Refused
from workbench_sync import Batch, OpError

from .... import model_prompts, providers, uploads
from ....audit import AgentSessions
from ....board import Board, as_board, sync_refusal
from ....board_shapes import BoardDoc, Source
from ....docsync import BUS, scope_of
from ....exports.board import board_files, file_name, read_board_zip
from ....feature_registry import RECIPES as RECIPES_FEATURE
from ....feature_registry import WEB_SEARCH
from ....services import search_check
from ....services.asset_search import AssetSearch
from ....services.feature_service import FeatureService
from ....services.gallery_service import GalleryService
from ....services.llm_models import AuditedModel
from ....services.llm_service import LlmService, refuses_tools
from ....services.model_service import ModelService
from ....services.progress import ProgressBoard
from ....services.registry import Registry
from ....services.settings_service import SettingsService
from ....studio import Studio
from ....web.deps import (
    get_assets,
    get_features,
    get_gallery,
    get_llm,
    get_models,
    get_progress_board,
    get_registry,
    get_render_asks,
    get_sessions,
    get_settings,
    get_sprite_asks,
    get_studio,
    progress_id,
)
from ....web.leaving import until_left
from ....web.wire import MAX_UPLOAD_BYTES, Upload, base64_length, zip_response
from .. import board_pictures
from .. import recipe_steps as _recipe_steps  # noqa: F401 -- registers the board reading step
from ..board_chat import MAX_READS, MAX_TEXT, BoardChat, Speaker, Talk, chat_of
from ..board_tools import Live, RenderAsker, Searcher, SpriteMaker, addresses_in, game_of

MAX_BOARD_ZIP_BYTES = uploads.MAX_BOARD_ZIP_BYTES

router = APIRouter(prefix="/board")

# What a turn runs in, so the model's failure is said in words (``LlmService.explaining``).
Explaining = Callable[[], AbstractContextManager[None]]


class BoardBody(BaseModel):
    """The whole board. What cannot be kept (an unknown kind, a relation to an item not there) is left out."""

    items: list[dict] = Field(default_factory=list, max_length=2000)
    edges: list[dict] = Field(default_factory=list, max_length=4000)


class BoardChangeBody(BaseModel):
    """Changes to one board (``workbench_sync`` operations), from ``client``'s batch ``seq``."""

    v: int = 1
    client: str = Field("", max_length=64)
    seq: int = Field(0, ge=0)
    ops: list = Field(default_factory=list)


class BoardUpload(Upload):
    # No longer than the largest picture's.
    data: str = Field(max_length=base64_length(MAX_UPLOAD_BYTES))


class BoardPictureBody(BaseModel):
    """One picture to put on the board: a render of the game, a library entry or a dropped file."""

    render_id: str | None = None
    library_id: str | None = None
    upload: BoardUpload | None = None


class NewBoardBody(BaseModel):
    """A new board: empty, or a copy of ``copy_of``'s things. No name: ``board N`` (a copy: ``<name> copy``)."""

    name: str = Field("", max_length=60)
    copy_of: str | None = None


class RenameBoardBody(BaseModel):
    name: str = Field(min_length=1, max_length=60)


class ActiveBoardBody(BaseModel):
    id: str


class BoardZipBody(BaseModel):
    """A board zip, as a FileReader hands it over."""

    name: str = Field("", max_length=200)
    data: str = Field(max_length=base64_length(MAX_BOARD_ZIP_BYTES))


class ChatTurnBody(BaseModel):
    """What the person said, and the things they chose on the board (by id) when they said it."""

    text: str = Field(min_length=1, max_length=MAX_TEXT, pattern=r"\S")
    reads: list[str] = Field(default_factory=list, max_length=MAX_READS)
    # Search the web on this line (through the provider settings › web search names): the turn
    # is then proposed, as with ask first.
    web: bool = False


class AskFirstBody(BaseModel):
    on: bool


class ChatModel(BaseModel):
    provider: str = Field(min_length=1, max_length=64)
    id: str = Field(min_length=1, max_length=256)


class ChatModelBody(BaseModel):
    """The model the chat asks from now on; null for the settings' model."""

    model: ChatModel | None


class ApplyBody(BaseModel):
    """The calls (by id) whose changes the person kept."""

    keep: list[str] = Field(default_factory=list, max_length=100)


@router.get("/boards")
def list_boards(studio: Studio = Depends(get_studio)) -> dict:
    return studio.boards.payload()


@router.post("/boards")
def new_board(body: NewBoardBody, studio: Studio = Depends(get_studio)) -> dict:
    return studio.boards.create(body.name, copy_of=body.copy_of)


@router.put("/boards/active")
def activate_board(body: ActiveBoardBody, studio: Studio = Depends(get_studio)) -> dict:
    return studio.boards.activate(body.id)


@router.delete("/boards/{board_id}")
def remove_board(board_id: str, studio: Studio = Depends(get_studio)) -> dict:
    """The board leaves the list; its file stays, so it can be brought back."""
    return studio.boards.remove(board_id)


@router.post("/boards/{board_id}/bring-back")
def bring_back_board(board_id: str, studio: Studio = Depends(get_studio)) -> dict:
    return studio.boards.bring_back(board_id)


@router.get("/boards/{board_id}/export")
def export_board(
    board_id: str,
    fmt: str = Query("board", alias="format"),
    studio: Studio = Depends(get_studio),
    gallery: GalleryService = Depends(get_gallery),
) -> Response:
    """A board as one zip in a format of ``exports/board/``: ``smidjaboard`` or ``board`` (the same
    zip, to bring back), ``markdown``."""
    # Its drawings' strokes put back in, so what leaves stands on its own.
    doc = studio.boards.board(board_id).read(inline=True)
    name = next(
        (b["name"] for b in studio.boards.payload()["boards"] if b["id"] == board_id), "board"
    )

    def picture_of(source: Source) -> Path | None:
        if source["kind"] == "library":
            entry = gallery.entry(source["ref"])
            return Path(entry["file"]) if entry else None
        try:
            return studio.boards.picture_file(source["ref"])
        except KeyError:
            return None

    files = board_files(doc, name, picture_of, fmt)
    return zip_response(zip_files(files), file_name(name, fmt))


@router.post("/boards/import")
def import_board(body: BoardZipBody, studio: Studio = Depends(get_studio)) -> dict:
    """A board file (``.smidjaboard``) or board zip brought back as a new board, made the active one; its pictures become the game's."""
    checked = uploads.read(uploads.BOARD_FILES, body.name, body.data, _no_board_file)
    studio.boards.check_room()  # before its pictures are kept
    name, doc = read_board_zip(checked.data, studio.boards.keep_picture)
    return studio.boards.create(name or Path(body.name).stem[:60], doc=doc)


def _no_board_file(refused: Refused) -> Refusal:
    """A board file refused as the import says it: too large, or no zip at all."""
    if refused.reason is Reason.TOO_LARGE:
        return Invalid("board.import.too_large", "that zip is too large to bring back")
    return Invalid(
        "board.import.not_zip",
        "that is no board file; a board is brought back from its .smidjaboard or board zip",
    )


def _answer(studio: Studio, doc: BoardDoc, rev: int, **more: object) -> dict[str, object]:
    return {**doc, "rev": rev, "epoch": BUS.epoch, "scope": scope_of(studio.folder), **more}


def _read(board: Board, studio: Studio) -> dict:
    doc, rev = board.snapshot()
    return _answer(studio, doc, rev)


def _write(board: Board, studio: Studio, body: BoardBody) -> dict:
    written = board.replace(body.model_dump())
    return _answer(studio, as_board(written.doc), written.rev)


@router.get("/boards/{board_id}.json")
def read_board(board_id: str, studio: Studio = Depends(get_studio)) -> dict:
    return _read(studio.boards.board(board_id), studio)


@router.patch("/boards/{board_id}.json")
def change_board(
    board_id: str, body: BoardChangeBody, studio: Studio = Depends(get_studio)
) -> dict:
    """The changes applied to the board as it is now; everyone showing it is told."""
    board = studio.boards.board(board_id)
    try:
        written = board.change(Batch(body.ops, body.client, body.seq, body.v))
    except OpError as refused:
        raise sync_refusal(refused) from None
    return _answer(
        studio,
        as_board(written.doc),
        written.rev,
        ignored=len(written.ignored),
        repeated=written.repeated,
    )


@router.put("/boards/{board_id}.json")
def write_board(board_id: str, body: BoardBody, studio: Studio = Depends(get_studio)) -> dict:
    """The board replaced whole: an older page, a script. The page sends changes (PATCH)."""
    return _write(studio.boards.board(board_id), studio, body)


# After the .json routes: a board id never has a dot, but this path would take `2.json` too.
@router.patch("/boards/{board_id}")
def rename_board(
    board_id: str, body: RenameBoardBody, studio: Studio = Depends(get_studio)
) -> dict:
    return studio.boards.rename(board_id, body.name)


@router.get("/board.json")
def read(studio: Studio = Depends(get_studio)) -> dict:
    """The active board."""
    return _read(studio.boards.active(), studio)


@router.put("/board.json")
def write(body: BoardBody, studio: Studio = Depends(get_studio)) -> dict:
    return _write(studio.boards.active(), studio, body)


def _no_picture(refused: Refused) -> Refusal:
    """Why a dropped file is not read for the board, in the API's codes."""
    if refused.reason is Reason.TOO_LARGE:
        return Invalid("board.picture.too_large", "that file is too large for the board")
    return Invalid("board.picture.unreadable", "the dropped file could not be read")


@router.post("/picture")
def picture(
    body: BoardPictureBody,
    studio: Studio = Depends(get_studio),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """{source, w, h, name, file} for a picture item. Places nothing: the page saves the board."""
    if sum(x is not None for x in (body.render_id, body.library_id, body.upload)) != 1:
        raise Invalid("board.picture.choose_one", "choose one picture")
    if body.upload is not None:
        upload = body.upload
        # Whether it is a picture is the board's to say as it keeps it (board.picture.not_image).
        data = uploads.read(uploads.DROPPED_FILE, upload.name, upload.data, _no_picture).data
        return board_pictures.uploaded(studio, upload.name, data)
    if body.render_id is not None:
        return board_pictures.rendered(studio, body.render_id)
    return board_pictures.from_library(gallery, body.library_id)


@router.get("/picture/{name}")
def picture_file(name: str, studio: Studio = Depends(get_studio)) -> FileResponse:
    return FileResponse(studio.boards.picture_file(name))


# ---- the board's chat ---------------------------------------------------------------------------


def _chat(studio: Studio, board_id: str):
    studio.boards.board(board_id)  # a board the game never had is refused
    return chat_of(studio.folder)


@router.get("/boards/{board_id}/chat")
def read_chat(board_id: str, studio: Studio = Depends(get_studio)) -> dict:
    chat = _chat(studio, board_id).chats.read(board_id)
    chat.pop("session", None)  # the agent session's id is the server's
    return chat


@router.post("/boards/{board_id}/chat")
async def chat_turn(
    board_id: str,
    body: ChatTurnBody,
    request: Request,
    studio: Studio = Depends(get_studio),
    gallery: GalleryService = Depends(get_gallery),
    llm: LlmService = Depends(get_llm),
    models: ModelService = Depends(get_models),
    board: ProgressBoard = Depends(get_progress_board),
    sessions: AgentSessions = Depends(get_sessions),
    settings: SettingsService = Depends(get_settings),
    features: FeatureService = Depends(get_features),
    registry: Registry = Depends(get_registry),
    renders: RenderAsker = Depends(get_render_asks),
    sprites: SpriteMaker = Depends(get_sprite_asks),
    assets: AssetSearch = Depends(get_assets),
    watch: str | None = Depends(progress_id),
) -> dict:
    """One turn: the chat's model (or the settings') answers and calls tools until it is done.
    Each call is a row on the watched job as it is made; a model that cannot be offered tools
    writes its calls instead, at once when it is known not to. The chat as kept comes back; with
    ask first on, or the line asked to search the web, its last message holds the proposal.
    Async: the turn waits on the model on the server's loop, not in a pool thread; what reads
    settings, keys and files runs in the pool. A page that leaves cancels the turn: what it did
    is kept, marked stopped."""
    chat, model, speaker, talk, explaining = await run_in_threadpool(
        _turn_makings, studio, board_id, body, llm, models, settings, features
    )
    talk.renders = renders
    talk.sprites = sprites
    game = await run_in_threadpool(game_of, registry, studio)  # reads the games list
    live = Live(studio, gallery, assets, f"chat-{board_id}", board=board_id, game=game)
    with explaining(), board.job(watch, "talking to the board") as job:
        turn = chat.turn(
            model,
            live,
            talk,
            job,
            prompts=model_prompts.render,
            explaining=explaining,
            refuses=refuses_tools,
            speaker=speaker,
            recorder=lambda session, line: sessions.chat(
                session, project=str(studio.folder), board=board_id, line=line
            ),
        )
        return await until_left(request, turn)


def _turn_makings(
    studio: Studio,
    board_id: str,
    body: ChatTurnBody,
    llm: LlmService,
    models: ModelService,
    settings: SettingsService,
    features: FeatureService,
) -> tuple[BoardChat, AuditedModel, Speaker, Talk, Explaining]:
    """The board's chat, the model it asks, who that is, the person's line, and what words that
    model's failures. What the features switch off is refused here, whatever the page sent: a line with the web while web
    search is off, and the recipe tools while recipes are."""
    enabled = features.state().enabled()
    if body.web and WEB_SEARCH not in enabled:
        raise Invalid(
            "board.chat.web_off", "web search in the board's chat is off in settings › features"
        )
    searcher = _searcher(settings, body.text) if body.web else None
    chat = _chat(studio, board_id)
    chosen = chat.chats.read(board_id)["model"]
    picked = (chosen["provider"], chosen["id"]) if chosen else (None, None)
    model = llm.model(*picked, use="board.chat")
    talk = Talk(
        board_id,
        body.text.strip(),
        body.reads,
        searcher,
        RECIPES_FEATURE in enabled,
        WEB_SEARCH in enabled,
    )
    return chat, model, _speaker(models, chosen), talk, partial(llm.explaining, *picked)


def _searcher(settings: SettingsService, text: str) -> Searcher:
    """The web search a line asked for: the provider chosen in settings, with its key and
    address; a key or address it needs and does not have, refused. The addresses the line
    names may be read."""
    provider, key, saved_address = search_check.configured(settings)
    if provider.needs_key and not key:
        raise Invalid(
            "board.chat.no_search_key",
            "store a key for {provider} in settings › web search to search the web",
            provider=provider.label,
        )
    address = saved_address if provider.needs_address else None
    if provider.needs_address and not address:
        raise Invalid(
            "board.chat.no_search_address",
            "store {provider}'s address in settings › web search to search the web",
            provider=provider.label,
        )
    return Searcher(provider.make(key, address), known=addresses_in(text))


def _speaker(models: ModelService, chosen: dict | None) -> Speaker:
    """The model a turn asks, as the chat keeps it: the chosen one, or the settings' (then not
    named on its messages); whether it is known to write its calls; remembering a refusal."""
    current = models.settings.get()
    provider = chosen["provider"] if chosen else current["llm_provider"]
    model = chosen["id"] if chosen else current["llm_model"]
    return Speaker(
        model=chosen,
        writes=models.tools(provider, model) == "no",
        sees=models.sees(provider, model),
        on_refused=lambda: models.remember_no_tools(provider, model),
    )


@router.delete("/boards/{board_id}/chat")
def clear_chat(board_id: str, studio: Studio = Depends(get_studio)) -> dict:
    return _chat(studio, board_id).clear(board_id)


@router.put("/boards/{board_id}/chat/ask-first")
def chat_ask_first(board_id: str, body: AskFirstBody, studio: Studio = Depends(get_studio)) -> dict:
    return _chat(studio, board_id).ask_first(board_id, body.on)


@router.put("/boards/{board_id}/chat/model")
def chat_model(board_id: str, body: ChatModelBody, studio: Studio = Depends(get_studio)) -> dict:
    model = body.model.model_dump() if body.model else None
    if model and not providers.is_known(model["provider"]):
        raise Invalid(
            "board.chat.provider_unknown",
            "provider must be one of {allowed}",
            allowed=", ".join(providers.PROVIDERS.ids()),
        )
    return _chat(studio, board_id).set_model(board_id, model)


@router.post("/boards/{board_id}/chat/apply")
def chat_apply(
    board_id: str,
    body: ApplyBody,
    studio: Studio = Depends(get_studio),
    gallery: GalleryService = Depends(get_gallery),
    assets: AssetSearch = Depends(get_assets),
) -> dict:
    """The waiting proposal's kept changes, each its own batch (its own undo), in order."""
    live = Live(studio, gallery, assets, f"chat-{board_id}", board=board_id)
    return _chat(studio, board_id).apply(live, board_id, body.keep)


@router.delete("/boards/{board_id}/chat/proposal")
def chat_discard(board_id: str, studio: Studio = Depends(get_studio)) -> dict:
    return _chat(studio, board_id).discard(board_id)
