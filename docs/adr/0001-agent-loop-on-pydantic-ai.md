# ADR 0001: agents on PydanticAI, with sessions, token usage and web search

- **Status:** accepted (2026-11-06), after the phase 0 spike (*Spike findings*, below).
- **Deciders:** ppincak
- **Touches:** `libs/workbench-agent`, `libs/workbench-llm` (on main since 4ae035bc),
  `apps/asset-workbench` (`services/llm_service.py`, `features/core/board_chat.py`,
  the audit trail `audit/`, two new settings sections), `schemas/workbench-api`,
  `tools/prompt-forge` (only to stop being the chat's client)
- **Related:** `docs/spec/agent-tools.md` (today's design), `docs/spec/mcp.md`,
  `docs/spec/sections/log.md` (the audit trail and today's token counts), the recipes plan
  (canvas https://claude.ai/artifact/LUH6hhmJEze6iMzBPcvJ91, row R)

## Context

The board chat runs a model and the agent tools in a loop that we wrote
(`workbench_agent.run_turn`, `libs/workbench-agent/src/workbench_agent/turn.py`). Every provider
is reached through one OpenAI-compatible client (`prompt_forge.Client.complete_tools`), so a
provider is only a base URL. `providers.py` lists six providers, all OpenAI-compatible.

The loop is small, but what is coming asks more of it:

- **Native providers.** We want Anthropic and Gemini on their own APIs, not only behind
  OpenAI-compatible proxies. Each has its own format for tools, tool results, images and errors.
- **Recipes.** The model plans a board into tool calls (calls recorded, not made, with
  `{"from": "s3"}` links between them), and the plan runs later.
- **The chat itself.** Streaming the model's words and calls into the drawer, budgeting the
  context instead of always sending the last 40 messages, traces of a turn, and maybe agents
  handing work to each other.
- **Web search.** The board chat's model may look things up on the web.
- **Seeing what agents did.** Today a turn is visible only in its board's chat drawer, and an
  MCP agent's calls only as rows in the log dock. There is no place that lists agent sessions,
  their turns, the calls each made, the model that answered and what it cost.
- **Token usage.** The audit trail already counts tokens per day, model and project
  (`token_counts` in `audit.sqlite3`, `GET /audit/tokens.json`), and the log dock shows one line
  of it ("12.3k in · 4.1k out tokens today"). It does not say which provider, or which part of
  the workbench (the chat, the prompt writer, tags, …), used them, and no page shows them over
  time.

Writing and keeping a wire format per provider, plus streaming and budgeting, is the part a
library does better than we would. What makes our tools ours is a different part:

- the tools are described once in workbench-api and shared with the MCP relay;
- each tool acts on a part of the workbench, and a caller is offered only the tools whose parts
  it carries;
- *ask first* makes changes on a scratch copy and proposes them;
- a model that cannot be offered tools writes its calls as JSON;
- each call shows as a row on the page, and *stop* ends the turn;
- refusals use the app's error codes, and the model's words come from files.

## Decision

1. **The tools stay defined as they are.** Their source stays the same:
   `schemas/workbench-api/schema/agent-tools/` and `components/schemas/agent-tools.yaml`, written
   into `agent_tools.json`. The `ToolRegistry` keeps its handlers, parts, `jsonschema` check and
   coded refusals. `/agent/tools` and workbench-mcp do not change.
2. **Providers and models stay ours.** They live in `workbench-llm`: `ProviderRegistry`,
   `ModelRegistry`, the model sources, `remember` for a model that refused tools. A provider
   gains one field, `api` (`openai`, `anthropic` or `google`), which says which wire format it
   speaks. Keys stay in the keyring and settings stay in the settings registry.
3. **PydanticAI runs the loop and speaks each provider's format.** The app builds a PydanticAI
   `Model` from a provider and a model id (`OpenAIChatModel`, `AnthropicModel` or `GoogleModel`,
   each with its provider object, base URL and key). `workbench-agent` turns our described tools
   into PydanticAI tools (`Tool.from_schema` with our `inputSchema`) and drives the turn with an
   `Agent`. PydanticAI converts the tools, the tool calls, the tool results (images too) and the
   message history into each provider's format.
4. **What is ours stays outside PydanticAI, as thin adapters.** Every tool is one wrapper that
   calls `ToolRegistry.call`. That wrapper also makes the rows, checks *stop*, counts toward the
   12-call limit and turns a refusal into what the model is told. Written calls are a custom
   PydanticAI `Model`. *Ask first* stays a caller part, as today.
5. **`run_turn` keeps its signature**, so `board_chat.py` and the routes barely change. PydanticAI
   is a dependency of `workbench-agent` and of the app only. workbench-llm stays standard library
   only, and prompt-forge stays standalone on the OpenAI SDK.
6. **Web search is a part, `web`, offered to the board chat only.** It uses the provider's
   built-in search where the model's API has one, and Tavily (a key, as a tool we describe and
   register) otherwise. It is off by default behind an experimental feature flag, and a turn
   that searched proposes its changes, as ask first does.
7. **Agent sessions are recorded and shown.** Every turn (the board chat, recipes planning) and
   every MCP agent's run of calls is kept in the audit store as a session with its turns. Each
   turn records its calls, its model and provider, its usage and, optionally, its transcript.
   A new settings section, *agent sessions*, lists and opens them.
8. **Token usage gets its own page.** `token_counts` gains the provider and the *use* (which part
   of the workbench called the model). A new settings section, *usage*, shows them by day,
   provider, model, use and project, with a cost estimate from prices a person enters.

Where the two pages sit (settings sections or a place of their own) is decided on a design
canvas before they are built (CLAUDE.md, Design). This ADR proposes settings.

## How it works

### The components (compare *Now: one tool surface on the server* in agent-tools.md)

```mermaid
flowchart LR
  subgraph clients["callers of the tools"]
    direction TB
    agent["agent (Claude Code, …)"]
    chatui["board chat<br/>(panels/board, the page)"]
  end
  agent -- "MCP over stdio" --> relay["workbench-mcp (Go)<br/>relay: list + call<br/>(unchanged)"]
  relay -- "GET /agent/tools<br/>POST /agent/tools/{name}" --> registry
  chatui -- "POST /board/boards/{id}/chat<br/>(X-Progress-Id: a row per call)" --> chat

  subgraph server["asset-workbench (Python)"]
    direction TB
    chat["board_chat.py<br/>messages, words, rows, ask first"]
    llmsvc["LlmService.model(provider, model)<br/>key from the keyring, audit, errors"]
    subgraph wa["workbench-agent"]
      direction TB
      turn["run_turn (same signature)<br/>drives a PydanticAI Agent"]
      bridge["toolset(registry, caller)<br/>Tool.from_schema per tool<br/>wrapper: rows, stop, limit, refusals"]
      written["WrittenModel + sticky Fallback<br/>(custom PydanticAI Model)"]
      registry["ToolRegistry<br/>schema check, parts, handlers"]
    end
    subgraph pai["PydanticAI"]
      direction TB
      agentloop["Agent loop<br/>model ⇄ tools"]
      models["OpenAIChatModel · AnthropicModel · GoogleModel<br/>each provider's wire format"]
    end
    wl["workbench-llm<br/>ProviderRegistry (+ api), ModelRegistry"]
    handlers["board tools<br/>features/core/board_tools/"]
    web["web part (chat only, flagged)<br/>provider's WebSearchTool,<br/>else tavily_search"]
    sync["docsync · workbench_sync"]
    chats[(".asset-workbench/chats/N.json")]
    recorder["session recorder<br/>(the host's Recorder:<br/>turn, calls, usage, transcript)"]
    audit[("audit.sqlite3<br/>entries · token_counts (+provider, use)<br/>agent_sessions · agent_turns")]
    apiroutes["GET /agent/sessions…<br/>GET /audit/usage.json?by=…"]

    chat --> turn
    chat --> llmsvc
    llmsvc --> wl
    llmsvc -- "a Model" --> turn
    turn --> agentloop
    agentloop --> models
    agentloop -- "tool call" --> bridge
    bridge --> registry
    agentloop -. "web part only" .-> web
    turn -. "a model without tools" .-> written
    written --> models
    registry --> handlers --> sync
    chat --> chats
    turn -- "each turn" --> recorder
    registry -- "MCP calls, by client" --> recorder
    llmsvc -- "AuditedModel: each request's tokens" --> audit
    recorder --> audit
    audit --> apiroutes
  end
  models -- "HTTPS" --> providers["Ollama · LM Studio · vLLM · OpenAI · DeepSeek<br/>GLM · Together · Anthropic · Gemini"]
  web -- "HTTPS" --> search["provider's search, or Tavily"]
  sync -- "/sync/stream" --> page["every open board page"]
  apiroutes --> pages["settings › agent sessions<br/>settings › usage<br/>(log dock line links to usage)"]

  schema["schemas/workbench-api<br/>agent-tools/ + agent-tools.yaml"] -. "scripts/agent_tools.py:<br/>agent_tools.json" .-> registry
```

What changes against today:
- The **PydanticAI** box replaces `run_turn`'s own loop and `prompt_forge.Client.complete_tools`.
- **LlmService** answers a PydanticAI `Model` built from workbench-llm's provider instead of a
  prompt-forge client.
- The **web part**, the **session recorder**, the two new tables, the token counts' new columns
  and the **two settings sections** are new.

Everything else to the left of `ToolRegistry`, and below it, is as it is.

### A chat turn

```mermaid
sequenceDiagram
  participant P as board page (chat)
  participant C as board_chat.py
  participant L as LlmService
  participant T as run_turn (workbench-agent)
  participant A as PydanticAI Agent
  participant M as provider (its own format)
  participant R as ToolRegistry + handlers
  participant S as docsync + /sync/stream
  P->>C: POST /board/boards/3/chat {text, reads}
  C->>L: model(chat's provider, model)
  L-->>C: AnthropicModel / GoogleModel / OpenAIChatModel (audited)
  C->>T: run_turn(model, Table, messages)
  T->>A: Agent(model, toolset from the registry, instructions = board.chat.system)
  A->>M: history + tools, in the provider's format
  M-->>A: tool calls
  loop each call (the wrapper; at most 12)
    A->>T: wrapper(add_note, args)
    T-->>P: row "add note “…”" (watcher.calling)
    T->>R: call(add_note, args, caller)
    R->>S: one ops batch (client "chat-3")
    R-->>T: Answer
    T-->>A: result (or ToolReturn with the picture)
  end
  A->>M: the tools' answers
  M-->>A: text
  A-->>T: output + messages + run usage
  T->>T: recorder.turn(session, rows, usage, messages)
  T-->>C: Turn {text, calls, stopped, limited, usage}
  C-->>P: the chat as kept
```

### Each part in detail

**workbench-llm** (stdlib)

- `Provider.api: Literal["openai", "anthropic", "google"] = "openai"`. The six presets stay
  `openai`, and new presets `anthropic` and `google` are added in `providers.py`.
- Model sources for the new APIs: Anthropic's `GET /v1/models` (`x-api-key` header) and Gemini's
  model list, through the injectable `fetch` the lib already has. `StaticModels` is the fallback.
- It knows nothing of PydanticAI. Building a client stays the host's job.

**workbench-agent** (version 2.0.0; takes `pydantic-ai-slim` with no extras)

- `toolset(registry, caller, skip, table) -> FunctionToolset`: one `Tool.from_schema` per tool
  in `registry.tools(caller)` minus `skip`, with our `inputSchema` and description. Parts filter
  the list before the run, so PydanticAI's `prepare` hooks are not needed.
- The wrapper behind every tool:
  1. If *stop* was asked, it answers `words.stopped()`, marks the turn stopped and cancels the
     run after the current node.
  2. Past `max_calls`, it answers `words.limited(n)` and marks the turn limited.
  3. Otherwise it calls `watcher.calling`, then `registry.call(name, args, caller)`. PydanticAI
     does not validate `from_schema` arguments, so our `jsonschema` check stays the only one.
     Then it calls `watcher.called`.
  4. A `Refused` or a host refusal becomes what the model is told (`words.refused(...)`) and
     still counts toward the limit. The tool's retry budget is set to `max_calls`, so
     PydanticAI's default of one retry never ends a turn early.
  5. An `Answer` with an image is answered as `ToolReturn(return_value=result,
     content=[BinaryContent(data, media_type)])`, so `view_picture` reaches every provider in its
     own image format.
- `run_turn(model, table, messages, turn)` keeps its signature:
  - Our message list (system, history, this turn's line) becomes `instructions` plus
    `message_history`.
  - It drives `agent.iter()` inside `asyncio.run` (the routes run in FastAPI's thread pool, where
    no loop is running).
  - `UsageLimits(request_limit=…)` is a safety net only. The 12-call limit is the wrapper's.
  - `Turn.text` is the run's output, and `Turn.calls` are the wrapper's rows.
- `WrittenModel(inner, words)`: a custom PydanticAI `Model`. It sends a request with no tools,
  and puts the tool definitions into the instructions using `WrittenWords`. It reads
  `{"say", "calls"}` back as `ToolCallPart`s and earlier calls as text, as `written.py` does
  today. Its parsing (`written_object`, `listed`) is kept and tested as it is.
- `Fallback(first, then, refuses)` stays our own wrapper, because it must stick for the rest of
  the turn. PydanticAI's `FallbackModel` decides again on every request. `refuses` is the host's
  test of an error ("this model will not take tools").
- `ChatLog`, `you`, `said` and `history` stay. Keeping PydanticAI's full message history
  (calls included) is a later choice.
- `Recorder` (a protocol, the host's, like `Store`): `turn(session, record)` once a turn ends,
  however it ends. The `TurnRecord` holds the rows, the run's usage (requests, tokens in and out,
  cache reads, the provider's own tool uses such as searches), the time taken, how it ended and
  the run's messages. The lib only hands it over, and the host decides what is kept.

**asset-workbench**

- `services/llm_models.py` (new) builds the Model from a provider, base URL, key and timeout:
  - `openai` → `OpenAIChatModel(id, provider=OpenAIProvider(base_url=…, api_key=…,
    http_client=…))`
  - `anthropic` → `AnthropicModel(id, provider=AnthropicProvider(api_key=…))`
  - `google` → `GoogleModel(id, provider=GoogleProvider(api_key=…))`

  The HTTP client trusts the system's certificate store (this machine's TLS proxy), as the
  OpenAI client does today. A test passes its own builder that returns PydanticAI's
  `FunctionModel`.
- `LlmService.model(provider=None, model=None, use=…)`: the key from the keyring, wrapped in
  `AuditedModel`. That is a `WrapperModel` that writes the same audit lines as today (model,
  characters in, tokens in and out from `ModelResponse.usage`, the calls asked for) through
  `workbench_audit`, plus the provider and the `use`. `completer()` takes `use` too. A use is a
  short dotted name from one list in the app (`board.chat`, `prompts.write`, `tags.suggest`,
  `looks`, `story`, `build`, `recipes.plan`, …); a test fails when a caller passes none.
- `LlmService.explaining()` and `describe_failure` learn PydanticAI's errors
  (`ModelHTTPError` by status code, `ModelAPIError` and its cause chain). The sentences a person
  reads stay the same, and `llm.no_tools` stays the code.
- `LlmService.refuses_tools(exc)` replaces `no_tools`. It is true for a 400 that names tools, on
  any provider. Each one calls `ModelRegistry.remember(provider, model, "no")`, and a model
  already known as `tools: no` starts the turn on `WrittenModel` directly.
- `board_chat.py` passes `llm.model(...)` where it passed the completer, and nothing else
  changes: `Watch`, `Scratch`, the proposal, the words and the store.
- Calls to a model outside the chat (prompts, tags, looks, story, build) keep `completer()` until
  phase 4. Then `completer(use=)` returns a small adapter with `complete(messages)` and `stream()`
  over `pydantic_ai.direct.model_request` and `model_request_stream`, run on one event loop of the
  app's (the `_sync` variants must be read on the thread that made them, and Starlette reads a
  streamed body on any), so they reach the native providers too. prompt-forge does not change: its CLI keeps its own OpenAI client, and the
  app's adapter fits its `complete(messages) -> str` duck type.
- Dependencies: `pydantic-ai-slim[openai,anthropic,google]` in asset-workbench, pinned exactly.
  pydantic and the openai SDK are already in the app. `anthropic` and `google-genai` are new; the
  Docker test image and the installer grow by them.

**Unchanged:** workbench-api's tool schemas, `agent_tools.json`, `/agent/tools`, workbench-mcp,
the board tools, docsync, the chat store and its routes, the board's chat drawer, the model
prompt files, workbench-prompts, workbench-audit (the lib; the app's audit store grows).

### Web search for the board chat

- **The tool.** PydanticAI's built-in `WebSearchTool` runs at the provider (Anthropic, OpenAI's
  Responses API, Google, xAI, Groq, OpenRouter). Our server makes no web request, and Anthropic
  and OpenAI take allowed/blocked domains and a `max_uses`. It is not available on OpenAI Chat
  Completions, so not on Ollama, LM Studio, DeepSeek or GLM. There the chat offers
  `web_search`, a tool we describe in workbench-api like the others and whose handler calls
  Tavily with the key from the keyring. DuckDuckGo's tool is not used: it is unofficial and gets
  blocked. On OpenAI, search needs `OpenAIResponsesModel`, so `llm_models.py` picks it for
  OpenAI when the web part is on.
- **The part.** `web` is carried only by the board chat's caller, never by `/agent/tools` (MCP
  agents have their own search). This settles the "chat-only tools" question parked on
  2026-11-05: what a caller is offered is decided by its parts, and `GET /agent/tools` lists by
  the MCP caller's parts.
- **Fetching pages** (`web_fetch`) comes later, and then only for URLs a search returned or the
  person typed, through PydanticAI's `web_fetch_tool` (it guards against private addresses)
  wrapped by that rule, with no headers configured.
- **Text from the web reaching the model.** A page can carry instructions. A turn that searched
  runs as *ask first*: its changes are proposed and drawn dashed, and nothing reaches the board
  until the person applies them. Search queries leave the computer, which the setting's hint
  says.
- **On the page.** Each search is a row with its query, and its sources are listed under the
  turn (`says` in `tools.yaml`; the provider's built-in search makes its rows from PydanticAI's
  built-in tool events, since it bypasses our wrapper). The feature flag `web-search` is
  experimental and off by default; settings › llm holds the Tavily key.
- **Counted.** The provider's search uses and Tavily calls are counted in the usage (below).

### Agent sessions

**What a session is**

- A **board chat** from its first turn until it is cleared. Clearing starts a new session; the
  old one stays in the record until it is deleted or ages out.
- An **MCP agent's** calls under one `X-Agent-Client` id, until it is idle for 30 minutes. These
  sessions have calls but no tokens, because the agent's model is not ours.
- A **recipes planning** run (later, a recipe run too).

**Where it is kept.** In `audit.sqlite3`, beside the trail it already is part of, under the
audit's own alembic history (revision `0003_agent_sessions`):

| Table            | Columns                                                                                                                                                                                                                                                                            |
| ---------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `agent_sessions` | `id`, `kind` (`chat`, `mcp`, `recipe`), `project`, `board`, `client`, `started`, `last`, `turns`, `calls`, `tokens_in`, `tokens_out`, `status`                                                                                                                                     |
| `agent_turns`    | `id`, `session_id`, `at`, `provider`, `model`, `ms`, `requests`, `tokens_in`, `tokens_out`, `cache_in`, `searches`, `ended` (`done`, `stopped`, `limited`, `failed`, `proposed`), `calls` (the rows as JSON), `request_id` (the link to the log dock), `transcript` (JSON or null) |

- **The recorder** is the app's `Recorder`, given to `run_turn` by `board_chat.py` and recipes
  planning. `/agent/tools/{name}` records MCP calls by client into the same tables.
- **The transcript** is PydanticAI's messages for the turn, dumped with its message adapter.
  Images are replaced by their type and size, and no key or header is ever in it. Keeping
  transcripts is a setting (on by default), and they are dropped with the trail's retention.
  A session can be deleted from the page.
- **The chat's own store** (`.asset-workbench/chats/N.json`) stays what the drawer shows. The
  session record is history for the new page, not a second chat.

**Routes and schema** (`schemas/workbench-api`: `paths/agent@sessions*.yaml`,
`components/schemas/agent-sessions.yaml`):

- `GET /agent/sessions.json?kind=&project=&board=&days=&q=`: the sessions, newest first.
- `GET /agent/sessions/{id}.json`: one session with its turns, each turn's calls, usage and
  transcript.
- `DELETE /agent/sessions/{id}`: forget one (`Gone` when there is no such session; code
  `agent.no_session`, with its Czech).

**The page: settings › agent sessions** (placement and look come from the canvas)

- A list: kind, board or client, model, when, turns, calls, tokens. Filters for kind, project,
  model and days, and a search box.
- A session opened: its turns in order, each with the person's line, the model's words, the
  calls as rows (worded from `says` by `lib/agent_tools.ts`, as in the drawer), the model and
  provider, the time taken, tokens, how it ended, searches with their sources, and the
  transcript folded.
- *Open the board* from a chat session, and *delete*.
- Built from shared components only. Any part the system lacks (a session row, a turn card) is
  named on the canvas and added to the design system with the code.

### Token usage

**Counting.** `token_counts` gets audit revision `0004_token_use`:

- New key columns `provider` and `use`, and new value columns `cache_in` and `searches`.
- Rows from before the revision keep `provider = ""` and `use = ""`, shown as "unknown".
- `AuditedModel` and the completer adapter fill them from each request's usage. PydanticAI's
  usage carries cache reads and the provider's own tool uses.

**Routes:** `GET /audit/usage.json?by=day|provider|model|use|project&days=&project=` answers
totals and rows grouped as asked. `GET /audit/tokens.json?days=&project=` keeps today's shape, so
the log dock's line does not change.

**Cost.** An estimate only: PydanticAI's own price list (`genai-prices`, updated with the library)
for the models it knows, overridden by prices a person enters per model (input and output per
million tokens) in the model registry's known layer (`llm_models` in settings, beside `label`
and `tools`). A model with neither shows tokens only. (Before the spike this said no price list
ships with the app; the library brings one.)

**The page: settings › usage**

- Totals for today, 7 and 30 days.
- Tokens per day as bars, split by provider or by use.
- Tables by model, by use and by project, each with calls, tokens in, out and cached, searches,
  and the estimated cost.
- The log dock's token line links here.
- A chart is a new part for the design system unless the canvas finds one. The `dataviz`
  conventions apply.

### Recipes on the same bridge

- **Planning** is `run_turn` with a recording caller. The part `make` is offered, and the wrapper
  records a call as a step instead of making it. It checks the arguments with each
  `{"from": "sN"}` replaced by that step's `outputSchema` property, and answers
  `{"step": "sN", "gives": …}`.
- **Running** a plan stays our runner in `workbench-agent` (waits, review stops, survive a
  restart), calling the same `ToolRegistry`. PydanticAI's durable-execution integrations make an
  agent run durable, but a recipe plan is data the model writes, so they do not fit it.

## Phases

Each phase is its own worktree and branch, fast-forwarded to main.

| Phase | What                                                                                                                                                                                       | Waits on          |
| ----- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ----------------- |
| 0     | Spike, a day at most: the checks below, on a scratch branch. Its findings go into this ADR, which is then accepted or rejected                                                             | nothing           |
| 1     | workbench-agent 2.0: the toolset, the wrapper, `run_turn` on `Agent`, `WrittenModel`, the sticky `Fallback`, the `Recorder` protocol; its tests moved to `FunctionModel`/`TestModel`       | 0                 |
| 2     | The app on it: `llm_models.py`, `LlmService.model(use=)`, `AuditedModel`, PydanticAI errors in `explaining`, `board_chat.py` switched; OpenAI-compatible providers only                    | 1                 |
| 3     | Native providers: `Provider.api`, Anthropic and Gemini presets and their model sources, Czech words for any new setting line                                                               | 2                 |
| 4     | Calls outside the chat through the direct API adapter, each with its `use`; prompt-forge's `complete_tools` no longer used by the app (kept for its CLI or removed with a note)            | 2                 |
| 5     | Recording: audit revisions `0003_agent_sessions` and `0004_token_use`, the app's `Recorder`, MCP sessions by client, the sessions and `usage.json` routes with their schema                | 2                 |
| 6     | Design canvas: settings › agent sessions, settings › usage, and the web search marks in the chat drawer (the switch, search rows, sources, a "searched, so proposed" turn); the user picks | 0                 |
| 7     | The two pages as picked, their parts added to the design system, their Czech, `docs/spec/sections/` and the site's settings page                                                           | 5, 6              |
| 8     | Web search: the `web` part, the provider's built-in search, the `web_search` tool over Tavily, the feature flag, searched turns proposed, rows and sources                                 | 3, 6              |
| 9     | Recipes planning (recording caller) on the bridge, as recipes P1                                                                                                                           | 2, recipes canvas |

Progress (2026-11-07): phases 0, 1, 2, 4, 5, 6, 7 and 8 are on main (6: the canvas, 1B 2B 3B 4B
picked; 7: the log dock's tabs trail · sessions · usage; 8: `web_search` over Tavily on every
provider, the *web* chip by send, `web-search` off by default, rows, sources and the proposed
turn). Phase 3 was put off, Anthropic and Gemini not being needed then (the user). Since
2026-11-23 its Anthropic half is on main: `Provider.api` (`openai` or `anthropic`), the
`anthropic` preset, `AnthropicModels` (Anthropic's `/v1/models`, which also says each model's
window and whether it sees and thinks), and `AnthropicModel` in `llm_models.py`. With it, what a
model can do is written down in the app's `model_catalog.json` (workbench-llm's `ModelCatalog`),
which replaced the id guess for seeing, and a model that refuses sampling settings is sent no
temperature. Gemini, and the provider's own search, are still put off. Phase 9: the recipes planner runs on the bridge
(`recipes/planner.py`, a `Table` with the caller `planner`, on main since 2026-11-08), but its
turns are not recorded: `POST /recipes/plan` passes no `recorder`, and an agent session's kind is
`chat` or `mcp` only (`audit/sessions.py`, `KINDS`). What is left of phase 9 is that recording
caller: a session kind for the planner and its turns in the log's sessions tab.

The spike checks, each a yes or no written into this ADR:

1. `Tool.from_schema` takes every `inputSchema` in `agent_tools.json` as it is, for the OpenAI,
   Anthropic and Gemini formats. Gemini accepts only a subset of JSON Schema; anything it
   refuses is listed.
2. A turn on Ollama (qwen3) and LM Studio makes the same calls as today's loop, on the existing
   `tests/core/test_board_chat.py` scenarios replayed live.
3. A refusal goes back to the model and the run goes on: `ModelRetry` with a raised retry budget,
   or `ToolFailed`, whichever tells the model its message.
4. `view_picture`'s image reaches the model as an image (`ToolReturn` with `BinaryContent`) on
   OpenAI-compatible and native APIs.
5. `agent.iter()` under `asyncio.run` in a thread-pool thread, and cancelling after a node,
   behave as *stop* does today.
6. A 400 for "this model does not take tools" is told apart on each API, and `WrittenModel` runs
   as a custom `Model`.
7. Token usage and the audit lines match today's, and the TLS proxy is trusted.
8. How much the Docker image and the installer grow with `anthropic` and `google-genai`.
9. What a run's usage carries on each API (requests, tokens in and out, cache reads, search
   uses), so the new columns are filled and not guessed.
10. The provider's built-in search on Anthropic and on OpenAI's Responses API: its events give
    the query and the sources for a row.

### Spike findings (2026-11-06, pydantic-ai-slim 2.66.0)

Run against `agent_tools.json` as it is. Requests were captured with a mock transport (`httpx2`)
unless marked live. No Anthropic or Gemini key and no Ollama or LM Studio were at hand, so those
APIs were checked on the request we send and the response shapes they document, not live.

| #  | Answer  | What was seen                                                                                                                                                                                                                                                                                                                                                                                                      |
| -- | ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 1  | yes     | All 13 tools go out on every API. Anthropic and Gemini carry our schemas byte for byte (Gemini as `parameters_json_schema`, the full JSON Schema field, so nothing is dropped). OpenAI (Chat and Responses) adds only `additionalProperties: false` to `add_drawing`'s stroke items. Whether Gemini accepts `oneOf` and `pattern` is owed on a live key                                                            |
| 2  | yes     | Live on DeepSeek: "a note, a moss green swatch, link them" made `list_boards`, `read_board`, `add_note`, `add_swatch`, `relate` in 7 s, as today's loop does. Ollama and LM Studio owed                                                                                                                                                                                                                            |
| 3  | yes     | A refusal *returned as text* (as today) goes back as the tool's answer and the run goes on; no `ModelRetry` is needed. Arguments that are not JSON never reach our wrapper: PydanticAI tells the model itself (a retry prompt that counts against the tool's retries), so the turn's rows must pick that up from the run's events (`FunctionToolResultEvent` with a `RetryPromptPart`) to keep today's refused row |
| 4  | yes     | `ToolReturn(content=[BinaryContent])`: OpenAI sends the picture as a user message with an `image_url` data URL after the tool message, Anthropic as an `image` block beside the `tool_result`, Gemini as `inlineData` after the `functionResponse`                                                                                                                                                                 |
| 5  | yes     | `agent.iter()` under `asyncio.run` in a thread-pool thread. A *stop* set during a call answers the rest of that batch "stopped", and leaving the loop before the next `ModelRequestNode` asks the model nothing more. The run's `result` is then None, so the turn's text is taken from the responses                                                                                                              |
| 6  | yes     | A "does not support tools" 400 arrives as `ModelRequestRejectedError` (a `ModelHTTPError`) with the status and the provider's body. `WrittenModel` works as a `WrapperModel`: tools taken out of the request parameters, listed into the instructions, earlier calls and answers rewritten as text, the reply's `{say, calls}` read back as `ToolCallPart`s                                                        |
| 7  | yes     | Live: PydanticAI's default HTTP client got through this machine's TLS proxy with no setup. A Python with `SSLKEYLOGFILE` set crashed (`OPENSSL_Applink`) before any request; unsetting it fixed that. The app should not inherit it                                                                                                                                                                                |
| 8  | 34.6 MB | New to the app: pydantic-ai-slim 10.1, anthropic 8.0, google-genai 6.4, tiktoken 2.5, genai-prices 1.7, regex 1.2, google-auth 1.0, websockets 0.9, others under 1 MB each. Python 3.11 (the installer's) is supported; pydantic ≥ 2.12 (the app locks 2.13.5)                                                                                                                                                     |
| 9  | yes     | `RunUsage` per run and `RequestUsage` per response: `requests`, `input_tokens`, `output_tokens`, `cache_read_tokens`, `web_searches`, `tool_calls`, and the provider's raw counts in `details`. Anthropic's `input_tokens` already includes cache reads. A `cost` (from the bundled `genai-prices`) is given for models it knows: DeepSeek's live turn was priced at $0.00096                                      |
| 10 | partly  | Anthropic: the search is a `NativeToolCallPart` (`{"query": …}`) and a `NativeToolReturnPart` (each result's `url` and `title`), and `max_uses` and `blocked_domains` reach the request. OpenAI Responses owed on a key. PydanticAI's `WebSearch` capability does *not* fall back to its `local` tool on `OpenAIChatModel` (it raises `UserError`); we pick native or ours per provider                            |

What this changes in the design:
- **Refusals stay text.** The wrapper returns `words.refused(...)` as the tool's answer, as today.
  The retry budget only matters for arguments that are not JSON, and is set to `max_calls`.
- **Rows for bad JSON** come from the run's events, not the wrapper.
- **Cost.** PydanticAI prices known models through `genai-prices`, a list that ships with the
  library. *Usage* shows that estimate, and a price a person enters for a model overrides it. A
  model neither knows shows tokens only.
- **Search.** `llm_models.py` decides between the provider's search (`WebSearch(native=…)`) and
  our `web_search` tool by the provider's `api`, never PydanticAI's automatic fallback.

## Consequences

**Better**

- Anthropic and Gemini on their own APIs, with their tool, image and error formats handled by a
  maintained library.
- Streaming, context budgeting and OpenTelemetry traces become available when the chat wants
  them, without new wire code.
- Tests use PydanticAI's `FunctionModel`/`TestModel` instead of our fake completers.
- Recipes planning and the chat share one bridge.
- One place to see what every agent did, with the model, the calls and the cost of each turn.
- Token usage by provider and by what used it, so a costly use can be found.
- The chat can look things up on the web, behind ask first.

**Worse**

- New dependencies (`pydantic-ai-slim`, `anthropic`, `google-genai`) in the app, the Docker
  image and the installer, and an exact pin to keep up to date.
- The loop is async inside sync routes (`asyncio.run` per turn). *Since 2026-11-07 (workbench-agent
  2.1.0) the chat's route is async and awaits `arun_turn` on the server's loop; the tools' sync
  code runs in worker threads.*
- Two layers to read when a turn misbehaves: our wrapper and PydanticAI's graph.
- `workbench-agent` is no longer `jsonschema` only. CLAUDE.md's line for it changes.
- `audit.sqlite3` grows with transcripts. Its retention and the transcript setting bound it.
- Web search sends queries off the computer, and pages' text reaches a model that can change the
  board. The flag, the `web` part for the chat only and ask first bound that.

**Kept as they are:** one tool schema for MCP and the chat, parts, ask first, written calls,
coded refusals, rows and stop, model prompts as files, the relay.

## Alternatives considered

- **Keep our loop and add each provider's format ourselves.** The cheapest today, but every
  native API, streaming and budgeting would be our code to keep.
- **The agent in Go (Eino, ADK for Go).** The tools, the scratch copy, the jobs, the prompts and
  the keys are Python. A Go process beside the server adds memory instead of saving it, and needs
  a turn stream, a scratch session over HTTP and the key handed across. Worth it only if the
  server itself moves to Go.
- **LangGraph, the OpenAI Agents SDK.** They define workflows in code, have a heavier footprint,
  and fit hand-written JSON schemas less well than PydanticAI does.
- **LiteLLM behind prompt-forge's client.** It gives provider breadth alone. It is the fallback if
  phase 0 rejects PydanticAI but native providers are still wanted.

## Docs to update when built

- `docs/spec/agent-tools.md`: the diagrams, *The library*, the `web` part and chat-only tools.
- `docs/spec/mcp.md`: no change expected; checked.
- `docs/spec/sections/log.md`: the token counts' new columns, sessions in the audit store.
- New section specs for settings › agent sessions and settings › usage.
- `docs/spec/errors.md`: `agent.no_session`, and any web search codes.
- `libs/workbench-agent/README.md` and `libs/workbench-llm/README.md`.
- CLAUDE.md: the workbench-agent dependency line, and workbench-llm in the layout (on main).
- `docs/next-steps.md`.
- The site's settings page and its two new sections, then `python site/build-docs.py`.
