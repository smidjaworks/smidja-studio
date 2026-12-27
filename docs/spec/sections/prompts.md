# Prompts

## Purpose
From an anchor (or an idea, a picture, or nothing but your own words) the LLM writes a batch of
variation prompts the person edits and culls before saving; the batch is what generate renders.
Prompts worth keeping go to the game's library. The step follows the chosen pipeline's
kind: an image pipeline is written for in words; a video pipeline that starts from a picture is
written for from pictures; a video pipeline without one takes words written for a clip.

## What the person sees
- **The list is the page** (prompts canvas 2026-10-31, https://claude.ai/artifact/LQfcioUxgCRoUssK87KNPA,
  P1B2): the writer is one line over the list and the batch a table under it.
- **Writer** (`.writer`): one line of the idea field (*write about …*, with *from an image* inside
  it; for music, the song or the lyrics), the target model (a forge, below: `qwen` for image,
  `h3` for video, `music` for audio, until another is picked; it wins over the settings' default
  however late that arrives; a forge of kind `song` asks for a song's mode), how many, and the write button, a `SplitButton`
  that says what it does: *add 8*, *refill 2 culled*, *replace all 8* (red; the only one that
  throws work away, so it alone of the ways of writing leaves a 30-second undo), or *write 8* for a first batch. Its caret
  switches the way (each with a line on what it does) and never writes. The rules and axes
  (comma-separated) fold under it in a `FoldSection` whose line says their values, *none* when
  empty, remembered open or shut (`prompts.folds`). A picture the batch was made from, or *made
  from your prompt*, is said under the line with *ask again* and *undo insert*. *Describe an image*
  does not hold the window: closed while the pipeline describes, it goes on, the jobs page holds it
  (*describe · <picture>*; *see what it saw…*) and a toast says when it is ready. It takes its turn
  on the render line (`generate.md`): asked while renders wait, the dialog's footer says its place
  (*number 2 in line…*) and the jobs page lists it waiting on the line with *take it off*; its lines go into the step as
  it is then, the prompts step shown now (not only the one that opened it: left for the jobs page and
  come back to, it is another), and only while one is shown (else *from an image* opens the answer again). It is the step's
  one filled button (D7). A row can be rewritten on its own, steered by a quick nudge (shorter,
  different pose, more detail, change the element) or a nudge typed in free words. The rewrite panel
  has two modes: *new variation* (the writer writes a fresh one, seeing the others) and *edit this
  one* (`shared/prompt_chat.tsx`): say what to change, see the prompt with only that changed as a word
  diff, keep asking, then *use this*; the row keeps the old text for *keep old*.
- **The table** (`.ptable`, a `tbody.prow` per prompt, `prompts/batch_row.tsx`): a `Check` to select it, its
  number, label, the text on one line, its takes (up to three 28px thumbs, a button to assets),
  its state and its actions. The state is one of *culled*, *kept* (a render with its text was kept
  in assets), *rendered*, *edited* (since its render), *new* / *rewritten*, *yours*, *saved* (from
  saved prompts). The actions are icon buttons shown on the hovered row and the keyboard's row:
  render ×N, refine, rewrite, *write variations of this one* (yours and saved ones), copy, *add to
  saved prompts*, keep (one toggle, *keep this prompt*, pressed while kept; pressing it culls the
  row), remove (unasked: a toast says *removed <label>* with a 30-second *undo* of its own, which puts
  that row back at its place and leaves every change made since; several removed come back in any
  order, `useRowRemoval`; the toasts go when the step is left). What must show stays under the text: *keep old* after a
  rewrite, *refined · N rounds*, a clip prompt's picture, a song's sections. The rewrite box and a
  refine loop open in a full-width row under it.
- **Head**: the count, *N rendered · N kept · saved as you edit* (and yours, culled), a filter
  (label or text), *+ my own*, *saved prompts* (the drawer) and ⋯ (*add all* / *add kept to saved
  prompts*, *download prompts.json*).
- **Selecting** rows brings the assets' kind of selection bar, docked over the key hints: *render ×N*,
  *add to saved prompts*, *copy to tab*, and *remove N…* (asked first with `RemoveDialog`). The
  head's box selects every row shown; Esc clears.
- **Editing in place**: a click on the text, or Enter on the keyboard's row, opens label, text (a
  song's caption and lyrics), tags, its axes and *an earlier version · keep old* under the row.
  Enter keeps it (Shift Enter a new line), Esc leaves it as it was.
- **Keys** (`prompts` scope, settings › keys): ↑ ↓ move the row, x selects it, Enter edits it, r
  renders it, d deletes it (with the same undo) and moves on to the next, Esc clears the selection, then the row.
- **Saved as you edit**: a moment after a change the kept rows go to `POST /prompts/edit`, which
  writes the prompts.json of the tab it was edited in (the edit names it, so leaving for another tab
  at once loses nothing); leaving the page or the game sends what still waits as well, unless the
  writer is writing, and each edit waits for the one before it; *apply edits* and *save prompts* went. Rows write `label`, `prompt`,
  `axes`, `yours`, `refine`, `source`, `from_library`; tags belong to the library, not the batch.
  Rows added before the step's first read answers (the list opens empty) go after what it reads,
  numbered on, and are saved as any change is; the read never replaces them.
- **Your own prompts** (`prompts/own_prompts.tsx`, canvas O1B2): *+ my own* opens a dialog of one field. What
  it makes is read from it, with no switch: braces are a matrix, a pasted numbered or bulleted list,
  blank-line blocks or one a line split into one prompt each (said under the field), anything else
  is one prompt. Under the field the prompts it adds, each with its label and a box to leave it
  out; one already in the batch or repeated above is left out and says so. A typed label goes in
  front; tags (the tag editor) go on every one; *also add them to the game's saved prompts* keeps
  them there too. Beside it the *ways to write several* card (hideable, `prompts.own.helper`) with
  *try* on `{red|blue} slime`, `{fire|ice} {fox|wolf}`, `{big|} slime`, a numbered list, and how
  `\{ \| \}` are written. Ctrl Enter adds from the field; the button says *add N prompts*, and the foot's
  left says *added as they are, no model involved* (a tool, no key hints; dialogs, one set, 2026-12-19).
  Closed before they are added, the text, the label, the tags and the ticks stay for the next time
  (`ownDrafts`).
- **Prompt matrix** (canvas G3, `expand` / `matrixRows` in `prompts/own_prompts_model.ts`): a choice in braces,
  `{fire|ice|storm} {fox|wolf}`, is every combination, the first choice changing slowest. Each row
  is labelled with the words it took (`fire · fox`, `<label> · fire · fox` when a label is typed)
  and keeps them as its `axes`. A brace with one word, or never closed, is said as written; `\{`,
  `\}` and `\|` are the characters. More than `MATRIX_ASK` (64) waits for a tick (*yes, all N*);
  more than `MATRIX_MAX` (512) is refused.
- **From an image** (`prompts/describe_dialog.tsx`): pick a picture (the shared picker, `pickers.md`) and what to look for (labelled lines or
  free text, short / normal / long, temperature); the answer comes back as lines to tick and insert
  into the anchor or the rules (a tool with no step line in its head; dialogs, one set, 2026-12-19).
  Closed at any time it stays as it was left, the answer and its ticks too, and *insert* forgets it:
  one session for *from an image*, one for each picture asked *again*. It only reads; the stage owns the batch. Uses the describe pipeline,
  in its turn on the render line, as do the refine loop's describe and clip prompts' describe of a
  picture with no prompt.
- **Clip prompts** (`clip_sources.tsx`): choose renders (`SourcesPicker`, `pickers.md`); each becomes one clip prompt written from
  the prompt that made it, keeping the render as the row's `source` so generate starts the clip from it.
  The pictures may also come from the library or disk: the picker's tabs (several files at once, kept
  in the order given), a drop on the panel, or a paste. They are kept in the project (`POST
  /generate/sources/keep`, `shared/kept_sources.tsx`) and sent by their `ref:` id with their names
  (`labels`); having no prompt, such a picture's clip is written from the base typed for it, else from
  what the describe pipeline reads off it. The row's `source` keeps the `ref:` id and its `label`
  ("from fox-run.png"); a row's "change picture" offers the same three places.
- **Saved prompts drawer** (*saved prompts* in the head; `prompts/prompt_library.tsx`, `shared/prompt_panes.tsx`): the game's saved prompts and styles
  (two `Tabs`, *prompts* and *styles*, each with its count), to search and put into this batch. It is the shared `Drawer`, floating over the step on a
  light scrim; Escape closes it. Each saved prompt is a `PromptRow` card: the newest image kept in
  the library with the same text (the search's `render`; an empty square without one), the text,
  tags, and a meta line with its actions. Applying a style adds its line after a prompt as one
  more clause (`withStyle`). Variations are nested under the prompt they came from.
- **Refine panel** (`prompts/refine_panel.tsx`): say what you want, then go round (render, describe,
  improve) until the render matches, in auto-run up to `MAX_AUTO = 5` rounds. A tool, 1120 wide
  (approved 2026-12-19, D23; `TwoPane`): the left is what you look at. Before round 1 it shows *the
  prompt on the row*, *a round* (its three steps, each with what it does) and a slot where round 1
  will show (`refine_left.tsx`); once a round ran, the rounds head the left (each with how many
  lines differ, and what is still off) and the round shown scrolls under them. The 320 column is
  what you want, in the order it is decided (`refine_want.tsx`): the target or a picture to match,
  the lines to keep, images per round, seed, describe pipeline, and *rounds to run unasked* (a
  `SelectBox`) with *auto-run N rounds* beside its number. The foot (`DialogFoot`) says *nothing on
  the row changes until you use a prompt* (or what is missing to start), then *close*, *use round N*
  (tonal) and the filled *start round 1* / *run round N+1*; while a round runs, *stop*. It only
  proposes; "use ... prompt" changes the row and the stage keeps the old one for "keep old". A row
  can compare its rounds in a table and match a reference picture.
- **Export**: download `prompts.json` for forge-prompts and comfy-batch.
- **Forges** (TODO 2026-11-20, item 1): a target model is a *forge*, prompt-forge's formatting rules
  for one model, one Markdown file (TOML front matter between `+++` lines: `id`, `name`,
  `description`, `kind` = image, video or song; then the rules; tools/prompt-forge/README.md#forges).
  `qwen`, `h3` and `music` are built in. Settings › LLM › *forges* lists them all under *writes
  prompts for* (`ListRows`, an *imported* mark on the person's own, *remove…* on those only) and
  *import forge…* takes a `.md` file: the server reads it (`POST /forges/check`) and a `rows` dialog shows
  its id, name, kind and rules read-only, then *add forge* keeps it (`POST /forges/import`) or
  *cancel* does not. A file that is no forge says why in a toast, in prompt-forge's own code
  (`forge.no_front_matter`, `forge.missing_field`, `forge.unknown_kind`, `forge.too_large`,
  `forge.duplicate`, ...). A skill's SKILL.md is not a forge: skills are written for an agent with
  tools, and their words are not taken as the writer's rules. The writer's target and the setting
  offer the server's list (`GET /forges.json`, `lib/target_models.ts`), never a list of their own.
  Removing a forge the setting names puts the setting back to `qwen`; a built-in one is refused
  (`forge.builtin`).
- **Copy to tab ▾** (canvas 2026-10-24, D), in the selection bar: the selected prompts go after another
  generate tab's own (`POST /generate/tabs/{id}/prompts`), each row's second line saying what that
  tab's pipeline wants of them (a start picture, lyrics); or *a new tab with these prompts…*, which
  opens on its pipeline step. They stay in this tab too.
- The prompts **place** in the rail (`panels/prompts_place.tsx`) shows the library on its own, as a
  full-width page: the saved prompts as a list beside the one picked (`panels/prompts_browser.tsx`),
  with its text (edit in place), tags, versions with the diff and restore (an edit keeps the earlier
  text; a `chooser` in two panes, the diff left, the versions right), and its variations; *make this a
  variation of…* is a `chooser` too, the search and the saved prompts as rows left, the prompt filed right. While the text is edited, *ask the writer* sits under the box (the same
  thread as a row's *edit this one*); *put in the text box* fills it, and save makes a version. Searches can be saved by name. Styles keep a
  narrow column. It is one list, the open game's (*saved in <game>*); *copy from another game…*
  (`shared/copy_from_game.tsx`) picks a game, ticks its prompts and saves them here (the toast says how many were copied and how many were already here): a picker in two panes (the one set's D16, approved 2026-12-19; `TwoPane`, 880 for prompts, 1120 for pictures): the game it copies from on its own line (*1 of 2 other games*), then the search, how many there are and *tick all* (S M L for pictures), then a ticked list of prompts or the pickers' grid; the right column shows the one pointed at in full and what is chosen so far (a picture clicked there is left out). With no other game the button is off and says *no other game yet* (`CopyFromGameButton`).
- Removing a saved prompt, a style, a saved search (its ×) or a describe preset is asked first with
  the shared `RemoveDialog` (canvas 2026-10-24, 1A). A
  describe question is saved as a preset by naming it in place (no browser prompt): one of your own
  corrected and saved under the name it has is saved over (`savedOver`), another name makes a new one.

- **Songs** (`music` target, MiniMax Music 3; `prompts/prompt_song.tsx`): *what the writer is given*
  (an idea / my lyrics / instrumental, sent as `song`). A prompt is a song's caption, and its
  `lyrics` travel beside it (prompts.json, the library, every render of it). Its row shows the
  caption on one line, then the sections as chips and how many lines are sung; editing opens
  caption | lyrics tabs, with a strip that puts a `[section]` tag on its own line at the cursor.

## State
- **Imported forges** are `<id>.md` in `forges/` in the workbench home, for every game
  (`forges.py`'s `ForgeStore`, read afresh on every list, so the setting's choices and the writer
  agree at once). A file there that no longer reads, or whose id another has, is skipped and logged.
  An imported forge has no model prompt: settings › model prompts edits only the built-in ones'
  `forge.*`, and an imported one's own rules are sent; to change them, remove it and import the
  changed file. The reply's JSON shape is prompt-forge's own, put after the forge's rules, so a
  forge changes how a prompt is written and never what comes back.
- The batch is the active generate tab's ([generate](generate.md), Tabs): the first tab's is
  `prompts.json` in the project's `.asset-workbench/`, another's `tabs/<id>/prompts.json`
  (`features/make/prompts_stage.py`), including the picture it was made from. Every edit writes it
  (`PromptsStage.keep`); `POST /prompts/save` (the board's make, a new tab with prompts) also records a
  `prompts` activity event, which the step no longer does. A refine loop belongs to its tab's prompt (`tab` on the session) and runs as that tab's.
- **While the writer works** the list stays on screen, with the live job under it where added
  prompts land. A write belongs to the tab it was started in (`tab` on the job, `useJob(stage,
  {tab})`): another tab's prompts step neither shows it nor waits on it. A row's *render ×N* waits
  only on its own render; the other rows can be sent while it runs, and the line queues them.
- **Refine loops run on the server** as a built-in recipe (`features/refine/refine_runner.py`'s
  `refine_recipe`: start, a loop step of render · describe · improve until the writer has nothing
  new, settle) on the game's recipes line (`recipes/`), so a loop takes its turn there with any
  other run; the work of each step is `features/refine/refine_steps.py`. The session in
  `refine.json` stays what the page reads (its `run` names the recipe run). A loop's run is the
  session's to resume: a restart ends it, and never holds the recipes line.
  they survive reload and project switch; a round a stopped server cut off reopens as `interrupted`,
  to resume (without rendering again) or discard. A failed round keeps `failure`: the step, and
  why as an Error object (a refusal's own code and params, else `refine.step_failed`), which
  the page says through `errorText`. A picture dropped to match is kept in `references/` as the
  round is asked (`/refine/run`) and named by its copy from then on. State is `refine.json`. The page polls
  `GET /refine` (`state/refine.tsx`) and every step's job shows on the jobs page.
- **Library** is in the game's own `catalog.sqlite3` (`saved_prompts`, `prompt_tags`, `prompt_styles`,
  `saved_searches`, `parent_id`, versions), outside the catalog dump. A prompt is unique by its text
  with case and spacing folded. Search is `catalog/prompt_query.py`: words must all appear in the
  prompt, label, project or a tag; `tag:`, `project:`, `label:`, `-tag:`, `-project:`, quoted phrases,
  and `is:root`, `is:variation`, `has:variations`. A prompt inserted into a batch from the library
  is remembered (`from_library`) so variations written from it are filed under it; deleting a parent
  turns its variations into roots. The data model is in `docs/spec/catalog.md`.
- **What was made from a saved prompt** (`prompt_outputs`; no page shows it
  yet): every render made from a library prompt is paired with it as the render ends, and so is
  the library entry a paired render is kept as. A batch row with `from_library` (put in from the
  library, or written as a variation of it, even rewritten since) is paired with that prompt; a
  row whose words are a saved prompt's, case and spacing aside, with that one; a row of free
  words with none. The pairing keeps the words the row had (`text`), whether they were the
  prompt's own (`exact`), how it is known (`link`: `library` or `text`) and what made it
  (`source`: render, more, edit, variant, kept). *More like this* is paired as the render it is
  more of; an edit, a variant or make moves only by its words. Removing the prompt removes its
  pairings and leaves the renders; deleting a render or removing a library entry for good removes
  its own. Renders made before `prompt_outputs` are not paired: they name no saved prompt.

## Routes
`features/make/routes/`: `prompts.py` (`prompts.json`, generate, refine, chat-edit, from-sources, motion (one clip prompt, not
added to the batch), edit, export, save),
`forges.py` (`GET /forges.json`, `POST /forges/check` (nothing kept), `POST /forges/import`,
`DELETE /forges/{id}`), `prompt_library.py` (library, facets, add, tag, parent, edit, versions, restore, styles, searches,
remove, collections; `GET /prompt-library/outputs?id=` what was made from a prompt, newest first,
and `GET /prompt-library/prompts-of?kind=render|library&id=` the prompts a render of the open
project or a library entry was made from, for agents and a later page), `describe.py`; `features/core/routes/games.py` (another game's prompts, and
`POST /prompt-library/copy`, copy from another game). `features/refine/routes/refine.py`: the
refine loops (`/refine`, run, stop, resume, discard, improve-again).

## Code map
- `static/stages/prompts/`, entry `prompts.tsx` (`PromptsStage`): its state is put together in
  `use_stage.ts` from `use_batch.ts` (the rows, read and saved as edited), `use_writer.ts` (the
  writer's line and runs, rewrite, undo), `use_clips.ts` (pictures for clip prompts),
  `use_saved.ts`, `use_refine_rows.ts`, `use_table.ts` (filter, selection, the `prompts` keys);
  how rows change is `rows_model.ts`, the words and sums `prompts_model.ts`; drawn by `writer.tsx`,
  `table.tsx` and `dialogs.tsx`. Beside it: `batch_row.tsx` (`BatchRow`, one prompt of the batch),
  `prompt_copy.tsx` (`CopyToTab`), `own_prompts.tsx` (with `own_prompts_model.ts`),
  `describe_dialog.tsx` (with `describe_parts.tsx`), `prompt_library.tsx`, `prompt_song.tsx`,
  `refine_panel.tsx` (with `refine_model.ts`, `refine_parts.tsx`, `refine_round.tsx`,
  `refine_want.tsx`, `refine_left.tsx`); `static/stages/clip_sources.tsx` (shared with generate); `static/shared/{prompt_panes,prompt_chat,prompt_row,prompt_parts,prompt_item_dialogs}.tsx`; `static/state/refine.tsx`,
  `static/state/prompt_offer.ts`; `static/panels/{prompts_place,prompts_browser}.tsx`
- Forges: `forges.py` (base: the store, `loaded()` for the target-model setting and the stage),
  `features/make/routes/forges.py`, `uploads.FORGE_FILES` (a `.md` checked by prompt-forge's
  reader, ADR 0002); the page's `lib/target_models.ts` and `panels/settings/forges.tsx`.
- `features/make/prompts_stage.py` (drives `tools/prompt-forge`), `services/{prompt_library,describe_service,
  llm_service}.py`, `features/make/{refine_service,prompt_chat,motion_service}.py`, `catalog/db/prompts.py`,
  `catalog/repository/prompts.py`; what was made from a prompt: `prompt_outputs.py` (recorded from
  `features/make/render_jobs.py`, forgotten by `GenerateStage.delete`), `catalog/repository/prompt_outputs.py`
- `features/refine/`: `refine_runner.py` (`RefineLoops`, the loops on the server),
  `refine_steps.py` (`RefineSteps`, the render, describe and improve a round calls),
  `routes/refine.py`
- **Rows handed to the step** (`state/prompt_offer.ts`, `stages/prompts/use_offer.ts`): the
  assets' *more like this* (one row per asset; assets.md) and a variant's *open in generate →* (assets.md, *Edit…, rewrite its prompt: a variant*) leave
  rows for the step: `{label, prompt, lyrics?}` and, when the tab's pipeline takes a picture, the picture
  as the row's `source` (`{render_id, prompt, label?}`, the *from a picture* chip with *change
  picture*, as a clip prompt's). The step takes it once its list is read, or at once when it is
  already shown, adds it after the rows there as one of the person's own, marked new, and says so
  in a toast; a row with a picture's has **render it**, which renders that row. A row from the
  assets carries `origin` (page-only, not sent): it shows *from assets* (`.newtag`) and where it
  came from (`seed 0 · made by flux · text to image`) under its words, and its toast names the
  row and the tab, *seed 0's prompt is row 01, in a new tab on flux, the pipeline that made it.
  Change it, then render.*, with **render it** (several: rows NN to MM, no button)
  (`POST /renders`, `prompts`). `POST /prompts/variant` drafts a variant's prompt for the
  dialog and touches no batch.
- What the writer is told (`docs/spec/model-prompts.md`): `model_prompts/forge/` (prompt-forge's
  method, axes and model rules, passed as its `parts=`), `song/` (`song.rules`, a variant per song
  mode), `chat/` (chat edit), `motion/` (a clip from a picture), `variant/` (a variant's prompt
  from the one that made a picture), `refine/` (the improve step),
  `describe/` (the built-in presets' default questions, still editable through
  `describe_presets.json`, and the labelled-lines contract).
- Prompt-writing skills: `minimax-h3-prompt`, `minimax-music3-prompt`, `qwen-image-prompt`,
  `sprite-prompt-variations`. prompt-forge's `music` target (`resources/music.md`) is the last's contract.
- Tests: `tests/e2e/make/test_prompts_table.py`, `tests/e2e/make/test_prompt_matrix.py`, `tests/make/` (`test_prompt_chat.py`, `test_prompt_outputs.py`), `tests/refine/`, `tests/llm/`, `tests/catalog/test_prompt_query.py`,
  `tests/e2e/make/test_prompts_follow_pipeline.py`, `tests/e2e/make/test_prompt_chat.py`,
  `tests/e2e/make/test_song_prompts.py`, `tests/make/test_music_pipeline.py`; forges:
  `tests/make/test_forges.py`, `tests/core/test_forges_stay_out_of_tool_turns.py`,
  `tests/e2e/make/test_forges_settings.py`.

## Decisions and open
- 2026-11-20: forges are prompt-forge's own format only (TOML front matter, then the rules), never
  a skill's SKILL.md: a skill is written for an agent with tools, a surface for injected words. An
  imported forge's text reaches a model only through prompt-forge's system prompt (the writer),
  never a turn that offers tools (the board's chat, the recipes planner);
  `tests/core/test_forges_stay_out_of_tool_turns.py` holds it in the code and over HTTP. Imported
  forges are read-only in settings › model prompts (workbench-prompts' registry is the files'
  ids, fixed when it loads).
- 2026-11-16: what was made from a saved prompt is a table of the game's catalog
  (`prompt_outputs`), not a field on the render: a render outlives its batch row, and a library
  entry outlives its render. Recorded on the server as a render ends, from the row's
  `from_library` or the row's words, so every way a render is asked (generate, a row's render, a
  refine round, a recipe, the board's make) pairs alike. A pairing is not history: it goes with
  the prompt, the render or the entry removed for good. Open: a page that shows it (the prompts
  place's detail, the viewer's *made from*).
- 2026-11-15: removing a saved prompt in the prompts place says what the remove does: its earlier
  versions go with it, and its variations stay as prompts of their own (`RemovePrompt` in
  `panels/prompts_browser.tsx`, counted from what the detail already shows).
- 2026-10-31, prompts canvas (https://claude.ai/artifact/LQfcioUxgCRoUssK87KNPA), P1B2 and O1B2 built,
  in the app's own parts rather than the boards' drawing: the head is a stage head, the table's head
  `.game-table`'s; the selection bar docks over the key hints as the assets' does and ends in *remove
  N…* asked first (the board drew it under the head with a bare *delete*); the row's *rewrite* and
  *write variations of this one* stay as icon buttons beside the drawn six; the edit opens under the
  row rather than over its cells, so the text stays readable. The step's activity event went with
  *save prompts*. Board G (saved prompts under the game page) is not picked.
- 2026-10-30, generate + compose ideas canvas (https://claude.ai/artifact/RDb7iQSugTfJyhZZPWK6D7), G3 built. Left out from the board:
  naming the axes (`element: fire`) and the gallery's *by prompt* grouping by one axis; a row
  keeps the words, not what they are.
- 2026-10-24, project = game (https://claude.ai/artifact/3bsctbMVcF6YnRjPmXVsRh), S3: the library is the game's, in its own
  `catalog.sqlite3`; the *global / project* scope and "save this project's prompts" went, and
  *copy from another game…* replaced them.
- Library canvas: 1C, 2A, 3B, 4C picked. Steps 1 (SQLite + query search), 2 (variations) and 3
  (versions) are on main; **4C** (a renders link on each prompt) is still to plan.
- Prompts place redesign (canvas 2026-10-22): B (list and detail) picked and built. Left out until
  asked for: send to project and the renders count (4C), which need new routes.
- Prompts follow the pipeline kind (video canvas); built with refine-on-server in ada1c6b; 1B open.
- Describe-from-image is built but untested on a real ComfyUI.
- Music prompts (canvas 2026-10-23): B3 built. The drawn per-song length estimate is left out
  (only the model knows a song's length); the row says how many lines are sung instead.
  Refine does not apply to songs (nothing describes a track).
- Refine loop: render, describe, improve; image target `qwen`, video target `h3`.
- Edit with the writer (canvas 2026-10-23): C (the rewrite panel's *edit this one*) and library A
  (under the text box) picked and built; inline-under-the-row (A) not picked, drawers dropped because
  the thread must sit on its prompt. The thread is the page's and goes with every ask
  (`POST /prompts/chat-edit`, at most 12 earlier changes); closing the panel forgets it.
- 2026-10-23, UI unify 3 (https://claude.ai/artifact/4MNit1AZ4G2fgZgtBE8KQN): saved prompts are cards with their last kept image (5B; two
  lines with hover actions A and one dense line C not picked) in the drawer, the prompts place and its
  project list. The image is found by text (case and spacing aside) among library entries, so a render
  never kept to the library, or kept under a changed text, shows no thumbnail. The prompts place's head is
  a `PageHead`, its detail pane's too.
- 2026-10-23, TODO canvas (https://claude.ai/artifact/HgppAxDjc6D1BtUgLLUATV), 4A: a saved prompt is removed from the last line of
  its ⋯ menu (in the library pane and the prompts place), asked first; the separate bin is gone.
- 2026-10-26, UI consistency canvas (https://claude.ai/artifact/CuWEhZbkfKfDPbBHTzbjJc), board 3
  (I2, S2, N2, L2): the library's empty and no-match lines are shared: *nothing saved yet* (bookmark
  icon), *no saved prompt matches “…”* with *clear the search*, *no styles yet*, *no variations*;
  the file-under dialog's list says the same, and versions wait with *reading the versions…*.
- 2026-10-31, words: the drawer on the step is *saved prompts* (it was *prompt library*), matching
  the rail's prompts place; a prompt goes there with *add to saved prompts* (row bookmark) or *add all*
  / *add kept to saved prompts* (foot), never *save to library*.
