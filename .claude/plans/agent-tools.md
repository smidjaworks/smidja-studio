# Plan: agent tools on the server, the board chat, and workbench-mcp as a relay

Architecture and diagrams: `docs/spec/agent-tools.md`. This file is the detailed plan, worked
in the worktree `agent-tools` (branch `agent-tools`, from main 722f87b5).

## Context

The board's sentence dialog makes one call to the writer model and gets JSON notes and a palette
back (`services/board_writer.py`, `panels/board/sentence_dialog.tsx`). The user wants it grown
into a chat whose model has a tool list and changes the board. It is to be built generically, on
the same OpenAPI schema as the MCP server.

Picks (2026-11-05):
- the server runs every tool, and workbench-mcp becomes a relay with no board code;
- a chat is kept per board.

Canvas picks (https://claude.ai/artifact/DxaLvjiFaimFh66whLULgq, 2026-11-05):
- **1B**: the chat is a right drawer (`.cat-drawer`, 400 px); the board stays live beside it;
- **3A** empty chat with quick starts, **3B** a model that cannot call tools, **3C** a refused
  call and a stopped turn;
- **4B**: with *ask first* on (a switch in the drawer head, kept per board), a turn proposes. The
  tools run against a scratch copy of the board; proposed things are drawn dashed on the board
  (ghosts); the turn ends with a tick list; *apply N changes* or *discard*. Unticking a change
  also unticks those that need it. Each kept change lands as its own batch, so its own undo;
- row 2's *undo this turn* is not built (4B covers checking a turn first); 4A is not built.

Since the plan was written, main moved the core area to `features/core/` (routes under
`features/core/routes/`). Paths below that said `services/board_*` or `web/routes/board.py`
mean `features/core/…` now.

Today the 13 tools live in Go (`apps/workbench-mcp/internal/{board,place,picture}`, about 1100
lines without tests). Their contract is `schemas/workbench-mcp`, which `$ref`s workbench-api.

Outcome:
- one tool registry in the server, described once in workbench-api;
- agents reach it through the relay, and the board's own model through the chat loop;
- each tool call is one ops batch, so one undo on the page;
- a new tool is one schema entry plus one Python handler, and both callers have it.

## Phase 0. Design canvas (done; picks above)

Use Artifact quickstart `intent: "design"`, the Asset Workbench design system, and real
screenshots of the board with the sentence dialog open. Boards to draw:
1. **Where the chat lives:**
   - A: the sentence dialog grown taller;
   - B: a side panel docked right, like the item drawer;
   - C: a bar at the bottom that folds open.
2. **A turn:**
   - the user's line;
   - the model's text, streaming;
   - each tool call as a row (*added note "Lantern"*, *related Fox → Lantern*), the row ringing
     its thing on the board on hover, like the list's `hover`.
3. **What the model reads:** the selection chips and *pick on the board…*, carried over from the
   sentence dialog.
4. **States:**
   - stop mid-turn;
   - a refused tool (shown as a row with its sentence);
   - a model without tool support (`llm.no_tools`, with *settings*);
   - an empty chat (quick starts, such as today's *start from a sentence*);
   - clear the chat.
5. **Undo:** one row per change is the page's undo already. Should the turn also offer
   *undo this turn*?

Add a *design system · new parts* note (chat message row, tool-call row). Save the picks in
memory as a canvas entry.

## Phase 1. Schema: the tools in workbench-api

`schemas/workbench-api/schema/`:
- `components/schemas/agent.yaml`, holding:
  - **`AgentTool`**: `{name, description, inputSchema, outputSchema?}`, the shape of an MCP tool;
  - **`AgentToolAnswer`**: `{result: object, text?: string, image?: {data, mime}}`. `text` is
    what a model reads, used by `read_board` and `view_picture`; `image` is a picture as seen;
  - **`AgentToolList`**: `{tools: AgentTool[]}`;
  - **the 13 tools' inputs and answers**, moved from `schemas/workbench-mcp/schema/tools/board.yaml`
    with the same names (`AddNoteInput`, `Added`, `Changed`, `BoardText`, `PictureSeen`…);
  - **chat:** `BoardChatTurnBody {text, reads?: ThingIds}`, `BoardChatMessage {role, text?,
    calls?: [{tool, args, answer?, error?}], at}`, `BoardChat {board, messages}`.
- **The tool list.** It lives in a list file, `components/agent-tools.yaml`, giving each tool as
  `{name, input: $ref, output: $ref, description: $ref to a .md}`. It is not an OpenAPI key,
  because Redocly would not bundle one. The descriptions move from
  `schemas/workbench-mcp/schema/descriptions/` to `schemas/workbench-api/schema/agent-tools/*.md`.
- **Paths:**
  - `paths/agent@tools.yaml`: `GET /agent/tools` → `AgentToolList` (`listAgentTools`);
  - `paths/agent@tools@{name}.yaml`: `POST /agent/tools/{name}` with body object → `AgentToolAnswer`
    (`callAgentTool`); refusals in the one error shape;
  - `paths/board@boards@{board_id}@chat.yaml`: `GET` → `BoardChat` (`getBoardChat`), `POST`
    `BoardChatTurnBody` → `BoardChatMessage` (`sendBoardChat`, watched through the progress
    board), `DELETE` → `BoardChat` (`clearBoardChat`).
- **Checks:** `tests/` in workbench-api gains a test that every tool in `agent-tools.yaml` has
  its input, output and description, and that each input bundles to one self-contained JSON
  Schema (no `$ref` left).
- **Retire `schemas/workbench-mcp`.** Its `generate.py` resolver (`resolve`, `flattened`,
  `without_choice`) moves to `schemas/workbench-api/scripts/agent_tools.py`, which writes
  `build/agent-tools.json` (untracked). Both the server (at start) and the relay (embedded at
  build) read that one file. Remove the schema project from `affected-tests.py`, `docker_tests.py`
  and the Taskfile.

## Phase 2. Server: the tool registry (base) and the board tools (core)

New modules. Each goes in a list of `tests/core/test_boundaries.py`, with `affected-tests.py`'s
`SOURCE_AREAS` mirrored.
- **`src/asset_workbench/agent_tools.py`** (base, generic, knows no board):
  - `Tool(name, description, input_schema, output_schema, handler)`;
  - `ToolRegistry`:
    - `register(name, handler)` takes the schema from `agent-tools.json` by name, and refuses at
      start a tool with no schema or a schema with no handler;
    - `list() -> [AgentTool]`;
    - `call(name, args, *, caller) -> AgentToolAnswer`, which checks args with `jsonschema`
      (`Draft202012Validator`; add `jsonschema` to the app's dependencies) and answers
      `Invalid("agent.bad_args", …)` with the validator's errors in `errors`;
  - an unknown name → `Missing("agent.no_tool")`.
- **`agent-tools.json`** is packaged with the app: the bundler writes it into
  `src/asset_workbench/agent_tools.json` (untracked, built by `pagebuild`-like step on start and
  in `test.sh`/Docker), or the server loads it from `schemas/workbench-api/build/` in a checkout
  and from package data in the installer. Decide during step 1; prefer generating on start, as
  the page's TypeScript is.
- **`services/board_tools/`** (core), ported from Go one file each, with the Go tests becoming
  pytest under the same names:
  - `place.py` ← `place.go`: `Rect`, `bounds`, `around`, `below`, `beside`, `into`, `regroup`;
    `GAP=40`, the frame padding 24/44;
  - `opened.py` ← `board.go`: an opened board (`item`, `thing`, `group_named`), `new_id`,
    `put_op`/`set_op`/`drop_op`, `frame_fields`, `send`. `send` applies through
    `studio.boards.board(id).change(Batch(...))` directly, not over HTTP, with the client
    `caller` (`mcp-<hex>`, `chat-<board>`);
  - `tools.py` ← `board/tools.go`: list_boards, read_board, new_board, add_note, add_swatch,
    add_group, edit_note, relate, move_into_group, remove;
  - `media.py` ← `board/media.go` + `picture.go`:
    - `add_picture` saves the file through the same code `POST /board/picture` uses, factored
      out of `web/routes/board.py` (`picture()`) into `board.py` so a route is not imported;
    - `add_drawing`;
    - `view_picture` shrinks with Pillow `thumbnail` + `LANCZOS` and answers the image;
  - `text.py` ← `text.go`: the board as text (notes cut at 2000 runes).
- `add_picture`'s `file` is a path on the machine the server runs on, as it was for the relay,
  since both run locally. Only the relay's callers may pass `file`: the chat's model may not read
  the disk (`caller` kind `chat` → `Invalid("agent.no_files")`).
- **Registration** is in `services/board_tools/__init__.py:register(registry, studio)`, called
  where `Studio` is built. The registry lives on `Studio`.
- **Routes** in `web/routes/agent.py` (core list): `GET /agent/tools`, and `POST
  /agent/tools/{name}`, which is `@audited` with the tool name and the caller and stays
  loopback-only (the middleware already guards it). The caller is the header `X-Agent-Client`,
  else `agent-<hex>`, and the relay sends `mcp-<hex>`.
- **Errors**: `agent.no_tool`, `agent.bad_args`, `agent.no_files`, `agent.not_kept`
  (the workbench left the thing out), `agent.not_a_picture`, and so on. Register each in `CODES`
  and `ErrorCode`, with Czech sentences in `lib/locales/cs/errors.js`. The refusals today's Go
  makes in plain text become coded.

## Phase 3. Tool calls to the model

- `tools/prompt-forge/src/prompt_forge/client.py`: `complete_tools(messages, tools) ->
  Reply(text, calls=[Call(id, name, args)])` via `chat.completions.create(tools=…,
  tool_choice="auto")`. The tools are in OpenAI's shape:
  `{type: "function", function: {name, description, parameters}}`. Args that are not JSON become
  a `Call` with `error`, never guessed. It gets tests with a fake OpenAI client.
- `LlmService.completer()` audits `complete_tools` like `complete`, counting tokens the same way.
- A backend that rejects `tools` (`BadRequestError` naming tools, or a reply with no
  `tool_calls` support) raises `Invalid("llm.no_tools", …)`. Its sentence says to pick a
  tool-calling model (Qwen 3, Llama 3.1+, GPT-4.1…) in settings.
- The settings test (`LlmService.test`) gains a *tools* line reporting whether the model answered
  one tool call. Optional; decide at the canvas.

## Phase 4. The chat loop

- **`services/board_chat.py`** (core; pure, a completer and a registry in):
  - `turn(completer, registry, *, board, history, text, reads, prompts, job) -> Message`;
  - messages: a system prompt (`model_prompts/board/board.chat.system.md`: what the board is, to
    place nothing by coordinates, to read before changing, to say what it did), the board as text
    from `read_board`, the history (last 40 messages), what is selected (`reads`, as the
    sentence dialog's context), then the user's line;
  - the loop: complete → for each call, `registry.call(..., caller=f"chat-{board}")` → append the
    tool answer as a `tool` message (`text` if any, else the JSON result; an `image` goes as an
    image part when the provider takes images, else its `PictureSeen` text) → again. It stops on
    a reply with no calls, at 12 calls, or when the job is cancelled (`/progress/{id}/cancel`);
  - each call's row reaches the page through `job.set_items` as it happens, the same way prompts
    show while being written;
  - a tool refusal is given back to the model as the error text, and it may try again; it counts
    toward the 12.
- **The store**: `board/N.chat.json` beside the board, written with `write_atomic`. It holds the
  last 200 messages, written only by the server. It is removed with the board and brought back
  with it (`Boards.remove`/`bring_back`), but not exported in the `.smidjaboard` (decide at the
  canvas). It is not a synced document: one writer per turn, and the page rereads after a turn.
  A second turn on the same board while one runs gets `Conflict("board.chat.busy")`.
- **Routes** in `features/core/routes/board.py` (`getBoardChat`, `sendBoardChat`,
  `clearBoardChat`). Only the changing ones are `@audited`.
- **Propose mode (4B).** The chat file holds `ask_first` (`PUT …/chat/ask-first {on}`).
  With it on:
  - the registry is called with a `Scratch` target instead of the live board: the tools' `send`
    applies each batch to an in-memory copy with `workbench_sync.ops.apply` (pure) and records
    it, so the model reads its own changes and goes on;
  - the turn's message ends with `proposal: [{call, tool, summary, ops, needs: [call ids]}]`;
    `needs` lists the earlier changes whose new ids this one's ops name (a relation to a
    proposed note needs that note);
  - the page draws the proposal's ops over its copy of the board as ghosts (dashed, faded);
  - `POST …/chat/apply {keep: [call ids]}` sends each kept change's ops as its own batch to the
    live board, in order, with the client `chat-<board>`; a change whose `needs` were not kept is
    refused before anything is sent (`board.chat.needs`); a change the board no longer takes
    (its thing was removed meanwhile) is reported in the answer and the rest still land;
  - `DELETE …/chat/proposal` discards; a new turn while a proposal waits discards it first;
  - the message records what was applied and what was discarded.
- **Model prompts**: `board.chat.system.md` and `board.chat.with_selection.md`. Run
  `tests/core/test_model_prompts_golden.py` (rewrite the golden file on purpose), and
  `test_no_inline_prompts.py` must stay clean.
- **Feature flag**: `board-chat` in `feature_registry.py`, marked experimental. The page's entry
  points (the dock button, the palette command) are tagged `feature: "board-chat"`. With it off,
  the sentence dialog stays as it is.

## Phase 5. workbench-mcp as a relay

- `internal/relay` (new): at start, `GET /agent/tools`, and for each tool `server.AddTool(&mcp.Tool{…},
  handler)` (the go-sdk's raw `AddTool`, `mcp/server.go:273`). The handler POSTs the raw
  arguments to `/agent/tools/{name}` with `X-Agent-Client: mcp-<hex>`, then maps the answer:
  - `text` → `TextContent`;
  - `image` → `ImageContent`;
  - `result` → `StructuredContent`;
  - a refusal → `IsError` with `"message (code)"`, as now.
- **When the workbench is not running at start**, tools are still listed from the embedded
  `agent-tools.json`, built from the same schema at `task mcp:build`, so an agent sees them. A
  call then answers *the workbench is not running*. Once the workbench answers, the relay
  rechecks the list and sends `notifications/tools/list_changed` if it differs.
- **Kept:** `internal/find`, and the HTTP client's refusal shape and lost-answer resend (now
  over the tool route, with the same `{client, seq}` idempotency moved server-side, since the
  server's batch carries the caller and a seq).
- **Removed:** `internal/board`, `place`, `picture`, `contract`, `tools`, the go-jsonschema
  step, and `test.sh`'s contract generation, which becomes the copy of `agent-tools.json`.
- `cmd/workbench-mcp/workbench_test.go` is **unchanged**: the four tests must pass against the
  new server, as the proof agents see nothing different.

## Phase 6. The page (after the canvas pick)

- `panels/board/chat.tsx` (the view) and `use_board_chat.ts` (its state):
  - history from `GET …/chat`;
  - a send through `api.ts` with a progress id, rendering the job's items as rows while it runs;
  - stop → cancel;
  - clear.
  - Components stay near 50 lines (`tests/ui/test_shape.py`), and names say what a value is.
- The sentence dialog's chips and *pick on the board…* move into the chat's *reads* (shared,
  not copied). The sentence dialog is kept as the empty chat's quick start (3A).
- The drawer (1B) holds the head (*ask first* switch, clear, close), the log, and the compose
  row. With a proposal waiting, the log ends with its tick list and *discard* / *apply N
  changes*, and the board draws the ghosts; pointing at a row rings its thing (live or ghost).
- Things the chat's tools change arrive through `/sync/stream` like any other writer's: ringed,
  one undo each. With `chat-<board>` as the client, the toast can later name the writer (the
  open item in `mcp.md`).
- The page follows these repo rules:
  - every word goes through `t()`/`tn()`, with Czech in `lib/locales/cs/board.js`;
  - errors go through `errorText`;
  - only shared components are used (`Button`, `TextArea`, `Chip`, `ContextMenu`…);
  - new parts are added to `docs/design/components.md` and `docs/spec/component-catalog.md`.

## Phase 7. Docs

- `docs/spec/agent-tools.md`: from *proposed* to the spec, with the diagrams redrawn as built.
- `docs/spec/mcp.md`: the relay; the contract section points to workbench-api.
- `docs/spec/sections/board.md`: State, Routes, Code map, Decisions (2026-11-05, the canvas
  link).
- `docs/spec/model-prompts.md` (the new group), `docs/spec/errors.md` (if it lists codes).
- `docs/guide/src/app-board.md`: *Talk to the board* section; run `python docs/guide/build.py`.
- `AGENTS.md`: the tree loses `schemas/workbench-mcp`; the dependencies bullet says the relay
  takes no lib and that the tools are the server's.
- `apps/workbench-mcp/README.md`.

## Order of commits (each green on its own)

1. Schema: agent components, list, paths, and the bundler script. `schemas/workbench-mcp` stays,
   now `$ref`ing the moved components.
2. Server registry and the ported board tools behind `/agent/tools`, with the pytest port of the
   Go tests.
3. Relay: workbench-mcp switched to the routes. Its integration test passes unchanged, then
   `schemas/workbench-mcp` is retired.
4. prompt-forge `complete_tools` and `llm.no_tools`.
5. The chat loop, store, routes, model prompts and feature flag.
6. The page, after the canvas pick.
7. Docs and the site. These go with each commit where they describe that commit's change.

## Verification

- pytest (Docker, `python scripts/docker_tests.py apps/asset-workbench tests/core/test_board_tools.py`):
  - the placement cases ported by name;
  - schema refusals through the registry;
  - one ops batch per call;
  - `agent.not_kept`;
  - `view_picture` shrinking;
  - `no_files` for the chat.
- `tests/core/test_board_chat.py`, with a fake completer scripted to call `add_note` then answer
  text. It checks that the note is on the board, that one batch was sent per call, the 12-call
  cap, that cancel stops between calls, that history is kept and capped at 200, `busy`, and that
  a refusal is fed back.
- prompt-forge: `complete_tools` with a fake client (calls parsed, bad JSON args, tools refused).
- workbench-mcp: `test.sh` in Docker. The unchanged integration test drives the relay against
  the real server, plus a relay unit test with an `httptest` server (list mapped, image mapped,
  not running → embedded list).
- e2e (`tests/e2e/core/test_board_chat.py`, the LLM stubbed as the existing e2e tests stub it):
  type a line, see the tool rows, the note appears ringed, ctrl+Z takes it off, reload keeps the
  chat, clear empties it, and the flag off hides it.
- A real run against the user's LLM (Ollama, a tool-calling model) and Claude Code over the
  relay. This is owed and is noted in memory if it is not done.
- `python scripts/affected-tests.py --run`, then `--all` before fast-forwarding main. Also ruff,
  the site check, and `git status` free of generated files (`agent-tools.json`, `build/`).

## Risks

- **Local models' tool calling is uneven.** A small model may answer tool calls as text. The
  loop does not parse text as calls, and `llm.no_tools` points to a better model.
- **The size of the port** (about 1100 lines of Go and its tests). Keeping the Go integration
  test unchanged is the guard against drift.
- **The installer must ship `agent-tools.json`**, both to the server's package data and embedded
  in the relay. It is built from one schema in one step.
