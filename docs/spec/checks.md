# Checks: whether each connection still answers

The workbench asks what it talks to (ComfyUI, the writer's LLM, the board chat's web search, the
voice server) whether it still answers: each once as the server starts, then on its own interval while it runs. Before this a service
was tested only when someone pressed *test*, and an LLM that had stopped answering was found only
when a prompt was written (TODO canvas 2026-11-16 (2), row H; built: HB).

## The registry and the scheduler (generic)

`src/asset_workbench/checks/__init__.py`, in the app's base, standard library only, knowing no
service, setting or route (it could move into a lib unchanged; it lives in the app because only
the app uses it):

- A **check** (`Check`) is `{id, kind, label, run, every, what, paid, timeout_s, is_set_up}`. `run()` asks its
  service once and answers an `Outcome(ok, message, error)`; an exception it raises is its
  failure, never the scheduler's. `every` is its default interval in minutes, 0 only at the start and when asked. `is_set_up()` says
  whether there is anything to ask yet; until there is, the start skips it.
- A **provider** is a function that answers the checks there are now. `CheckRegistry.add(provider)`
  registers one; `checks()` asks every provider each time, so a check follows the settings (the
  LLM check names the provider chosen today; the web search's and the voice server's are there only
  while their features are on). A provider that raises is left out and logged. **A new kind of service is one provider
  added, never an edit of the scheduler.**
- The **scheduler** (`Scheduler`) runs on the server's event loop (`async with` it in the app's
  `lifespan`). Every 5 s it starts each check whose interval has come round since it last started
  (the person's interval, else the default); every check whose `is_set_up()` holds is also asked
  once at the start, whatever its interval (TODO 2026-12-17). One run at a time per check; each runs in a thread of the
  scheduler's own pool, with a timeout (30 s), so a service that hangs never holds a request or
  another check. A run that timed out is *no answer within 30 s*; its thread is not started again
  until it ends. `run_now(id)` asks at once, or waits for the run under way.
- Each check's last ten **answers** (`Answer`: `ok`, `message`, `error`, `latency_ms`, `at`) are
  kept in memory, oldest first; a restart forgets them. `on_answer` hears each as it is kept.
- Intervals are one of `INTERVALS`: 0 (only at the start, and when asked), 1, 5, 15, 60 minutes.

## The workbench's checks

`checks/kinds.py`, one provider each. A check asks what its section's *test* asks, the same way,
and leaves the same record, so a check and a test never disagree:

| id             | kind        | asks                                                          | keeps             | default                                                  |
| -------------- | ----------- | ------------------------------------------------------------- | ----------------- | -------------------------------------------------------- |
| `comfyui`      | `comfy`     | its health, afresh (`ComfyService.health(force=True)`)        | the health answer | every minute                                             |
| `llm`          | `llm`       | one tiny completion on the saved settings (`LlmService.test`) | `llm_tested`      | every 5 min asked with no key; only at start with a key  |
| `web_search`   | `websearch` | the provider's own health, searching nothing (`ask_search`)   | `search_tested`   | every 15 min for smidja-search; only at start for Tavily |
| `voice_server` | `voice`     | its own health, making no sound (`VoiceServer.health`)        | nothing           | every 5 min                                              |

The LLM is set up with a model chosen and, where its provider needs one, a key kept; the web search
with its key or address; the voice server with its folder, or an address of the person's own. A hosted LLM (a provider that needs a key, or a Custom connection given
one) is asked once at the start and not
again until the person chooses an
interval, since each run is a request that may be billed (`paid` says so); Tavily is a hosted
search on a key, so the same. ComfyUI's and the LLM's checks ask the saved host and connection in
use ([shell](sections/shell.md), settings › ComfyUI and › LLM): the LLM's keeps its record under
that connection's id in `llm_tested` and is named after it (*LLM · <provider> · <connection>*),
and putting another one in use drops the check's last answer (`Scheduler.forget`), so nothing
the one before said stands for the new one. The person's interval is kept in the settings' `check_every`
(`{check id: minutes}`), only where it differs from the default, and holds whatever provider is
chosen later.

A failed check's `error` is a coded body the page translates: ComfyUI's `upstream.comfy` (or
`comfy.key_refused` / `comfy.key_needed` when a hosted one would not take the key), the
LLM's `upstream.llm` (or the test's own code), the web search's `web.search_down` (params
`provider`, `why`), the voice server's `voice.server_down` (`why`).

## Routes

`features/core/routes/checks.py` (schema: `schemas/workbench-api/schema/paths/checks*.yaml`):

- `GET /checks`: `{intervals, checks: [CheckState]}`, each with `every`, `default_every`,
  `running`, `last` and `history`. Asks nothing.
- `POST /checks/{id}/run`: asks it now, answers its `CheckState` once it has an answer. Not in the
  audit trail (`NOT_CHANGES`), as the settings' tests are not.
- `PUT /checks/{check_id}` `{every}`: keeps the interval. Refusals: `check.unknown` (404, no such
  check now), `check.every_unknown` (400, not one of the intervals).

## The page

`state/checks.tsx` (`ChecksProvider`, `useChecks`) reads `GET /checks` every 10 s for the whole
page (every 1.5 s while one is being asked, so the start's answers show at once; not while the tab is
hidden), as `state/comfy.tsx` reads ComfyUI. What it does with an
answer is in [shell](sections/shell.md): settings › connections' rows, a row of the status
panel per check (`app/status_feeds.ts`; one that found no answer is red and said in the status
bar; ComfyUI's row follows its health instead), and the model's state, which
follows `llm_tested`.
