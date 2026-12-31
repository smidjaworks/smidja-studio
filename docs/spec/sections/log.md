# Log (the dock)

## Purpose
The audit trail, along the bottom of the page like a terminal. It shows:
- every change made: each POST, PUT, PATCH and DELETE
- each call out to ComfyUI and to the writer's model
- the renders and refine steps running in the background
- the server's warnings and errors

The [history rail](shell.md) says what a project *made*. The log says what *happened*, call by
call, with how long each step took and how it ended. Reads are not logged.

The dock has three tabs (docs/adr/0001, canvas https://claude.ai/artifact/RLCWtX1kKovY9aNJ1Z2Zys,
1B): the **trail** (the audit trail above), **sessions** (what each board chat and each agent through
MCP did) and **usage** (the tokens every model used, and about what they cost).

## What the person sees
- **Off by default.** The title bar has no log button until *settings › log* turns on
  *log button in the title bar*. The switch saves as it is flipped; the dialog has no
  save button for that tab. The trail is kept either way.
- **The button** (`>_ log`) sits in the title bar after *history*. It opens and closes the dock,
  which rises from the stage's foot as it opens and sinks back as it closes (the bottom sheet's
  timings; a fade under reduced motion). It moves over the page, which gives up its room once it is
  covered (`dock-in`/`dock-out`), so the page is laid out once and no bare ground shows. `LogDock` takes `open` and stays
  drawn for the 180ms it leaves (`useExit` from `ui/drawer.tsx`).
  While the dock is shut, the button counts the errors written since then (a red badge, `9+`
  past nine). Opening the dock clears the count.
- **The dock** (`panels/log/log.tsx`) sits under the stage in every place, as an inset terminal: a
  panel with a margin, a rounded border and a shadow, its rows on their own darker surface
  (`--bg-log`, per theme) under a raised bar. Collapsed, it is one line.
  - The bar starts with the tabs, *trail · sessions · usage* (`Tabs`, small), and opens on the one
    it was last on (the `log.tab` preference). After the open tab's own controls come today's
    tokens, `12.3k in · 4.1k out tokens today`, for this game or all as chosen, with the number
    of calls on hover (a click opens *usage*), then collapse and close. The count's room is held
    from the start (`–` until it is read), so the bar keeps its height; the word *tokens today* goes
    in a window under 1600 px. *This game / all* is one
    choice for the three tabs.
  - The trail's bar holds:
    - *live* (green), *held* (amber) or *…* (connecting)
    - the level, as *all / warn / error*
    - the sources as chips: request, comfy, llm, job, server, each with its own colour
    - *this game / all*
    - a search over the action, target, status, request and job ids and the detail
    - *hold / follow*
  - The rows, in mono, are: time, level, source, the job's last six characters, action, target,
    status, and how long it took. A warning row is tinted amber and an error row red.
- **Opening a row**, by clicking it, shows its detail in place:
  - the game, request id, job id and path
  - for a call to the writer's model, the model and its tokens in and out
  - the body, with any field that looks like a secret blanked out
  - the error, and the traceback if there is one
  - buttons for *all of <request>*, *all of job <id>* and *copy*
- **The live tail.** New entries stream in and the list follows the newest one. Scrolling up, or
  *hold*, stops following. A pill (`N new ↓`) counts what came in meanwhile and, when clicked,
  follows again. Scrolling to the top loads 200 older entries, one page at a time; a page asked
  under filters since changed is dropped.
- **Resizing and collapsing.** Dragging the top edge resizes the dock between 140 px and 75% of the
  window. Collapsing it leaves one line: the newest entry, the warning and error counts, and a
  chevron that opens it again.
- **The empty state.** It reads "Nothing logged for this game yet" and offers *show all
  games*. When the filters hide everything it is a `NoMatch` (*nothing logged matches*) with
  *clear the filters*; the sessions tab says *no session matches* the same way.
- **Sessions** (`panels/log/sessions.tsx`, 2B): a row per session, newest first, dense like the
  trail's: when it was last active, a mark (a speech bubble for a chat, a plug for an agent), its
  title (the chat's first line, or the agent's client), where and on what (the board and the model;
  an agent's "an agent through MCP, for 14 min", smidjactl's "from a terminal, for 3 min": its
  commands share one client, `smidjactl`, so those of a while in one game are one session), turns, calls, tokens in · out (an agent's are
  *its own*) and the cost estimate. The bar holds *all / chats / agents*, *this game / all* and a
  search over the title, client and model.
  - A row unfolds under itself (one at a time) to a line per turn: its time, what was said, the
    calls it made in the chat's own words (`callSays`), a refusal's reason in red, the model's reply,
    how long it took and its tokens in, and how it ended as a chip (*done*, *stopped*, *call limit*,
    *failed*, *refused*). The time finds the turn's lines in the trail: the dock switches to *trail*
    and searches the request id.
  - Under the turns: *each turn's calls and transcript…* (a `tool`-sized dialog, one height, its column scrolling: each turn's facts, its calls
    with their arguments, the reply, and the transcript on asking), *open the board →* (a chat of
    the open project) and *remove…* (`RemoveDialog`: its turns and calls go, the trail's lines and
    the board stay).
- **Usage** (`panels/log/usage.tsx`, 3B; laid out as the usage tab canvas's B, 2026-11-10), from
  `/audit/usage.json`, with no chart of its own, in two columns that keep their widths (520 and
  640 px, left-aligned) and wrap under each other in a narrow dock:
  - three tiles, *today / 7 days / 30 days* (`.activity-stats` as buttons): tokens in large, out
    and the cost where one was priced under it. They are also the period: the one picked
    (`aria-pressed`, ringed in `accent-info`) is what the table counts; the bar has only *this
    game / all*.
  - tokens in per day over 26 weeks on the game's activity calendar (`ActivityGrid`); a day
    clicked there narrows the table to it (`/audit/usage.json?day=`), the table's hint then names
    the day with *all N days* to go back; clicking it again, or a tile, goes back too. The tiles
    stay. The day is not remembered.
  - a table (`use-table`) over the period, grouped *by model / use / game / provider*: calls,
    in, cached, out, searches and cost, a total row under it. Above it a `KindBar` split the same
    way, coloured by place (`indexed`, no legend): the three groups that took most tokens in, in
    `--id-0`, `--id-4`, `--id-2`, the rest one grey *other*; each row carries its colour
    (`.use-key`). A provider or use counted before they were kept reads *kept before providers
    were* / *kept before uses were*. Under it, how many calls have no price (a local model, one
    the price list does not know, or one kept before costs were), and that cost is an estimate from the agent library's price
    list.
- **Could not read**: the agent sessions (*the sessions could not be read*) and one session's
  turns (*the session could not be read*, in its row and in the turns dialog) are a
  `CouldNotLoad` with the reason and *try again* (desktop look canvas 2026-12-04, A4).

## What is recorded, and how
The marks live in `libs/workbench-audit`. The store is asset-workbench's (`audit/`).
- **Requests**: `AuditMiddleware` (plain ASGI) records every POST, PUT, PATCH and DELETE except
  `/quit`, `/preferences` (the page remembering its own choices) and the POSTs that only preview,
  plan, measure or test (`NOT_CHANGES` in `web/app.py`: settings › about the app showing a folder
  `/about/open`, the desktop window's show in Explorer `/editors/reveal`, the import's check of the files handed in
  `/assets/import/check`, match size measuring a picture `/assets/picture/measure`, the contact sheet measuring its figures
  `/library/figures`, what still
  uses an asset `/assets/uses`, pack layout and previews (`/build/pack/layout`,
  `/build/pack/preview`, `/build/pack/snap-preview`), pick regroup `/build/pick/group`, animate
  and compose plans (`/build/animate/plan`, `/build/compose/plan`), edit resize, size, strays and work
  (`/build/edit/resize`, `/build/edit/size`, `/build/edit/strays`, `/build/edit/work`), the game export's plan
  (`/catalog/export/game/plan`), game › licences' read of the game's
  folder `/catalog/export/game/licences`, what made a file handed in
  `/catalog/made-by`, the palette read off a picture
  `/generate/palette/extract`, a prompt a pipeline writes to be read first
  `/generate/written-prompt`, a check run `/checks/{check_id}/run`, a forge file read for its
  preview `/forges/check`, `/settings/test`,
  `/settings/test-search`, a saved ComfyUI host asked `/settings/comfy-hosts/{host_id}/test`,
  describe's tag suggestions `/tags/suggest`). Each entry has:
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
  | `RecipeRunner.run` (`recipes/runs.py`)                   | job    | each recipe run, started and ended (parked, done, stopped), as job `<run id>`; its steps' calls under it |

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
    before providers and uses (`token_counts`) carry over with both empty.
  - It has its own Alembic history (`audit/migrations/`, version table `audit_version`), upgraded
    whole or not at all after a copy to `backups/audit-<revision>.sqlite3` (`sqlite_upgrade.py`).
  - It runs in WAL mode with `synchronous=NORMAL`. Opened, it is compacted once the dropped
    entries leave a fifth of it free, and analysed when it has no statistics; closed, it runs
    `PRAGMA optimize` (`sqlite_upkeep.py`, as the catalogs do).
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
  `X-Agent-Client` in one game are one until it is idle for 30 minutes (work on plain files, which
  has no game, goes with the one the client was last in, or comes to next). A chat turn is kept whole
  (`workbench_agent.TurnRecord`: calls, model, usage, cost, how it ended, the transcript with a
  picture's bytes left out, unless `keep_transcripts` is off: then none, and the turn's dialog
  offers none); an agent's call is a turn of one call and no tokens. Written through
  the trail's writer (`AuditLog.later`), dropped with the entries after 30 days. The log's *sessions* tab shows them (below).
- **Settings**: `show_log` (default `false`); `keep_transcripts` (default `true`, settings › log,
  *keep what agents said*: off, a turn keeps its line, calls and tokens, and what was kept stays).
- **Global preferences**: `log.open`, `log.height`, `log.collapsed`, `log.level`, `log.sources`,
  `log.scope`.

## Routes
- `GET /audit.json?before_id=&level=&source=&project=&q=&limit=`: newest first, plus `last_id`.
- `GET /audit/tokens.json?days=&project=`: today's token totals, and one row per day and model.
- `GET /audit/usage.json?by=&days=&project=`: the period's total and one row per `by` (`day`,
  `provider`, `model`, `use`, `project`), with cache reads, searches and the cost estimate.
- `GET /agent/sessions.json?kind=&project=&board=&days=&q=`, `GET /agent/sessions/{id}.json` (its
  turns), `DELETE /agent/sessions/{id}`: the agent sessions (below).
- `GET /audit/stream?after_id=`: server-sent events, one `entry` event per entry (its `id` the
  entry's) and a comment line every 15 s of quiet; a reconnecting browser's `Last-Event-ID` wins
  over `after_id`, so nothing is lost or told twice. This is the app's first SSE route.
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
  - a "jump to the step" link from a row
- 2026-10-23, UI unify 3 (https://claude.ai/artifact/4MNit1AZ4G2fgZgtBE8KQN): the empty state is an `EmptyState` (centred, with the
  terminal icon) and an entry's detail a `Facts` list, each term above its value (4B).
- 2026-10-23, TODO canvas (https://claude.ai/artifact/HgppAxDjc6D1BtUgLLUATV), 2B: the dock had the title bar's colour and only a
  1px rule at its top, so where it began was unclear; it became an inset panel with `--bg-log`
  (2A, a new surface only, and 2C, a stronger rule and a tab, not picked).
- 2026-10-29, drawer consistency: the dock came and went at once while the activity rail and the
  sheets slide; it slides up and down on the sheets' timings now.
- 2026-11-07, agent sessions canvas (https://claude.ai/artifact/RLCWtX1kKovY9aNJ1Z2Zys): sessions and
  usage are tabs of the dock (1B) rather than sections of settings › agents (1A); the log tab is
  called *trail*, the audit trail's own word (*activity* is the title bar's rail). A session folds
  open under its row like a trail row (2B, over 2A's list and session side by side). Usage reuses
  the activity calendar and KindBar (3B, over 3A's new stacked bars). The split's colours were
  checked for colour-blind separation on dusk; a fourth hue was not, so a fourth group is *other*.
  A turn's time, not the session, finds it in the trail: a session spans many requests.
- 2026-11-07, phase 7's leftovers (user): a switch keeps transcripts or not, on by default as they
  were; turning it off forgets nothing already kept, since a transcript goes with its session
  after 30 days anyway. The usage calendar's day narrows the split and the table, not the facts,
  which are fixed periods already.
- 2026-11-10, usage tab canvas (https://claude.ai/artifact/Vq4Zfytp2nhRQ7HSPoZQ1T): on a wide window
  the left column grew to the whole width, so the facts spread apart, the calendar stayed small
  while its legend went to the far right, and the split bar ran across the screen. B (picked, over
  A's layout fix alone): the columns keep their widths; the periods are tiles that are also the
  period choice, so the bar loses its period switch; *split by* went, the table's grouping draws
  the bar above it and its rows key the colours. *unknown* and *unpriced (local models)* said what
  was not so (deepseek is not local): they say when the call was kept, and that a price can be
  missing for a model the price list does not know.
