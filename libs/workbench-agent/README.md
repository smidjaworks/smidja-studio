# workbench-agent

Tools a workbench offers a model, and the chat in which a model uses them. The host describes
its tools and registers a handler for each; the library checks every call against the tool's
schema, runs a model and the tools in turn, and keeps the chat. It is a library only: no command,
no pages, no model client and no storage of its own. Its one dependency is `jsonschema`. It knows
nothing of the app, of boards, or of what any tool does.

asset-workbench is its user: `src/asset_workbench/agent_tools.py` (the described list, the
refusals as the app's coded errors), `features/core/board_tools/` (the board's tools),
`features/core/board_chat.py` (the board's chat) and the `/agent/tools` routes workbench-mcp
relays. The architecture is in `docs/spec/agent-tools.md`.

## What it holds

| Module       | What it gives                                                                                           |
| ------------ | ------------------------------------------------------------------------------------------------------- |
| `tools.py`   | `ToolRegistry` (`register`, `check`, `tools`, `call`), `Caller` (`client`, `parts`, `may`), `Answer`    |
| `turn.py`    | `run_turn(model, table, messages, turn)`, `Table`, `Turn`, `Words`, `Watcher`, `offered`, `told_of`     |
| `written.py` | `Written` (a model that writes its calls as JSON), `WrittenWords`, `Fallback` (one model, then another) |
| `log.py`     | `ChatLog` over a `Store` (`read`, `write`, `turn_lock`), `you`, `said`, `history`                       |
| `errors.py`  | `Refused` and its kinds: `NoTool`, `NoPart`, `BadArgs` (with every `Problem`)                           |

## Tools

A tool is described as an MCP tool is (`name`, `description`, `inputSchema`, `outputSchema`);
whatever else the host keeps in the description is handed back as it is. A handler takes the
arguments, already checked, and the caller.

```python
from workbench_agent import Answer, Caller, ToolRegistry


def add_note(args: dict, caller: Caller) -> Answer:
    board = caller.part("board")  # the part this tool was registered as needing
    return Answer({"id": board.add(args["text"])})


TOOLS = ToolRegistry(described)  # the host's list, in the order a model sees it
TOOLS.register("add_note", add_note, needs=("board",))
TOOLS.check()  # every described tool has its handler, or this raises

agent = Caller("mcp-1f", {"board": boards}, may=frozenset({"files"}))
TOOLS.tools(agent)  # the tools this caller reaches
TOOLS.call("add_note", {"text": "# Moths"}, agent).body()  # {"result": {...}, "text"?, "image"?}
```

- **Parts.** A tool acts on a part of the host's workbench, named when it is registered. A
  caller carries its parts by name; it is offered only the tools whose parts it has, and a call
  without one is `NoPart`. So two callers can reach different things through one registry, and a
  caller can be handed a copy in place of the real thing (a proposal).
- **`may`** is what else a caller is allowed, in the host's words; a handler asks
  `caller.allows("files")`.
- **Refusals.** `NoTool`, `NoPart` and `BadArgs` are `Refused`: each has a `code`
  (`agent.no_tool`, `agent.no_part`, `agent.bad_args`), a `message` and the `params` it was built
  from, for the host to say in its own error shape. `BadArgs.problems` lists every way the
  arguments do not fit (`field`, `why`).

## A turn

```python
from workbench_agent import Table, Turn, Watcher, Words, run_turn

table = Table(
    TOOLS,
    Caller("chat-3", {"board": boards}),
    Words(
        refused=lambda why: f"refused: {why}",
        stopped=lambda: "stopped",
        limited=lambda n: f"limit {n}",
    ),
    watcher=Watcher(),  # hears each row, and answers should_stop()
    max_calls=12,
    skip=frozenset({"new_board"}),  # tools this model is not offered
    refusals=(
        Invalid,
        Missing,
    ),  # the handlers' own refusals, told to the model like the registry's
)
turn = run_turn(model, table, messages, Turn())
turn.text, turn.calls, turn.stopped, turn.limited
```

- The model is anything with `complete_tools(messages, tools)` answering `.text` and `.calls`
  (each `id`, `name`, `args`, `error`, `raw`), in OpenAI's shapes; prompt-forge's client is one.
- Each call is a row `{id, tool, args, status: done | refused, result | error}`, added to the
  turn as it is made, so a turn the model fails part-way still says what it did.
- A refused call goes back to the model in the host's words (`Words.refused`) and counts toward
  the limit. Past the limit, or after a stop, the calls left are told so and the turn ends.
- An exception that is neither `Refused` nor one of `refusals` ends the turn and is raised.

## A model that cannot be offered tools

```python
from workbench_agent import Fallback, Written, WrittenWords

words = WrittenWords(
    how=lambda tools: f"Answer with one JSON object ... The tools:
{tools}",
    answered=lambda tool, told: f"{tool} answered:
{told}",
)
model = Fallback(client, Written(client, words), on=(ToolsRefused,))
turn = run_turn(model, table, messages, Turn())
model.fell  # True when the calls were written
```

- `Written(model, words)` is a turn's model over a plain `complete(messages) -> str`. The tools
  (one JSON object a line: `tool`, `description`, `args` as a JSON Schema) and how to answer are
  added to the system message in the host's words; the turn's own messages are said again as
  text, several answers in a row as one line.
- The reply is `{"say": "...", "calls": [{"tool": "...", "args": {...}}]}`, a code fence or a
  lead-in allowed. A reply with no such object is the model's words alone, and the turn ends.
  What is not a call (no `tool`, arguments that are not an object) is refused and told to the
  model like any bad call. The calls are numbered `w1`, `w2`, ... in the turn, so one `Written`
  is made per turn.
- `Fallback(first, then, on)` asks `first` and, once it raised one of `on` (the host's
  "this model takes no tools"), `then` for the rest of the turn. A backend that ignores the
  tools without refusing them never falls back: its model answers in plain words.

## A chat kept

```python
from workbench_agent import ChatLog, history, said, you

log = ChatLog(store, kept=200)  # store: read(key) -> dict, write(key, dict)
chat = log.read("3")  # {"messages": [...], and what else the host wrote}
chat["messages"].append(you("group these", reads=["a", "b"]))
chat["messages"].append(said(turn))  # or said(turn, error) for a turn that failed
log.write("3", chat)
history(chat["messages"], sent=40)  # the last words, as a model reads them again
```

`log.turn_lock(key)` is one lock per key: the host takes it for a turn, so a chat's turns go one
at a time.

## Tests

```
uv run pytest
```
