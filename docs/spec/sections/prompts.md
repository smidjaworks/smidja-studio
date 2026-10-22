# Prompts

## Purpose
From an anchor prompt and a count, the LLM writes a batch of variation prompts that the person
edits and culls before saving. Saved prompts and styles go to a library that spans projects.

## What the person sees
- Prompts step (`prompts.js`, `own_prompts.js`): the batch, per-row edit, a refine button.
- Library drawer (`prompt_library.js`, `shared/prompt_panes.js`): prompts and styles saved
  from any project, searched and put into the batch; applying a style adds its line as a clause.
- Refine panel (`refine_panel.js`): say what you want, then go round (render, describe,
  improve) until the render matches. It only proposes; "use ... prompt" changes the row and the
  stage keeps the old one for "keep old".
- A prompts place in the rail (`panels/prompts_place.js`) for the library on its own: a full-width page
  with the saved prompts as a list beside the one picked (`panels/prompts_browser.js`): its text (edit
  in place), tags, versions with the diff and restore, and its variations. Styles and one project's
  prompts keep a narrow column.

## State
- The refine loop runs on the server (`services/refine_runner.py`, `web/refine_steps.py`),
  so it carries on with the panel closed and survives reload, switch and restart.
- The library is in the global catalog (SQLite), with versions, variations (parent link) and
  collections. Search is a query language (`catalog/prompt_query.py`).

## Routes
`web/routes/`: `prompts.py`, `prompt_library.py`, `refine.py`, `describe.py`.

## Code map
- `static/stages/prompts.js`, `prompt_library.js`, `panels/prompts_browser.js`, `refine_panel.js`, `static/state/refine.js`
- `prompts_stage.py`, `services/prompt_library.py`, `services/refine_service.py`,
  `services/describe_service.py`, `catalog/db/prompts.py`
- Prompt-writing skills: `minimax-h3-prompt`, `qwen-image-prompt`, `sprite-prompt-variations`

## Decisions and open
- Library canvas: 1C, 2A, 3B, 4C picked. Steps 1 (SQLite + query search), 2 (variations) and
  3 (versions) are on main; step 4C (a renders link on each prompt) is still to plan.
- Prompts place redesign (canvas 2026-10-22): B (list and detail) picked and built. Left out until
  asked for: send to project and the renders count (4C), which need new routes.
- Describe-from-image is built but untested against a real ComfyUI.
