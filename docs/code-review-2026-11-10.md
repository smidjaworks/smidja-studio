# Code review 2026-11-10: defects, gaps and inconsistencies

Date: 2026-11-10. Read-only passes; nothing was changed. Three passes, kept apart: **backend**
(Python: the app, libs, tools), **page code** (Preact `.ts`/`.tsx`), and **page UI** (CSS, components,
words, keyboard, against `docs/design/`). Duplicates are the subject of
[code-review-2026-11-08.md](code-review-2026-11-08.md) (L/P/U/T/S/K ids) and are not repeated here;
only new copies are listed (`X` ids). Items in [drift.md](design/drift.md) are not repeated either.

Ids: `D` defect, `G` gap in behaviour, `I` inconsistency, `X` new duplicate; UI ids `C` component,
`P` pattern, `S` CSS/tokens, `W` words, `K` keyboard/a11y. Severity h/m/l. Paths are relative to
`apps/asset-workbench/src/asset_workbench/` (BE) or its `ui/static/` (FE), unless they start with
`libs/`, `docs/` or `tools/`.

Checked and clean: routes = schema (331 paths, same methods); every raised code is in `CODES`,
`ErrorCode` and Czech; all 18 agent tools have handlers; every `t()`/`tn()` key has Czech; the key
dispatcher, the sync stream and the activity/log intervals.

---

## 1. Backend

### Defects

| Id     | Sev | Where                                                                       | Problem                                                                                                     | Failure                                                                                                                                                                  | Fix                                                                         |
| ------ | --- | --------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------- |
| BE-D1  | h   | `jobs/line.py:102-108`, `recipes/runs.py:32-41`, `features/make/routes/recipes.py` | The recipes line opens paused (`restarted`) when a waiting run survives a restart; no route calls `resume()` | Every recipe run and refine loop waits forever; `Studio.busy` blocks update install, project removal and merge; only removing the runs frees it                           | `POST /recipe-runs/resume` and `/pause` like the render line, plus a page control |
| BE-D2  | m   | `recipes/steps.py:77-80`, `features/make/recipe_steps.py:70,199-201`        | `job_for` numbers ids from a per-walk counter shared by every step kind                                      | After go-on, round 2 reuses `…-render-1` and drops round 1's entry; after a restart a resumed walk submits a second render, or matches the old one and ends as stopped   | Key the id on step id and round                                             |
| BE-D3  | m   | `features/frames/recipe_steps.py:74-76,141-142` → `studio.py:636-639,508`   | `extract`/`remove_bg` switch `studio.active_set` from the recipes thread                                     | The person's open frame set changes under them; a build request between `open_set` and `derive` derives the wrong set                                                    | Pass an explicit source; never touch `active_set` from a step               |
| BE-D4  | m   | `features/frames/recipe_steps.py:25-32,73-75`, `studio.py:395-396`          | `extract` names the set from the run name with no free-name counter                                          | Running the same sheet recipe twice on one group fails at extract with 409                                                                                               | `frameset.free_name(folder, …)`                                             |
| BE-D5  | m   | `recipes/builtin.py:44-65,117`, `features/refine/refine_runner.py:700-709`, `recipes/planner.py:80-83` | The *refine a picture* built-in and the `refine.*` steps can be run and planned, but need an owner and settings | `KeyError: 'settings'` / `RuntimeError`; the planner offers dotted tool names (unconfirmed live refusal)                                                                | Hide them from `listed()`/`plan_tools`; refuse running a `prompt` recipe    |
| BE-D6  | m   | `features/refine/refine_runner.py:416,458,543-547`                          | `improve_again` passes `studio=None`, which overwrites the shared `_studio`                                  | Loop A between rounds; *improve again* on loop B; A's next render gets no studio and fails                                                                               | Never overwrite with None (fixed 748c6a0d) |
| BE-D7  | m   | `features/core/board_chat.py:333-352`, `416-438`                            | A turn writes back the chat it read at the start; clear/ask-first/model/apply/discard don't take the turn lock | Clearing the chat or switching *ask first* during a turn is undone when the turn ends                                                                                   | Refuse with `board.chat.busy` while a turn holds the lock (fixed 748c6a0d) |
| BE-D8  | m   | `jobs/line.py:414-454,520-522`                                              | Only `runner.run` is guarded; a `_save()` failure ends the worker thread                                     | Disk full or a locked file: the line stops for good, the entry stays `running`, nothing is logged                                                                        | Guard the loop body, log, keep going in memory                              |
| BE-D9  | l   | `features/core/routes/audit.py:84-101`                                      | `/audit/stream` writes `id:` but ignores `Last-Event-ID`                                                     | An automatic reconnect loses or repeats entries                                                                                                                          | Prefer the header over `after_id`, as `sync.py:47-48` does (fixed 748c6a0d) |
| BE-D10 | l   | `recipes/plan.py:42,142` vs `recipes/runs.py:101`, `recipes/recipes.py:107` | The check treats a loop as `isinstance(loop, dict)`; the walk tests `"loop" in spec`                          | `"loop": null` passes the check, then the run fails with a TypeError                                                                                                     | One `is_loop(spec)`                                                         |
| BE-D11 | l   | `recipes/plan.py:81`, `recipes/steps.py:143-144`                            | `step_of` with a list or dict raises `TypeError: unhashable`                                                 | `"step": ["x"]` answers 500 instead of `recipe.step_unknown`                                                                                                             | Check `isinstance(step, str)`                                               |
| BE-D12 | l   | `features/core/board_chat.py:405-414`                                       | `apply` sends changes one by one; a failure leaves the proposal `waiting`                                    | Change 1 lands, change 2 is refused; a retry sends change 1 again                                                                                                        | Record what applied; mark the proposal partial (fixed 748c6a0d) |
| BE-D13 | l   | `features/make/recipe_steps.py:125-146`                                     | `write_prompts` creates the generate tab before generating                                                   | A failed or stopped step leaves an empty tab, one more per retry                                                                                                         | Create it after generating                                                  |

### Gaps

| Id    | Sev | Where                                                                      | Problem                                                                                     | Fix                                                             |
| ----- | --- | -------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------- | --------------------------------------------------------------- |
| BE-G1 | m   | `recipes/runs.py:202-211`, `libs/workbench-events/…/kinds.py:150-152`      | No `failed` recipe event is ever recorded; the spec lists one                               | Record `failed` on an exception                                 |
| BE-G2 | m   | `features/make/routes/recipes.py:139-144` vs `features/core/board_tools/recipes.py:48-51` | The HTTP run doesn't check `takes` against `on`; the spec says clip recipes run from an agent, the tool refuses them | Validate in `start_run`; let the tool take `render`, or fix the spec |
| BE-G3 | m   | `recipes/planner.py:93-118,209`                                            | The docstring says the planner changes the plan sent; its tools only build a new one         | Seed the planning with the current steps                        |
| BE-G4 | l   | `recipes/recipes.py:63-100`                                                | Recipes have no rename/update and no name-taken check                                       | `recipe.name_taken`, a rename route                             |
| BE-G5 | l   | `docs/spec/sections/recipes.md`                                            | Says runs are audited (`recipes`); 45dd22e7 removed that                                    | Correct the spec                                                |
| BE-G6 | m   | `features/make/recipe_steps.py:201`, `jobs/line.py:270`                    | Stopping a run doesn't stop the render it waits on                                          | Stop the render entry when the run is stopped                   |
| BE-G7 | l   | `features/core/routes/board.py:86-88,114-118,209-216,299-306`              | Base64 `data` has no `max_length`; the cap is checked after decoding                         | `max_length` ≈ 4/3 × cap (fixed 748c6a0d) |
| BE-G8 | l   | `board.py:638-643`, `features/core/board_tools/opened.py:69-73`            | A removed board stays writable (intent unconfirmed)                                         | Refuse writes to removed boards, or document it (left: board.md says nothing either way; behaviour unchanged) |

### Inconsistencies

| Id    | Sev | Where                                                                     | Problem                                                                                                          | Fix                                    |
| ----- | --- | ------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- | -------------------------------------- |
| BE-I1 | m   | `jobs/line.py:353,368,385`, `features/refine/refine_runner.py:310,335,354` | State refusals (`line.not_parked`, `line.running`, `refine.loop_running`) are `Invalid` 400; errors.md says 409 | `Conflict` (refine part fixed 748c6a0d; line.* left to the recipes agent) |
| BE-I2 | l   | `features/make/routes/recipes.py:133-136,164-172`, `routes/agent.py:120`  | Remove answers: `{recipes}`, line state, `{run}`, `{forgotten}`; catalog and story answer `{removed}`             | One shape                              |
| BE-I3 | l   | `features/make/routes/recipes.py:159-172` vs `routes/renders.py:137-186`  | Renders are REST paths with pause/resume; recipe runs are verb paths with an `IdBody`                            | Mirror the render routes               |
| BE-I4 | l   | `features/make/routes/recipes.py:144` vs `board_tools/recipes.py:57`      | `run` is the entry over HTTP and the id string in the tool                                                       | `run_id` in the tool                   |
| BE-I5 | l   | `libs/workbench-agent/…/log.py:67-73`                                     | Chat `at` is epoch seconds; the app's JSON stamps ISO strings                                                    | ISO with an upgrader, or document it   |
| BE-I6 | l   | `features/core/board_tools/recipes.py:48-51`                              | Reuses `recipe.takes_unknown` with `allowed="board"`; the message reads wrong                                    | `recipe.not_on_board`                  |
| BE-I7 | l   | `features/core/board_tools/web.py:69-78`                                  | A failed search's audit row lacks provider/use/model                                                             | Share the detail (fixed 748c6a0d) |
| BE-I8 | l   | `features/core/board_chat.py:89-99` vs `projectdir.py:33-36`              | Chats are per-project JSON outside the `STATE` registry                                                          | Register them, or say why not          |

### New duplicates

| Id    | Sev | Where                                                                       | Copy of                                       |
| ----- | --- | --------------------------------------------------------------------------- | --------------------------------------------- |
| BE-X1 | l   | `features/frames/recipe_steps.py:25-32`                                     | `frameset.slug` (`frameset.py:80-84`), drifted |
| BE-X2 | l   | `features/make/recipe_steps.py:25-29` = `features/refine/refine_steps.py:44-54` | the "all" describe preset fallback           |

---

## 2. Page code

### Defects

| Id     | Sev | Where                                                           | Problem                                                                                         | Failure                                                                                         | Fix                                                        |
| ------ | --- | --------------------------------------------------------------- | ----------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------- | ---------------------------------------------------------- |
| FE-D1  | h   | `panels/board/use_board_chat.ts:88-91`, `board_state.ts:76-78`  | The open/close effect calls `newest()` on every change, which drops the request in flight; reopening doesn't re-read | Send a line, close the chat: the reply never shows until the board is reopened                  | Invalidate only when a read starts; re-read on reopen      |
| FE-D2  | m   | `panels/board/board.tsx:99` vs `:176`                           | The pinned and the sheet `ChatPanel` are two instances; pinning remounts                         | An unsent line and the web switch are lost                                                       | Lift `line`/`isWeb` into the chat hook                     |
| FE-D3  | m   | `panels/log/log_state.ts:202-211`, `trail.tsx:109`              | `older()` has no in-flight guard or filter generation                                           | One scroll sends several pages; rows repeat (duplicate keys); a filter change mixes old rows    | In-flight ref + generation                                 |
| FE-D4  | m   | `panels/recipes/step_form.tsx:33`                               | `Number("")` is 0                                                                               | Clearing a number sends 0                                                                       | Empty drops the knob                                       |
| FE-D5  | m   | `panels/recipes/save_dialog.tsx:28`                             | `onEnter` bypasses the button's `disabled`                                                      | Enter saves an empty name, or twice                                                             | Guard inside `save`                                        |
| FE-D6  | m   | `panels/recipes/recipes.tsx:72-73`, `planner.tsx:67`            | A late plan answer becomes the draft of whatever recipe is chosen now                           | Plan, switch recipe, run: B's id with someone else's steps                                      | Drop answers older than the choice                         |
| FE-D7  | l   | `panels/recipes/recipes.tsx:100`                                | `setKnobs({...knobs})` spreads a stale render                                                   | Two changes in one frame lose one                                                               | Functional update                                          |
| FE-D8  | l   | `lib/locales/cs/recipes.js:55`, `save_dialog.tsx:29`            | `"{n} steps"` with `t()`                                                                        | "1 steps"; wrong Czech form                                                                     | `tn()`                                                     |
| FE-D9  | l   | `panels/log/log_rows.tsx:85-86`                                 | `"{n} error"` with `t()`                                                                        | "3 error"                                                                                       | `tn()`                                                     |
| FE-D10 | l   | `panels/recipes/head.tsx:57,70`                                 | An unknown run state falls back to "done"                                                       | A new state reads as done                                                                       | Fall back to the raw state                                 |
| FE-D11 | l   | `panels/recipes/board_scope.ts:19-24`, `panels/board/chat_model.tsx:62-63` | No live guard; board_scope turns a failed read into `[]`                                | "0 pictures" for a board that could not be read                                                 | Live flag; say the read failed                             |

### Gaps

| Id     | Sev | Where                                                                                                                   | Problem                                                                     | Fix                                              |
| ------ | --- | ----------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------- | ------------------------------------------------ |
| FE-G1  | h   | `panels/recipes/use_recipes.ts:51-60`, `head.tsx:63-66`, `made.tsx:72`, `shared/run_ask.tsx:64,69`                      | Run / run the plan / then… / stop / go on have no busy state                | Busy flag; disable while set                     |
| FE-G2  | m   | `panels/recipes/use_recipes.ts:27-38`                                                                                   | Runs are polled only while one is live; a run an agent starts never appears | Recheck on visible + slow idle poll              |
| FE-G3  | m   | `panels/recipes/use_recipes.ts:23,40`, `start.tsx:82-94`                                                                | The recipes list error is never read; no empty/error state                  | `EmptyState` with `errorText` and retry          |
| FE-G4  | m   | `panels/board/use_board_chat.ts:116-120`, `chat.tsx:94,235-236`                                                         | Apply/discard/clear/ask-first have no busy state                            | Busy flag                                        |
| FE-G5  | m   | `panels/board/chat.tsx:94`                                                                                              | "clear" wipes the chat with no confirm; removing a session confirms         | `RemoveDialog`                                   |
| FE-G6  | m   | `panels/log/sessions_turns.tsx:43,109`                                                                                  | Raw `error.message`; the chat uses `errorText`                              | `errorText`                                      |
| FE-G7  | m   | `stages/catalog/{characters,scenes,item_drawer,backgrounds,assets,setup}.tsx`, `stages/prompts/describe_dialog.tsx:68`  | Banners as English template literals                                        | `t("saved {name}", …)`; fixed 87851511           |
| FE-G8  | m   | `panels/recipes/head.tsx:70`, `stages/prompts/refine_panel.tsx:169`, `refine_parts.tsx:131`, `shared/run_ask.tsx:34-35` | Server failure strings shown untranslated; one case matched by English text | Carry `{code, params}`; map `parked.why` by code |
| FE-G9  | l   | `panels/recipes/step_form.tsx:22,59`, `recipes.tsx:114`                                                                 | Step field labels and `gives` untranslated                                  | `tw()` over a label map                          |
| FE-G10 | l   | `shared/games.tsx:101-102`                                                                                              | The sources title outside `t()`                                             | `t("{game} · sources")`; fixed 87851511          |
| FE-G11 | l   | `stages/assets/assets.tsx:91`, `shared/run_ask.tsx:41-55`                                                               | Polls every 2.5 s with recipes off or the tab hidden                        | Skip when off; pause when hidden                 |
| FE-G12 | l   | `panels/recipes/recipes.tsx:103`                                                                                        | The band plans from scratch for a chosen recipe (unconfirmed intent)        | Pass the recipe's steps                          |
| FE-G13 | l   | `panels/board/chat.tsx:163,258`                                                                                         | The call row's ring is mouse-only                                           | Focus equivalent                                 |

### Inconsistencies and new duplicates

| Id    | Sev | Where                                                                                                        | Problem                                                         | Fix                            |
| ----- | --- | ------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------- | ------------------------------ |
| FE-I1 | m   | `panels/story/dialog.tsx:89,156` vs `quest.tsx:209-210`                                                      | A dialog line is removed at once; a quest step confirms         | `RemoveDialog`; fixed 87851511 |
| FE-I2 | l   | `panels/board/chat.tsx:287,303` vs `panels/recipes/planner.tsx:87-88`, `start.tsx:67,70`                     | Enter sends in the chat, ctrl+Enter in the planner              | One send key                   |
| FE-I3 | l   | `panels/recipes/head.tsx:15`                                                                                 | A local `Choice` tuple shadows the global `Choice` object       | Rename                         |
| FE-I4 | l   | `panels/recipes/start.tsx:35`, `head.tsx:41`, `planner.tsx:52`, `save_dialog.tsx:17`                         | `onOpen`/`onRecipe`, `isAsking`/`busy`/`isBusy` for one concept | One name each                  |
| FE-I5 | l   | `panels/recipes/planner.tsx:28-47`, `start.tsx:75`                                                           | The planner uses `bd-chat-*` classes                            | Shared `agent-*` classes       |
| FE-X1 | m   | `panels/board/chat.tsx:157-180`, `panels/recipes/planner.tsx:24-34`, `panels/log/sessions_turns.tsx:103-112` | Three tool-call row renderers, already disagreeing (FE-G6)      | `shared/agent_log.tsx`         |
| FE-X2 | m   | `panels/recipes/use_recipes.ts:22-38`, `shared/run_ask.tsx:41-55`                                            | Two runs pollers at different rates (cause of FE-G2, FE-G11)    | One `useRecipeRuns`            |
| FE-X3 | l   | `panels/recipes/board_scope.ts:11,30-40` vs `panels/board/making.ts:20-31`                                   | The group-members walk written again                            | Reuse `scopeOf`                |
| FE-X4 | l   | `planner.tsx:21` = `head.tsx:17`; `recipes.tsx:49` ≈ `model.ts:121`; two `Knobs`                             | Small type/helper copies in one folder                          | One each                       |

Unconfirmed: `useTokensToday` drops entries that arrive before the count and never resets at
midnight (`log_state.ts:219-234`); `useLogErrors` tails without `after`; `useSelfClose` never resets
`isLeaving` (no caller declines a close today).

---

## 3. Page UI

### Components and patterns

| Id    | Sev | Where                                                                                                   | Inconsistency                                                                                | Fix                                                                                                  |
| ----- | --- | ------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| UI-C1 | m   | `panels/recipes/planner.tsx:24-49`, `start.tsx:75`                                                      | Hand-copies the chat's call rows and messages (= FE-X1)                                      | Shared part                                                                                          |
| UI-C2 | m   | `panels/recipes/step_form.tsx:65`                                                                       | A `<Chip>` with no action: a focusable button doing nothing (UI-K4)                          | A `span.chip.info` tag                                                                               |
| UI-C3 | m   | `panels/recipes/made.tsx:41-42` vs `:71`                                                                | "open assets →" as `.rl-open` and as `.btn.text.small`                                       | `.btn.text.small`                                                                                    |
| UI-C4 | l   | `panels/story/flow_parts.tsx:99`, `map_parts.tsx:134`                                                   | `.story-pop` is a hand-anchored popover not listed in catalog §7                             | List it; fixed 87851511                                                                              |
| UI-C5 | l   | `stages/generate/run_view.tsx:49,69`                                                                    | `.empty-line` instead of `EmptyState inline`                                                 | `EmptyState`; fixed 87851511                                                                         |
| UI-C6 | l   | `panels/recipes/start.tsx:66`, `planner.tsx:86`, `panels/board/chat.tsx:285`                            | Compose boxes borrow `cat-notes` / `notes-box`                                               | One class                                                                                            |
| UI-P1 | m   | `panels/recipes/head.tsx:63-66`                                                                         | Main actions in `PageHead aside` (meant for a word); patterns put tools on line two          | Design first                                                                                         |
| UI-P2 | m   | `style.css:2985` vs `:4611-4613`                                                                        | The planner band "is the chat pinned" but 380 vs 440 px, other ground, no head, other height | Design first                                                                                         |
| UI-P3 | m   | `panels/log/sessions.tsx:155`, `panels/features_section.tsx:104`, `panels/model_prompts_section.tsx:62` | Read errors as grey hints                                                                    | `.note-error role="alert"`; fixed 87851511 (features, model prompts; sessions left to the log batch) |
| UI-P4 | m   | `shared/confirm.tsx:49`                                                                                 | The yes is always red, also for resets                                                       | A `danger` prop; fixed 87851511                                                                      |
| UI-P5 | l   | `style.css:1089`                                                                                        | `.confirm-dialog` 400 px; not in the size list                                               | Drop it, or list it; fixed f937158e                                                                  |
| UI-P6 | l   | `style.css:2971`, `:4382`                                                                               | `PageHead` re-padded per place                                                               | `PageHead` owns it; fixed f937158e (rc-place and bd-place agree; PageHead itself pads nothing yet)   |
| UI-P7 | l   | `shared/run_ask.tsx:22`, `style.css:2983`                                                               | The shared `WaitBand` carries the recipes class `rc-parked`                                  | `.wait-band`, margin per place; fixed f937158e (CSS; run_ask.tsx still to emit .wait-band)           |
| UI-P8 | l   | `docs/design/components.md:158,517`, `panels/board/chat.tsx:2,48`                                       | Docs say the chat is at the left, opened from the head, pinned beside                        | Update                                                                                               |
| UI-P9 | l   | `panels/board/board_parts.tsx:61`                                                                       | "What is the game about?" capitalised                                                        | Lowercase; fixed 87851511                                                                            |

### CSS and tokens

| Id     | Sev | Where                          | Inconsistency                                                            | Fix                                    |
| ------ | --- | ------------------------------ | ------------------------------------------------------------------------ | -------------------------------------- |
| UI-S1  | h   | `style.css:1150,3279,3289`     | `--radius-row`, `--radius-pill` used, never declared: square corners     | Declare or use values; fixed f937158e  |
| UI-S2  | h   | `build.css:1241`               | `.lightbox` z-index 20 (drawer rung), under the rail (24) and scrim (25) | 30, as `.lbx-scrim`; fixed f937158e    |
| UI-S3  | m   | `style.css:4613-4614`          | The pinned band animates `height`; layout.md: nothing animates layout    | Design first                           |
| UI-S4  | m   | `build.css:1255-1275`          | A second toast block, scoped under `.build-scope`, never applies         | Delete; fixed f937158e                 |
| UI-S5  | m   | `build.css:264,871`            | `--ok-mark` dark-only                                                    | `--accent-ok`; fixed f937158e          |
| UI-S6  | m   | `style.css:3311-3315`          | `--id-0…5` no dusk values                                                | Add, regenerate tokens; fixed f937158e |
| UI-S7  | l   | `style.css:60-96`              | `--rail-scrim` no light value                                            | Add; fixed f937158e                    |
| UI-S8  | m   | `style.css:843,1846,1905,3426` | Chevrons turn at .12s, .15s, .2s ease and not at all                     | .12s; fixed f937158e                   |
| UI-S9  | l   | `style.css:1307`               | `.card-label` upper-case at 12 px; typography says 10.5-11               | 11 px; fixed f937158e                  |
| UI-S10 | l   | `style.css:4663-4664`          | `.bd-make-pictures` rendered by nothing                                  | Delete; fixed f937158e                 |
| UI-S11 | l   | `style.css:3001,3003`          | Recipes overrides the list gap and pulls chips up                        | Drop; fixed f937158e                   |

### Words

| Id     | Sev | Where                                                                                                                                                           | Inconsistency                                                | Fix                                                                          |
| ------ | --- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------ | ---------------------------------------------------------------------------- |
| UI-W1  | h   | `shared/prunesheet.tsx:79,82`                                                                                                                                   | Buttons and hint raw English                                 | `t()` + Czech; fixed 87851511                                                |
| UI-W2  | m   | `stages/build/edit/panel_anchors.tsx:50`, `stages/build/build.tsx:185`                                                                                          | `select ${name}`, `"remove"` raw                             | `t()`; fixed 87851511                                                        |
| UI-W3  | m   | `stages/build/edit/layer_menu.tsx:41`, `mark_menu.tsx:90`, `shared/lightbox.tsx:42`, `stages/build/stage_keys.ts:70`                                            | "delete" where voice says "remove"                           | "remove"; fixed 87851511                                                     |
| UI-W4  | m   | `shared/selection_bar.tsx:22`, `stages/build/pick_parts.tsx:120`, `panels/board/chat.tsx:324`, `stages/build/edit/hud.tsx:45`, `panels/level/editor_keys.ts:26` | "clear selection", "clear", "none", "deselect"               | One word, in voice.md; fixed 87851511 (deselect; the board chat's none left) |
| UI-W5  | m   | `panels/recipes/start.tsx:71`, `planner.tsx:89`                                                                                                                 | "plan it" and "send" for one action                          | One verb                                                                     |
| UI-W6  | m   | `panels/board/chat.tsx:96`                                                                                                                                      | "pin the chat beside the board"; it pins under               | "under"                                                                      |
| UI-W7  | m   | `shared/bulk_bar.tsx:96` and 6 more                                                                                                                             | `IconArrowRight` at three sizes; 24 labels write "→"         | "→" in the string; fixed 87851511                                            |
| UI-W8  | l   | `panels/log/trail.tsx:62-63`, `sessions.tsx:159`, `usage.tsx:130`                                                                                               | Empty titles end in a period; filter misses aren't `NoMatch` | Drop; `NoMatch`                                                              |
| UI-W9  | l   | = FE-D8, FE-D9                                                                                                                                                  |                                                              |                                                                              |
| UI-W10 | l   | `panels/recipes/head.tsx:57,60,67`                                                                                                                              | "recipe" next to "the run"; "a new run…" opens nothing       | "run", "a new run"                                                           |

### Keyboard and a11y

| Id    | Sev | Where                                            | Inconsistency                                               | Fix                                    |
| ----- | --- | ------------------------------------------------ | ----------------------------------------------------------- | -------------------------------------- |
| UI-K1 | m   | = FE-I2                                          | Enter vs ctrl+Enter                                         | One key                                |
| UI-K2 | m   | `ui/drawer.tsx:186-189` vs `ui/dialog.tsx:42-46` | Drawer takes focus, never gives it back                     | Restore as Dialog does; fixed 87851511 |
| UI-K3 | l   | `panels/board/chat.tsx:70,285`                   | Opening the chat leaves focus on the canvas                 | Focus the compose box                  |
| UI-K4 | l   | = UI-C2                                          | A dead tab stop                                             |                                        |
| UI-K5 | l   | `panels/log/log.tsx:98`                          | Title "collapse to one line", aria-label "collapse the log" | One string                             |

---

## 4. Order

BE and page are fixed in separate batches; a BE change a page control needs lands first.

1. BE run lifecycle: D1, D8, G6, G1.
2. BE steps: D2, D3, D4, D13, X1, X2.
3. BE plan validation: D5, D10, D11, G2, G3, I6.
4. BE chat and refine: D6, D7, D12.
5. BE consistency: I1, D9, G7, G5, I7, I4/I2. G4, I3, I5, I8, G8 go to next-steps unless picked.
6. Page: D1, G1, G4, D5.
7. Page, recipes: D4, D6, D7, D10, G2, G11, X2, G3, G9, G12, I3, I4, X3, X4.
8. Page, log and chat: D2, D3, D11, G6, G13, X1 + UI-C1 + UI-C6, UI-P8.
9. Page words: G7, G8 (parked code map), G10, D8, D9, UI-W1-W6, W8, W10, P9, K5.
10. UI CSS/tokens: S1, S2, S4-S11, P3-P7, C2-C5, W7.
11. UI keyboard: K1, K2, K3, FE-I1, FE-G5.
12. Design first: UI-P1, UI-P2, UI-S3 and the BE-D1 resume control.
