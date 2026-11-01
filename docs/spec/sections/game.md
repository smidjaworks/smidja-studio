# Game (the place)

## Purpose
The open game's plumbing in one place: what it takes on disk, the ComfyUI pipelines it can use and
whose they are, the footage folders it reads. What holds for every game (ComfyUI host, the LLM,
programs, the look, the log) stays in the title bar's settings.

## What the person sees
- A **place** at the foot of the rail, apart from the making places (*game*, an item of
  `lib/nav.json` with `"group": "foot"`), route `#/game`, the tab in `?tab=` (`disk` is the default; the old `#/disk` lands
  here). `panels/game.js`: a `PageHead` and `Tabs`.
- **disk**: the [disk](disk.md) table and prune.
- **pipelines** (`shared/pipelines_table.js`, canvas 2026-10-24 4A): one table, a row per preset:
  name, kind, *whose* (`this game`: its `pipelines/` folder; `everywhere`: the workflow folder in
  settings › comfyui; `starter`: bundled, read-only), whether this ComfyUI can run it, what it is
  *used for* (generate, when chosen; describe, for a text one). A row offers *copy into this game* /
  *copy everywhere* (a starter: *add to this game* / *add everywhere*; never into a scope that has
  one of that name), *treat as* (the kind by hand) and *remove…* ([remove dialog](../component-catalog.md)).
  The tool row filters by kind and imports into this game or everywhere. Generate's pipeline step
  only chooses, and its *manage pipelines…* opens this tab.
  - **Can this ComfyUI run it** (`check_graph` in `services/comfy_service.py`): every node class
    against ComfyUI's node info, and every choice input set to a literal (a checkpoint, a LoRA, a
    VAE, a sampler) against the list that info offers, both spellings of a choice read
    (`combo_options` in `media_knobs.py`). The cell says *all N nodes*, or a `LacksBadge`: the one
    thing missing, or the counts (*missing 2 nodes · 1 file*), each named in its title. Offline,
    *not checked*, and nothing is claimed missing.
  - **On import** the answer carries the same check for the new file (`check`), and the toast
    says what this ComfyUI lacks (a warning; the file is imported either way), or that it was not
    checked because ComfyUI did not answer.
- **footage sources**: the folders the game reads (`shared/games.js` `SourcesPanel`; *remove…* on a
  footage folder asks with the `RemoveDialog`, the sets it stops listing as its table; the set bar's
  *+ add footage…* opens the same as a dialog).
- **about** (`panels/game_about.js`): the game's name and folder, and **view**, how the game is
  seen: *not set*, *side view* (a platformer's camera: left and right), *top-down* or
  *isometric*, a `Segmented` in a `SettingRow` that keeps it at once (*saved*). It is the game's
  own, kept in its catalog (`game_info`, one row; `POST /catalog/game`, and `game` in
  `GET /catalog.json`): the catalog's [sides](catalog.md) lay a character out by it, a
  character is offered the direction counts that fit it, and change view and the catalog's missing
  directions ask an edit pipeline for each side from its camera (*in an isometric view, the
  camera above at a 30 degree angle*).

## State
Nothing of its own but the view, which is the catalog's: the tab is the address's. Pipelines are `GET /generate/workflows`; copying is
`POST /generate/import` with the row's file and the other scope.

## Code map
- `static/panels/game.js`, `static/panels/game_about.js`, `static/panels/disk.js`,
  `static/shared/pipelines_table.js`, `static/shared/game_view.js` (which counts and layout a
  view means), `catalog/db/game.py`,
  `static/shared/games.js`, `static/stages/pipeline_dialog.js`
- Tests: `tests/e2e/core/test_game_place.py`, `tests/e2e/make/test_pipeline_kind.py`; the view in
  `tests/catalog/test_catalog_routes.py` and `tests/e2e/catalog/test_catalog_playing.py`

## Decisions and open
- 2026-10-29: how the game is seen is the game's, not each character's (one camera per game;
  an override can come when a real case asks). The level editor stays a side view (parallax,
  one-way platforms, gravity in play): a top-down or isometric level is a design of its own.
- Canvas 2026-10-24 (https://claude.ai/artifact/6Vo81qc9LfrKQFgZKnW61G): 2A (a place at the rail's foot) over a dialog off the
  game tab (2B) or a split settings dialog (2C); 4A (one table, scope a column) over two shelves
  (4B) or badges on the chooser (4C).
- Open: a Godot export tab (one game-wide Godot folder and live link; today each export asks for
  its folder).
