# Log (the dock)

## Purpose
The audit trail, along the bottom of the page like a terminal. It shows:
- every change made: each POST, PUT, PATCH and DELETE
- each call out to ComfyUI and to the writer's model
- the renders and refine steps running in the background
- the server's warnings and errors

The [activity rail](shell.md) says what a project *made*. The log says what *happened*, call by
call, with how long each step took and how it ended. Reads are not logged.

## What the person sees
- **Off by default.** The title bar has no log button until *settings › log* turns on
  *show the log button in the title bar*. The switch saves as it is flipped; the dialog has no
  save button for that tab. The trail is kept either way.
- **The button** (`>_ log`) sits in the title bar after *activity*. It opens and closes the dock,
  which rises from the stage's foot as it opens and sinks back as it closes (the bottom sheet's
  slides, `sheet-in`/`sheet-out`; a fade under reduced motion). `LogDock` takes `open` and stays
  drawn for the 180ms it leaves (`useExit` from `ui/drawer.tsx`).
  While the dock is shut, the button counts the errors written since then (a red badge, `9+`
  past nine). Opening the dock clears the count.
- **The dock** (`panels/log/log.tsx`) sits under the stage in every place, as an inset terminal: a
  panel with a margin, a rounded border and a shadow, its rows on their own darker surface
  (`--bg-log`, per theme) under a raised bar with `>_ log`. Collapsed, it is the bar alone.
  - The bar holds:
    - *live* (green), *held* (amber) or *…* (connecting)
    - the level, as *all / warn / error*
    - the sources as chips: request, comfy, llm, job, server, each with its own colour
    - *this project / all*
    - a search over the action, target, status, request and job ids and the detail
    - today's tokens, `12.3k in · 4.1k out tokens today`, for this project or all as chosen, and
      the number of calls on hover
    - *hold / follow*, collapse, close
  - The rows, in mono, are: time, level, source, the job's last six characters, action, target,
    status, and how long it took. A warning row is tinted amber and an error row red.
- **Opening a row**, by clicking it, shows its detail in place:
  - the project, request id, job id and path
  - for a call to the writer's model, the model and its tokens in and out
  - the body, with any field that looks like a secret blanked out
  - the error, and the traceback if there is one
  - buttons for *all of <request>*, *all of job <id>* and *copy*
- **The live tail.** New entries stream in and the list follows the newest one. Scrolling up, or
  *hold*, stops following. A pill (`N new ↓`) counts what came in meanwhile and, when clicked,
  follows again. Scrolling to the top loads 200 older entries.
- **Resizing and collapsing.** Dragging the top edge resizes the dock between 140 px and 75% of the
  window. Collapsing it leaves one line: the newest entry, the warning and error counts, and a
  chevron that opens it again.
- **The empty state.** It reads "Nothing logged for this project yet" and offers *show all
  projects*.

## What is recorded, and how
The marks live in `libs/workbench-audit`. The store is asset-workbench's (`audit/`).
- **Requests**: `AuditMiddleware` (plain ASGI) records every POST, PUT, PATCH and DELETE except
  `/quit`, `/preferences` (the page remembering its own choices) and the POSTs that only preview,
  plan or test (`NOT_CHANGES` in `web/app.py`: pack layout and previews, pick regroup, animate and
  compose plans, edit resize and size, the game and level export plans, the palette read off a
  picture, `/settings/test`, describe's tag suggestions `/tags/suggest`). Each entry has:
  - the route template as its action (`POST /items/{id}`) and the status
  - a body summary (up to 400 characters, with secrets blanked)
  - the error's `message` and `code` on a 4xx or 5xx (`docs/spec/errors.md`)
  - for a crash, the traceback (level error)

  A 4xx is a warning; a 5xx is an error. The request id and the open project go into the context,
  so the calls the route makes are filed under it. A read (GET) that crashes is recorded by the
  last-resort handler in `web/errors.py` as a `server` error. A feature turned on or off
  (`POST /features {changes}`, settings › features) is one such entry, its body the switches; it
  records no activity event.
- **Marked code** (`@audited`, around-advice):

  | where                                                    | source | records                                                                           |
  | -------------------------------------------------------- | ------ | --------------------------------------------------------------------------------- |
  | `ComfyService.client()` (`COMFY_AUDITED`)                | comfy  | `queue`, `await_prompt`, `interrupt`, `upload_image` on the comfy-batch client    |
  | `LlmService.model(use=)` (`AuditedModel`)                | llm    | each request to a model: model, provider, use, tokens, cache, cost                |
  | `LlmService.completer(use=)`                             | llm    | the same, as `complete` and `stream` reach the model (a stream once it is over)   |
  | `RenderJobs.run` (`features/make/render_jobs.py`)                  | job    | each render, started and ended (`8 made`, `stopped, 3 made`), as job `<entry id>` |
  | `RefineLoops._step` (`features/refine/refine_runner.py`) | job    | each refine step (render, describe, improve), filed under the loop's id           |

  The tools themselves are never marked. The app marks the clients and models it hands out
  (`audited_calls`, `AuditedModel`).
- **Log lines**: a root `logging` handler (`AuditHandler`) records warnings and errors as
  `server` entries.

## State
- **`audit.sqlite3`** in the home, a file of its own beside `catalog.sqlite3`.
  - Table `audit_entries`: id, at, level, source, action, target, status, duration_ms, project,
    request_id, job_id, and detail as JSON.
  - Table `token_use`: calls, tokens_in, tokens_out, cache_in, searches, cost and priced (the
    calls that had a price) per local day, model, provider, use (`board.chat`, what the call was
    for) and project (`""` for none). An llm entry whose detail carries `tokens_in` adds to its row as one upsert
    (`ON CONFLICT DO UPDATE SET n = n + excluded.n`) in the transaction that writes the entry, so
    a count is never half-made. The counts outlive the 30 days the entries are kept. Counts kept
    before providers and uses (`token_counts`, revision 0004) carry over with both empty.
  - It has its own Alembic history (`audit/migrations/`, version table `audit_version`).
  - It runs in WAL mode with `synchronous=NORMAL`.
  - The writer thread opens and migrates it as the server starts, so the server does not wait on
    it (nor on importing Alembic); a read before then waits for it. Entries older than 30 days
    are dropped then.
- **`AuditLog`** (`audit/store.py`):
  - It is the sink the server installs.
  - `record` only queues. One writer thread inserts in batches (it waits up to 200 ms for company).
  - The last 1000 written entries stay in memory for the live tail.
  - `close()` writes what is still queued.
- **Agent sessions** (`audit/sessions.py`, `AgentSessions`; docs/adr/0001): tables
  `agent_sessions` and `agent_turns` in the same file. A board's chat is a session from its first
  turn until it is cleared (its id kept in the chat file); an MCP agent's calls under one
  `X-Agent-Client` are one until it is idle for 30 minutes. A chat turn is kept whole
  (`workbench_agent.TurnRecord`: calls, model, usage, cost, how it ended, the transcript with a
  picture's bytes left out); an agent's call is a turn of one call and no tokens. Written through
  the trail's writer (`AuditLog.later`), dropped with the entries after 30 days. No page shows
  them yet (ADR phase 6-7).
- **Settings**: `show_log` (default `false`).
- **Global preferences**: `log.open`, `log.height`, `log.collapsed`, `log.level`, `log.sources`,
  `log.scope`.

## Routes
- `GET /audit.json?before_id=&level=&source=&project=&q=&limit=`: newest first, plus `last_id`.
- `GET /audit/tokens.json?days=&project=`: today's token totals, and one row per day and model.
- `GET /audit/usage.json?by=&days=&project=`: the period's total and one row per `by` (`day`,
  `provider`, `model`, `use`, `project`), with cache reads, searches and the cost estimate.
- `GET /agent/sessions.json?kind=&project=&board=&days=&q=`, `GET /agent/sessions/{id}.json` (its
  turns), `DELETE /agent/sessions/{id}`: the agent sessions (below).
- `GET /audit/stream?after_id=`: server-sent events, one `entry` event per entry and a comment
  line every 15 s of quiet. This is the app's first SSE route.
- `POST /settings {show_log}`.

Contract: `schemas/workbench-api/schema/` (`audit.yaml`, `paths/audit*.yaml`).

## Code map
- `libs/workbench-audit/src/workbench_audit/`: `aspect.py`, `context.py`, `middleware.py`,
  `logs.py`, `sink.py`, `model.py`
- `audit/` (`store.py`, `schema.py`, `migrations/`), `features/core/routes/audit.py`, `web/app.py` (install,
  middleware, handler, close), `server.py`
- `static/panels/log/log.tsx` (`LogDock`, `useLogErrors`; its top edge dragged through `lib/pointer.ts`
  `dragOnWindow`), `static/app/title_bar.tsx` (button), `static/app/app_shell.tsx` (dock),
  `static/panels/settings/settings.tsx` (the *log* tab), `static/lib/api.ts` (`audit`), `style.css`
  (`.log-*`)
- Tests:
  - `libs/workbench-audit/tests/test_audit.py`
  - `tests/core/test_audit.py`
  - `tests/e2e/core/test_log_dock.py`

## Decisions and open
- 2026-10-22: canvas "Log terminal", board A (the bottom dock) was picked over B (a tab in the
  activity rail) and C (a place of its own). The button is hidden unless settings turn it on.
- 2026-10-22: what is logged is marked where it is written, with explicit decorators. Pointcut-style
  weaving by name pattern was considered and left for later; it would apply the same advice.
- 2026-10-22: a separate SQLite file, so the trail's many small writes never wait on the catalog's
  writer (SQLite locks per file) and can be cleared alone.
- 2026-10-22: Alembic keeps the migration under way in module globals, so the catalog and the audit
  file migrated at once on two threads ran each other's steps. Every upgrade now takes
  `catalog.db.database.MIGRATING`.
- 2026-10-22: token counts come from the `usage` the model's server sends. prompt-forge's client
  keeps the last call's (`client.usage`, per thread) and asks a stream for it with
  `stream_options.include_usage`; `@audited(after=...)` puts them in the entry's detail
  (`model`, `tokens_in`, `tokens_out`) once the call or stream ends. A server that sends none
  leaves the call uncounted, and its row says chars out instead of tokens out. The dock's bar
  shows today's totals for the project (or all), read from `token_use` and added to live.
- GET requests are not logged, for now.
- Open:
  - board C's full-page table, for digging through history
  - a page of token use and one of agent sessions (the routes have them; ADR 0001 phases 6-7)
  - a "jump to the step" link from a row
- 2026-10-23, UI unify 3 (https://claude.ai/artifact/4MNit1AZ4G2fgZgtBE8KQN): the empty state is an `EmptyState` (centred, with the
  terminal icon) and an entry's detail a `Facts` list, each term above its value (4B).
- 2026-10-23, TODO canvas (https://claude.ai/artifact/HgppAxDjc6D1BtUgLLUATV), 2B: the dock had the title bar's colour and only a
  1px rule at its top, so where it began was unclear; it became an inset panel with `--bg-log`
  (2A, a new surface only, and 2C, a stronger rule and a tab, not picked).
- 2026-10-29, drawer consistency: the dock came and went at once while the activity rail and the
  sheets slide; it slides up and down on the sheets' timings now.
