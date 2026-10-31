# Prompts

## Purpose
From an anchor (or an idea, a picture, or nothing but your own words) the LLM writes a batch of
variation prompts the person edits and culls before saving; the batch is what generate renders.
Prompts worth keeping go to the game's library. The step follows the chosen pipeline's
kind: an image pipeline is written for in words; a video pipeline that starts from a picture is
written for from pictures; a video pipeline without one takes words written for a clip.

## What the person sees
- **Writer**: anchor, count, target model (`qwen` for image, `h3` for video, `music` for audio,
  until another is picked), optional axes (comma-separated) and rules, and what generate does with a batch that
  exists: *add to batch*, *refill culled*, *replace all* (the only one that throws work away, so it
  alone leaves a 30-second undo). A row can be rewritten on its own, steered by a quick nudge (shorter,
  different pose, more detail, change the element) or a nudge typed in free words. The rewrite panel
  has two modes: *new variation* (the writer writes a fresh one, seeing the others) and *edit this
  one* (`shared/prompt_chat.js`): say what to change, see the prompt with only that changed as a word
  diff, keep asking, then *use this*; the row keeps the old text for *keep old*.
- **Rows**: label, prompt text (edit in place), copy, *add to saved prompts* (the bookmark; *add all* / *add kept to saved prompts* in the foot), rewrite, refine, keep /
  cull, remove. A row shows `yours` (written by hand), `from saved prompts` (variations written from it are
  filed under it), and `refined · N rounds`. Rows write through `prompts.json` (`label`, `prompt`,
  `axes`, `yours`, `refine`, `source`, `from_library`); tags belong to the library, not the batch.
- **Your own prompts** (`own_prompts.js`): a composer at the end of the list, or a pasted list split
  by blank line, one per line, or a numbered list (the mode is detected). No model involved.
- **Prompt matrix** (canvas G3, `expand` / `matrixRows` in `own_prompts.js`): a choice in braces,
  `{fire|ice|storm} {fox|wolf}`, in the composer or a pasted prompt is every combination, the
  first choice changing slowest. The composer shows the axes, `3 × 2 = 6 prompts` and the first
  six before anything is added, and its button says how many. Each row is labelled with the words
  it took (`<label> · fire fox` when a label is typed) and keeps them as its `axes`, drawn as
  chips. A brace with one word, or never closed, is said as written; `\{`, `\}` and `\|` are the
  characters. More than `MATRIX_ASK` (64) waits for a tick (*yes, all N*); more than `MATRIX_MAX`
  (512) is refused.
- **From an image** (`describe_dialog.js`): pick a picture (the shared picker, `pickers.md`) and what to look for (labelled lines or
  free text, short / normal / long, temperature); the answer comes back as lines to tick and insert
  into the anchor or the rules. It only reads; the stage owns the batch. Uses the describe pipeline.
- **Clip prompts** (`clip_sources.js`): choose renders (`SourcesPicker`, `pickers.md`); each becomes one clip prompt written from
  the prompt that made it, keeping the render as the row's `source` so generate starts the clip from it.
  The pictures may also come from the library or disk: the picker's tabs (several files at once, kept
  in the order given), a drop on the panel, or a paste. They are kept in the project (`POST
  /generate/sources/keep`, `shared/kept_sources.js`) and sent by their `ref:` id with their names
  (`labels`); having no prompt, such a picture's clip is written from the base typed for it, else from
  what the describe pipeline reads off it. The row's `source` keeps the `ref:` id and its `label`
  ("from fox-run.png"); a row's "change picture" offers the same three places.
- **Saved prompts drawer** (*saved prompts* in the head; `prompt_library.js`, `shared/prompt_panes.js`): the game's saved prompts and styles,
  to search and put into this batch. It is the shared `Drawer`, floating over the step on a
  light scrim; Escape closes it. Each saved prompt is a `PromptRow` card: the newest image kept in
  the library with the same text (the search's `render`; an empty square without one), the text,
  tags, and a meta line with its actions. Applying a style adds its line after a prompt as one
  more clause (`withStyle`). Variations are nested under the prompt they came from.
- **Refine panel** (`refine_panel.js`): say what you want, then go round (render, describe,
  improve) until the render matches, in auto-run up to `MAX_AUTO = 5` rounds. It only proposes; "use
  ... prompt" changes the row and the stage keeps the old one for "keep old". A row can compare its
  rounds in a table and match a reference picture.
- **Export**: download `prompts.json` for forge-prompts and comfy-batch.
- **Copy to tab ▾** (canvas 2026-10-24, D), in the list's head: the kept prompts go after another
  generate tab's own (`POST /generate/tabs/{id}/prompts`), each row's second line saying what that
  tab's pipeline wants of them (a start picture, lyrics); or *a new tab with these prompts…*, which
  opens on its pipeline step. They stay in this tab too.
- The prompts **place** in the rail (`panels/prompts_place.js`) shows the library on its own, as a
  full-width page: the saved prompts as a list beside the one picked (`panels/prompts_browser.js`),
  with its text (edit in place), tags, versions with the diff and restore (an edit keeps the earlier
  text), and its variations. While the text is edited, *ask the writer* sits under the box (the same
  thread as a row's *edit this one*); *put in the text box* fills it, and save makes a version. Searches can be saved by name. Styles keep a
  narrow column. It is one list, the open game's (*saved in <game>*); *copy from another game…*
  (`shared/copy_from_game.js`) picks a game, ticks its prompts and saves them here.
- Removing a saved prompt, a style, a saved search (its ×) or a describe preset is asked first with
  the shared `RemoveDialog` (canvas 2026-10-24, 1A). A
  describe question is saved as a preset by naming it in place (no browser prompt).

- **Songs** (`music` target, MiniMax Music 3; `prompt_song.js`): *what the writer is given*
  (an idea / my lyrics / instrumental, sent as `song`). A prompt is a song's caption, and its
  `lyrics` travel beside it (prompts.json, the library, every render of it). Its row shows the
  caption on one line, then the sections as chips and how many lines are sung; editing opens
  caption | lyrics tabs, with a strip that puts a `[section]` tag on its own line at the cursor.

## State
- The batch is the active generate tab's ([generate](generate.md), Tabs): the first tab's is
  `prompts.json` in the project's `.asset-workbench/`, another's `tabs/<id>/prompts.json`
  (`prompts_stage.py`), including the picture it was made from. Save records a `prompts` activity
  event. A refine loop belongs to its tab's prompt (`tab` on the session) and runs as that tab's.
- **While the writer works** the list stays on screen, with the live job under it where added
  prompts land. A write belongs to the tab it was started in (`tab` on the job, `useJob(stage,
  {tab})`): another tab's prompts step neither shows it nor waits on it. A row's *render ×N* waits
  only on its own render; the other rows can be sent while it runs, and the line queues them.
- **Refine loops run on the server** (`services/refine_runner.py`, steps in `web/refine_steps.py`):
  they survive reload and project switch; a round a stopped server cut off reopens as `interrupted`,
  to resume (without rendering again) or discard. State is `refine.json`. The page polls
  `GET /refine` (`state/refine.js`) and every step's job shows in the activity strip.
- **Library** is in the game's own `catalog.sqlite3` (`saved_prompts`, `prompt_tags`, `prompt_styles`,
  `saved_searches`, `parent_id`, versions), outside the catalog dump. A prompt is unique by its text
  with case and spacing folded. Search is `catalog/prompt_query.py`: words must all appear in the
  prompt, label, project or a tag; `tag:`, `project:`, `label:`, `-tag:`, `-project:`, quoted phrases,
  and `is:root`, `is:variation`, `has:variations`. A prompt inserted into a batch from the library
  is remembered (`from_library`) so variations written from it are filed under it; deleting a parent
  turns its variations into roots. The data model is in `docs/spec/catalog.md`.

## Routes
`web/routes/`: `prompts.py` (`prompts.json`, generate, refine, chat-edit, from-sources, motion (one clip prompt, not
added to the batch), edit, export, save),
`prompt_library.py` (library, facets, add, tag, parent, edit, versions, restore, styles, searches,
remove, collections), `refine.py`, `describe.py`, `games.py` (another game's prompts, and
`POST /prompt-library/copy`, copy from another game).

## Code map
- `static/stages/prompts.js`, `batch_row.js` (`BatchRow`, one prompt of the batch), `prompt_copy.js`
  (`CopyToTab`), `own_prompts.js`, `describe_dialog.js`, `clip_sources.js`,
  `prompt_library.js`, `prompt_song.js`, `refine_panel.js`; `static/shared/{prompt_panes,prompt_chat,prompt_row}.js`; `static/state/{refine,
  prompt_offer}.js`; `static/panels/{prompts_place,prompts_browser}.js`
- `prompts_stage.py` (drives `tools/prompt-forge`), `services/{prompt_library,refine_service,
  refine_runner,describe_service,llm_service,prompt_chat}.py`, `catalog/db/prompts.py`,
  `catalog/repository/prompts.py`
- Prompt-writing skills: `minimax-h3-prompt`, `minimax-music3-prompt`, `qwen-image-prompt`,
  `sprite-prompt-variations`. prompt-forge's `music` target (`resources/music.md`) is the last's contract.
- Tests: `tests/e2e/make/test_prompt_matrix.py`, `tests/make/` (`test_prompt_chat.py`), `tests/refine/`, `tests/llm/`, `tests/catalog/test_prompt_query.py`,
  `tests/e2e/make/test_prompts_follow_pipeline.py`, `tests/e2e/make/test_prompt_chat.py`,
  `tests/e2e/make/test_song_prompts.py`, `tests/make/test_music_pipeline.py`.

## Decisions and open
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
- Prompts follow the pipeline kind (video canvas); built with refine-on-server in 9ff330c; 1B open.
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
