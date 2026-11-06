# ADR 0001: the agent loop and the providers' wire formats move to PydanticAI

- **Status:** proposed (2026-11-06). Nothing is built. Phase 0 (a spike) decides whether it is
  accepted.
- **Deciders:** ppincak
- **Touches:** `libs/workbench-agent`, `libs/workbench-llm` (on the `chat-model` branch, not yet
  on main), `apps/asset-workbench` (`services/llm_service.py`, `features/core/board_chat.py`),
  `tools/prompt-forge` (only to stop being the chat's client)
- **Related:** `docs/spec/agent-tools.md` (today's design), `docs/spec/mcp.md`, the recipes plan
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
    sync["docsync · workbench_sync"]
    chats[(".asset-workbench/chats/N.json")]

    chat --> turn
    chat --> llmsvc
    llmsvc --> wl
    llmsvc -- "a Model" --> turn
    turn --> agentloop
    agentloop --> models
    agentloop -- "tool call" --> bridge
    bridge --> registry
    turn -. "a model without tools" .-> written
    written --> models
    registry --> handlers --> sync
    chat --> chats
  end
  models -- "HTTPS" --> providers["Ollama · LM Studio · vLLM · OpenAI · DeepSeek<br/>GLM · Together · Anthropic · Gemini"]
  sync -- "/sync/stream" --> page["every open board page"]

  schema["schemas/workbench-api<br/>agent-tools/ + agent-tools.yaml"] -. "scripts/agent_tools.py:<br/>agent_tools.json" .-> registry
```

What changes against today: the **PydanticAI** box replaces `run_turn`'s own loop and
`prompt_forge.Client.complete_tools`, and **LlmService** answers a PydanticAI `Model` built from
workbench-llm's provider instead of a prompt-forge client. Everything to the left of
`ToolRegistry`, and below it, is as it is.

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
  A-->>T: output + messages
  T-->>C: Turn {text, calls, stopped, limited}
  C-->>P: the chat as kept
```

### Each part in detail

**workbench-llm** (stdlib, from the `chat-model` branch)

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

**asset-workbench**

- `services/llm_models.py` (new) builds the Model from a provider, base URL, key and timeout:
  - `openai` → `OpenAIChatModel(id, provider=OpenAIProvider(base_url=…, api_key=…,
    http_client=…))`
  - `anthropic` → `AnthropicModel(id, provider=AnthropicProvider(api_key=…))`
  - `google` → `GoogleModel(id, provider=GoogleProvider(api_key=…))`

  The HTTP client trusts the system's certificate store (this machine's TLS proxy), as the
  OpenAI client does today. A test passes its own builder that returns PydanticAI's
  `FunctionModel`.
- `LlmService.model(provider=None, model=None)`: the key from the keyring, wrapped in
  `AuditedModel`. That is a `WrapperModel` that writes the same audit lines as today (model,
  characters in, tokens in and out from `ModelResponse.usage`, the calls asked for) through
  `workbench_audit`.
- `LlmService.explaining()` and `describe_failure` learn PydanticAI's errors
  (`ModelHTTPError` by status code, `ModelAPIError` and its cause chain). The sentences a person
  reads stay the same, and `llm.no_tools` stays the code.
- `LlmService.refuses_tools(exc)` replaces `no_tools`. It is true for a 400 that names tools, on
  any provider. Each one calls `ModelRegistry.remember(provider, model, "no")`, and a model
  already known as `tools: no` starts the turn on `WrittenModel` directly.
- `board_chat.py` passes `llm.model(...)` where it passed the completer, and nothing else
  changes: `Watch`, `Scratch`, the proposal, the words and the store.
- Calls to a model outside the chat (prompts, tags, looks, story, build) keep `completer()` until
  phase 4. Then `completer()` returns a small adapter with `complete(messages)` and `stream()`
  over `pydantic_ai.direct.model_request_sync` and `model_request_stream_sync`, so they reach the
  native providers too. prompt-forge does not change: its CLI keeps its own OpenAI client, and the
  app's adapter fits its `complete(messages) -> str` duck type.
- Dependencies: `pydantic-ai-slim[openai,anthropic,google]` in asset-workbench, pinned exactly.
  pydantic and the openai SDK are already in the app. `anthropic` and `google-genai` are new; the
  Docker test image and the installer grow by them.

**Unchanged:** workbench-api's tool schemas, `agent_tools.json`, `/agent/tools`, workbench-mcp,
the board tools, docsync, the chat store and its routes, the page, the model prompt files,
workbench-prompts, workbench-audit.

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

| Phase | What                                                                                                                                                              | Waits on          |
| ----- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------- |
| 0     | Spike, a day at most: the checks below, on a scratch branch. Its findings go into this ADR, which is then accepted or rejected                                    | nothing           |
| 1     | workbench-agent 2.0: the toolset, the wrapper, `run_turn` on `Agent`, `WrittenModel`, the sticky `Fallback`; its tests moved to `FunctionModel`/`TestModel`       | 0                 |
| 2     | The app on it: `llm_models.py`, `LlmService.model`, `AuditedModel`, PydanticAI errors in `explaining`, `board_chat.py` switched; OpenAI-compatible providers only | 1, `chat-model`   |
| 3     | Native providers: `Provider.api`, Anthropic and Gemini presets and their model sources, Czech words for any new setting line                                      | 2                 |
| 4     | Calls outside the chat through the direct API adapter; prompt-forge's `complete_tools` no longer used by the app (kept for its CLI or removed with a note)        | 2                 |
| 5     | Recipes planning (recording caller) on the bridge, as recipes P1                                                                                                  | 2, recipes canvas |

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

## Consequences

**Better**

- Anthropic and Gemini on their own APIs, with their tool, image and error formats handled by a
  maintained library.
- Streaming, context budgeting and OpenTelemetry traces become available when the chat wants
  them, without new wire code.
- Tests use PydanticAI's `FunctionModel`/`TestModel` instead of our fake completers.
- Recipes planning and the chat share one bridge.

**Worse**

- New dependencies (`pydantic-ai-slim`, `anthropic`, `google-genai`) in the app, the Docker
  image and the installer, and an exact pin to keep up to date.
- The loop is async inside sync routes (`asyncio.run` per turn).
- Two layers to read when a turn misbehaves: our wrapper and PydanticAI's graph.
- `workbench-agent` is no longer `jsonschema` only. CLAUDE.md's line for it changes.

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

`docs/spec/agent-tools.md` (the diagrams and *The library*), `docs/spec/mcp.md` (no change
expected; checked), `libs/workbench-agent/README.md`, `libs/workbench-llm/README.md`, CLAUDE.md
(the workbench-agent dependency line, and workbench-llm in the layout once `chat-model` lands),
`docs/next-steps.md`, and the site's settings page if new providers are shown.
