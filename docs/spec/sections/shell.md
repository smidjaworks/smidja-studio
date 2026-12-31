# Shell

## Purpose
The frame around every step: which project is open, which step, which place, and the surfaces
that belong to no step (history, settings, the landing page). The shell (`app.tsx`, which mounts
`app/app_shell.tsx`'s `App`, with its state in `app/shell.ts`'s `useShell`) owns what is open and the
address; each stage fetches and owns its own data. The steps are one list of records in `app/steps.ts`
(`STEPS`: id, half, and for a build step the activity `event` that marks it done); what each place
draws is a table in `app/place_views.tsx` (`PLACE_VIEWS`), each make step its own stage in
`app/step_views.tsx`, the build steps all one `BuildStage`. A new step or place is an entry, not
another branch.

## What the person sees
- **The opening cover** (canvas *One loading sign*, A, 2026-12-29; `index.html`'s `#boot`, `lib/boot.ts`):
  the one sign while a game opens. The app's ground over the whole window with the anvil struck by a
  hammer once a second (`.anvil`; still under reduced motion) in the exact middle, where the desktop
  window's splash had it, and hung under it *opening deer-walk…*, a bar and a count when the place says
  how far it is, so the anvil never moves.
  - It is there as the page loads: `index.html` writes the words the last page kept for the game of
    the address (`localStorage`, `rememberOpenings`, written with the games list); a game never listed
    gets them once the shell knows it, the games page none.
  - It comes back at the click as another game opens (`openingWhile`): from a card, the game's menu,
    the palette, the open dialog, a folder, a lineage or a run in another game. In the desktop window it
    covers the page until the shell loads the next one (`coverUntilLeft`), except for a game whose own
    window is shown instead. Something of the game already open covers nothing: that is a working toast.
  - It fades out (.25s, then removed) once the server has answered and no place under it still reads
    (no `Loading` on a page for 120 ms). It never takes the pointer; the shell's body is `inert`
    under it when it came back, while the title bar still answers.
  - An error or a refused promise, app.js failing to load, or an opening refused takes it away at
    once. After 10 s with nothing new it gives way: to the place's own anvil, or to a working toast
    while the opening itself is not answered.
- **Title bar**: the mark, the game's name and where the window stands in the middle (below), then
  right-hand actions in scope groups (option A): history, the log (only when settings › log turns
  it on; see [log](log.md)), then dark mode (the moon) and settings. Between the game's name and
  the actions, the search (`ui/command_search.tsx`): *search or run a command* (in a game's window
  the place and step it shows, `where`) and the palette's key, a button that opens the ctrl+K palette. In the desktop window (desktop look T5) the bar is
  the window's caption: the window is frameless, the bar drags it (`--wails-draggable: drag`, a
  press that moves 4 px posts `window:drag`), a double-click on it maximises or restores, the window's
  rim resizes (`window:resize:<edge>`, not while maximised), and its right end holds minimise,
  maximise (restore) and close (`ui/window_controls.tsx`, 46px, close `--window-close` on hover)
  above a dialog's scrim; a scrim (a dialog's, the viewer's, compare's, review's) still covers the
  bar, but what it holds starts under the bar's 44px, so its close is never under the window's. Each posts `window:<ask>` through `lib/shell.ts`; the shell checks the
  origin as for every message. Close is the window's close (*Starting and quitting* says what follows it).
  Windows 11's snap layouts on hovering maximise are not offered (see `apps/desktop-shell`'s
  README); Aero snap by dragging and Win+arrows are Windows' own. In a browser there are no window
  buttons and nothing drags.
  The history button is lit while the history is shown; another game opened in this window keeps
  the place shown (*Another game* below).
- **Places rail** down the left edge (`panels/places.ts`), in three named runs. *make*: first the
  *board*, the game's ideas ([board](board.md)), *recipes*, a board planned into tool-call steps
  ([recipes](recipes.md); off until turned on), then *generate* (the open project's make
  steps), and the frame places (build places rethink canvas 2026-11-17): *edit* (a set's
  frames by hand, each open set a tab on *pick* or *edit*; it carries a count of the frame sets no pick was
  saved for, read from the latest events), *sheet* (pack and the sheet's animations) and *layers*
  (sets laid over each other). *kept*, what is visited most first: its *assets* (every render
  waiting for review and everything kept, with a count of what waits; [assets](assets.md); the
  game's frame sets from every source are its *frame sets* chip, [frame sets](framesets.md)), and
  its saved *prompts* (what generate renders). *plan*: the *catalog* of what the game needs, the *levels* its
  areas are drawn as ([levels](level.md)), its *story* ([story](story.md)) and its *sound*
  ([sound](sound.md)). At its foot, apart from the runs, the
  *game* itself: disk, pipelines, footage sources ([game](game.md)), and under it the *guide*
  (the docs as a place; *The guide in the app* below). Every place belongs to the open game, so with
  no game open there is no rail and every address lands on the landing page. The places are data,
  `static/lib/nav.json`, a list of items in rail order (`id`, `label`, `icon` named as `ui/icons.tsx`
  names it without `Icon`, kebab-case; `path`, the hash it opens; `title`; `group`, a class on the button (`foot` sits at the foot; the last of a run also gets `<group>-last`);
  `heading`, on a run's first item, the run's name drawn above it as a group head, each run a
  card of its own (`.place-run`, a hairline-bordered `--bg-panel` box, 8px corners, the runs 6px
  apart; TODO canvas 2026-11-18-b, R5), the foot's places loose under them (a hidden item hands
  its heading to the next one shown); `half`,
  the project's steps a place holds (make, edit, sheet or layers, `app/steps.ts`); `aliases`, old hashes that still open it; `guide`,
  `{page, anchor?}`, the guide's page on the place, what its ? and F1 open), drawn by the
  shared `NavRail` (`ui/nav_rail.tsx`), which knows no place or run by name; the router (`lib/route.ts`) and the halves' places in `app/steps.ts`
  read the same list. A new place is an item there and a view in `app/place_views.tsx`'s `PLACE_VIEWS`; a new run
  is a `heading` on its first item (and its Czech in `cs/shell.js`).
  Every item is a feature (`"feature": "<id>"`, its own id, but for *sound*, which is the feature `voices` it came in as; `feature_registry.py` lists the same
  places with the same labels, `tests/ui/test_nav.py`). *Recipes*, the *catalog*, *levels*,
  *story* and *sound* can be turned off (settings › features; all but the catalog are experimental,
  and recipes and sound are off until turned on); every other place is
  locked on. A place turned off is not in the rail (`navItems()` in `lib/route.ts` answers only
  the places on, and the next place of a run carries the heading of a first place that is off),
  nor anywhere else: see *Feature flags* below. An experimental place (recipes, levels, story) says so
  wherever it is met, through one part, `ExperimentalMark` (`ui/experimental_mark.tsx`; experimental
  tag canvas 2026-11-04, 1A + 2C + 3A on 4A): in the rail a warn circle with a flask in the
  place's top-right corner (`.place-mark`; with a count too, the count keeps the corner and the
  flask takes the left one) and its tooltip ending "· experimental"; in the place, a `MenuButton`
  whose trigger is the badge *experimental* with the flask, after its `PageHead` title (a second
  press closes it); its list's head says *levels is
  experimental*, *it works, but may still change or go*, *added in 1.0.0*, and leads to
  *settings › features →*; in the palette, a mini badge at the end of its row; in settings ›
  features (and that section's search hits), the full badge with the flask.
  The *make* run's six places (board, recipes, generate, edit, sheet and layers) are marked as
  one flow (`"group": "flow"` in nav.json: a small ▾ under each). Opening a game lands where it left off; a game
  opened *by idea* with nothing made yet (no prompts, renders or frame sets) lands on the board.
- **Generate tabs** over the stepper while a generate step is shown: run setups of the open
  project, each its own pipeline and prompts; the pipeline, prompts and render steps are the active
  tab's, and switching tabs draws them again for it (see [generate](generate.md), Tabs). The strip
  is the shared `TabStrip` (`ui/tab_strip.tsx`), which the board's boards use too ([board](board.md)).
  Its tabs scroll with the one shown kept in view, *+ new … ▾* and the end staying put; a
  right-click has the ways to close (`ui/tab_menu.tsx`): this tab, the others, those to the left
  or right, all. The board's menu has none of them, since its × removes a board. Generate closes
  them one by one: a tab whose renders are in the line stays (a toast says so), all of them leave
  a blank one, and more than the 8 that can be reopened are asked about first.
- **Stepper** joined by hairlines, on generate only: pipeline, prompts, render. Edit, sheet and
  layers have none: each opens sets (or, on the sheet, sheets) as tabs over a set bar ([build](build.md)),
  on its own step (edit's `edit`, with `pick` the other mode of a set's tab, *pick | edit* in its
  bar; sheet's `pack`, which names the sheet's animations, see
  [animate](animate.md); layers' `compose`). Each place numbers from 1. A step's id stays what the
  server and the stages call it (`generate`, `compose`); "render" and "scene" are its name in the
  address and the code (`app/steps.ts`), so no place holds a step of its own name. In prose the
  layers place's step is *layers*; *scene* is the catalog's entity ([compose](compose.md)). Generate ends on a dashed **review N in assets →** button
  (*on to assets* once nothing waits), which opens the assets on what waits; going on to edit
  is the assets' *build sprites →* (assets canvas 2026-10-31, U1), which opens the new set. A set waits for a pick when the
  server says so (`waits_for_pick` on each of `build.sets`, `Studio._waits_for_pick`): one built from
  renders, a video or a folder, with no picks saved and nothing cut out or packed from it. A set
  made from another (mirror, copy, resize, remove background, an edit) and a footage folder never
  wait; the edit place's badge counts the same sets. Each place comes back to the step it was
  last on (a frame place starts on its own step). The current step is filled, one that has left evidence is ticked,
  one that cannot be visited yet is disabled with a reason, one needing attention shows `!`.
  A project opens on its first unfinished step (`resumeStage`): generate if anything was rendered
  or a pipeline and prompts exist, prompts if a pipeline is chosen, else pipeline;
  build-only projects open on pick.
- **A game a window** (ADR 0009, step 5; TODO canvas 2026-12-19, `w1`, `w2`, `ok-b2`): there are no
  game tabs. The title bar's middle reads where the window stands, *fox girl › generate › render ›
  tab 2* (`app/title_where.ts`): the game's name and its `›` are a `MenuButton` (`app/game_menu.tsx`,
  `.game-crumb`), the rest is the `CommandSearch`, which opens the palette (ctrl+K too). The games
  page has the search alone. The game's menu: *this game* (*rename…*, *sources…*), *other games*
  (each with when it was opened, or *its window is open · show it*), then *open a folder…*, *start
  from frames or video…* and *all games…*.
- **Another game** (the menu, the palette, ADR 0009 answer 1; `app/game_switch.ts`): a game that
  already has a window in the desktop shows that window (`game:open:<id>`); which games have one,
  every page says on a `BroadcastChannel` (`lib/game_window.ts`). Otherwise settings › window's
  *another game opens* says where (*ask*, the default, *this window*, *new window*; a global
  pref, `shell.open_game_in`), and *ask* asks: `GameWindowDialog` (`app/game_window_dialog.tsx`), a
  question *open meadow* with *this window* (tonal), *new window* (filled) and cancel, and a
  *remember my choice* check that sets the pref. *new window* posts `game:open:<id>` in the desktop
  and opens the game's page (`/games/<id>/`) in a new tab in a browser; *this window* posts
  `game:here:<id>` in the desktop, and the shell loads `/games/<id>/` into that window (the page
  does not navigate itself there); in a browser this tab opens the game. *all games…* posts `game:games` (the games window); in a
  browser it opens the games page in a new tab.
- **Open**: in the game's menu (in every place): *open a folder…*, *start from frames or
  video…*. In the desktop window those two, the landing
  page's doors and ctrl+K's two open the system's own folder window at once, with no dialog of the
  page's (`app/open_game.ts`; dialogs canvas 2026-12-17): the folder picked opens the way the door
  says, or as a game when it holds `.asset-workbench/`, and a cancel changes nothing. One question
  can follow, `GodotOpenDialog`: a Godot project whose `.gitignore` lacks the workbench's lines,
  with the Godot card and its tick. In a browser, which is never told a folder's path, they lead to the open dialog
  (`stages/open.tsx`, a chooser, one height, its foot saying the path; `GodotOpenDialog` a
  question; dialogs, one set, 2026-12-19): a `FolderField` on the left, the
  folder's path typed (the page draws no folder list: every file-open is the system's window,
  dialogs canvas 2026-12-19); on the right *open it*, two chips (*as a game*, *on
  frames or video*, straight onto the build steps) with one hint, the chosen way's, then *closed
  games*; the foot has one filled yes that says the way chosen (*open game*, *open on frames or
  video*; dialog consistency canvas 2026-11-18, 6B). The way starts on what the folder holds: a
  game when it holds `.asset-workbench/` (`GET /projects/godot.json`'s `worked`, read a moment
  after the path changes, any folder; said in the hint under the chips instead), else the door's
  (the footage door: frames; else a game); a chip the person chose wins. Nothing reads the
  folder's pictures or videos, so a folder of footage is told from a new game by the door, not by
  its files. A game taken off the list is in a closed list that the dialog can reopen. Cancel
  leaves no half-made game.
- **Games page** (`stages/landing.tsx`), with no game open and no rail: *your games* first, newest
  opened on top, each card previewing its latest renders and saying where it stands (and how many
  footage folders it reads); a dashed *start a new game* card is the way in, by idea or by footage;
  an activity calendar by day, drawn as a coloured bar with a legend, quiet games dimmed. In the
  desktop it is the games window (`w2`): a card of a game with a window says *window open*; any
  other opens in this
  window, which shows no game yet (TODO 2026-12-21; it was a new window). Both post
  `game:here:<id>`: the shell shows the window the game has, else loads the game into this one. In a
  browser a card opens its game in this tab. A card has no buttons (2026-12-22): a click opens its
  game, a right-click its `ContextMenu`, named for the game: *show its window* for a game with a
  window, else *open* (*continue* on the newest), then *remove from the list…*: a `RemoveDialog` ("remove fox girl from the
  list?", the folder and its files stay on disk, opening the folder again brings it back) posts
  `/projects/remove`, as a game's tab's × did; held while the game has a window in the desktop.
- **A game and its sources**: a project is a game, its folder the main one. The game's menu
  starts with *rename…* (a `NameDialog`, *game name*, up to 80 characters; `POST /projects/rename`
  changes the label in the title bar and in lists, the folder stays; TODO canvas 2026-11-16, row N),
  then *sources…* (`shared/games.tsx`, `SourcesDialog`, a `rows` dialog): the main folder and each footage folder the
  game reads, with how many frame sets each brings, *+ add a folder…* and *remove…* (nothing on
  disk is touched). The set bar's dropdown groups its sets by source and ends on *+ add footage to
  <game>…*.
  A footage folder opens as an external set named after it, built into its own `out/`.
- **A game made elsewhere** (canvas "A game made elsewhere", A): a listed game whose folder is not
  found here (moved, a drive not plugged in, or a path of another system's: made on Windows, listed
  on Linux) is listed with `missing` (`GET /projects.json`), and the landing page draws its card in
  a missing state instead of failing to open it (`stages/landing_missing.tsx`, `.proj-card.missing`:
  a warn left edge, tiles dimmed, *not found at this path*, *remove…* and *choose where
  it is now…*). Choosing asks the system's folder window in the desktop window, a small dialog with
  the path to type in a browser. `POST /projects/relocate` (`services/game_relocate.py`) takes the
  folder only when it is the same game: the id its `.asset-workbench/game.json` keeps is the
  entry's (else `project.not_that_game`); one that keeps no id (made before ids) is taken when it
  holds a `.asset-workbench/` (`checked: looks`, said in the toast), else `project.not_a_game`. Its
  entry then points there, every path its state files, its catalog and the home's catalog kept under
  the old folder names the new one (`godot_move.Renamer`, every way the path was written, either
  slash; one pass), and the id is written into the folder if it had none. The game opens with one
  done toast: *hero opened from its new place: 214 paths moved under /home/me/games/hero · 1
  footage folder not found*, with *sources →* (as a working toast has *jobs →*) to the sources
  dialog when a footage folder is not found; that toast stays until closed. What is under the
  game's own folder is kept relative (`stored_paths`), so a game found where the list says needs
  nothing; a footage folder of another system's path shows missing (game › footage sources).
- **History rail** (`panels/activity/activity.tsx`; the page's word is *history* since 2026-11-15, and only
  the word changed: the modules, `ActivityRail`, the `rail`/`rl-`/`activity-` classes, the `activity.pinned`
  and `activity.seen` preferences, `/events.json` and workbench-events' *activity event* keep the name the
  code has; the viewer's tab, the editor's undo list and the catalog cell's drawer are other histories):
  closed until asked for; the title bar's button slides it in
  from under the title bar over a light scrim (no blur). Unpinned it is the shared `Drawer` (`open`,
  `scrim`, `scrimCloses`, `escape={false}`, `autoFocus`, class `rail-drawer` for its 340px and its
  46px head) in `.rail-layer`, which places it under the title bar: a click on the scrim, its ×,
  Escape (the shell keymap's `closeActivity`) or a jump from a row closes it, and it slides away
  each way. A pin docks it beside the stage (`.rail.docked`, a plain column). Timeline of
  what the project has done (prompts saved, batches rendered, images kept, picks, cutouts, packs...),
  grouped by day; it holds only what has ended (no live card, and its button has no running dot: what
  runs now is the jobs page's to say); counters double as the filter; a
  render row shows thumbnails and expands to its parameters (`batchview.tsx`); a click jumps to the
  step that produced it. What is new is "since the bar was last open", kept per project folder.
  Each kind is drawn by its entry in `SHAPES`; a kind with none falls back to a clock and its name.
- **Settings › gallery** (assets canvas 6A): `tile_parts` and `viewer_sections`, each a *check
  grid* (a registry row kind: `rows` down, `columns` across, a `Check` per cell, `ui/check_grid.tsx`)
  of parts by place; then `viewer_open`, *open at first*: a chips row (`none_ok`, so every chip
  may be off) of the viewer's folds open when it opens, file and tags by default (viewer folds
  canvas 2026-12-20, S2 drawn as chips). *reset every place to these* forgets each place's *show…* choice. A place's
  *show…* menu ends on a line that opens this page (the `open-settings` event, which `app/settings_dialog.ts` hears).
- **Settings dialog** (`panels/settings/settings.tsx`; whether it is shown is `app/settings_dialog.ts`,
  and the shell's `ShellDialogs` draws it): a `page` `Dialog` (min(1440px, 96vw) wide, 92vh tall) over
  whichever place is shown, which stays in view behind the scrim, the title bar with the game's name,
  history and log too. The header says *settings* and *the same for every game*; the gear is pressed
  (`aria-pressed`) while it is open. It opens with a game or with none, over the start page then. Its
  address is `#/settings/<section>` (the section's id, `#/settings/web_search`; `lib/route.ts`, no item
  of `nav.json`): opening it adds one history entry, going from section to section replaces it, an
  address to it from outside opens it (on a reload, over the place the game resumes on) and any other
  address closes it. Opened by its address as the page loads, it is over the step the game resumes
  on, and the pipeline step's own chooser waits until it is closed (`PipelineStage held`), so
  nothing opens over it. ×, *close* in the foot, Escape (from a field too), a press on the scrim (the gear
  is under it, so a press there closes too) and the browser's Back all close it for the address it was
  opened from, query and all; going to a place from the palette closes it too. However it is closed,
  what was typed and not yet kept is kept. No key reaches the place under it; ctrl+K still opens the
  palette, from a field too, and `/` puts the cursor in the search (`SettingsKeys`, a key layer over
  the dialog's). A question it asks (remove a stored key, reset every key or knob, reset the sound) is drawn beside
  the dialog and stacks over it. The side list (256px) and the section's column (at most 900px) each
  scroll on their own; the foot says *each change is kept as you make it*.
  A side list of sections under two heads, *services*
  (connections, ComfyUI, LLM, web search and voice server while their features are on, model prompts, models) and *workbench* (assets, tiles
  and viewer, sound, programs, window, appearance, palettes, features, keys, behaviour, log, updates, about the app), `SECTIONS` in
  `sections.ts`, drawn by `Tabs vertical`
  (arrow keys up and down), with the section's page beside it. A section tagged with a `feature`
  is in the list only while the server sends it a row (it sends none for a feature that is off),
  and its palette entry carries the tag. Each setting is one `SettingRow`
  (`ui/setting_row.tsx`: name, a short hint, the control at the right, "saved ✓" and the server's
  reason): the server's from `settings.described`, the page's own from `PAGE_ROWS`, joined by
  `rowsFrom` into the rows that also feed the **search** above the list: it matches names and
  hints without accents or case, counts the hits per section in the list and shows the matching
  settings themselves, live, under a crumb ("library ›"); Enter goes to the first hit's section,
  Esc clears, `/` focuses it. ComfyUI and the LLM keep several of each and use one at a time (canvas
  Fn4GGNfo, H1; `saved_connections.py`, `host_list.tsx`, `connection_list.tsx`). A pipeline
  may run on another than the one in use, and a generate tab may send its renders to another
  ([generate](generate.md#which-comfyui-a-render-goes-to)). **ComfyUI** (`ComfyPage`): a group *ComfyUI hosts*, a `SettingRow` per saved
  host (`comfy_hosts: [{id, name, url}]`, the one in use `comfy_host_id`): its name, its address in
  mono, its `Status` (the one in use from its health: ok with the version, not reachable, *key
  refused*; another from its last *test* here, *responds* or *not reachable*, else *not tested*),
  the `chip info` *in use* or a tonal *use this*, and a ⋯ `MenuButton` (*more for <name>*: *edit…*,
  *test*, *remove…*, which is off for the one in use, *use another host first*). A test of the one
  in use is `/comfy/health?force=true` (the status bar follows); of another,
  `POST /settings/comfy-hosts/{id}/test`, asked now and kept nowhere. The group's last row says
  *renders go to the host in use; switch here or from the status bar* with *add a host…*,
  which opens a `rows` dialog (*add a ComfyUI host* / *edit <name>*), a row each: *name*, *address* (the
  `comfy_host` row's hint under its word) and, while the experimental `comfy-cloud` feature is on (off by
  default; *Feature flags* below), the *API key* a hosted ComfyUI asks for (Comfy Cloud at
  `https://cloud.comfy.org`, which the address's hint names then and only then,
  `Setting.hint_with`; one of your own takes none; editing, a blank one keeps the stored key). A
  host's key is kept in the keyring once per address (`comfy:<url>`, sent as `X-API-Key` to that
  host only, so a host moved or mistyped is never sent it; removing a host forgets its key) and
  never answered (`comfy_key_set` says whether the host in use has one). A host that will not
  take the key is not *not reachable*: the status reads *key refused* (`comfy.key_refused`) or
  *needs a key* (`comfy.key_needed`), here and on connections. Then the group *renders*, *background
  colour for sprites* (`render_backdrop`, magenta to start with; a swatch and a list, `BackdropPicker`; a colour being
  dragged is kept once it stands still), what every maker of pictures starts from ([generate](generate.md));
  and *pipelines*, the workflow folder. A search still finds *ComfyUI host* (a `SelectBox` of the saved hosts, which
  puts the one picked in use) and the key (`useComfyKey`, for the host in use).
  **LLM** (`LlmPage`): the head holds the connection in use's `Status` pill and *test*; a group
  *LLM connections*, a row per saved connection (`llm_connections: [{id, name, provider, base_url,
  model}]`, the one in use `llm_connection_id`): its name, *provider · model* in mono (and the base
  URL when it is not the provider's own), its last test (*tested*, *test failed*, *not tested*),
  *in use* or *use this*, and ⋯ (*edit…*, *test*, *remove…*, off for the one in use); the last row
  says *a connection is a provider, its address, a model and its key; the one in use writes every
  prompt* with *add a connection…*. Its dialog (`connection_dialog.tsx`; *add an LLM connection* /
  *edit <name>*; closed before it is saved, it keeps what was typed, the key in the page's memory
  only, as a host's does), a `rows` dialog, a row each (the one set, 2026-12-19): *name*, the
  provider as a select (*LLM provider*, one line each) with one hint for the chosen one (no key
  needed, key stored, needs a key or, for *Custom*, a key only if the address asks for one, and whether a test of a connection of it passed: works, test
  failed, not tested; picking one fills its base URL and default model, and its name while the
  name is still the last provider's), *base URL*, *model*, the provider's *API key* only when it
  needs one or may take one (`needs_key`, `takes_key`: *Custom*) (a "stored" pill with *replace…* and *remove…* once kept), and a row *test* (the
  values typed, before they are kept) with its answer before its small button; its foot *cancel* and *add the
  connection* / *save*. A key is the
  provider's (`llm:<provider>`), shared by its connections; a second account of one provider is a
  `custom` connection at its address. A `custom` key is kept for its address
  (`llm:custom@<base url>`, `providers.key_scope`) and sent nowhere else: with another base URL
  typed the row asks for a key again, `llm_connections[].key_set` says which connections have
  one, and the key goes with the last connection at its address. Then *writes prompts for* and *forges* in a group *prompts*.
  A test that reached the model is remembered per connection (`llm_tested[<connection id>]`: ok,
  when, model, base URL; a connection seeded from an older file has its provider's id, so an old
  record is still its own), shown as *works · tested <day>* or *failed* until a fresh one and read
  by the board chat's picker; values typed for no saved connection are tested and kept nowhere;
  removing a key forgets its provider's tests. The flat `comfy_host`, `llm_provider`,
  `llm_base_url` and `llm_model` stay what everything reads: putting one in use writes them, and a
  flat value posted (`POST /settings`) moves the one in use to the saved entry it matches, else
  into the one in use. A settings.json from before the lists is read as one host (*this PC* on this
  computer) and one connection per provider it kept a test of, the one in use first. Routes:
  `POST /settings/comfy-hosts`, `PUT|DELETE /settings/comfy-hosts/{id}`,
  `POST /settings/comfy-hosts/{id}/use|test`, `POST /settings/llm-connections`,
  `PUT|DELETE /settings/llm-connections/{id}`, `POST /settings/llm-connections/{id}/use`; each
  answers the settings. Refusals: `settings.name_empty`, `settings.host_unknown`,
  `settings.host_exists`, `settings.host_in_use`, `settings.connection_unknown`,
  `settings.connection_in_use`. Removing a host lets go of the pipelines that ran on it (they
  follow the one in use). Putting another one in use drops what was asked of the one before
  (ComfyUI's health and node info, the connection check's answer). A provider speaks OpenAI's API or Anthropic's (`providers.json`'s
  `api`; Anthropic's base URL has no `/v1`, and a failure's hint names `/v1` only for an
  OpenAI-style one). What a model can do (tools, pictures, temperature, thinking, window) is
  `model_catalog.json`'s, under the provider's listing and settings.json's `llm_models`; a model
  that refuses sampling settings is sent no temperature. Folders (workflow, library) are picked as
  every folder is, a `FolderField` (type or paste; in the desktop window *choose…* or *choose
  files…*) with *cancel* and *use this
  folder* under it. Programs (`panels/editors.tsx`) are one table: the mark, name (its title lists
  the file types it opens, `opens`), path or "not
  found", a switch to offer it in the open-in menus, and a ⋯ menu (*detect again*, *choose its
  program…* through `FolderField` picking a program, *use the one found*); *detect the
  missing* in the head. Appearance: the everyday theme as swatch cards (plum dusk, the default,
  or light) and a *dark mode* switch beside them; the language (English or čeština; picking one
  reloads the page in it, see `docs/spec/i18n.md`); *selection tiles show* (a page row,
  `selection_tiles`, canvas Av9UErvhCUZhjEPSGzscG4 S2): a `Segmented` *your frame* (the default) /
  *the rule*, what edit's selection rule tiles draw ([edit](edit.md)), a global pref
  `edit.selection_tiles` (`lib/selection_tiles.ts`, which tells the open tab at once), its ? the
  guide's `app-shell#selection-tiles` (`RowHelp` in `controls.tsx`, as sound's two switches);
  *where your studio is* (`studio_region`, *in
  the EU* or *elsewhere*), which game › licences reads ([game](game.md)). Palettes (`panels/palettes_section.tsx`,
  canvas 2026-11-16, LA): the saved palettes kept for every game (the home's `palettes.json`,
  `/palettes*`), one `SettingRow` each (its colours as dots, its name, how many and what it was
  made from) with *rename…* (`NameDialog`) and *remove…* (`RemoveDialog`); *import palette…* in
  the head takes a `.json` extract-palette wrote (`POST /palettes/import`, checked as a JSON file
  by `uploads.PALETTE_FILES`), named after its `name` with ` (2)` added when that is taken; with
  none, an `EmptyState` says where one comes from. Features (`panels/features_section.tsx`,
  features canvas 2026-11-03, F1): one group, *places*, every place of the rail in its order, each
  row the rail's icon and name (recipes, levels and story with the warn badge *experimental*), the rail's
  title as its hint, *added in 1.0.0* (`.set-added`) and a `Switch`; recipes, catalog, levels and story
  switch, every other place's switch is `locked` (on, greyed, a lock and *always on*); then a group,
  *parts of a place*, each under its place's icon: the board's chat, its web search and Comfy Cloud
  (under generate's), all experimental. Turning one
  posts it (`useFlags().change`, `POST /features`) and reloads the page; a refusal is said under
  the row. When the features could not be read, an inline `CouldNotLoad` offers *reload the page*. The search finds a place by its name and title, under *features ›*. Model prompts
  (`panels/model_prompts_section.tsx`, TODO canvas 2026-11-06, P1; `docs/spec/model-prompts.md`,
  Layers; unread, an inline `CouldNotLoad` with *try again*): a line saying how many are edited with *reset all N…* (a `ConfirmDialog`), then every
  prompt in a list by group (the id before its first dot; an edited one dotted, a reply contract
  greyed with a lock) beside the one picked: its title, key and *reset to default*, its text in a
  mono `TextArea` kept when the box is left or on ctrl+Enter (the server's refusal under it; the text and its
  refusal stay while other prompts are picked, and the row is marked *not saved*), its variables as `Chip`s (a click puts `$name` at the cursor; the title holds the sample) and a
  preview with every sample put in. A contract is shown read-only. Keys (keys canvas 2026-10-27, K1): every
  place's keys, a `SettingGroup` per place in the rail's order (`lib/keymaps.ts` `SCOPES`), each
  action one row: its name, when it applies, its keys as `KeyCapture` buttons (click, press the
  new keys; Escape cancels, Backspace clears), ↺ back to the default once changed; a fixed key
  (Escape, Enter, the arrows, a held space) is greyed with a lock; a key that also runs another
  action in the same place or in the shell is said on the row (`warn`), not refused; *reset all…*
  asks (`ConfirmDialog`) and puts every key back. The search finds an action by its name, under
  *keys › place*. The kept keys are the global preference `keymap` (only what differs from the
  defaults, `{"board.fit": ["shift+f"]}`), installed over the defaults after the preferences are
  read. The page's own `/` is the `settings` scope. Behaviour (behaviour canvas 2026-10-27,
  B1): the knobs the places read (`lib/knobs.ts`; each declared by its place with `defineKnobs`
  and read with `knob` or `useKnob`), a `SettingGroup` per place, each knob one row with the
  control its kind implies (a `NumberField` with its unit, a `Switch`, a `Segmented` or
  `SelectBox` for a choice, two `NumberField`s for a size), ↺ back to the default once changed,
  *reset all…* asks. The first set: the shell's key hints on or off, the canvases' zoom step,
  the board's double-click (a note, a page, nothing), new note and page sizes and save delay,
  edit's zoom step, brush size step and shift nudge, compose's shift nudge. The players' knobs
  (`SOUND_KNOBS`: the seek) are drawn under playback instead, and found there by the search.
  Kept as the global preference `knobs` (only what differs, `{"board.dblclick": "page"}`); a
  value outside a knob's range falls back to the default. Playback (TODO canvas 2026-12-19, t12c; its id and
  address are `sound`, the name it had until the sound place took it; `SoundPage` in `pages.tsx`, its rows `panels/settings/sound_rows.tsx`): how clips and tracks
  sound, in every game, kept as global prefs (`lib/sound.ts`, see [assets](assets.md), *One
  volume*). A *players* group: *volume* (a `VolumeControl`, `wide`: the shared volume and mute,
  which every player's slider also changes), *a clip opens muted* (a `Switch`, off; on, every clip
  opens muted and unmuting one does not carry to the next) and the players' *seek* (a knob, moved
  here from behaviour); a *previews* group: *hover previews play sound* (a `Switch`, off; on, a
  hover preview plays aloud unless something else is heard). The two switches have a ? (`RowHelp`):
  the guide's `app-shell#a-clip-opens-muted` and `#hover-previews-play-sound`. *reset all…* asks
  (`ConfirmDialog`) and puts the volume, mute, both switches and the seek back. Log: whether the title bar shows the log
  button. Updates (`panels/updates.tsx`, `state/updates.tsx`, `services/updates.py`): this version and
  how it was installed (setup, checkout, package), *check for a new version* (once a day, each time
  it starts, never) and *check now*; a newer release shows its notes, *skip this version* (*show
  it again*), and for the setup install *download*, its progress, *close and install*; a checkout
  gets the commands to type. The page reads `GET /updates?auto=true` at start and every 3 hours;
  a new version is told once by a toast (`updates.told`) and is an *updates* row of the
  status panel (*Status* below) while it is out, adding a blue *something new* to the status bar until the section
  is opened (`updates.seen`); the nav item shows the version. After an install the new app tells
  "updated to … from …" once (or why the setup failed, in the page's words from
  `install_failed`). Installing refuses while a render,
  another job or another copy from the install folder runs (the setup cannot close a copy with
  no window and gives up), backs up the home's `.sqlite3` files and hands the setup to the launcher (see
  the installer's README, *Updating*). About the app (`panels/about_section.tsx`, `GET /about`,
  `services/about.py`; desktop look canvas 2026-12-04, A2; its id `about`): everything a bug report
  needs, *nothing here is sent anywhere*. One `SettingGroup`, a `SettingRow` per fact, its value
  under its name in mono (`.about-value`): *version* (and how it was installed; a checkout's branch
  and commit, read from its `.git` files), *Python* (version, the setup's own or installed, its
  path), *window* (the desktop window, `lib/shell.ts`'s `windowEngine`: WebView2 or WebKitGTK,
  or a browser, its version from the user agent), *system* (`platform.platform()`), *data folder*
  (with *open the data folder*), *server* (address and uptime), *ComfyUI* (the host in use and
  whether it answers: `useComfyHealth`, the status bar's own ask), *LLM* (the connection in use:
  name, provider, model), *catalog* (the open game's file and its size, *not there yet* before its
  first write), *logs* (the home's `logs/` and its size, with *open the log folder*), then
  *licences* with *model licences…*, which goes to settings › models. *copy details* in the head puts
  every row on the clipboard as `name: value` lines; its ? is the guide's
  `app-shell#about-and-bug-reports`. A folder opens through `POST /about/open` (`{folder: "home" |
  "logs"}`, named, never a path; outside the audit trail), `services/about.open_folder`. A failed read is a `CouldNotLoad`. Every setting is kept as it is changed (audit canvas 2026-10-23, 6A): a text field when
  it is left, on Enter, or when the dialog closes from it; a choice when it is made; a folder on
  *use this folder*. No section has a save, the foot only *close*. A key (the LLM's, Tavily's,
  smidja-search's) waits for its own **store key** button, so a secret is never
  written because the focus moved; a stored one is replaced or removed the same way
  (`POST /settings/clear-key`; the remove dialog names it, *the stored Tavily key*).
- **Settings › models** (canvas 2026-11-21 D1, https://claude.ai/artifact/5Qf9Da5YjdrfWr7ZroL8wg;
  `models_page.tsx`, `GET /settings/models`): the one list of models the app knows by licence
  (`model_licences.json`, see [game](game.md) › licences). The head names the region read for
  with a link to appearance. A `Segmented` *supported N / every known model N* opens on the
  supported ones (a starter pipeline runs them); a `.note-warn` counts those restricted for a game
  sold where the studio is. A `.disk-table` row per model: name (under it *starter · file* or
  *works, not tested*), what it is for, its verdict chip with a condition under it, its licence
  (*known from press* where it was), and `ModelLinks` (page, licence). Two `.set-quiet` lines say
  what supported means and when the licences were read.
- **Settings › connections** (settings canvas 2026-11-14, 2B; `connections_page.tsx`): the first
  section, and the one settings opens on the first time (afterwards the section last shown). One
  `SettingGroup`, a `SettingRow` per thing the workbench talks to, in the side list's order:
  ComfyUI, LLM, and web search and the voice server while their features are on. A row is the section's icon and name, a
  hint saying what it is for and where it points now: the host or connection in use (*renders
  pictures, clips and music · this PC · http://127.0.0.1:8188*; *writes and rewrites prompts,
  answers in the board chat · <connection> · <provider>*, the provider only when it is not the name;
  *the board chat's web line · <provider>*; *makes voices and records lines · <address>*), the shared `Status` (never the pill; *not tested*
  while nothing is known, from the same tests the sections show: ComfyUI's health, `llm_tested`,
  `search_tested`) and *set up →*, which goes to that section. Each row also says how often its
  connection is asked whether it still answers (TODO canvas 2026-11-16 (2), HB; *Connection
  checks* below): after the status a `SelectBox`, *only at start*, *every minute*, *every 5 min*, *every
  15 min*, *every hour* (`PUT /checks/{id}`, kept as it is chosen), and *check now*
  (`POST /checks/{id}/run`). Once its check has answered, the status says that answer instead of the
  test's: *answered 2 minutes ago* with the time it took in mono, or *no answer* with the why on
  its own line under the row (`SettingRow`'s error line, never squeezed beside the controls); *asking…*
  while one runs. *test all* in the head asks each connection through its check (each row then
  says the answer), or runs a section's own test where there is no check. Under the group: *Each
  one is asked when the workbench starts, then again on its own interval; one that stops answering
  is marked in the status bar. Only at start: after that it is asked only
  when you press check now or test.*, then *Keys are kept in the OS keyring and never shown back.*
- **Settings › voice server** (voices canvas 2026-12-27; `voice_page.tsx`): smidja-voice, the
  program that makes the characters' voices ([ADR 0014](../../adr/0014-voices-from-smidja-voice.md)),
  under *services* after web search while the `voices` feature is on. Its head holds its check's
  answer (a `Status` pill), *check now*, and, unless it answered, *start it*: `POST
  /voice-server/start` runs the copy in *smidja-voice folder* (`voice_folder`) on *voice server
  address* (`voice_address`, `http://127.0.0.1:8645`) with no window, waits until it answers (at most
  90 s) and asks the check again. One that answers there already is used as it is, whoever started it;
  one started here ends with the workbench, and what it printed is in `voice-server.log` in the home.
  Why it is down, or was not started, is one line under the head: `voice.server_down`,
  `voice.not_here` (an address on another computer), `voice.no_folder`, `voice.not_installed`,
  `voice.not_started` with the program's last line. There is no key setting: a server that asks for
  one is said to.
- **Settings › web search** (settings canvas 2026-11-14, 2A; `service_pages.tsx`): the board
  chat's web search has a section of its own under *services*, after LLM, there only while the
  `web-search` feature is on. Its head says what it is for and holds the test as the LLM's does
  (a `Status` pill and *test*). A wide row *searches through* holds the two provider cards
  (`search_provider`, `tavily` or `smidja-search`); each says what it is and where the query
  goes (*a hosted search · what is searched for is sent to Tavily*, *your own search service ·
  the query stays with it*), *key stored* or, for a provider that cannot be asked without one,
  *needs a key*, and *works* or *test failed* from its last test. Under them one group titled
  with the chosen provider's name holds only its rows (`shownForProvider` in `services.ts`):
  *Tavily key* (`search_api_key`, kept in the keyring as `tavily`, cleared with
  `{key: "search_api_key"}`), or *smidja-search address* (`search_address`,
  `http://127.0.0.1:8644`) and *smidja-search key* (`search_service_key`, kept as
  `smidja-search`, cleared with `{key: "search_service_key"}`; only when the service asks for
  one: `needs_key` is false for it, so its card never says *needs a key* and the chat does not
  refuse a line for it). A row names its provider, since a search shows it without its section;
  the search finds only the chosen provider's rows. A failed test says why under the row that
  carries it (the Tavily key, the address), a smidja-search with no crawler is a warning under
  its address. A quiet line under the group says the board chat's web line is all that uses it,
  with *settings › features →* to its switch. `GET /settings.json` sends the `search_providers`,
  `search_key_set`, `search_service_key_set` and `search_tested`;
  `POST /settings/test-search` asks the posted (or saved) provider whether it answers, searching
  nothing (Tavily its usage, smidja-search its health): `{provider, status: ok|degraded|down,
  detail, reads}`, and keeps what it showed in `search_tested` (`{provider: {ok, at, reads,
  address, detail}}`), so the head, the card and the side list's dot say so after a reload; a
  record made at another address than the one kept now is not shown, and removing a provider's
  key forgets its test.
- **Which choices are whose**: how things are looked at (zooms, speeds, the player's backdrop) is
  remembered for every project (`scope: "global"`, or `{global: true}` in a sprite stage's
  `remember`); what is made, and how a stage saves it, is remembered per project and as the last
  choice anywhere (the default scope). Pick's zoom is global; build's *replace without asking* is
  remembered like game export's replace.
- **Log dock** (`panels/log/log.tsx`): the audit trail under the stage, live; see [log](log.md).
  The key is write-only; the server keeps it in the OS keyring and never sends it back.
- **Status bar** (desktop look canvas 2026-12-04, T5; `ui/status_bar.tsx`,
  `app/shell_status_bar.tsx`, the items `app/status_bar_items.ts`): 26px across the window's foot,
  in every place, in the window and in a browser. Left: the place's line, its count and selection
  joined by *·* (*16 to review · 3 selected*), which a place says through `usePlaceStatus`
  (`lib/place_status.ts`) while it is drawn: assets (*n to review*, *n selected*), the board (*n
  things*, *n selected*), prompts (*n saved*), levels (*n levels*, the list only); another place
  leaves it empty. Right, a registry of items in order, each a hook answering the item or nothing:
  **ComfyUI** (dot and the host in use, *checking…*, *not answering*), **LLM** (dot and the
  connection in use, *not asked yet*, *not answering*; absent with no LLM check), **more** only while
  another source needs a look (*1 more needs a look*, amber or red) or there is news (*something
  new*, blue), and the **version**, which opens settings › about the app. The first three open the
  status panel over themselves (a second press closes it, `aria-expanded` while open). The rails
  and the guide drawer end above the bar; the key hints and the selection bar dock above it.
- **Status** (canvas 2026-11-21, S3; `app/status_panel.tsx`, the rows from `state/status_sources.ts`):
  the status bar's items (above) for all the workbench watches; the title bar has no mark of its
  own for it. An item is red while its source is down, amber while behind, blue for news. Grey while everything answers (*status: all answering*);
  A press opens the status panel over it, a popover (`role=dialog`, *status*; focused as it
  opens, Escape gives the focus back to the item, a press elsewhere, the focus leaving or the item going closes it): rows under *connections*, *this
  game* and *the app* (a group with no rows is not drawn), each a dot (green up, red down, amber
  behind or held, blue news, grey not known), its name, a state line and one small action. The
  rows: **ComfyUI** from its health (*running at 127.0.0.1:8188 · 0.3.99 · 40 ms*, *no answer:
  <why>*, *checking 127.0.0.1:8188…*), *check again*, and *change host…* in its line, which opens
  settings › ComfyUI; **each other connection check** (*Tavily · 210 ms · every 15 min*, *no
  answer: <why> · checked 2 minutes ago*, *not asked yet*; the LLM's named *LLM · <provider> ·
  <connection>*), *check now*, which asks it and keeps the panel open on the answer. While more
  than one host (or LLM connection) is saved, its row has a small `SelectBox` under its line
  (*ComfyUI host in use*, *LLM connection in use*) naming the one in use; picking another puts it
  in use at once and asks it again (`state/saved_services.ts`). Each other ComfyUI a pipeline runs
  on has a row too (*ComfyUI · cloud*: *1 pipeline runs here · <address>*, or why it does not
  answer), the one in use then named *ComfyUI · <name>* and its line begun with *in use*;
  **updates** while a newer version is out (*9.0.0 is out; this is
  1.0.0*), *see what's new →* to settings › updates. Its foot: *checked on their own, each on its
  interval* and *settings › connections →*. A row is a registered feed (`registerStatusFeed`, a
  hook answering `StatusSource[]`), so another source adds one feed and no mark of its own. The
  built-in feeds are `app/status_feeds.ts`; a game inside its Godot project adds **Godot** under
  *this game* (`shared/godot_status.ts`, see [game](game.md)).
- **ComfyUI status** (`shared/comfy_status.tsx`, `/comfy/health`): warns while it does not answer;
  renders are refused at once. ComfyUI's check asks the same health afresh, so the status row
  follows it. A hosted ComfyUI that will not take the key answers, so its status row says *key
  refused* or *needs a key* (`downWord`, `state/comfy.tsx`) with the sentence, and offers
  *ComfyUI settings…* in place of *change host…*; the steps' notice says to store a working key in
  settings › ComfyUI.
- **One notice for a service that does not answer** (`ServiceNotice`, `ui/service_notice.tsx`;
  TODO canvas 2026-11-20, N1): a warn-tinted band whose state is *down*, *key*, *untested*,
  *paused* or *saved*; *down* and *key* are alerts, the rest a status. ComfyUI's is `ComfyNotice`:
  *ComfyUI is not reachable at <host>, so <work> waits until it answers.* with *ComfyUI settings…*
  and *check again* (the key's: *… would not take the API key, so <work> waits until a working one
  is stored.*, settings only), drawn by the render bar, describe, refine and the level split, and
  in its `compact` one-line form (no buttons) by edit with a pipeline, change view, make moves,
  make's describe, likeness on pick and the prompts list. Every action there that would render is
  off while ComfyUI is down (`useComfyDown`), and the render bar shows no state pill (no *ready*):
  the notice over it is what says so. Work that goes to another ComfyUI than the one in use is
  judged by that one, and the notice names it. The fields over a pipeline's optional
  parameters say *ComfyUI is not reachable, so these are the saved values …* (`saved`, compact),
  and the held lines' notes are its *paused* state. The word is *not reachable* in a sentence,
  *offline* only as a short state.
- **Connection checks** (`state/checks.tsx`; the server's registry and
  scheduler in [checks](../checks.md)): the server asks ComfyUI, the LLM, the web search and the voice
  server (each of the two while its feature is on) whether each still answers, each once as the server starts (when it is set up: a model, a key),
  then on its own interval (ComfyUI every minute,
  a local LLM every 5 min, the voice server every 5 min, smidja-search every 15 min; a hosted LLM and Tavily not again until an
  interval is chosen, since a run may be billed), while the server runs. The page reads
  `GET /checks` every 10 s, sooner while one is being asked (not while the tab is hidden). A check asked on an interval
  whose last run found no answer is a red row of the status panel and is said in the status bar
  (*Status* above; ComfyUI's check feeds no row of its own, its health does), until it answers
  again. No toast says it, neither when it stops nor when it answers again: the status bar does, and
  the place whose work needs the service (`ServiceNotice`, above). A render never waits on a check.
- **Whether a model is ready** (`state/llm.tsx`, `shared/model_status.tsx`): one state for the
  page, read off the settings (`GET /settings.json`: the provider, `keys_set`, `llm_tested`),
  never by asking the model. Not ready when the provider needs a key and none is stored, or its
  last test failed; ready when its last test passed at the base URL it is asked at now; unknown
  when it was never tested there. The shell hands its settings in as it reads or changes them
  and reads them again when the settings dialog closes (a test there is remembered by the
  server only). An action that asks the model draws `ModelNotice` (a `ServiceNotice`, as ComfyUI's): an
  alert when not ready, a status (*has not been tested yet … may fail*) when unknown, nothing
  when ready, with *settings › LLM…*, which opens settings on that section. It never disables
  the action: a model never tested may well answer. Drawn by the story's *steps from writing*,
  the prompt writer of the prompts step, the board's *prompts from …* dialog, the prompt
  chat edit and make moves' *write all for H3*. Not yet by: likeness (pick's bar, the render hand-off), group by look, the motion
  prompts of rotate and missing directions, the variant prompt, the recipes planner.
  The board's chat has its own model chip, which offers only providers whose test passed. The
  LLM's check is the same test on the saved settings and keeps its record in `llm_tested`: when
  a check answers, the shell reads the settings again (`onCheckAnswered` in
  `app/settings_dialog.ts`), so a model that stopped answering is not ready wherever it is asked,
  and ready again once it answers. The status bar marks the model only through its check, while
  the check is watched and finds no answer.
- **The look** (`useTheme` in `lib/hooks.ts`): the everyday theme from settings, and dark mode, the
  title bar's moon, which shows the dark theme over it while on. Picking a theme in settings turns dark
  mode off, so the pick shows. `<html data-theme>` is the one painted: `dusk`, `light` or `dark`.
- **The jobs pill** (`JobsPill` in `state/jobs_pill.tsx`; TODO canvas 2026-11-15, 4B): a pill in the
  title bar's row, before *history*, whenever a game is open (not on the landing page, nor while
  settings is up). It is the jobs page's button and reads *jobs* with what the page holds: *jobs · 3
  running · 2 wait for you* (*N waiting* only while nothing runs), just *jobs*, quiet, with nothing in
  it. A ring shows the first running row's progress; it is amber while something waits for you or
  is held (a paused render), red while a job that failed waits to be looked at (*needs a look* in its
  label), and pressed (`aria-pressed`) while the jobs page shows. A click opens the page; on the page
  it goes back as the page's *←* does. A row hidden while it runs is not counted. There is no jobs
  bar any more (long-work canvas 2026-12-18, J2: the page replaced it, the pill opening it directly).
- **The jobs page** (long-work canvas 2026-12-18, J2; TODO canvas 2026-12-19, JG;
  `panels/jobs/page.tsx`, `states.ts`, `table.tsx`, `line_head.tsx`, `cells.tsx`, `facts.ts`,
  `pane.tsx`, `ended_rows.ts`; held by `app/jobs_page.ts`): everything that runs, waits or ended
  lately, at `#/jobs`: state tiles, the table grouped by line, the picked job's pane at its right. It is not a place of the rail:
  nav.json does not list it and no rail item is lit on it, but the router knows it (`JOBS_PLACE` in
  `lib/route.ts`: `isPlace`, `formatRoute`, `parseRoute`), so its address, Back and a reload keep it,
  as any place's. It needs a game open. The place it was opened from is left (work it started runs
  on: a tracked job is the server's, and the page's own work, `state/page_work.ts`, outlives the
  place that began it).
  The ways in: the pill, **Shift+J** from anywhere outside a field (the shell keymap's `jobsPage`,
  *the jobs page, or back from it*, which settings › keys can rebind), the palette's *jobs* (*every
  job, full width*, with its key), under the game's commands, and a working toast's **jobs →**,
  which opens `#/jobs?job=<id>`: that row is lit (`.picked`, the info accent at its left) and
  scrolled into view. A click on a row lights it the same way and shows it in the pane; with none
  named, the first row listed is the one shown. While the page shows the pill is lit
  and no working toast is said (the page says it all).
  Its head (`PageHead`, with `back`): a text button *← generate* (the rail's name of the place it
  was opened from; *← back* after a reload of `#/jobs`, which came from nowhere this window can step
  back to), *jobs*, what the rows count (*1 running · 2 waiting · 1 waits for you*, or *nothing is
  running*), *what runs on this game's lines*; then *show* (`Segmented`: *now* · *ended today* ·
  *all*). *Now* lists what runs and waits; *ended today* the renders the line still
  holds after they ended (its last few, `RenderLine.entries` done, failed or stopped) that ended
  today; *all* both, with every ended one the line holds. What ended before that is history's.
  Under the head five state tiles (`StatTiles`, *show the jobs that are*): *running*, *waiting*,
  *needs you*, *failed today*, *done today*, each with its count (the ended ones count today's,
  whatever *show* says). A click on one lists only the rows in that state (a tile of the ended ones
  lists today's ended renders even under *now*); a click on the picked tile lets it go. A row's state
  (`states.ts`) is read from where it is listed and its tone: running (on a line or here), waiting
  its turn, needs you (parked, held, a render a restart cut off, a dialog's renders ready), failed,
  done (an ended render, a stopped one too).
  Then the table (`DataTable`, `.jobs-table`) grouped by line, each line a heading row
  (`.jobs-group <line>`, `line_head.tsx`): *render line · N*, *recipes line · N*, *other work · N*,
  then *ended · N*; beside the name *waits for you* when one of its rows does, else the work left on
  it (*about 13 min of work*, the line's `left` from `GET /renders` and `GET /recipe-runs`: each job
  ahead as long as the last five done took, the running one less what it has run; nothing while the
  line has done none), and at its end the line's own *pause* (`POST /renders/pause`,
  `POST /recipe-runs/pause`; *resume* while it is held). A row's kind (`rows.ts`) is its line. A row
  each (`.jstrip <tone> at-<group>`): *state* (its dot and word), *job* (its first picture so far, a
  blank square before one, what it is and under it where it is at), *kind* (*render*, *recipe*,
  *other work*), *from* (a render's *generate › tab 2*, a run's *recipes*; a render asked again,
  the tab of the prompt its asset is under, or *assets* when none), *runs on* (only while more than
  one ComfyUI is saved: the host a render was put in line for; for one that names none, *in use · <name>* while it
  waits or runs and *the one in use then* once it ended), *how far* (a bar while it
  runs; its count and time left as `progress_model.ts` words them, amber when nothing new came for a
  while), *began* (the time of day), *time* (how long it has run; an ended render, how long it took),
  and ⋯, a menu of its buttons (`MenuButton`). A tracked render that ended keeps its own row and is
  not listed again among the ended.
  A render asked again (TODO canvas 2026-12-19, 4; its line entry's `again`, see
  [generate](generate.md)) says what it renders under its line (`.jobs-again`, `AgainWhat` in
  `cells.tsx`): the asset's thumbnail, its pipeline by its title in bold and its words, on one line cut
  at its end; the pane has them as *pipeline* and *prompt*. Its way back is *its picture in assets →*
  (`#/assets?state=all&item=<id>`), never *open in generate →*: the tab open when it was asked is
  not where it belongs.
  Voices made or lines recorded ([sound](sound.md)) are jobs of the render line too: a mic where the
  first picture would be, their *kind* *voices* and *from* *sound*, their lines and where each stands in the pane
  (`PaneLines`), *runs on* the voice server, and *its lines in voices →*. Sound effects
  made (`effect`) are too: a note where the mic is, *sound effects*, and *its sounds in effects →*.
  The pane (`DetailsPane`, *job*, 340 px, folds as any; `pane.tsx`): the picked job's dot and title,
  the pictures it has made so far (a line entry's `pictures`, the first seven, and *3/8* while it
  runs with a known count), its bar and count, its facts (*kind*, *from*, *runs on* with the host's address, *line*, *began*, *where it
  is*), and its buttons in words, in their looks (the review's tonal *review 2 →*). Which buttons a
  row has, by where it is listed:
  - *running*: a render running on the render line (*pause* / *resume*, *stop now*, *view*), a
    recipe run walking its steps (*recipes line · step 2 / 5: render*; *open the run →* and *stop*),
    a dialog's renders while one renders, a dialog's task (*open*, *hide*, *stop*), and any other
    tracked job (*stop*, *view*). A render whose ComfyUI stopped answering stays here in the held
    colour, titled *… · waits for ComfyUI*, until ComfyUI answers again or the render fails (see
    [generate](generate.md)); so does a paused one (*… · paused*).
  - *here, on this page*: work the page does itself (`state/page_work.ts`,
    `beginWork(id, label, {total, canStop, open})` → `step`, `isStopped`, `end`): make moves' sheet
    build (*open*, and *stop*, heard between two moves: the frame sets made so far stay) and an import
    into the assets, counted in files (*stop* when it takes more than one request, heard between
    two of them: the files already sent stay). (A tracked job of the stage on screen is *here* too,
    for the pill; on the page no stage is on screen, so it is *running*.)
    A recipe run is listed whether or not the recipes place is on: off, its row has no button
    that opens it (a parked one has *stop* in place of *answer…*). A run a refine loop owns is
    never a row: the loop's session shows it.
  - *waiting on the line*: each render or run waiting its turn, with its place (*render line · number
    2 in line*) and *take it off*; so is a describe or a split waiting its turn on the render line
    (*describe · fox.png*, *split · cave.png*: a dialog's task, with *open*, or the job of a likeness
    check, tag suggestions or grouping by look, which waits when its describe does), whose *take it
    off* gives it up (the dialog's task ends as its *stop* does). Running, such a row has a plain
    *stop* (at once: there is no image to finish first), not the render's pause. A restart ends a
    describe or a split still in line (*cut off by a restart*), since nobody waits for it any more.
    A render a restart cut off is listed here too, after a
    reload as well, in the held colour: *cut off by a restart*, with the line's *resume* and a
    *take it off* that leaves what it had made; so is a dialog's row when one of its renders was.
  - *waits for you*: a dialog's renders that have ended (*ready*; or *stopped · 1 of 2 made*,
    *only 1 of 2 made*, or, in red, *1 failed*; its reopen button, *pick the clips…*, and
    *dismiss*), a task that ended (*see the steps…*; red when it failed), a job that ended with
    a problem (*view*, *dismiss*), a parked recipe run (why it waits, and *answer…*, which opens the
    run), and a line held after a restart or by ComfyUI going quiet (*rendering is paused*, *recipes
    are paused*: the held notes' *resume* and *clear the line*).
  - *ended* (with *ended today* or *all*): the line's ended renders (*render line · done · 14:02 ·
    16 images*).
  A render's row (running, or ended) also has *open in generate →*, which opens the tab it was
  asked in on its render step.
  A finished render's row (a render job that ended, or a variant's or an edit's renders: dialog
  words with `isReviewed`) leads with a tonal **review N →** while N of what its jobs made still
  waits for review (none at 0; `reviewButton` in `rows.ts`, counted by `useWaiting` in
  `shared/run_review.ts` as each ends and again when what waits changes). It opens the review of
  just those renders, `#/assets?review=1&job=<ids>` ([assets](assets.md)); the row's own button
  (*see the variants…*, *dismiss*) steps down to text. Make moves, change view, a cell's missing
  directions and a frame set's edit keep their reopen button alone: their renders are chosen in
  the dialog (TODO canvas 2026-11-16, R).
  The rows are read by `use_jobs.ts` (`useJobRows`, held by the shell so the pill and the page count
  the same ones) from where each kind of work already lives: `JobContext` (the tracked jobs, the
  render line and `shown`, the stage on screen), `dialogStrips` and `taskStrips`
  (`state/dialog_watch.ts`), `usePageWork`, and the recipes line (`recipe_line.ts`: `RecipeLineWatch`
  reads `GET /recipe-runs` every 2.5 s while a game is
  open, and hands on only what changed; with recipes off only the held line is said). A button that
  goes to a place (*view*, *review N →*, *open the run →*) leaves the page for it; a dialog's reopen
  (*pick the clips…*) first goes back where the page was opened from, so the dialog opens over that
  place (its result lands there: *insert* into the prompts step). *Open the run →* asks
  the recipes place for that run (`shared/recipe_run_ask.ts`), which opens its tab once its line has
  it. With nothing in it the page says *nothing is running* (*nothing has ended today*), *what has
  ended is in history*. Rows are drawn nowhere else: the toasts for finished sessions and tasks stay.
  The way back: the head's *←*, **Escape** (the `jobs` scope's fixed `back`, set aside while the
  history drawer is open over the page, which Escape closes first), Shift+J again and the pill.
  Opened from a place in this window it is one step back in the history, to the address it was
  opened from, query and all; after a reload, the game's steps. F1 on it opens the guide at the
  shell's *Jobs*.
- **The guide in the app** (design canvas 2026-11-16, TA + TC; `app/guide.ts`,
  `panels/guide_drawer.tsx`, `lib/guide_link.ts`): the guide's pages (`docs/guide/`, the one
  source the project site shows too; [its README](../../guide/README.md)), served by the
  workbench under `/guide/` (see Routes), in a drawer over the window's right edge under the title
  bar. A setting's `HelpTip` (a ? after its label: one or two sentences and *read more in the
  guide →*) opens it at the setting's section (`openGuide({page, anchor})`, an event the shell
  hears, as `openSettings`); the palette's *open the guide* (*app*) opens it at the overview.
  A step of a run that names its place (`` `→ generate` `` in `docs/guide/src/guide.md`) shows
  *open generate →* inside the app (design canvas YatM3Zmo, A): the frame hears the press
  (`panels/guide_frame.tsx`) and `takeTo` (`lib/guide_link.ts`) goes to the place and opens
  the drawer at the run the reader was on, so the guide stays beside the work, from the
  drawer and from the guide place alike. A place switched off does nothing.
  The ?'s sentences are that section's help line, the guide's own words (`> help: …` under the
  heading, gathered into `/guide/help.json` by the build, read by `lib/guide_help.ts` when a ?
  first opens and translated with `tw()`), so the popover and the guide never say it twice.
  `tests/ui/test_guide_places.py` holds every `{page, anchor}` the page names to a heading of the
  built guide, every ? to a help line, and the Czech help lines to the guide's.
  Asked again for the page shown, it goes back to the section. The page is an iframe of the served
  page, dressed as it loads: the app's theme tokens on its root (again when the theme changes),
  `guide_frame.css` hiding the site's bar and foot and marking the section opened at, links out of
  the docs opening a tab, Escape in it closing the drawer. Its head says *guide* and the page's
  name, with *open in a window ↗* (the same page in a browser tab, the site's side list and links
  with it) and close. It shares the edge with the two rails: opening it closes a rail open as a
  drawer, a rail opened closes it, a pinned rail stays under it. Its layer is over the dialogs
  (z 26: settings is one, and its ?s open the guide beside it), under the palette and a question;
  Escape closes it first. It never pins.

  **Moving and searching** (canvas 2026-11-17, T1): before the drawer's title, back, forward and
  the guide's start (`GuideNav`, `panels/guide_nav.tsx`). They follow where the page has been in
  the drawer, a trail kept by the drawer, not the frame's history (an iframe's entries are the
  window's, so its back could leave the app); back and forward put the page there in place of its
  entry, and the start is the overview. Its head also has *open as a page →*, which closes the
  drawer and opens the guide place at the same page and section. Under the head a search of the
  whole guide (`GuideSearch`, `panels/guide_search.tsx`): `docs/guide/build.py` writes every
  section of the app's and the tools' pages and every run to `search.json` (`page`, `anchor`,
  `title`, `page_title`, `text`, a run's `seconds`), served at `/guide/search.json` and read once
  (`lib/guide_search.ts`). What is typed is matched in the page, no library: every word in the
  section's heading or its words, a heading's hit first, at most 12. The hits drop down as the
  lists' list under *N places say “…”*, each its heading, its page and the words around the match,
  marked; ↑↓ move, Enter or a click opens the section, Escape closes the list (a second Escape
  closes the drawer); none found says *nothing in the guide says “…”*, and an index that could
  not be read *the guide could not be read* (`readOnce`, `lib/read_once.ts`, tried again by the next
  search field).

  **Help for where you are** (T2): each place's head (`PageHead`) and each step's head has a ?
  after its title (`PlaceHelp`, `ui/place_help.tsx`, *help for this place (f1)*), and F1 from
  anywhere, a field included (the shell keymap's `help`, which settings › keys can rebind; the
  browser's own help is not opened), opens the drawer at the page on the place shown
  (`openGuideHere()`, an event the shell answers with `guideHere` in `app/guide.ts`): in a
  project's steps the step's own section (`STEPS`' `guide` in `app/steps.ts`: the pipeline step
  `app-generate#pipeline-step`, the render step `#render-step`, prompts, pick, edit, sheet and
  scene their pages, animate its own), else the page nav.json's `guide` names for the place (the
  prompts place at `app-prompts#saved-prompts`, the guide place at the shell's *Help and the
  guide*); with no game open, the guide's runs. The places' pages are one table, nav.json, beside
  each place's label and icon, so a new place cannot come without its page;
  `tests/ui/test_guide_places.py` holds every place's and every step's page and section to the
  built guide. A dialog open over the page keeps its keys, F1 among them.

  **The guide as a place** (T3; `panels/guide_place.tsx`, `GuideView`): *guide*, a book, at the
  rail's foot under *game*, at `#/guide`, and `#/guide?page=<page>&at=<heading id>` for a page
  and section (the address's query, as a place keeps what it shows; the page writes it as it
  moves, in place, so a reload or a link comes back there). It cannot be turned off. A `PageHead`
  (the page's name, its ?, *the docs and the guide's runs*; then `GuideNav`, the search, 320px,
  its hits dropping down as in the drawer, and *open in a window ↗*) over the same frame the
  drawer shows (`GuideFrame`, `panels/guide_frame.tsx`: the dressing above), the full width. The
  one list of the guide's pages is the site's own, inside the frame (*guide →*, the overview, the
  app's pages under *make*, *kept*, *plan*, *around the app*, the tools'), the page shown lit by
  the site; a page chosen there is followed like any other, so the address and the head move
  with it (canvas 1Ds4D4v2, G2: the app's own side list beside it, the search, *start here*,
  *runs, with video* and *places*, said the same twice and is gone). The palette's *open
  the guide* still opens the drawer; *go to the guide* (*app*) opens the place.
- **A dialog that renders does not hold the window** (make from canvas 2026-11-15, 4A;
  `state/dialog_sessions.ts`, `state/dialog_watch.ts`, `app/session_dialogs.tsx`): edit with a
  pipeline, change view, make moves and the catalog's missing directions. Each is a *session*,
  `<kind>:<key of what it was opened on>`: what it was opened with, where it has got, and its
  renders by id. When it puts renders on the line it closes and a toast says *rendering 4 clips
  of Fire Mage. Carry on; they are followed in the title bar.* with the button that opens it
  again. The jobs page then has **one row for the session** (all its renders as one count, the
  one running now, then *ready*) with one text button, *pick the views…*, *pick the clips…*,
  *see the clips…* or *see the edits…*, which opens the dialog where it had got, from any place.
  When the renders have all ended a toast says so with the same button, unless the dialog is
  open: *…: the renders are ready* only when everything asked for was made, else how many did
  not run, *…: stopped; 1 of 2 were made* (a render stopped, or taken off the line while a
  restart held it), or *…: only 1 of 2 were made* (images failed inside a render that ended). The strip stays until it is
  dismissed or the dialog's work is finished (kept, built, or *close* on its last step), which forgets the session.
  Asking again from the original entry (the picture's *change view…*) lands in the session.
  A launched session is kept in the project's preferences (`dialogs.index`, `dialogs.<slot>`; one
  over 7000 characters, such as make moves with every move's text written out, is kept as text
  in up to six parts, `dialogs.<slot>` then `{parts: n}` and `dialogs.<slot>.<n>` each part,
  cut by what the server's 8 KB a preference weighs; past that it is not kept, and the launch
  toast adds *It is too long to keep over a reload: leave this page open until it is done.*),
  so a reload brings the strip and the dialog back; its
  renders are settled from the render line by id. One the line no longer holds is let go: taken
  off the line by the person, quietly; ended while the page was away and dropped from the
  line's list (it keeps the last 30 ended), with a toast, *…: 1 render ended while this page
  was away and is no longer in the line; what it made is in assets*. A session left with no
  render at all is no longer followed: no strip, and out of the preferences. The
  dialogs are mounted once, by the shell, over whatever place is shown; a place opens one
  (`openRotate`, `openMoves`, `openEdit`, `openDirections`) and never mounts it.
  An edit and a variant (both *edit…*) have no results step: their button leads to assets,
  *to review* ([assets](assets.md), the band over an edit's results). They are one session per
  pictures, `edit:<keys>`, whichever way its words were asked; the strip's title and button
  (*see the edits…* or *see the variants…*) follow what was asked (`asked.variant`). A
  `variant:<key>` or `look:<key>` session kept before 2026-11-20 has no dialog now: it draws
  nothing and the jobs pill passes it by. A frame set's edit
  (`openFrameEdit`, `shared/set_make.tsx`) is such a session too, opened again on its results
  (*make the set…*).
- **A dialog that waits for a model off the render line** (`state/dialog_tasks.ts`; gaps canvas
  2026-11-15, 7): steps from writing (story), prompts from the board, describe an image
  (prompts) and split a picture into layers (levels) are sessions too. The call is a **task** of
  the session (`useTask(id)`: `start(label, work(report), onDone)`; `report.step` says where it
  has got, `report.follow(jobId)` ties a line's job to it), so the dialog can be closed while it
  works: the jobs page has a row for it with **hide** while it runs (it leaves the pill's count
  and stays on the page, and the toast still says when it is ready), **stop**, and a dismiss once it has ended; a toast says
  *<what>: ready* or *<what>: failed* with the button that opens the dialog on what
  came back (*see the steps…*, *see the prompts…*, *see what it saw…*, *place the layers…*).
  Build sprites and normalise stay held: they are single quick requests, over before a dialog
  could be left.
  **A task never ends silently.** It lives in the page only, and its session is not kept (it
  never launches), so there are three ways it ends without an answer, each said:
  - **stop** on its strip: the request is aborted (`report.signal`, an `AbortSignal` every
    request of the work carries) and the job it follows is asked to stop; the toast says
    *<what>: stopped*.
  - **another game is opened**: every running task is stopped the same way before the server
    is asked to open it (`api.beforeProjectChange`, which waits for the task's work to end,
    so what it tidies is tidied in the game that asked), and each says *<what>: stopped,
    another game was opened*. Should a game be found open that this page did not ask for, the
    tasks are stopped as its sessions are read.
  - **a reload**, which ends the request with the page: what was running is noted in the
    tab's `sessionStorage` as the unload is asked for, and the page loaded next says
    *<what>: cut off by a reload; ask again*, once. The dialog itself is not brought back:
    asking again starts it afresh.

  **A reload asks first while the page holds work only it has** (`lib/unsaved.ts`): whoever
  holds such work says so once with `guardUnload(() => <is there any>)`, and while any does the
  page's `beforeunload` asks the browser to ask (its own question, the only one a page may put
  then; it shows once the page was clicked or typed into). The steps the story's writer wrote that
  nobody added yet (`panels/story/sentence.tsx`) and a description not inserted yet
  (`stages/prompts/describe_dialog.tsx`) are held in their dialogs' sessions; every form is held
  as below.

  **What is typed into a form outlives the form** (`createDrafts`, `lib/unsaved.ts`): one store a
  form, by the game and the thing the form is about, holding only the fields that differ from the
  thing as it is saved; `useDraft(store, key, start)` is the form's state read from it. A list
  (tags, sounds, a scene's layers) is held as what was put in and taken out, laid over the list as
  it is saved by then, so what another place saved into it since stays. Closing
  the form, or opening another thing in between, throws nothing away; saved, sent or made, it is
  forgotten, and so it is when the thing is removed, or what it belongs to (`forgetWhere`; an area
  or a frame set removed where the form is not known is told with `tellOwnerGone`); a frame set
  renamed keeps it. It lives in the page's memory and never in the browser's storage (some of it is a
  key), and a store says (`asks`) whether losing it is worth the question: words typed are, a
  choice made or the ask bar's words are not. A catalog character's form
  (`character_model.ts`), an area's and the catalog's drawers (a cell, its sounds, a background, an
  asset, a scene; [catalog](catalog.md)), and the dialogs *edit…*, *edit with a pipeline* (what is asked, and the
  result picked and the name typed), *a new variation* (its bar's sentence too, which is the
  dialog's words for *her picture*), *add your own prompts*, *add to the
  catalog* (what describe answers after it was closed lands there too), *an LLM connection* and *a
  ComfyUI host*. The ask bar, the redraw bar, a picture's sides and the name of a character's own sound are held
  the same way.
  Animate's unsaved drafts are not guarded yet. A change of language or of a feature reloads
  the page and so is asked about too.

  The server takes an aborted request as its page leaving (`web/leaving.py`): describe and
  split interrupt their ComfyUI prompt and keep nothing (no stored copy, no library entry, no
  event); the story writer's model call cannot be interrupted on its
  thread, so its answer is dropped unread. The prompts writer stops at its next prompt: its
  job is cancelled by a stop, and `POST /prompts/generate` takes its page leaving (a reload)
  as a stop too. Prompts from the board closes the tab it made when the writer fails or is
  stopped, so no empty tab is left. A reload in the middle cannot tidy up as it goes: a task
  notes what it made for nothing (`noteUndo(kind, value)`, in the tab's `sessionStorage`) and
  the page loaded next undoes it for the game it was made in (`registerUndo`, `undoCut`), so
  the tab is closed then.
- **ctrl+K** (`panels/command.tsx`, feature ideas canvas 2026-10-23, 13A): a box near the top that goes
  anywhere and does anything, from any place (the title bar's search opens it too), a field included (cmd+K too; a dialog open over the
  page keeps its keys). What is typed is asked of the server (`GET /search.json`: projects, catalog
  characters and assets, every project's frame sets, the library, saved prompts, a few of each;
  on the games page, with no game in the address, the projects and frame sets only; a catalog hit carries `feature: "catalog"` and `searchHits` in `lib/commands.ts` leaves it out
  while the catalog is off)
  and of what the page offers now (`lib/commands.ts`: a part of the page calls `useCommands(group,
  list)` while it is drawn; the shell offers the places, catalog tabs, the open project's steps,
  history, dark mode, the log and each settings tab, a build step its set bar's *this set ▾* and
  *+ import…* items under "on <set>"; a place's command carries its `experimental`, and the row
  ends in the mini badge). ↑↓ move, ↵ opens, Tab lists what can be done on the
  highlighted hit (a set or a project: open in pick, edit, sheet or layers, the last labelled
  *scene*), a leading `>` lists
  only what can be done. A file's path instead of words (`res://…` as Godot copies it, or whole on
  disk; `isFilePath`) lists what made that file under *made this file*, the nearest first
  (`GET /catalog/made-by.json`, [game](game.md)), or *nothing in this game says it made that file*. An
  address with `?find=<path>` opens the palette on that path, and the key leaves the address. A
  library entry or a prompt opens its place narrowed by what was typed,
  with that one open (the address is written before the place is drawn again). What was opened
  from here is kept (`command.recent`, shared) and shown first with nothing typed. A command that
  names a keymap action (`key: "board.fit"`) shows that key at its right, as bound now. No key hints
  (2026-12-20): no *ctrl K* in the field, no ↵ on the lit row and no strip of keys in the foot, which
  keeps only what is searched. The shell's
  own keys are the `shell` scope of the keymap: ctrl+K, F1 (help for the place shown), Shift+J (the
  jobs page, or back from it) and Escape closing the history rail (fixed); no place
  may reuse a shell key. The jobs page's Escape is its own scope's, `jobs`.
- **Starting and quitting**: from a checkout, `asset-workbench` serves from a console (Ctrl+C or
  the page's quit stops it) and opens the browser; `task run` (Windows) serves it on a free port in
  the window's development build instead (`scripts/run-window.py`), stopped when the window quits. Installed, *Smidja Studio* is a window of its own
  (`apps/desktop-shell`, Wails v3 over WebView2, [ADR 0008](../../adr/0008-desktop-window-wails-shell.md)),
  frameless, the page's title bar its caption (*Title bar* above; the splash and *could not start*
  have a caption strip of their own that drags, minimises and closes): it starts `desktop.py --shell` with no console, shows *starting…* until the server answers, then
  the page. A server that stops before it answers, or does not answer in 90 s, is said in the
  window, in the kept theme (the shell's own `failed.html`, not a message box): *Smidja Studio
  could not start*, what went wrong and the last 16 lines of `logs\desktop.log` (the error alone
  without a log), the log's path, and *open the log* (selected in Explorer), *copy details* (the
  error, the app's, Windows' and WebView2's versions, the log's tail), *quit* and *try again*
  (filled: the splash, and the server started afresh). Its buttons are heard only from that page
  (`about:blank` as sender and top document) and only while it shows. A tray icon (the logo) has
  *Open Smidja Studio* (also its click), then what runs in words, a line never clicked
  (*rendering 3 of 12 · fox girl run*, *render line paused · 2 renders left*, `/busy`'s words for
  other work, *nothing running*), *Pause the render line* / *Resume the render line* while the
  open game's line has renders left (`POST /renders/pause`, `/renders/resume`), *Open in
  browser*, *Open data folder* and *Quit*. The icon wears a dot: green while something runs,
  amber while the render line is paused with renders left, a prompt is held or ComfyUI is away,
  red when a render failed since the window was last opened or focused, or the server could not
  start; none when nothing runs. A server that stops answering `GET /health` for about a minute
  while it still runs (hung) turns the dot red, *the server does not answer*, with *Restart the
  server* where the window started it (the splash, then a new server). The tray asks `GET /busy` and `GET /renders` every 3 s while the
  server is up; the render line it says and pauses is the game's of the window in front, and
  *Open in browser* opens that window's page. A window per game ([ADR 0009](../../adr/0009-a-window-per-game.md)):
  the first window shows the games page (`/`) once the server answers, and each game opens in a
  window of its own at `/games/<id>/`. The page asks through `lib/shell.ts`: `game:open:<id>`
  shows that game's window, or makes one; `game:here:<id>` loads the game in the window that
  asked (a game another window shows shows that window instead); `game:games` shows the games
  window, the first window back as it when it went (`internal/windows` keeps which window shows
  which game). Every other message is heard for the window that sent it: its unsaved work, its
  file window, its caption; a theme paints them all. Closing a game's window asks first when its
  page holds work only it has (*Close* or *Keep working*), then it goes, and its game is let go
  (`POST /projects/close`) when no other window shows it; after the last game's window the games
  window shows, or, while something runs, every window hides into the tray (the icon's click
  brings the last one back). Closing the games window with no game open quits, or hides into the
  tray while something runs. On the splash or a failed start closing quits.
  The tray's *Quit* quits: when a window's page holds work only it has (`lib/unsaved.ts`) or `GET /busy`
  names something running, or a server that is there does not answer it, the window in front comes back and asks first (*Quit* or *Keep working*). The server's own quit ends the windows too. One runs at a time: a second start
  shows the window last in front. Started at sign-in (`--no-browser`) it waits hidden in the tray.
  Each window opens where its game's window last was, maximised if it was (kept by game in the
  home's `window-places.json` when it closes, hides or quits; the one window's `window-place.json`
  of before is read for a window with none); a place no screen shows any more is not used. The
  games shown in a window are kept in the home's `windows.json`, which `workbench-mcp` reads (written
  at every start too, and only by the window whose server `desktop.lock` names); a page
  that moves to another game by itself (a folder opened in it) says so (`game:shows:<id>`).
  Started with `--open <Godot project's folder>` and, at will, `--find <res:// path>` (the Godot
  addon does, the app running or not) it shows that project's game in its window, else in the games
  window, else in a new one, at `#/game?tab=godot&find=<path>`; the page of a window already open
  moves there without loading again. A project not listed is listed first, its `.gitignore` left
  alone; a folder without `project.godot` only brings the window last in front. The home's
  `desktop-app.json` (`{"exe", "version"}`, written at each start; a window attached to a checkout's server
  leaves one whose program is there) says which program to start.
  In the window every *choose…* of a `FolderField` (and *choose files…* for a workflow, a video or a
  program) is the system's own file window, opened at the path shown (`lib/shell_pick.ts` posts
  `pick:<json>`, `internal/pick` reads it, the answer is a `smidja:picked` event); a field that
  opens on choosing (`open`: the sources' *+ add a folder…*, the pipelines' import) opens that
  window at once. The page draws no folder list of its own (dialogs canvas 2026-12-19): in a
  browser, which the system's window cannot reach, the path is typed and *choose…* is not shown.
  In the window a link meant for a new window (`target="_blank"`, `window.open`), or a plain link
  to another site, opens in the user's browser (`lib/shell.ts`), and one of the page's own clicked
  with Ctrl, Shift or the middle button opens in the window (WebView2's new window would be bare); WebView2's own right-click menu
  shows only on text being edited or selected, and a file dropped where no drop well takes it is
  refused instead of opening in place of the page (`lib/window_guards.ts`). WebView2's browser keys
  (F5, Ctrl+R, Ctrl+P, Ctrl+F, zoom, back) and swipes are off (Wails' own settings); downloads save to Downloads with WebView2's own bubble. The
  window's title bar wears the theme painted (`--bg-bar`, `--text-primary`, `--border-strong`),
  told by `lib/shell.ts` at start and on each change of `<html data-theme>`, and the next start's
  splash begins in the last one.
  On Linux (WebKitGTK through Wails; checked on X11 in a container, not yet packaged) the same
  window: the page posts through `webkit.messageHandlers.external`, found by its top document only
  (`lib/window_host.ts`), and the window reads every message as the top document's (WebKitGTK names
  no frame); the shell's own pages are `wails://` there, not `about:blank`. The caption's drag and
  rim are GTK's own move and resize (Wails' `wails:drag`, `wails:resize:<edge>-resize`). Closing
  hides into the tray only while something shows tray icons (a `StatusNotifierWatcher` on the
  session bus); without one (GNOME with no AppIndicator extension) closing quits, asking first as
  *Quit* does, and a start at sign-in shows the window. A logout, a shutdown or a kill (SIGTERM,
  SIGHUP, SIGINT) stops the server and quits, asking nothing. The server runs in a process group
  of its own; a killed window takes the server with it (`Pdeathsig`), but not what the server
  started; a restart or a failed start ends
  the group (SIGTERM, then SIGKILL after 5 s), and quitting kills what is left of it. Downloads
  land in the desktop's Downloads folder, WebKit's own doing, with no bubble. On Wayland a window's size and
  whether it was maximised come back, not its position, which the compositor decides.
- **Toasts** (`ui/banner.tsx`, `useBanner()`): messages drop from under the title bar, top centre,
  over the page. Info and done leave after 6 s, warn after 10 s, an error stays until its × (hover
  holds them all). One may carry an action (*undo*, *show*). The same message again counts up
  (×N); past three the oldest fold into *+N more · clear all*. Callers say the kind
  (`showBanner.done(…)`, `.error(…)`); a finished thing is *done* (a tick), not *info*. A toast
  with a `key` is changed in place by the next show of that key (the server's *not answering*
  becomes *answers again*, refine's notice the next loop's). The stack is an `aria-live` region
  that is always there; an error is also an `alert`.
- **Long work has a clear start** (long-work canvas 2026-12-18, A). Work that takes a while says so
  the same way everywhere:
  - **The working toast** (`showBanner.working(text, {progress, detail, action})`): a turning ring,
    the words of what runs (*opening deer-walk…*), a bar when how far is known (a sliding one
    while it is not), a count, and *stop* when the work can stop. It stays until its caller takes it
    away; it never counts up. `workingWhile(toaster, text, promise)` shows one only once the
    promise has run 400 ms, so a quick answer never flashes. Openers say it: a frame set
    from assets or the catalog, a version made current, a copy, the renders, a set redrawn,
    renders added to a set, a board exported or brought back. Another game opens under the opening
    cover instead (above).
  - **A tracked job no place on screen shows** (`state/working_toasts.tsx`) is a working toast, keyed
    by the job, while it runs: picking frames from a clip, keeping many pictures,
    a board's describe. The place that shows its own job (`useJob`), a job its caller says (`isSaid`:
    the frame places' measuring) and the render line (generate, the jobs page) do not; it goes when the job ends, and what it made is said by its caller.
  - **The button pressed** keeps its look (`aria-busy`, a ring before its words) and takes no
    second press: `useAction`'s `busy` on a primary button, and `run(task, {pending})` for a
    working toast too.
  - **One wait has one sign** (canvas *One loading sign*, C and D). A place with nothing on screen yet
    says it under its own anvil, with the bar and the count, and no toast; with something on screen
    it is a toast, one from the click to the end ([build](build.md)).
  - **A place still reading** shows `Loading`, the small anvil in the middle of its room over what it
    reads (*reading the frames…*), never its empty state. Inline and in a slot a ring turns beside the words instead.
- **Server not answering** (`state/server.tsx`): the page asks `GET /health` every 5 s (3 s while
  it is down, never while the tab is hidden). Two missed asks in a row (4 s each at most) open an
  error toast, *the workbench server is not answering*, with *check again*; it stays until the
  server answers, then gives way to *answers again*. A × keeps it shut until the next time.

## State
- **A request names its game** (ADR 0009, steps 1-4). `/games/<id>/<route>` is `<route>`
  answered for the listed game `<id>`: `web/game_scope.py` finds its studio (opening it when it
  is listed but not open; `project.missing` otherwise), serves
  the request on it (`Registry.serving`) and strips the prefix, so the routes keep their paths.
  Every reader of "the game" asks the request's (`Registry.current()`, `request_studio`): the
  catalog's file and the history (`server.py`), the preferences' game half, the levels'
  workflows, the frame sets' overview, the catalog links' order, lineage, `Registry.known()`, the
  game the audit trail records. The server keeps no open game for every window (no
  `Registry.active_id`; `GET /projects.json` names none); the catalog's file is found by the
  request's folder (`GameDatabase`, `registry.requested_folder()`, the home's outside a request).
  Lineage is asked by
  folder (`lineage.default(folder)`, the home's with none) and a route's library is held to its
  game's folder (`get_gallery`, `pinned`). An address the server writes into an answer (a level's
  pictures, an item's history thumbnails) goes through `game_scope.address`, which puts the
  request's prefix before it, so the picture comes from the same game; a test refuses one written
  by hand. The sync bus names each event's game, and `/sync/stream` under a prefix tells only
  that game's ([sync](../sync.md)). `POST /projects/close {id}` lets a game go when its last
  window closes (the desktop window posts it): its studio and its catalog let go of their files
  (so its folder can be moved or deleted; removing a game does too) and it stays
  listed; one with renders or recipes running stays open until they end (`closed: false`,
  `running` says what), and a request under its prefix opens it again. A game route asked
  without the prefix is refused, 409 `game.unnamed`; the page sends it on every one. Another game's
  library and saved prompts, to copy from, are read under its prefix
  (`/games/<id>/library.json`, `/games/<id>/prompt-library.json`, `…/library/thumb/<entry>`).
  The routes of no game (`NO_GAME` beside the middleware) never need it.
- **The page's address names its game** (ADR 0009, step 3, the page's half). The page is served
  at `/games/<id>/` (its places stay in the hash, `/games/<id>/#/board`) and loads its own files
  from the root (`/app.js`, `/style.css`, the import map's `/vendor/`), so they are one copy
  whichever game. `lib/api.ts` reads the game from the address (`addressGame`) and builds every
  game route's address under its prefix (`addressOf`): every fetch, the sync stream, and the
  image and download addresses it hands out (`thumbUrl`, `imageUrl`, …; the build steps' in
  `stages/build/api.ts` through the same helper). The routes of no game stay unprefixed: the page
  keeps the server's `NO_GAME` list, and `tests/ui/test_game_addresses.py` holds the two equal
  and refuses a game route spelled anywhere but the two wire modules. `/` names no game: it is
  the games page, whatever another window shows (an old `/#/…` bookmark lands there). Opening a
  game (a card, the game's menu, the palette, a lineage, a folder) opens it on the server for this page
  alone (`POST /projects/open` moves no other window) and moves the address to the game's, the
  hash and query kept (`history.replaceState`); the sync stream opens again under the new
  prefix; closing the game shown moves it to `/`. Back or forward to an entry of another game
  (or of `/`) loads that address whole. The list's game shown (`is_active`, `active`) is the one
  the address names (`projects.list`), so two windows on two games each read and write their
  own, and none is moved by another: the server's old `X-Game` check (`project.changed`) and the
  page's *another window opened another game* warning are gone.
- **The address** is the route: `#/projects[/<id>]/generate[/<step>]` and
  `#/projects[/<id>]/{edit,sheet,layers}[/<step>]` with a step's name (`render`, `scene`; the
  old `compose` view still opens, on edit unless its step says another), `#/catalog[/<tab>]`,
  `#/assets`, `#/prompts`, `#/board`, `#/game[?tab=<tab>]` (the old
  `#/disk` lands on its first tab), `#/levels[?level=<area id>]`, then `?key=value` for what a page keeps (the assets' state, search,
  sort and open `?item=`; `?edit=<id>` is the edit page of that picture, pushed so Back returns
  to the viewer). The old `#/library` opens the assets on what is kept, and the gallery
  step (`.../generate/gallery[?image=]`) the assets on everything, its image the open item, and
  the frame sets place's `#/framesets` the assets' frame sets chip
  (`#/assets?state=all&kind=frameset`) (`respellOld` in `lib/route.ts`). The path is the App's, the query is the page's. `?stage=` is an
  alias for a step. Back and forward work (`hashchange`). Older `#/projects/.../catalog` links still open it,
  and so does `#/projects[/<id>]/workflow/<step id>`: it is respelled in place, keeping its query.
  The App writes the path only over an address it wrote or took in itself (`routeSeen` in
  `app/route_sync.ts`), and once a `hashchange` names another place, only for that place (`adopting`): a
  write for the page as it was (a catalog tab read late, after the address had moved) once put
  `#/catalog/<tab>` back over `#/assets?state=kept`, losing the query.
  The router's tables (the plain places, the aliases, each place's path, the halves' views) are
  read from `navItems()` on every call, so they hold only the places turned on: an address to a
  place that is off names nothing, and the page falls back as for any unknown address (no
  redirect, no toast). `setPlace` in `app/place.ts` opens only a place the router knows (`isPlace`).
- **Feature flags** (settings › features). `feature_registry.py` lists every feature once (one
  `Feature` per place, `kind` "place", and a part of a place, `kind` "part" under its `parent`: the
  board's chat, `board-chat`, experimental, and its web search, `web-search`, experimental, off
  by default and enabled only with the chat; Comfy Cloud, `comfy-cloud` under generate,
  experimental and off by default, since it was written from the cloud's published API and never
  tried against it; the sound place, still `voices` by its id, which requires the catalog,
  experimental and off by default while they are being built; the sounds nobody says, made
  by the same server, `sound-effects` under the sound place, which requires the catalog and the voices,
  experimental and off by default; all added in 1.0.0), with `libs/workbench-flags`.
  The levels and the story stand on the catalog (a level is one of its areas, a step is where
  its characters are, what a step owes is made there), so each `requires` it: with the catalog
  off they are not enabled, whatever their own switch, and their rows in settings › features
  say *off while catalog is off* after the hint (as web search's does with the chat off;
  `heldBack`, from the answer's `blocked_by`). A hand-off into the catalog is offered only
  while the catalog is a place (`isPlace("catalog")`, the router's own question, which is how
  assets and the board ask too): the set bar's *this set ▾* has no *assign to catalog…* while
  it is off. Their
  switches are `settings.json`'s `features`, only what differs from a default, changed only through
  `POST /features` (`services/feature_service.py`; the settings form refuses the key). The page reads
  `GET /features.json` once, before it reads the address (`await loadFlags()` in `app.tsx`,
  `state/flags.tsx`); until it answers, or if it does not, every feature is on. A change reloads
  the page, as a language change does. Components never know about flags: an entry of a registry
  is tagged `feature: "<id>"` in data (nav.json's items, the board chat's entry in `panels/board/chat_entry.ts`, the palette's commands in `lib/commands.ts`,
  `lib/keymaps.ts`'s key scopes, the server's search hits), and `withFeatures`/`enabledOnly`
  (`lib/flags.ts`) are applied once, in the registry's accessor (`navItems()`, `commandsNow()`,
  `searchHits()`, `loadKeymap()`), so the rail,
  the router, the palette and settings › keys and › behaviour get lists in which an off feature
  does not exist. The same accessors hand the feature's marks back joined on (`withMarks`:
  `experimental`, `added_in`, from the same answer), so `navItems()` (and `placeItem(id)`, what a
  place's `PageHead` is given as `place`) answers each place with them, and the rail, the palette's
  place commands and the head read them off the item as they read its label. `tests/ui/test_flags_boundary.py` holds who may import the flags. The server
  filters its own lists the same way (`FeatureState.filter`: the settings dialog's rows, by a
  `Setting`'s `feature`), and marks a row whose feature is experimental (`experimental`,
  `added_in` in `settings.described`; the page draws the `ExperimentalMark` badge after its name:
  Comfy Cloud's *API key*, web search's rows); its routes do not check flags, but for what a
  model may reach and what ComfyUI is sent: a board
  chat line with the web is refused while `web-search` is off (`board.chat.web_off`), the
  recipe tools are offered to the chat and to agents only while `recipes` is on
  (docs/spec/agent-tools.md), and while `comfy-cloud` is off `ComfyService` (one place, the
  settings it makes every client from) reads no key and sends none, whatever the keyring holds,
  asks even `cloud.comfy.org` as a ComfyUI of one's own, and says a host that asks for a key as
  any failure (`upstream.comfy`), never `comfy.key_refused` or `comfy.key_needed`. A key stored
  stays in the keyring and goes out again once the feature is turned back on.
- **Per project**, in `<project>/.asset-workbench/`: `prompts.json`, `render_queue.json`, `images.json`, `recipe.json`, `looks.json`, `tabs.json` (the generate tabs; tab 2 and on keep their prompts, pipeline and recipe under `tabs/<id>/`),
  `pipeline.json`, `refine.json`, `preferences.json`, `sources.json`, `board.json` and `boards.json`
  ([board](board.md)), `references.json` (the library entry each copy in `references/` is,
  [assets](assets.md#item-history-lineage)). Declared once in `projectdir.STATE`
  (`projectdir.py`); state files left loose in a project from before the folder existed are not
  read.
- **The game's** `catalog.sqlite3` and `lineage-thumbs/`, in its `.asset-workbench/`: the catalog, the
  prompt library, the library and item history (`GameDatabase` finds the request's game by its folder), and
  `sources.json`, its footage folders (`sources.py`).
- **Paths in these files** are kept the same on every system (`stored_paths.py`): inside the folder
  they are kept from (the game's work root; for `projects.json` the game's folder, then its work
  root) relative with forward slashes, else absolute with forward slashes (`C:/games/hero`). So are
  `images.json`'s files and a set manifest's `source.path`. A value written before (native, with
  backslashes) still reads and takes the new form on the next write; one made on another system
  (`C:/...` read on Linux) reads as that path, missing, never as a folder inside the game.
- **The home** (`ASSET_WORKBENCH_HOME` moves it): settings, `projects.json`,
  `audit.sqlite3` (the audit trail, [log](log.md)),
  `catalog.sqlite3` (every project's activity log, `activity_events` keyed by project folder, see
  *Events* below; and the catalog files' tables for when no game is open, plus the shared rows of
  before games, left as they were), shared preferences.
- **Preferences** (`GET/POST /preferences`, `lib/prefs.ts`) hold what is shared across projects (the
  pins of history and jobs, the catalog tab, view modes, what the history bar has shown per project:
  `activity.seen`);
  `localStorage` is only read where a choice was kept before it moved to the server. The colour
  picker's recent colours are a shared preference (`colour.recents`).
- What must go on when no window shows its game runs server-side, per project: the render line and
  the refine loops.
- The server binds loopback only (`workbench-core`).
- **The installed app** keeps `desktop.lock` (the running one's port) and `logs/desktop.log` (what a
  console would have shown; past 1 MB a start begins it afresh and keeps the last as
  `desktop.log.1`) in the home, and the window's own crashes in `logs/desktop-shell-crash.log`. A lock whose port no longer answers is taken over.

## Events
The activity log's events are the typed models of `libs/workbench-events`: one class per kind
(`Prompts`, `Rendered`, `Picked`, ...), each a flat row of `kind`, UTC `at`, `v` (the version of
that kind's shape) and its own detail. Routes record them with `studio.events.record(Rendered(...))`;
sprite-workbench's saves record theirs through `EventSink`, and `BuildFlow` stamps the frame set on
them. `EventLog` reads rows with `parse`, which upgrades older ones (a row without `v`, from before
the schema, is version 1) and keeps a row it cannot read untouched, and writes them back with
`dump`, so a project's file reaches the current shape the next time it records. A new kind is a
class there plus a `SHAPES` entry here; `tests/core/test_events.py` fails until both exist and
until the API's `events.yaml` is regenerated from it.

## Routes
`features/core/routes/`: `projects.py` (list, closed, summaries, activity, previews, add, a folder's
Godot read and move, the game in a Godot project's folder for the addon (`GET /projects/godot/link`), rename, remove, close, open), `sources.py` (the open game's footage folders), `games.py` (copying another game's library
entries and prompts; the reading is under its prefix), `state.py`, `events.py`, `progress.py`, `settings.py`, `checks.py`
(`GET /checks`, `POST /checks/{id}/run`, `PUT /checks/{id}`: settings › connections' checks), `features.py`
(`GET /features.json`, `POST /features`: settings › features), `about.py` (`GET /about`, `POST
/about/open`: settings › about the app), `preferences.py`, `editors.py`,
`health.py` (`GET /health`, liveness), `updates.py` (the update check), `quit.py`, `static.py`, `audit.py` ([log](log.md)), `search.py` (the
palette's `/search.json`), `guide.py` (`GET /guide/<path>`: the built guide, read-only, outside the
API schema like static's files). The built guide, `docs/guide/html/`, is served as it is laid
out, so a page's `../style.css` and `../assets/` resolve: `/guide/docs/app-generate.html`, and
`/guide/help.json`, the help lines, and `/guide/search.json`, the search index. Only what is inside that folder is served, judged by where a
path resolves (the generator and its sources sit beside it); anything else, or a page that is
not there, is 404 `no_route`. An HTML page goes out without its Google Fonts links (the app asks
nothing of the web for its own pages). An install reads the copy the installer puts in the
package (`asset_workbench/guide/`); a checkout reads the repository's `docs/guide/html/` above
the package. Nothing imports from `docs/guide/`: the files are read, never run.

## Code map
- `static/app.tsx` (the entry: flags, the shell's keys, providers), `static/app/` (the shell: `app_shell.tsx`
  the layout, `shell.ts` its state built from `activity`, `settings_dialog`, `update_notices`, `projects`,
  `place`, `stage`, `stage_follow`, `route_sync`, `navigation`, `generate_tabs`, `review` and `commands`;
  `steps.ts`, `start.ts`, `stepper_model.ts`, `activity_seen.ts`, `title_where.ts` pure; `game_switch.ts` and
  `open_game.ts` another game and a folder opened; `title_bar`, `game_menu`, `game_window_dialog`,
  `dialogs`, `held_note`, `recipe_held_note`, `project_stepper`, `place_views` and `step_views` draw),
  `static/lib/{route,prefs,api,hooks,commands}.ts`, `static/panels/*` (`command.tsx` the
  palette, `places.ts` the rail, `stepper.tsx` the stepper), `static/lib/nav.json` (the rail's items), `static/stages/{landing,open}.tsx`
- `static/ui/experimental_mark.tsx` (the experimental mark, three sizes), `static/lib/settings_link.ts`
  (`openSettings(tab)`, the event the shell opens settings on)
- `static/ui/help_tip.tsx` (`HelpTip`, a setting's ?), `static/lib/guide_help.ts` (`useHelpLine`,
  its sentence), `static/lib/guide_link.ts` (`openGuide`, `guideUrl`), `static/app/guide.ts` (`useGuide`), `static/panels/guide_drawer.tsx`
  (`GuideDrawer`), `static/guide_frame.css` (the docs page dressed in the drawer),
  `features/core/routes/guide.py`
- `static/lib/flags.ts` (`withFeatures`, what is off; `withMarks`, experimental and added in), `static/state/flags.tsx` (`loadFlags`,
  `FlagsProvider`, `useFlags` for settings › features), `static/panels/features_section.tsx` (the
  section, its rows and its search rows); `feature_registry.py`,
  `services/feature_service.py`, `libs/workbench-flags`
- `static/state/progress.tsx` (job tracking; its parts `progress_{model,store,line,track,controls,context}.ts`
  and `jobs_pill.tsx`; `page_work.ts`, the page's own work), `static/panels/jobs/` (the jobs page's rows: `use_jobs.ts`, `rows.ts`, `dialog_rows.ts`,
  `line_rows.ts`, `recipe_line.ts`, `ended_rows.ts`; the page: `page.tsx`, `states.ts`, `table.tsx`, `line_head.tsx`,
  `cells.tsx`, `facts.ts`, `pane.tsx`, held by `app/jobs_page.ts`), `static/ui/rail.tsx`,
  `static/state/{comfy,checks,server,updates,refine}.tsx` and `status_sources.ts` (the status panel's registry;
  `app/status_panel.tsx` and `app/status_feeds.ts` the status panel and built-in rows;
  `app/shell_status_bar.tsx` and `app/status_bar_items.ts` the status bar and its items;
  `lib/place_status.ts` a place's line; `lib/window_frame.ts` the desktop window's caption) (with `refine_model.ts`, `refine_loops.ts`), `static/ui/*` (dialog, banner, icons, icon_button, nav_rail, tab_strip,
  page_head)
- `static/panels/about_section.tsx` (settings › about the app), `services/about.py`,
  `features/core/routes/about.py`; tests `tests/core/test_about.py`,
  `tests/e2e/core/test_settings_about.py`
- `projects.py`, `projectdir.py`, `events.py`, `activity_days.py`, `keystore.py`, `settings.py`,
  `settings_registry.py` (every setting: default, check, file or keyring), `preferences.py`, `services/{registry,settings_service,progress,updates,search_check}.py`, `features/core/editors.py`,
  `checks/` (the connection checks: `__init__.py` the generic registry and scheduler, `kinds.py` the workbench's)
- `desktop.py` (the server for the window, `--shell`; `scripts/run-window.py` shows a checkout's in it, `task run`), `lib/shell.ts` (the
  page in the window), `features/core/routes/busy.py`, `apps/desktop-shell/` (the window: Go,
  Wails v3), `installer/` (the bundled Python, the window and the setup exe; see its README)
- Tests: `tests/core/`, `tests/e2e/core/`, `tests/ui/test_nav.py` (nav.json's items and icons),
  `tests/core/test_checks.py` and `tests/e2e/core/test_checks.py` (the connection checks),
  `tests/core/test_features.py`, `tests/e2e/core/test_features.py`, `tests/ui/test_flags_boundary.py`,
  `tests/e2e/core/test_experimental_mark.py`, `tests/core/test_guide.py` and
  `tests/e2e/core/test_guide.py` (the guide served, a ?, the drawer, the palette's entry),
  `tests/ui/test_guide_places.py` (the places the page names in the guide, the help lines and their
  Czech).

## Decisions and open
- 2026-11-23: Anthropic on its own API (ADR 0001 phase 3, Gemini still put off): a provider
  names its `api`, and `services/llm_models.py` builds an `AnthropicModel` for it. What a model
  can do is written down once, `model_catalog.json` (families matched by id, each with its
  source), read by workbench-llm's `ModelCatalog`; it replaced the id guess for *sees*. The page
  shows none of it yet: a canvas for capability marks in the picker and settings › LLM is open.
- 2026-11-16, TODO canvas (2), row H, HB built: no *checks* section (HA); each connection's row
  on settings › connections takes its interval and says its last answer. A failure is HC's mark
  beside ComfyUI's and one toast. The registry underneath is generic (a check is a provider's,
  the scheduler knows none), in the app's base and stdlib only. Defaults: a hosted LLM and Tavily
  are never asked by themselves (a run may be billed), the rest are. Open: HA's *when a check
  fails* choices (nowhere to live in HB); the describe pipeline as a check; the answers are kept
  in memory only.
- 2026-11-04, experimental tag canvas (1A + 2C + 3A, built on 4A): the rail's flask in the corner,
  the head's badge that explains itself in a menu (no strip that nags every visit), the palette's
  trailing mini badge, all one `ExperimentalMark` in warn (settings already used `badge warn`;
  `docs/design/decisions.md`). nav.json is unchanged: the marks come from the server's feature
  list, joined on where the places are handed out, so no component asks a flag. The palette has
  no per-feature settings row; a feature's settings hit is settings' own search, which draws the
  same `FeatureRow` with the full badge.
- 2026-11-03, feature flags (plan `workbench-features-plan-2026-11-03`, user's answers): only the
  catalog, levels and story can be turned off, levels and story experimental, all on by default;
  every row says "added in". A place turned off is not reachable at all: the router's tables are
  built from the places on, so its address is an unknown one, not a redirect with a toast; its
  keys and behaviour rows are hidden too. Things are tagged, not components: the flags are applied
  where a registry is read, never asked in JSX. The library is `workbench-flags`, so its name does
  not clash with the `features/<area>/` folders; the page's word stays "features". Built: the
  library, the server (registry, service, routes, codes, schema) and the page's plumbing.
- 2026-11-03, features canvas (F1 over F2, F3): settings › features lists every place, the fixed
  ones too with a locked switch (`Switch locked`), so the section also says which cannot be turned
  off; every row says *added in*. The palette's search hits are tagged on the server (a catalog
  hit names `feature: "catalog"`) and filtered on the page, in `lib/commands.ts`'s `searchHits`,
  beside the commands: the server's routes stay flag-free, and what the page shows off is decided
  in one place, by the same `withFeatures` the rail and the commands go through.
- 2026-11-03: a field typed into and not yet kept is one that differs from the settings the form
  was last filled from, not from the settings just arrived. Compared with the new ones, a save
  that answered after the dialog had closed and opened again (the save on close, under load) made
  the reopened dialog keep the old value as if typed, though the server had the new one.
- 2026-10-31: the compose badge (*N frame sets not picked yet*) counted any set with no `picked`
  event among the latest 50 events, so sets that never need a pick (made from another set:
  resized, background removed, mirrored, copied, edited; footage folders) counted forever, and a
  set picked before the window, or cut out without a pick, counted again.
  It reads `waits_for_pick` from the server now, worked out from the pick, cutout and sheet
  folders the build steps read (`tests/frames/test_build.py`).
- 2026-10-28: settings are described once, in `settings_registry.py` (a `Setting` each: default,
  check, `store` file or keyring, and for a secret the file setting that scopes it). The file's
  defaults, `SettingsService.update`'s checks and `POST /settings`'s body are read from it, and
  `SettingsService` owns both stores (the keyring rollback moved there from the route). Keyring
  entries keep their names (`llm:<provider>`). Preferences stay a free key/value store.
- 2026-11-15: a described row may carry a `group` (rows of one group are drawn under its title,
  after the section's ungrouped rows) and the kind `chips` (any number of its options on, at least
  one: `ChipGroup`, the last one on stays on; the server's check is `some_of`, refusing
  `settings.not_among` and `settings.none_on`). The first are settings › assets › *import*:
  `import_kinds` (*import takes*: pictures, sounds) and `import_list_first` (*list the files
  first*), which the assets place reads (`docs/spec/sections/assets.md`, Import from disk).
- 2026-10-28: the settings page draws the server's settings from the registry, its look unchanged
  (every section and search compared pixel for pixel before and after). `GET /settings.json` sends
  `described` (key, section, label, hint, kind, options, wide, in the registry's order); a row's
  control comes from its kind (text, folder, choice → SelectBox, switch). The rows drawn their own
  way stay by id in `panels/settings/settings.tsx`: the host with its test, the provider cards, the key, the
  target model (named from the server's forges, `GET /forges.json`, as the prompts stage's writer
  is), and the page's own rows (programs, theme, language, check now, forges: settings › LLM's
  list of forges with *import forge…*, docs/spec/sections/prompts.md), each placed after the row it follows. The registry's words are
  English the page translates; `tests/ui/test_i18n.py` asks the Czech for them. The log switch is
  named by its row, as the behaviour section's switches are.
- 2026-10-22: the activity log moved into `catalog.sqlite3` (revision 0009: `activity_events`,
  `activity_counts`; `catalog/repository/activity.py`). Recording an event was two whole-file JSON
  rewrites with an fsync each; it is one insert, and the log is no longer capped (`/events.json` answers
  the latest 50). The landing calendar is a query over the counted events. Each project's old
  `events.json` and the home's `activity-days.json` were brought in once: the counts became
  `activity_counts`, and the events they had counted came in `counted=False` so no day counts twice.
  Every user of the file shares one `CatalogDatabase` per path (`catalog_database.shared`).
- 2026-10-22: the one-time imports of the old JSON (activity, library, saved prompts) and the
  sprite-workbench migration are gone; those files are no longer read. A home older than that must be
  started once with an earlier version.
- 2026-10-22: activity events got a schema of their own (`libs/workbench-events`), versioned per
  kind and upgraded on read; no migration step. The wire shape is unchanged but for `v`.
- 2026-10-22: a third theme, plum dusk (canvas "Third theme", board D1), is the default. Settings
  picks the everyday theme; the title bar only turns dark mode on and off. The global preferences are
  `theme` (`dusk`/`light`) and `dark_mode`; a `theme: "dark"` saved before reads as dark mode on.
  Selection stays blue (`#7A9CF5`), and the checker behind pictures stays plum; a neutral-grey
  backdrop setting (board C) is open.
- Title bar: since v6.0 project tabs span the window under the title bar, in every place (the library
  pinned-tab option A was superseded; the tabs went 2026-12-20, below). Redesign A (scope groups) built.
- Open step removed; B (`+ open` on the tabs, projects only) with an open dialog and closed projects built.
- Activity rail slide: A built (4111172).
- 2026-10-25, idea board canvas (https://claude.ai/artifact/8JrGvQe8wsNAQjRyfEwaoS): R2, the board
  first on the rail and the flow marked, built ([board](board.md)).
- 2026-10-26, places rail canvas (https://claude.ai/artifact/MtdcLB4eK1paCyf2v1sJib): prompts sat
  among the flow's outputs. C picked: the rail in three named runs, *make*, *kept* (prompts, library,
  frame sets, in the flow's order) and *plan*; the rule under compose gave way to the headings.
  Not picked: A (prompts in the flow), B (the order alone), D (stores in a tray under their step),
  E (prompts as a library tab).
- 2026-11-01: the *kept* run reads assets, frame sets, prompts (was prompts, library, frame sets):
  assets is where a render is reviewed and kept, so it heads the run; prompts are opened least.
- 2026-10-26, settings redesign canvas (https://claude.ai/artifact/HLF4jLPHjhvrataCBzfEX1): the
  dialog hand-rolled its captioned fields, its test boxes and the folder fields. Picked: 1B″ (a side
  list with a search across sections), 2B (the connection status at the end of the host field;
  folders through the shared `FolderField`, as the other file dialogs pick them), 3B (provider
  cards), 4B (theme swatch cards and a dark-mode switch), 5B (programs as one table with a ⋯ menu
  per row). Not picked: 1A (merged tabs), 1C (one page), the status box under the field, the
  provider dropdown, the segmented theme, the programs' row buttons. `TestRow` is gone.
- 2026-10-24, project = game canvas (https://claude.ai/artifact/3bsctbMVcF6YnRjPmXVsRh): the
  *projects* place split into **generate** and **compose** with a hand-off and a count (R-C), the
  steps renamed render and scene (N1). The tabs and the activity button are live in every place.
  Then the project became a game (G1-G4): every place is scoped to the open game, the catalog, library,
  prompts and history live in the game's own `catalog.sqlite3` (not a project column in a shared
  one: no table rebuilds, no filter to forget), footage folders are its sources, the landing has no
  rail, and a one-off merge splits the old shared catalog. Row S as drawn: the library, frame sets
  and prompts show one game, with *copy from another game…* in the library and prompts.
- 2026-10-23, TODO canvas (https://claude.ai/artifact/HgppAxDjc6D1BtUgLLUATV): the job strip along the bottom covered the pick and
  gallery grids and the log, so running jobs became a pill in the title bar's row (1C, placed in the
  row rather than over it), and the one-at-a-time snackbar became toasts under the title bar (7):
  kinds, ×, an action, a count, errors kept. Refine's notice and the prompts' undo are toasts now.
- 2026-10-23, same canvas (5A): dialogs come in three sizes, small 480 × auto, medium 880 and
  large 1120, both min(640px, 84vh) tall on every tab; settings and export are medium, the
  picker, describe, refine, paste prompts and normalise large. (Superseded 2026-12-19 by the one
  set, `ui/dialog.tsx`: question, rows, chooser, tool, and page for settings.)
- 2026-11-15, TODO canvas (2B): settings is a dialog again, large, with the address, the
  palette's commands and the links the page gained (2026-11-14) kept. Not picked: the page as it
  was (2A).
- 2026-11-15, TODO canvas (1A): the three sizes follow the window. Medium is min(820px, 86vh)
  tall and large min(1000px, 86vh), still one height on every tab and step. A dialog of
  pictures or clips is `wide`, min(1600px, 94vw): the pickers, make moves, change view, missing
  directions, normalise. The game and level exports are large (were 1040 wide), a past batch
  medium (was small), add to the catalog has no height of its own. Not picked: a width that
  grows for every dialog.
- 2026-11-16, TODO 7: *edit with a pipeline…* and *a variant…* (`EditPicturesDialog`) are
  large, were medium. The picture going in grows with it (its column is 38% of the body, at least
  300: about 400 here), the form takes the rest. A frame set's edit (`frame_edit.tsx`) stays medium.
- 2026-10-24, feature ideas canvas (13A): ctrl+K built. The search is a union of the searches
  there were, not an index of its own; names rank whole > start > word start > anywhere, the
  library and prompts keep their own order. Edit's *remove background* (inside sprite-workbench's
  edit page) is not offered yet: only what the app itself draws registers commands.
- 2026-10-24: a Windows installer (`apps/asset-workbench/installer/`): python.org's embeddable
  Python with the locked packages installed into it (not frozen with PyInstaller or Nuitka, so
  `Path(__file__)` data and keyring's entry points work unchanged), a C launcher built with zig that
  runs it in a job object, and an Inno Setup per-user install. The bundled runtime is also what a
  later Wails shell would start as its sidecar. Uninstalling keeps the home and the game folders.
- 2026-10-26, UI consistency canvas (https://claude.ai/artifact/CuWEhZbkfKfDPbBHTzbjJc), board 3
  (I2, S2, N2, L2): every empty and loading look is `ui/empty.tsx`'s, in six kinds: a page
  (`EmptyState`), a section (`EmptyState inline`, now with the section's icon at its left), a slot
  (`EmptySlot`, a dashed box at the picture's size with the icon of what goes in), needs something
  first (`EmptyState needs`, a warn-tinted note whose action is a `GoTo` there; never a red error),
  nothing matches (`NoMatch`, moved from marks.tsx) and loading (`Loading`, a small turning ring and
  what it reads, drawn after 250 ms, still under reduced motion). The activity rail's empties carry its icon; the
  page waits with *opening the game…* and *reading your games…*. The guard test knows every
  hand-rolled empty class, empty hint and loading line.
- 2026-10-28, update check canvas (https://claude.ai/artifact/4388xSA9yENh3n68ECP84P): picked A
  (settings › updates), B2 (a dot on the gear and one toast per version, keeping the title bar
  clear) and C1 (download and install in the app). Not picked: B1 (a title-bar chip), C2 (open the
  release page), C3 (download only). The setup is started by the launcher after the server exits
  with 75, since a child of the server dies with the launcher's job; the real upgrade from one
  setup to the next has only been run up to the launcher starting the setup.
- 2026-10-29, drawer consistency: the rail's overlay was a hand-made layer, scrim and leaving timer
  in `app.js` (now `app/app_shell.tsx`); it is the shared `Drawer`, which gained `open` (it shows and hides itself and slides
  away however it is closed), `scrimCloses`, `escape` and `autoFocus`. The slide keyframes moved
  next to the drawer's CSS.
- 2026-11-15, make from canvas (4A): the four dialogs that render close at launch and are
  followed by one jobs strip each, with a text button that opens them again; sessions are kept in
  the project's preferences. Chosen beyond the canvas: one strip per dialog rather than per
  render (as its screenshot draws it); project preferences as the store (no new route); the
  strip's count is plain, with no time left. Make moves' setup for the game (3B) is the
  preference `moves.setup`, beside `moves.workflow`, `moves.seeds` and `moves.same_seed`: like
  them it is the project's, and what a project that never chose starts from. Settings: `grid_rows` (not on the form) records the
  rows each check grid had when the file was written, so a row added later (the viewer's *make
  from this*) is on where it is on by default instead of reading as switched off.
- 2026-11-15, TODO canvas 4B (history + jobs): the title bar's *activity* is *history* and holds only
  what ended (the live card and the button's running dot went); the pill became the button of a
  *jobs* bar, a second rail on the same edge that lists what runs, what this page does, what waits on
  a line and what waits for you. Its popover went. Not picked: 4A, the same groups in the pill's
  popover. A recipe run, make moves' sheet build, an import and the job of the place on screen had no
  shared place before. Not built: a jobs row on the landing page or in
  settings (the pill is not shown there).
- 2026-11-18, TODO canvas 2026-11-18 (E1): *edit…* replaced *a variant…* and *edit with a
  pipeline…*; the pictures' edit and variant became one session kind (`edit`), what was asked
  saying which. Old `variant:` sessions keep their kind and are drawn by the same dialog.
- 2026-11-18, TODO: settings had shrunk as a large dialog (min(1120px, 94vw) × min(1000px, 86vh),
  since f1b0d891) after being the whole window. It is `Dialog`'s fourth size, `page`, now:
  min(1440px, 96vw) × 92vh, its sections up to 900px wide. Only settings is a `page`.
- 2026-11-21, canvas https://claude.ai/artifact/4EPkR2t7A5vDZTf3HcdaHB, row 6: picked S3 (one
  status icon and a count, and the status panel). ComfyUI's always-shown mark, the mark per
  failing check (`CheckMarks`) and the gear's update dot (B2 of 2026-10-28) went; their states
  are rows of the panel. Not picked: S1 (a dot per service), S2 (a mark per service).
- 2026-12-04, desktop look canvas, row T: picked T5 (= T3):
  one top bar, the window frameless with the app bar as its caption and the window's buttons at
  its end, the search in its middle; the status icon went to a status bar at the foot that names
  ComfyUI, the LLM and the version (see [decisions](../../design/decisions.md)). Not offered:
  Windows 11's snap layouts flyout (it needs WebView2 composition hosting, which in Wails 3.1.0
  drops OS file drops).
- 2026-12-19, dialogs canvas (TODO canvas 2026-12-19): every file-open goes through the
  system's own window. The folder list the page drew (`FolderField`'s list, `GET /browse`) went;
  the field and *choose…* stay, *choose…* only in the desktop window. In a browser the path is
  typed. Whether a folder was worked in is `GET /projects/godot.json`'s `worked`, for any folder.
- 2026-12-20, ADR 0009 step 5 and plan step 8 (TODO canvas 2026-12-19, `w1`, `w2`, `ok-b2`; ADR
  answer 1 changed that day): the game tabs went (`app/project_tabs.tsx`); the game's name and
  menu sit first in the title bar's middle, which reads "game › place › step"; another game asks
  *this window* or *new window* as IntelliJ does, settings › window remembering the answer. With
  the tabs went closing a game from its tab: `POST /projects/remove` is the games page's ⋯
  *remove from the list…* now, and the closed list is reached only from the browser's open dialog.
