"""The board's chat (docs/spec/agent-tools.md, board chat canvas 2026-11-05): a person talks to the
writer's model about one board, and the model changes it with the agent tools.

A turn is: the board as text and the chat so far, the person's line, then the model and the tools
in turn, until the model answers with no call, :data:`MAX_CALLS` calls were made, or the person
stops it. Each call is a row on the progress board while the turn runs (``job.set_items``), so the
page shows them as they happen. A refused call goes back to the model as what was said, and it may
try again; it counts toward the limit.

With *ask first* on (kept per board), the tools change a scratch copy of the board instead
(``board_tools.Scratch``): the model reads its own changes back and goes on, and the turn ends
with a proposal, each change with its operations and the earlier changes it needs. Applying it
sends each change the person kept as its own batch, so its own undo; nothing reaches the board
before.

A chat is kept per board in ``.asset-workbench/chats/<id>.json``, its last :data:`KEPT` messages;
only the server writes it, one turn at a time per board.
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass, field

from sprite_workbench.web.errors import Conflict, Invalid, Missing
from workbench_core.jsonstore import JsonFile

from ...agent_tools import Caller, ToolRegistry
from ...model_prompts import Render
from ...projectdir import state_dir
from ...services.progress import Job
from .board_tools import TOOLS, Live, Scratch
from .board_tools.text import board_text, title

MAX_CALLS = 12
# What a chat keeps, and how much of it the model reads again each turn.
KEPT = 200
SENT = 40
MAX_TEXT = 4000
MAX_READS = 50
# A chat runs on its own board: a new board is the page's to make.
NOT_OFFERED = {"new_board"}
CHATS = "chats"


def _now() -> int:
    return int(time.time())


# ---- the store ----------------------------------------------------------------------------------


class Chats:
    """A game's chats, one file per board; a board's turns one at a time."""

    def __init__(self, folder) -> None:
        self.folder = state_dir(folder) / CHATS
        self._busy: dict[str, threading.Lock] = {}
        self._guard = threading.Lock()

    def _file(self, board_id: str) -> JsonFile:
        return JsonFile(self.folder / f"{board_id}.json")

    def read(self, board_id: str) -> dict:
        kept = self._file(board_id).read()
        messages = kept.get("messages") if isinstance(kept.get("messages"), list) else []
        return {
            "board": board_id,
            "ask_first": kept.get("ask_first") is True,
            "messages": [m for m in messages if isinstance(m, dict)][-KEPT:],
        }

    def write(self, chat: dict) -> dict:
        kept = {"ask_first": chat["ask_first"], "messages": chat["messages"][-KEPT:]}
        self._file(chat["board"]).write(kept)
        return {"board": chat["board"], **kept}

    def turn_lock(self, board_id: str) -> threading.Lock:
        with self._guard:
            return self._busy.setdefault(board_id, threading.Lock())


# ---- what the model is sent ---------------------------------------------------------------------


def offered(tools: ToolRegistry) -> list[dict]:
    """The tools in OpenAI's shape, as prompt-forge's ``complete_tools`` sends them."""
    return [
        {
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool["description"],
                "parameters": tool["inputSchema"],
            },
        }
        for tool in tools.tools()
        if tool["name"] not in NOT_OFFERED
    ]


def selected(doc: dict, reads: list[str]) -> str:
    """The things the person chose, one a line: ``id (title)``."""
    titles = {item["id"]: title(item) for item in doc["items"]}
    lines = [f"{i} ({titles[i]})" if titles[i] else i for i in reads if i in titles]
    return "\n".join(lines)


def build_messages(
    board: str, history: list[dict], text: str, chosen: str, *, prompts: Render
) -> list[dict]:
    """The system prompt, the chat so far (its words only), then this turn's line with the board."""
    messages = [{"role": "system", "content": prompts("board.chat.system", max_calls=MAX_CALLS)}]
    for said in history[-SENT:]:
        if said.get("text"):
            role = "user" if said["role"] == "you" else "assistant"
            messages.append({"role": role, "content": said["text"]})
    if chosen:
        line = prompts("board.chat.with_selection", text=text, board=board, selected=chosen)
    else:
        line = prompts("board.chat.turn", text=text, board=board)
    messages.append({"role": "user", "content": line})
    return messages


# ---- a turn ----------------------------------------------------------------------------------


@dataclass
class Turn:
    """What a turn did: the model's words, a row per call, and why it ended early, if it did."""

    text: str = ""
    calls: list[dict] = field(default_factory=list)
    stopped: bool = False
    limited: bool = False
    # For each call that proposed a change: its row index -> the change's index in the scratch.
    changes: dict[int, int] = field(default_factory=dict)


def _told(answer) -> str:
    """A tool's answer as the model reads it."""
    return answer.text if answer.text is not None else json.dumps(answer.result)


def _run(tools: ToolRegistry, caller: Caller, call, prompts: Render) -> tuple[dict, str]:
    """One call's row, and what the model is told of it."""
    row = {"id": call.id, "tool": call.name, "args": call.args or {}, "status": "done"}
    if call.args is None:
        row.update(status="refused", error={"code": "agent.bad_args", "message": call.error})
        return row, prompts("board.chat.refused", why=call.error)
    try:
        answer = tools.call(call.name, call.args, caller)
    except (Invalid, Missing, Conflict) as refused:
        row.update(status="refused", error={"code": refused.code, "message": refused.message})
        return row, prompts("board.chat.refused", why=f"{refused.message} ({refused.code})")
    row["result"] = answer.result
    return row, _told(answer)


def _asked(reply) -> dict:
    """The model's reply as the next request carries it back."""
    calls = [
        {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": c.raw or "{}"}}
        for c in reply.calls
    ]
    return {"role": "assistant", "content": reply.text or None, "tool_calls": calls}


def run_turn(
    completer,
    tools: ToolRegistry,
    caller: Caller,
    messages: list[dict],
    job: Job,
    turn: Turn,
    *,
    prompts: Render,
) -> Turn:
    """The model and the tools in turn, each call's row on ``job`` (and in ``turn``) as it is
    made, so a turn the model fails part-way still says what it did."""
    said = []
    menu = offered(tools)
    while not turn.stopped and not turn.limited:
        if job.should_stop():
            turn.stopped = True
            break
        reply = completer.complete_tools(messages, menu)
        if reply.text.strip():
            said.append(reply.text.strip())
        if not reply.calls:
            break
        messages.append(_asked(reply))
        for call in reply.calls:
            told = _step(turn, tools, caller, call, job, prompts)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": told})
        turn.text = "\n\n".join(said)
    turn.text = "\n\n".join(said)
    return turn


def _step(turn: Turn, tools: ToolRegistry, caller: Caller, call, job: Job, prompts: Render) -> str:
    """One call made (or not: stopped, past the limit), its row added; what the model is told."""
    if turn.stopped or job.should_stop():
        turn.stopped = True
        return prompts("board.chat.stopped")
    if len(turn.calls) >= MAX_CALLS:
        turn.limited = True
        return prompts("board.chat.limited", max_calls=MAX_CALLS)
    before = len(getattr(caller.target, "proposed", []))
    asked = {"id": call.id, "tool": call.name, "args": call.args or {}, "status": "done"}
    job.set_items(_items(turn.calls, running=asked))
    row, told = _run(tools, caller, call, prompts)
    if len(getattr(caller.target, "proposed", [])) > before:
        turn.changes[len(turn.calls)] = before
    turn.calls.append(row)
    job.set_items(_items(turn.calls))
    return told


def _items(rows: list[dict], running: dict | None = None) -> list[dict]:
    """The calls as the progress board's items: each row as ``call``, and the one running."""
    items = [
        {
            "index": at,
            "status": "failed" if row["status"] == "refused" else "done",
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


def _named(ops: list[dict]) -> set[str]:
    """Every id a batch's operations name: what they change, and what a put or set points at."""
    named = set()
    for op in ops:
        named.add(op.get("id"))
        entity = op.get("entity") or {}
        fields = op.get("fields") or {}
        named.update(entity.get(k) for k in ("from", "to", "group"))
        named.add(fields.get("group"))
    return {i for i in named if isinstance(i, str)}


def proposal(turn: Turn, scratch: Scratch) -> list[dict]:
    """The turn's changes, in order: the call, its board, its operations and the earlier changes
    (by call id) whose new things it names, so keeping it keeps them."""
    changes = []
    for row_index, change_index in sorted(turn.changes.items()):
        proposed = scratch.proposed[change_index]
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
    """One turn's makings: who asks, about which board, with what."""

    board: str
    text: str
    reads: list[str]


class BoardChat:
    """A game's chats, and turns on them, over the open game's boards."""

    def __init__(self, chats: Chats, tools: ToolRegistry) -> None:
        self.chats = chats
        self.tools = tools

    def turn(
        self,
        completer,
        live: Live,
        talk: Talk,
        job: Job,
        *,
        prompts: Render,
        explaining: Callable[[], AbstractContextManager] = nullcontext,
    ) -> dict:
        """One turn. ``explaining`` turns the model's failures into the one error shape (the
        LlmService's), inside, so a failed turn is kept with the error the page is answered."""
        lock = self.chats.turn_lock(talk.board)
        if not lock.acquire(blocking=False):
            raise Conflict("board.chat.busy", "this board's chat is still answering")
        try:
            return self._turn(completer, live, talk, job, prompts, explaining)
        finally:
            lock.release()

    def _turn(
        self, completer, live: Live, talk: Talk, job: Job, prompts: Render, explaining
    ) -> dict:
        chat = _settled(self.chats.read(talk.board))
        doc, _ = live.read(talk.board)
        listed = live.boards()
        name = next((b["name"] for b in listed["boards"] if b["id"] == talk.board), "")
        board = board_text(talk.board, name, talk.board == listed["active"], doc)
        messages = build_messages(
            board, chat["messages"], talk.text, selected(doc, talk.reads), prompts=prompts
        )
        target = Scratch(live) if chat["ask_first"] else live
        caller = Caller(live.client, target, reads_files=False)
        chat["messages"].append(
            {"role": "you", "text": talk.text, "reads": talk.reads, "at": _now()}
        )
        turn = Turn()
        try:
            with explaining():
                run_turn(completer, self.tools, caller, messages, job, turn, prompts=prompts)
        except Exception as failed:
            chat["messages"].append(_said(turn, failed))
            self.chats.write(chat)
            raise
        said = _said(turn)
        if chat["ask_first"] and turn.changes:
            said["proposal"] = {"state": "waiting", "changes": proposal(turn, target)}
        chat["messages"].append(said)
        return self.chats.write(chat)

    def apply(self, live: Live, board_id: str, keep: list[str]) -> dict:
        """The waiting proposal's kept changes sent, each its own batch, in order."""
        chat = self.chats.read(board_id)
        waiting = _waiting(chat)
        if waiting is None:
            raise Missing("board.chat.no_proposal", "nothing is waiting to be applied")
        changes = waiting["proposal"]["changes"]
        kept = [c for c in changes if c["call"] in keep]
        for change in kept:
            missing = [n for n in change["needs"] if n not in keep]
            if missing:
                raise Invalid(
                    "board.chat.needs",
                    "change {call} needs {needs}, which is not kept",
                    call=change["call"],
                    needs=", ".join(missing),
                )
        ignored = 0
        for change in kept:
            ignored += live.change(change["board"], change["ops"]).ignored
        waiting["proposal"] = {
            "state": "applied",
            "applied": [c["call"] for c in kept],
            "skipped": [c["call"] for c in changes if c not in kept],
            "ignored": ignored,
        }
        return self.chats.write(chat)

    def discard(self, board_id: str) -> dict:
        chat = self.chats.read(board_id)
        if _waiting(chat) is None:
            raise Missing("board.chat.no_proposal", "nothing is waiting to be applied")
        return self.chats.write(_settled(chat))

    def ask_first(self, board_id: str, on: bool) -> dict:
        chat = self.chats.read(board_id)
        chat["ask_first"] = on
        return self.chats.write(chat)

    def clear(self, board_id: str) -> dict:
        chat = self.chats.read(board_id)
        chat["messages"] = []
        return self.chats.write(chat)


def _said(turn: Turn, failed: Exception | None = None) -> dict:
    said = {"role": "model", "text": turn.text, "calls": turn.calls, "at": _now()}
    if turn.stopped:
        said["stopped"] = True
    if turn.limited:
        said["limited"] = True
    if failed is not None:
        said["error"] = {
            "code": getattr(failed, "code", "upstream.llm"),
            "message": getattr(failed, "message", str(failed)),
            "params": getattr(failed, "params", {}),
        }
    return said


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
        skipped = [c["call"] for c in waiting["proposal"]["changes"]]
        waiting["proposal"] = {"state": "discarded", "applied": [], "skipped": skipped}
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
