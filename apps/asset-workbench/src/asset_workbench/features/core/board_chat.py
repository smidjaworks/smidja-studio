"""The board's chat (docs/spec/agent-tools.md, board chat canvas 2026-11-05): a person talks to the
writer's model about one board, and the model changes it with the agent tools.

A turn is: the board as text and the chat so far, the person's line, then the model and the tools
in turn, until the model answers with no call, :data:`MAX_CALLS` calls were made, or the person
stops it. Each call is a row on the progress board while the turn runs (``job.set_items``), so the
page shows them as they happen. A refused call goes back to the model as what was said, and it may
try again; it counts toward the limit.

The model is a PydanticAI model (``LlmService.model``; docs/adr/0001). One that cannot be offered
tools (``refuses``, the host's test of the error it raised) writes its calls as JSON for the rest
of the turn (``workbench_agent.WrittenModel``), and the kept message says so (``written``).

With *ask first* on (kept per board), the tools change a scratch copy of the board instead
(``board_tools.Scratch``): the model reads its own changes back and goes on, and the turn ends
with a proposal, each change with its operations and the earlier changes it needs. Applying it
sends each change the person kept as its own batch, so its own undo; nothing reaches the board
before.

A line the person asked to search the web (``Talk.searcher``) is offered ``web_search`` too, and
its turn is always proposed, as with ask first: what a page said reaches the board only when the
person keeps it. Its message is marked ``web``.

A chat is kept per board in ``.asset-workbench/chats/<id>.json``, its last :data:`KEPT` messages;
only the server writes it, one turn at a time per board. A turn writes back the chat it read, so
while one runs, nothing else changes the chat (clear, ask first, the model, apply, discard): each
is refused with ``board.chat.busy``, as a second turn is.

The turn itself, the registry and the chat's log are ``workbench_agent``'s, which knows no board.
This module is the board's side: what the model is sent (the board as text, what was chosen), the
model's words (``model_prompts/board/board.chat.*``), the job's rows and ask first's proposal.
"""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager, nullcontext
from dataclasses import dataclass, replace

from pydantic_ai.models import Model

from sprite_workbench.web.errors import Conflict, Invalid, Missing, Refusal, error_of
from workbench_agent import (
    MAX_CALLS,
    CallRow,
    ChatLine,
    ChatLog,
    Fallback,
    Recorder,
    Table,
    ToolRegistry,
    Turn,
    Watcher,
    WrittenModel,
    arun_turn,
    history,
    said,
    you,
)
from workbench_core.jsonstore import JsonFile
from workbench_sync import Op

from ...agent_words import words, written_words
from ...audit.sessions import new_id
from ...board_shapes import BoardDoc
from ...model_prompts import Render
from ...projectdir import state_dir
from ...services.progress import Job
from .board_tools import TOOLS, WEB, Live, RenderAsker, Scratch, Searcher, SpriteMaker, caller_on
from .board_tools.catalog_writes import CREATES, TAGS, TIDIES, VARIES
from .board_tools.characters import TIES
from .board_tools.fence import digest, fence
from .board_tools.items import GIVES
from .board_tools.recipes import RUNS
from .board_tools.renders import QUEUES
from .board_tools.sprites import WRITES as SPRITE_WRITES
from .board_tools.text import board_text, title
from .board_tools.web import FETCHES, READS, WEB_READS

__all__ = [
    "KEPT",
    "MAX_CALLS",
    "MAX_READS",
    "MAX_TEXT",
    "WEB_CALLS",
    "BoardChat",
    "Chats",
    "Talk",
    "chat_of",
]

# What a chat keeps, and how much of it the model reads again each turn.
KEPT = 200
SENT = 40
MAX_TEXT = 4000
MAX_READS = 50
# The most of a board's text a turn's line carries; read_board answers the rest.
MAX_BOARD = 30_000
# The most of a call's args or result a chat keeps: a string's characters, a list's entries.
KEPT_CHARS = 2000
# A turn that may search the web makes this many calls.
WEB_CALLS = 24
KEPT_ITEMS = 200
# A chat runs on its own board: a new board is the page's to make.
NOT_OFFERED = frozenset({"new_board"})
# The tool only a model that sees images is offered.
VIEWS = "view_picture"
# A handler's no, of any kind: told to the model, which may try again. Anything else a handler
# raises is a fault, which the bridge tells as agent.tool_failed.
REFUSALS = (Refusal,)
CHATS = "chats"


# ---- the store ----------------------------------------------------------------------------------


class _Files:
    """A game's chats as files, one per board (the log's store)."""

    def __init__(self, folder) -> None:
        self.folder = state_dir(folder) / CHATS

    def read(self, key: str) -> dict:
        return JsonFile(self.folder / f"{key}.json").read()

    def write(self, key: str, value: dict) -> None:
        JsonFile(self.folder / f"{key}.json").write(value)


class Chats:
    """A game's chats, one per board, each with its *ask first* switch; a board's turns one at a
    time."""

    def __init__(self, folder) -> None:
        self.log = ChatLog(_Files(folder), KEPT)

    def read(self, board_id: str) -> dict:
        kept = self.log.read(board_id)
        return {
            "board": board_id,
            "ask_first": kept.get("ask_first") is True,
            "model": model_of(kept.get("model")),
            "session": kept.get("session") if isinstance(kept.get("session"), str) else None,
            "messages": kept["messages"],
        }

    def write(self, chat: dict) -> dict:
        kept = {"ask_first": chat["ask_first"], "messages": chat["messages"]}
        for key in ("model", "session"):
            if chat.get(key):
                kept[key] = chat[key]
        answer = self.log.write(chat["board"], kept)
        answer.pop("session", None)
        return {"board": chat["board"], "model": model_of(answer.pop("model", None)), **answer}

    def turn_lock(self, board_id: str) -> threading.Lock:
        return self.log.turn_lock(board_id)

    @contextmanager
    def between_turns(self, board_id: str) -> Iterator[None]:
        """Hold the board's turn lock for a change to its chat; refused while a turn holds it."""
        lock = self.turn_lock(board_id)
        if not lock.acquire(blocking=False):
            raise _busy()
        try:
            yield
        finally:
            lock.release()


def _busy() -> Conflict:
    return Conflict("board.chat.busy", "this board's chat is still answering")


def model_of(kept: object) -> dict | None:
    """A chat's model as kept, ``{provider, id}``, or None (the settings' model) for anything
    else."""
    if isinstance(kept, dict) and all(
        isinstance(kept.get(k), str) and kept[k] for k in ("provider", "id")
    ):
        return {"provider": kept["provider"], "id": kept["id"]}
    return None


@dataclass(frozen=True)
class Speaker:
    """The model a turn is asked of: who it is (kept on its message), whether it is known not to
    call tools (it then writes its calls at once), whether it ``sees`` images (``view_picture``
    sends it the picture; one that does not is not offered the tool), and what to do when it
    refuses tools."""

    model: dict | None = None
    writes: bool = False
    sees: bool = False
    on_refused: Callable[[], None] = lambda: None


# ---- what the model is sent ---------------------------------------------------------------------


def selected(doc: BoardDoc, reads: list[str]) -> str:
    """The things the person chose, one a line: ``id (title)``."""
    titles = {item["id"]: title(item) for item in doc["items"]}
    lines = [f"{i} ({titles[i]})" if titles[i] else i for i in reads if i in titles]
    return "\n".join(lines)


def build_messages(
    board: str,
    kept: list[dict],
    text: str,
    chosen: str,
    *,
    prompts: Render,
    proposing: bool = False,
    web: bool | None = None,
) -> list[ChatLine]:
    """The system prompt (told when the turn only proposes, and whether it may search the web:
    ``web`` is None while web search is off in settings), the chat so far (its words, and what
    each turn's calls were), then this turn's line with the board: at most ``MAX_BOARD``
    characters of it, between marks no note can write (``board_tools/fence.py``)."""
    rules = prompts("board.chat.system", max_calls=calls_of(bool(web)))
    if proposing:
        rules += "\n" + prompts("board.chat.proposing")
    if web:
        rules += "\n" + prompts("board.chat.web_on", max_reads=WEB_READS)
    elif web is not None:
        rules += "\n" + prompts("board.chat.web_off")
    system: ChatLine = {"role": "system", "content": rules}
    if len(board) > MAX_BOARD:
        board = board[:MAX_BOARD] + "\n… the board goes on; read_board answers all of it."
    board = fence("board", board, digest(board))
    if chosen:
        line = prompts("board.chat.with_selection", text=text, board=board, selected=chosen)
    else:
        line = prompts("board.chat.turn", text=text, board=board)
    return [system, *history(kept, SENT), {"role": "user", "content": line}]


# ---- a turn's rows ------------------------------------------------------------------------------


class Watch(Watcher):
    """A turn as its job shows it: each call a row as it is made, and the job's stop. With ask
    first (``scratch``), also which call proposed which change: its row's index -> the change's
    index in the scratch."""

    def __init__(self, job: Job, scratch: Scratch | None = None) -> None:
        self.job = job
        self.scratch = scratch
        self.changes: dict[int, int] = {}
        self._seen = 0

    def should_stop(self) -> bool:
        return self.job.should_stop()

    def calling(self, rows: list[CallRow], asked: CallRow) -> None:
        self.job.set_items(_items(rows, running=asked))

    def called(self, rows: list[CallRow]) -> None:
        proposed = len(self.scratch.proposed) if self.scratch is not None else 0
        if proposed > self._seen:
            self.changes[len(rows) - 1] = self._seen
            self._seen = proposed
        self.job.set_items(_items(rows))


def _items(rows: list[CallRow], running: CallRow | None = None) -> list[dict[str, object]]:
    """The calls as the progress board's items: each row as ``call``, and the one running."""
    items: list[dict[str, object]] = [
        {
            "index": at,
            "status": "done" if row["status"] == "done" else "failed",
            "label": row["tool"],
            "call": row,
        }
        for at, row in enumerate(rows)
    ]
    if running is not None:
        items.append(
            {"index": len(rows), "status": "running", "label": running["tool"], "call": running}
        )
    return items


# ---- proposals (ask first) ----------------------------------------------------------------------


def _created(ops: list[dict]) -> set[str]:
    return {op["id"] for op in ops if op["op"] == "put"}


def _named(ops: list[Op]) -> set[str]:
    """Every id a batch's operations name: what they change, and what a put or set points at."""
    named: set[object] = set()
    for op in ops:
        if op["op"] == "order":
            continue
        named.add(op.get("id"))
        if op["op"] == "put":
            named.update(op["entity"].get(k) for k in ("from", "to", "group"))
        elif op["op"] == "set":
            named.add(op["fields"].get("group"))
    return {i for i in named if isinstance(i, str)}


def proposal(turn: Turn, watch: Watch) -> list[dict]:
    """The turn's changes, in order: the call, its board, its operations and the earlier changes
    (by call id) whose new things it names, so keeping it keeps them."""
    changes = []
    for row_index, change_index in sorted(watch.changes.items()):
        proposed = watch.scratch.proposed[change_index]
        made_before = [(c["call"], _created(c["ops"])) for c in changes]
        names = _named(proposed.ops)
        needs = [call for call, made in made_before if made & names]
        changes.append(
            {
                "call": turn.calls[row_index]["id"],
                "board": proposed.board,
                "ops": proposed.ops,
                "needs": needs,
            }
        )
    return changes


# ---- the service the routes call ---------------------------------------------------------------


@dataclass
class Talk:
    """One turn's makings: who asks, about which board, with what; ``searcher`` when the person
    asked this line to search the web."""

    board: str
    text: str
    reads: list[str]
    searcher: Searcher | None = None
    # Whether the recipes feature is on: the recipe tools are offered only then.
    recipes: bool = False
    # Whether web search is on in settings: a line sent without it is told how to ask for it.
    web_offered: bool = False
    # What puts a render on the render line (queue_render); None offers no render to queue.
    renders: RenderAsker | None = None
    # What makes sprites of frame sets (make_frame_set …); None offers none of those tools.
    sprites: SpriteMaker | None = None


# The record of a chat's turn (docs/adr/0001), given the chat's session and the person's line;
# None keeps no record.
RecorderFor = Callable[[str, str], Recorder]


@dataclass(frozen=True)
class _Ready:
    """A turn's makings, read before the model is asked."""

    chat: dict
    messages: list[ChatLine]
    table: Table
    watch: Watch


def _answered(kept: dict, turn: Turn, talk: Talk, ready: _Ready) -> dict:
    """The model's message as kept: marked ``web`` for a searched line, with ask first's
    proposal when the turn made changes."""
    if talk.searcher:
        kept["web"] = True
    if ready.watch.changes:
        kept["proposal"] = {"state": "waiting", "changes": proposal(turn, ready.watch)}
    return kept


class BoardChat:
    """A game's chats, and turns on them, over the open game's boards."""

    def __init__(self, chats: Chats, tools: ToolRegistry) -> None:
        self.chats = chats
        self.tools = tools

    async def turn(
        self,
        model: Model,
        live: Live,
        talk: Talk,
        job: Job,
        *,
        prompts: Render,
        explaining: Callable[[], AbstractContextManager] = nullcontext,
        refuses: Callable[[Exception], bool] = lambda failed: False,
        speaker: Speaker | None = None,
        recorder: RecorderFor | None = None,
    ) -> dict:
        """One turn, awaited on the server's loop; what reads or writes files (the chat, the
        board, the tools) runs in worker threads. ``explaining`` turns the model's failures into
        the one error shape (the LlmService's), inside, so a failed turn is kept with the error
        the page is answered. ``refuses`` says whether an error the model raised means it will
        not be offered tools: the model then writes its calls. ``recorder`` keeps the turn in the
        chat's agent session, one per chat until it is cleared."""
        lock = self.chats.turn_lock(talk.board)
        if not lock.acquire(blocking=False):
            raise _busy()
        speaker = speaker or Speaker()
        try:
            ready = await asyncio.to_thread(
                self._ready, live, talk, job, prompts, recorder, speaker.sees
            )
            written = WrittenModel(model, written_words(prompts))
            asked = written if speaker.writes else Fallback(model, written, refuses)
            turn = Turn()
            try:
                with explaining():
                    await arun_turn(asked, ready.table, ready.messages, turn)
            except Exception as failed:
                kept = await asyncio.to_thread(
                    _said, turn, asked, speaker, error_of(failed, "upstream.llm")
                )
                await asyncio.to_thread(self._keep, ready.chat, kept)
                raise
            except asyncio.CancelledError:  # the page left: what was done is kept, stopped
                live.left = True  # a call still running in its thread changes nothing more
                kept = await asyncio.to_thread(_said, turn, asked, speaker)
                await asyncio.to_thread(self._keep, ready.chat, kept)
                raise
            kept = await asyncio.to_thread(_said, turn, asked, speaker)
            return await asyncio.to_thread(
                self._keep, ready.chat, _answered(kept, turn, talk, ready)
            )
        finally:
            lock.release()

    def _ready(
        self,
        live: Live,
        talk: Talk,
        job: Job,
        prompts: Render,
        recorder: RecorderFor | None,
        sees: bool,
    ) -> _Ready:
        """What a turn starts from: the chat with the person's line (kept at once, so a reload
        shows it while the turn runs), the messages the model is sent, the table it calls on,
        and the watch of its rows."""
        chat = _settled(self.chats.read(talk.board))
        chat["session"] = chat["session"] or new_id("chat")
        doc, _ = live.read(talk.board)
        listed = live.boards()
        name = next((b["name"] for b in listed["boards"] if b["id"] == talk.board), "")
        board = board_text(talk.board, name, talk.board == listed["active"], doc, is_default=True)
        scratch = Scratch(live) if chat["ask_first"] or talk.searcher else None
        messages = build_messages(
            board,
            chat["messages"],
            talk.text,
            selected(doc, talk.reads),
            prompts=prompts,
            proposing=scratch is not None,
            web=_web(talk),
        )
        watch = Watch(job, scratch)
        table = Table(
            self.tools,
            _caller(scratch or live, talk),
            words(prompts),
            watch,
            max_calls=calls_of(talk.searcher is not None),
            skip=_skipped(scratch, talk.searcher, sees),
            refusals=REFUSALS,
            pictures=sees,
            recorder=recorder(chat["session"], talk.text) if recorder else None,
        )
        chat["messages"].append(you(talk.text, reads=talk.reads))
        self.chats.write(chat)
        return _Ready(chat, messages, table, watch)

    def _keep(self, chat: dict, said: dict) -> dict:
        chat["messages"].append(said)
        return self.chats.write(chat)

    def apply(self, live: Live, board_id: str, keep: list[str]) -> dict:
        """The waiting proposal's kept changes sent, each its own batch, in order. A change the
        board refuses leaves the proposal waiting with what was sent before it as ``applied``
        (and out of ``changes``), so trying again does not send those twice."""
        with self.chats.between_turns(board_id):
            chat = self.chats.read(board_id)
            waiting = _waiting(chat)
            if waiting is None:
                raise Missing("board.chat.no_proposal", "nothing is waiting to be applied")
            self._send(live, chat, waiting["proposal"], keep)
            return self.chats.write(chat)

    def _send(self, live: Live, chat: dict, proposal: dict, keep: list[str]) -> None:
        changes = proposal["changes"]
        done: list[str] = list(proposal.get("applied") or [])
        kept = [c for c in changes if c["call"] in keep]
        for change in kept:
            missing = [n for n in change["needs"] if n not in keep and n not in done]
            if missing:
                raise Invalid(
                    "board.chat.needs",
                    "change {call} needs {needs}, which is not kept",
                    call=change["call"],
                    needs=", ".join(missing),
                )
        ignored = int(proposal.get("ignored") or 0)
        for change in kept:
            try:
                ignored += live.change(change["board"], change["ops"]).ignored
            except Exception:
                # What was sent stays sent: the proposal waits with the rest.
                left = [c for c in changes if c["call"] not in done]
                proposal.update(changes=left, applied=done, ignored=ignored)
                self.chats.write(chat)
                raise
            done.append(change["call"])
        proposal.clear()
        proposal.update(
            state="applied",
            applied=done,
            skipped=[c["call"] for c in changes if c["call"] not in done],
            ignored=ignored,
        )

    def discard(self, board_id: str) -> dict:
        with self.chats.between_turns(board_id):
            chat = self.chats.read(board_id)
            if _waiting(chat) is None:
                raise Missing("board.chat.no_proposal", "nothing is waiting to be applied")
            return self.chats.write(_settled(chat))

    def set_model(self, board_id: str, model: dict | None) -> dict:
        """The model this board's chat asks from now on (None: the settings' model)."""
        with self.chats.between_turns(board_id):
            chat = self.chats.read(board_id)
            chat["model"] = model_of(model)
            return self.chats.write(chat)

    def ask_first(self, board_id: str, on: bool) -> dict:
        with self.chats.between_turns(board_id):
            chat = self.chats.read(board_id)
            chat["ask_first"] = on
            return self.chats.write(chat)

    def clear(self, board_id: str) -> dict:
        """The chat emptied; its next turn starts a new agent session."""
        with self.chats.between_turns(board_id):
            chat = self.chats.read(board_id)
            chat["messages"] = []
            chat["session"] = None
            return self.chats.write(chat)


def _caller(boards: Live | Scratch, talk: Talk):
    """The turn's caller: its boards, the recipes while that feature is on, the render line, and
    the web when the person asked for it."""
    caller = caller_on(boards, recipes=talk.recipes, renders=talk.renders, sprites=talk.sprites)
    if talk.searcher is None:
        return caller
    return replace(caller, parts={**caller.parts, WEB: talk.searcher})


def _skipped(scratch: Scratch | None, searcher: Searcher | None, sees: bool) -> frozenset[str]:
    """What the turn is not offered: a new board; a run, a render queued, a tie, an item given, a
    character or a variation made, a tag changed or a sprite made when it only proposes (all are
    real); ``web_read`` when the provider reads no pages, ``add_web_picture`` when it fetches no
    pictures; ``view_picture`` to a model that sees no images (it would read only the
    picture's size)."""
    skip = set(NOT_OFFERED)
    if not sees:
        skip.add(VIEWS)
    if scratch is not None:
        skip.update((RUNS, QUEUES, TIES, GIVES, CREATES, VARIES, TAGS, TIDIES, *SPRITE_WRITES))
    if searcher is not None and not searcher.engine.capabilities.reads:
        skip.add(READS)
    if searcher is not None and not searcher.fetches:
        skip.add(FETCHES)
    return frozenset(skip)


def calls_of(web: bool) -> int:
    """How many calls a turn makes: more when it may search the web, since looking things up
    takes calls before the first one that writes."""
    return WEB_CALLS if web else MAX_CALLS


def _web(talk: Talk) -> bool | None:
    """Whether the turn may search the web; None while web search is off in settings."""
    if talk.searcher is not None:
        return True
    return False if talk.web_offered else None


def _said(
    turn: Turn, model: Fallback | WrittenModel, speaker: Speaker, error: dict | None = None
) -> dict:
    """The model's message as kept: which model said it, and ``written`` when it wrote its calls,
    not offered the tools. A model that refused them is told to the speaker's ``on_refused``."""
    kept = said(turn, error)
    # A call's args and result are kept for its row, cut short: a page read or a drawing's
    # points would grow the chat file by far more than the row shows.
    calls = kept.get("calls")
    kept["calls"] = [_trimmed(call) for call in calls] if isinstance(calls, list) else []
    if speaker.model:
        kept["model"] = speaker.model
    fell = isinstance(model, Fallback) and model.fell
    if fell:
        speaker.on_refused()
    if fell or isinstance(model, WrittenModel):
        kept["written"] = True
    return kept


def _trimmed(value: object) -> object:
    """``value`` as a chat keeps it: a long string cut to ``KEPT_CHARS``, a long list to
    ``KEPT_ITEMS`` entries, all the way down; a copy, so the turn's own rows stay whole."""
    if isinstance(value, str):
        return value if len(value) <= KEPT_CHARS else value[:KEPT_CHARS] + "…"
    if isinstance(value, list):
        return [_trimmed(each) for each in value[:KEPT_ITEMS]]
    if isinstance(value, dict):
        return {key: _trimmed(each) for key, each in value.items()}
    return value


def _waiting(chat: dict) -> dict | None:
    """The model's message whose proposal waits, if one does (only ever the last)."""
    last = chat["messages"][-1] if chat["messages"] else None
    if last and (last.get("proposal") or {}).get("state") == "waiting":
        return last
    return None


def _settled(chat: dict) -> dict:
    """The chat with a waiting proposal discarded: a new turn, or the person, let it go."""
    waiting = _waiting(chat)
    if waiting is not None:
        proposal = waiting["proposal"]
        skipped = [c["call"] for c in proposal["changes"]]
        applied = list(proposal.get("applied") or [])
        waiting["proposal"] = {"state": "discarded", "applied": applied, "skipped": skipped}
    return chat


_OPEN: dict[str, BoardChat] = {}
_OPEN_GUARD = threading.Lock()


def chat_of(folder) -> BoardChat:
    """The game's chats: one per folder for the server's life, so a board's turn lock is shared
    by every request about it."""
    with _OPEN_GUARD:
        key = str(folder)
        if key not in _OPEN:
            _OPEN[key] = BoardChat(Chats(folder), TOOLS)
        return _OPEN[key]
