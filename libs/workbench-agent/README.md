# workbench-agent

Tools a workbench offers a model, and the chat in which a model uses them. The host describes
its tools and registers a handler for each; the library checks every call against the tool's
schema, runs a model and the tools in turn, and keeps the chat. It is a library only: no command,
no pages, no model client and no storage of its own. It knows nothing of the app, of boards, or of
what any tool does.

Since 2.0 a turn runs on [PydanticAI](https://pydantic.dev/docs/ai/) (`pydantic-ai-slim`, no
provider's extra, pinned exactly), which runs the loop and speaks each provider's format; the host
builds the model (docs/adr/0001). `jsonschema` still checks every call: PydanticAI is handed our
schemas as they are and does not validate them.

asset-workbench is its user: `src/asset_workbench/agent_tools.py` (the described list, the
refusals as the app's coded errors), `features/core/board_tools/` (the board's tools),
`features/core/board_chat.py` (the board's chat) and the `/agent/tools` routes workbench-mcp
relays. The architecture is in `docs/spec/agent-tools.md`.

## What it holds

| Module       | What it gives                                                                                           |
| ------------ | ------------------------------------------------------------------------------------------------------- |
| `tools.py`   | `ToolRegistry` (`register`, `check`, `tools`, `call`), `Caller` (`client`, `parts`, `may`), `Answer`    |
| `turn.py`    | `arun_turn`/`run_turn(model, table, messages, turn)`, `Table`, `Turn`, `Words`, `Watcher`, `offered`    |
| `bridge.py`  | the offered tools as PydanticAI's, each call through one wrapper: rows, stop, the limit, refusals       |
| `written.py` | `WrittenModel` (a model that writes its calls as JSON), `WrittenWords`, `Fallback` (sticks once fallen) |
| `record.py`  | `Recorder` (the host's), `TurnRecord`, `Usage`                                                          |
| `log.py`     | `ChatLog` over a `Store` (`read`, `write`, `turn_lock`), `you`, `said`, `history`                       |
| `shapes.py`  | `Described`, `CallRow`, `CallError`, `Image`, `ChatLine`: the shapes a host is handed                   |
| `errors.py`  | `Refused` and its kinds: `NoTool`, `NoPart`, `BadArgs` (with every `Problem`), `Repeated`; `Failed`     |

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
from workbench_agent import Table, Turn, Watcher, Words, arun_turn, run_turn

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
turn = await arun_turn(model, table, messages, Turn())  # or run_turn(...) with no loop
turn.text, turn.calls, turn.stopped, turn.limited
```

- The model is a PydanticAI `Model` the host built (`OpenAIChatModel`, `AnthropicModel`,
  `GoogleModel`, a test's `FunctionModel`). `messages` are `{role, content}`: the system's words
  become the run's instructions, the chat so far its history, the last (a `user`'s) the prompt. An
  `assistant`'s may carry `calls`, the rows its turn made: they are sent as calls and their answers.
- `arun_turn` is awaited on the host's loop (an `async` route); `run_turn` runs it under
  `asyncio.run` for sync code with no loop running (a script, a test), and refuses on a loop.
  Each call (handler and watcher) and the recorder are the host's sync code: they run in a worker
  thread (`asyncio.to_thread`, the context carried over), so the loop never waits on them. The
  tools run one at a time, in the order asked.
- Each call is a row `{id, tool, args, status: done | refused | failed, result | error}`, added to the
  turn as it is made, so a turn the model fails part-way still says what it did. A call
  PydanticAI answers itself (arguments that are not JSON, a tool not offered) is a refused row
  too (`agent.bad_args`, `agent.no_tool`), read off the run's events.
- A refused or failed call goes back to the model as the tool's answer, in the host's words
  (`Words.refused`), and counts toward the limit. From `Table.warn_at` (3) calls left, each answer
  ends with how many are (`Words.left`). Past the limit the calls left are told so
  (`Words.limited`) and the model is asked once more, for its last words: a call it still asks is
  not run. After a stop it is not asked again.
- A tool marked `readOnlyHint` asked the same thing twice in a turn, with no other tool run
  between (a refused call ran nothing, so it does not count), is refused
  (`agent.repeated_call`): its answer is already before the model.
- `Table(pictures=True)` sends a tool's image to the model as an image, in its provider's form;
  without it the model reads the tool's words only (a model that cannot see).
- `turn.usage` is what the turn used (`Usage`: requests, tokens in and out, cache reads,
  searches, PydanticAI's cost estimate); `turn.messages` are the run's messages.
- `Table(recorder=...)` is handed a `TurnRecord` once the turn ends, however it ends (`done`,
  `stopped`, `limited`, `failed`): the rows, the usage, the time, the model and the messages.
- A handler that raises what is neither `Refused` nor one of `refusals` is a fault: it is
  logged, and the call is a `failed` row (not `refused`: a host counting refusals does not count
  faults) whose answer tells the model the tool failed (`Failed`, `agent.tool_failed`), so one
  broken tool never ends the turn. Rows kept before `failed` said `refused` with that code. An exception anywhere else ends
  the turn and is raised.
- A cancelled `arun_turn` (the host's page left) is `stopped`, its record kept, and the
  cancel goes on.

## A model that cannot be offered tools

```python
from workbench_agent import Fallback, WrittenModel, WrittenWords

words = WrittenWords(
    how=lambda tools: f"Answer with one JSON object ... The tools:\n{tools}",
    answered=lambda tool, told: f"{tool} answered:\n{told}",
)
model = Fallback(built, WrittenModel(built, words), refuses=lambda e: is_no_tools(e))
turn = await arun_turn(model, table, messages, Turn())  # or run_turn(...) with no loop
model.fell  # True when the calls were written
```

- `WrittenModel(model, words)` is a PydanticAI model over another one, which it asks with no
  tools. The tools (one JSON object a line: `tool`, `description`, `args` as a JSON Schema) and
  how to answer are added to the instructions in the host's words; the turn's own messages are
  said again as text, several answers in a row as one line.
- The reply is `{"say": "...", "calls": [{"tool": "...", "args": {...}}]}`, a code fence or a
  lead-in allowed. A reply with no such object is the model's words alone, and the turn ends.
  What is not a call (no `tool`, arguments that are not an object) is refused and told to the
  model like any bad call. The calls are numbered `w1`, `w2`, ... in the turn, so one
  `WrittenModel` is made per turn.
- `Fallback(first, then, refuses)` asks `first` and, once it raised an error `refuses` says yes
  to (the host's "this model takes no tools"), `then` for the rest of the turn. PydanticAI's own
  `FallbackModel` decides again on every request, so it is not the one used. A backend that
  ignores the tools without refusing them never falls back: its model answers in plain words.

## A chat kept

```python
from workbench_agent import ChatLog, history, said, you

log = ChatLog(store, kept=200)  # store: read(key) -> dict, write(key, dict)
chat = log.read("3")  # {"messages": [...], and what else the host wrote}
chat["messages"].append(you("group these", reads=["a", "b"]))
chat["messages"].append(said(turn))  # or said(turn, error) for a turn that failed
log.write("3", chat)
history(chat["messages"], sent=40)  # the last words, each turn's calls with them
```

A turn's calls go back to the model as the calls they were (arguments cut to 300 characters a
string, and of the answer only the `id` it made), never as text in its words: a model that reads
its earlier calls as text writes the next one as text too, and says it did what it did not.

`log.turn_lock(key)` is one lock per key: the host takes it for a turn, so a chat's turns go one
at a time.

## Tests

```
uv run pytest
```
