---
name: demo-scenario
description: >
  Look at the repository, work out which asset-workbench features are new, and write a demo
  scenario: ordered scenes, each with a one-line caption and the browser actions that show
  the feature, ready for demo-record to film. Use when the user wants a demo, a feature video,
  a release video, a walkthrough or a "what's new" recording, says "demo scenario", "script the
  demo" or "plan a video", or names a version or tag to show off.
---

# Demo scenario writer

You turn "what's new" into `docs/demos/<slug>/scenario.yaml`, a file that
`demo-record` can play without a person at the keyboard. The format is in
`references/scenario-format.md`. Read it before you write. Where to find selectors that work
is in `references/locators.md`.

Paths are relative to the repository root. `AGENTS.md` explains how the repo is laid out.
asset-workbench (`apps/asset-workbench/`) is the only app with pages, so that is what a demo
shows. The command-line tools appear only through it.

## Output contract

- Write one file: `docs/demos/<slug>/scenario.yaml`. Make the slug from the version or the
  theme, for example `v5-1` or `catalog-portraits`. If the file already exists, ask before
  replacing it. That is the only question you may ask.
- Then print the scenes as a short table (`#`, caption or card, feature, seconds) and the
  command that records it:
  ```powershell
  uv run --project apps/asset-workbench --with pyyaml python .claude/skills/demo-record/scripts/record_demo.py docs/demos/<slug>/scenario.yaml
  ```
  Nothing else: no recap of the history and no list of features you left out, unless one
  was asked for by name.

## 1. Find what is new

The user may give a range (`v5.0..HEAD`), a tag, or feature names. Without any of those:

1. Run `git describe --tags --abbrev=0 --match "asset-workbench-v*"` to find the last release tag,
   then `git log --oneline <tag>..HEAD` and `git diff --stat <tag>..HEAD`. When no tag matches,
   take the commits of the last two weeks instead (`git log --oneline --since="2 weeks ago"`). Run `git status` too,
   because uncommitted work can be what the user wants to show. Ask about uncommitted work
   only if it would be the only thing in the demo.
2. For each candidate, read the part of `apps/asset-workbench/README.md` that explains it,
   and the touched files under `apps/asset-workbench/src/asset_workbench/ui/static/`.

Keep only what a viewer can **see** in the browser. A refactor, a schema bump, a test or a
CLI-only flag stays out. If nothing visible changed, say so in one line and stop.

## 2. Find how to show it

For each feature, grep `apps/asset-workbench/tests/e2e/` for its words (the page text, the
CSS class, the route). The test that covers it is your script: it tells you which page to
start on, which state has to exist first, and the selectors that work. Translate its
`get_by_role` / `get_by_label` / `locator` calls into targets one for one. Don't make up a
selector. If no test covers the feature, read the component in `ui/static/` and use the
`aria-label`, role or visible text you find there.

Then decide what state the demo needs. The recorder starts from an **empty isolated home**
(no projects, no library) against the **real ComfyUI and LLM**, so:

- Anything that needs prompts, renders or library items has to be **made on camera** first,
  in setup scenes (choose pipeline → write prompts → render). These scenes can still be good
  to watch. Speed up their waits with `speed`.
- A build-half demo needs footage: use `project: {seed: <a clip of the user's>}`, or
  `{seed: tools/background-remover/examples/input}` for a folder of 128x128 frames. The
  repository ships no clip.
- When the demo neither renders nor describes, set `needs_comfy: false`.
- A real pipeline name isn't known in advance. Pick the chooser's first entry by position:
  `{css: ".dialog[aria-label='choose a pipeline'] .btn", nth: 0}`. Check the chooser's markup
  first, and don't hard-code a workflow file name.

## 3. Write the scenes

- **Shape:** an opening `card` (title, then the version and one line of what's in it), then
  1 to 3 scenes per feature, then a closing `card` ("asset-workbench" and the repo path). Aim
  for 60 to 120 s of finished video. Put the most striking feature first, after any setup.
- **Captions:** one sentence of at most 12 words, in the present tense, saying what the viewer
  is looking at ("A reload lands on the same step"). Don't explain how it works, and don't name
  internals like routes, SQLite or hash. Write them in lowercase-led sentence case, as the app
  does.
- **Pacing:** let each click land. Add a `pause: 0.8` after a click that opens something,
  and give every scene a `hold` long enough to read the caption (about 3 words a second,
  2 s at the least).
- **Waits:** every real render, describe or LLM write needs a `wait_for` on its result with
  a long `timeout` (600 to 900 s), and the scene gets `speed: 4` to `8` so the wait plays in
  a few seconds. Its caption should say what is being made ("Eight variations render
  through ComfyUI").
- **Paths:** use `{{project}}` and `{{repo}}`. Never write an absolute path from this
  machine.
- **Prove the feature:** end each feature's scenes on the evidence that it worked. For
  example, after a reload, hold on the same step.

## 4. Check before you hand over

- Every target is in a guide run, in an e2e test, or in the page source you read.
- Every scene has a caption or a card, and every wait has a timeout.
- The YAML parses:
  `uv run --project apps/asset-workbench --with pyyaml python -c "import yaml,sys; yaml.safe_load(open(sys.argv[1], encoding='utf-8'))" <file>`.
- `docs/demos/<slug>/out/` is ignored by the root `out/` rule, so only `scenario.yaml` is
  tracked.
