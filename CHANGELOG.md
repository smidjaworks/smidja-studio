# Changelog

What has changed in the repository, newest first. The projects carry the app's version
in their `pyproject.toml`, and this file records them together; workbench-agent,
workbench-llm and workbench-websearch keep their own. The API schema
(`schemas/workbench-api`) keeps its own version, since it is a contract. A release dates
`## Unreleased` and makes it the release notes (CONTRIBUTING.md, *Releasing*).

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## Unreleased

### Added

- **workbench-mcp offers groups of tools**: `--tools board,tags` (or `WORKBENCH_MCP_TOOLS`) offers only the
  tools of those groups (`board`, `catalog`, `tags`, `recipes`); every tool when left out. Each tool's `groups`
  are in workbench-api's `tools.yaml` and the tool list.

- `task shell:check`: the desktop window checked in Windows Sandbox, with Windows' own dialogs, off the desktop
  someone is working on (`scripts/window-check.py`, `apps/desktop-shell/livecheck/`).
- **Windows' own file window**: in the Smidja Studio window, *open a folder…*, *start from frames or
  video…* and every *choose…* open the Windows window for a folder or a file, with your pinned folders, drives and
  search, in place of the app's own list. A folder picked opens as a game straight away; only a Godot project whose
  `.gitignore` lacks our lines is asked about first. In a browser the list stays. `pick:<json>` from the page to
  the window, `smidja:picked` back.
- **Assign an animation from a menu**: *assign animation…* and *change* on a character's slot list the
  animations of the newest sheets, and a click assigns one. *all sheets…* opens the dialog as before.
- **Redraw frames with AI**, in edit: a switch first in the bar says how you change the frames, *by hand* or
  *with AI*. With AI the tools make room for one bar: say what should change, on this frame, the checked
  ones or all of them. The new frames land in their places on the filmstrip, marked *new*, with nothing saved. Flip
  *before* and *after*, leave out the ones you do not want, ask for one again, then *use 3 frames · save v5*
  makes them the set's next version, or *drop them* leaves it as it was. You can work by hand while it renders.
  Derive's `redraw` operation, `POST /build/frames/shown`, `shown` on an edit.
- **An asset opens in the window** (in the window canvas 2026-12-16, row p), not in a viewer over it:
  the rail stays, and Esc finds the same spot in the list. A picture has four views. *Picture* shows
  its edits under it and asks for the next one in a bar at the foot; hold space to see what it was made from.
  *Sides* is a grid of the eight sides: click the empty places, render, and the results land
  in them; choose the take each side uses, or flip the opposite side. *Moves* has a row for each
  move with its clips: make the missing ones, choose the clip each uses, add a move of your own, and build
  the sheet where they stand. *Colours* changes its colours in
  place, with undo, and saves a copy. `GET /assets/picture/{id}/page.json`, `POST /assets/picture/side`.
- **The prompt in the bar**: a switch says whether the words are *a change* or the *whole prompt*. Point at
  *whole prompt* to read the prompt a picture was made with; press it to rewrite it, with what you changed
  shown under it. A whole prompt is sent as it stands.
- **Write it with my change**: a pipeline with a prompt enhancer writes the whole prompt from your change
  before anything renders, to read, copy, have written again or change. The render sends exactly that, and the
  result's details show what you asked and the prompt written from it. `POST /generate/written-prompt`,
  `written` on an edit, `params.made_with.written`; comfy-batch's `write_prompt`, `enhancer_graph` and
  `written_text`. On a narrow window the ask bar keeps to one line.
- **Edit in the bar** (in the window canvas 2026-12-16, rows a and b): in assets the selection bar
  shows the pictures selected and *edit*, *sides*, *moves* and *colours*. *Edit* opens no dialog: the
  bar takes the words, one chip holds how it renders, Enter renders, and the results land beside their
  picture while the bar waits for the next change. Two pictures are matched in size there too.
- **Again, new seed** in assets, under R, in the right-click menu and in the viewer: one more render
  of a picture, a clip or a track at once, with the same words, pipeline, pictures and settings, and
  an *undo*. `POST /generate/again`.
- **A right-click menu in assets**, on a tile or a row (assets menu canvas 2026-12-16, 1B): open,
  open in another program, the make list, keep, star, catalog, export, drop and remove, for the one
  clicked or for everything selected. It replaces the ⋯ button and the *open in* corner button.
  Shift+F10 opens it from the keyboard.
- **Selecting in assets works as in a file explorer**: a click selects one, ctrl-click adds or takes
  one, shift-click (or shift and an arrow) selects up to here, ctrl+A all, and a press between the
  tiles none. Keep, drop and star from the keyboard act on the whole selection. Before, every click
  added.
- **A render keeps what it was asked with**: its pipeline, pictures, size, changed settings, snap,
  enhancer and the dialog that asked (`params.made_with`), so it can be asked again with another
  seed. `GET /generate/made-with` answers it for a render or a library entry, and what is still
  known of an older one. An edit's body takes a `maker`.
- **`task run` starts the desktop app from a checkout.** It syncs the workbench's .venv, builds
  the window, serves the checkout on a free port and shows it in Smidja Studio's window; quitting
  the window stops the server. `task run:dev` still serves it in the browser. The window it builds
  is the development one (`task shell:build:dev`): F12 opens DevTools, F5 and Ctrl+R reload.
- **The desktop window copes when things go wrong.** A server that stops answering for about a
  minute turns the tray red, *the server does not answer*, with *Restart the server*; the
  previous run's log is kept as `desktop.log.1` instead of being wiped; the window's own crashes
  are written to `logs/desktop-shell-crash.log`; and the page's live updates open again when the
  browser gives up on them.
- **The desktop window opens where it last was.** Its size, place and whether it was maximised
  are kept between starts; a place on a monitor no longer there is not used, and the window opens
  centred instead.
- **Settings › about the app** (desktop look canvas 2026-12-04, A2). Everything a bug report
  needs on one page, read from the computer and sent nowhere: the version (and a checkout's
  branch and commit), the Python and whether it is the setup's own, the window or browser the
  page runs in, the OS, the data folder, the server's address and uptime, the ComfyUI host in use
  and whether it answers, the LLM connection in use, the catalog file and the log folder with
  their sizes. *copy details* puts it all on the clipboard as text; *open the log folder* and
  *open the data folder* show them in the system's file browser; *model licences…* goes to
  settings › models. New routes `GET /about` and `POST /about/open`.
- **The installed app is a window** ([ADR 0008](docs/adr/0008-desktop-window-wails-shell.md)).
  `Smidja Studio.exe` is now `apps/desktop-shell`, a Go program on Wails v3. It starts the bundled
  server and shows the page in a WebView2 window of its own, not a browser tab. Closing the
  window hides it into the tray; the tray's *Quit* quits, and asks first when the page holds
  unsaved work or a render, job or refine loop still runs (`GET /busy`, new). The tray keeps *Open Smidja Studio*, *Open in
  browser*, *Open data folder* and *Quit*. Links meant for a new window open in the user's
  browser (`lib/shell.ts`), and the title bar wears the page's theme. `desktop.py` takes `--shell` and `--port`. The installer builds the
  window with Go in place of the zig launcher, which is gone, and its setup checks for the
  WebView2 Runtime. The tag `before-wails` marks the last commit with the browser and the
  launcher.
- **The assets as a list, and a details pane** (canvas *Desktop look 2026-12-04*, row L). A
  *view* switch beside the tile size (ctrl+1 / ctrl+2, remembered) shows the assets as a table:
  the columns are what *show…* ticks, the layout's runs, prompts, looks and sweeps are heading
  rows with their own buttons, a heading sorts (the sort menu then says *by* it), and the keys,
  the selection and its bar are the tiles'. A details pane at the place's right says what the
  asset in focus is (picture, prompt, facts, star, keep, tags, details, open in, and *show in
  Explorer* in the desktop window: `POST /editors/reveal`, new), or what several selected share;
  `i` folds it. Two general components came with it: `DataTable` (the prompts table's look; any
  place's rows, one sort model in `lib/table_sort.ts`, the grid's cursor and selection) and
  `DetailsPane`.
- **The desktop window says a failed start in its own look, and the tray says what runs**
  (canvas *Desktop look 2026-12-04*, A1 and A3). A server that stops before it answers, or never
  answers, no longer gives a plain Windows message box: the window shows *Smidja Studio could not
  start* with the log's last lines, its path, and *open the log*, *copy details*, *quit* and *try
  again*. The tray's icon wears a dot (green working, amber paused or waiting for you, red
  failed), the menu's second line says what runs (*rendering 3 of 12 · fox girl run*), and
  *Pause the render line* / *Resume the render line* are there while the open game's line has
  renders left. Read from `GET /busy` and `GET /renders`; nothing new on the server.
- **Finding and tidying tags from the board's chat and MCP.** `find_tagged` answers the things
  of the game carrying some tags (every one or any, among characters, backgrounds, assets, saved
  prompts and library entries); `tidy_tags` renames a tag, merges tags into one or removes one
  from everything, as the tags tab does, and is never proposed; `tag` takes `set`, which replaces
  what each thing carries.
- **Before / after on pipeline results** (canvas Fn4GGNfoWTG1PxqTtR5M6Q, S1 and S2). In the viewer, a picture
  made from another (an edit, a variant, a change of view) gets *show: this · before / after · side
  by side* on its strip: the picture it was made from under it, cut at the shared split handle, or
  the two side by side at one scale, each named by a small chip; `c` turns before / after on and
  off, and the choice holds from picture to picture. Edit with a pipeline's results step sets the
  frame sent against the result looked at (a click on a result, ← →), as before / after, side by
  side or a flicker, with *use result N for frame M* for one frame's seeds. The new shared
  `BeforeAfter` (`ui/before_after.tsx`) draws both.
- **Jobs as a page** (canvas Fn4GGNfoWTG1PxqTtR5M6Q, J1). The jobs bar's head has *open as a
  page*, and Shift+J or the palette's *jobs* open it too: the same strips the full width of the
  window, at `#/jobs` (no place of the rail; a reload keeps it), one picked on the left and shown in
  full on the right (a running render as generate shows it, with *open in generate →*). Its head
  counts what runs and waits, has *show: now · ended today · all* (the renders the line still holds
  after they ended) and *pause the line*. The pill is lit while it shows; *← <the place you came
  from>*, Escape, Shift+J and the pill go back.
- **Several ComfyUI hosts and LLM connections, one in use** (canvas Fn4GGNfo, H1). Settings ›
  ComfyUI lists every saved host (name, address, whether it answers, *in use* or *use this*, ⋯
  edit/test/remove) with *add a host…*, whose dialog takes a hosted one's key; settings › LLM lists
  every saved connection (provider, model, its last test) with *add a connection…*, whose dialog
  holds the provider cards, base URL, model and key. The title bar's status switches either from
  a small select while more than one is saved. The one in use is still written to `comfy_host` and
  `llm_*`, an older settings.json is read as its one host and one connection per provider it
  tested, and `llm_tested` is kept per connection. Routes under `/settings/comfy-hosts` and
  `/settings/llm-connections`.
- **Crop a frame set to the character** (frame sets TODO canvas, C2). *crop…*, in edit's size tab
  and a filmstrip frame's menu, opens a dialog that finds the box round the character on every
  frame (even before the background is removed), or every pixel that shows, or takes a box you
  drag or type. The frame is shown large with the box over it: a scrim outside, eight handles, its
  size on a chip, the other frames' boxes dashed, and the strip below shows the box on each frame.
  It crops this frame, the checked ones or every frame (several share one box, the union), with
  room around the character, and the frames then take the box's size (every frame only), are
  scaled back to the set's size (the default) or centred in it. The crop is the set's next
  version, or a new set, with the hand work cut along and the anchors moved with it.
  `size-frames --crop character|everything|X,Y,W,H` with `--after keep|fit|centre` and `--room`
  does the same from the command line; `sprite_packer.anchors.moved` moves the marks;
  `POST /build/edit/crop/find` and the derive's `op: "crop"` are in the API schema, with eleven
  `crop.*` refusals. `CropVeil` gained a held mode (`box`, `onBox`, `ghosts`, `chip`).
- **Remove frames from a set in edit** (F1). A filmstrip tile's menu has *remove this frame…*
  and, with two or more checked, *remove the N checked frames…*; Del on the filmstrip asks the
  same. The ask shows the set's frames with the ones going dimmed, says that the frames after
  them move up and that their hand work and anchors go with them, and offers edit's save choice
  (*save as v8* or *replace v7*). The frames kept are the set's next version (`by: remove`), the
  other frames' hand work and anchors carried over by name; over an edit save they are cut out
  again at once, so the sheet keeps the hand work. A set keeps at least one frame
  (`frameset.last_frame`). `POST /build/edit/remove`. The red button is edit's own save with its
  caret (*remove frame 2 · replace v7*). Nothing that counts frames shifts by one: compose's layers
  made of the set follow at once, and the sheet packed again carries every animation's frames
  (parts, flips, runs, holds, repeats) by file name, an animation left with none going.
- **Edit's selection rules look like the background methods** (canvas Av9UErvhCUZhjEPSGzscG4, B
  and S2). *pick by* in the selection tab shows band, mismatch and outside as tiles of the frame
  you are on, dimmed, with the pixels each rule would take lit (worked out on the frame made small,
  so even a 1 px edge shows), redrawn as the frame or the knobs change. Each has the same hover
  card as a method tile (the rule's line from the guide and *read more in the guide →*); the
  chosen rule's line and link stand under the tiles, the caption has a ?, and the button is a
  filled *select by <rule> · applies to <target>*. A frame with no see-through pixels greys the
  tiles and their card says to remove the background first. Settings › appearance's new *selection
  tiles show* (*your frame* / *the rule*, with a ?) draws each rule on a little sprite instead. The
  guide's edit page has a section for each rule, and its shell page one for the setting.
- **A method tile's hover card** (TODO canvas 2026-11-24, 2A). In edit's background tab, resting
  the pointer on a method tile, or reaching it with the keyboard, opens a card under it with the
  method's name, its line from the guide and *read more in the guide →*; a greyed tile's card says
  why it cannot key this frame, as a warning. It replaces the browser's tooltip, and a greyed tile
  can now be focused for it. The card is a new shared part, `HoverTip` (`ui/hover_tip.tsx`), the
  same popover as a setting's ? (`HelpTip`'s `HelpPop`); `Segmented` options take a `wrap` for it.
- **Pick: the picks looked at large.** *view…* in the picks tray's head (or a pick
  double-clicked) opens the frame set viewer on the picks alone, in play order: the frame large, a
  strip of the picks, ←/→ to step, space to play at the tray's 8 fps (an fps field), Esc to close,
  and beside it the pick's place, frame, run, sharpness, height, size and file. Only a view: *find
  it in the grid* closes it on that frame. The viewer's play bar (`FramesBar`) and its preloading
  (`usePreloaded`) moved into `shared/viewer_shell.tsx`, which the frame set viewer uses too.
- **A save says what it makes, and edit has a versions tab** (TODO canvas 2026-11-24, 3A and 3B;
  ADR 0004 amended 2026-11-24). The "…" beside edit's save (now on the save foot too) and beside
  every take offers *save as v<n+1>* (the default) or *replace v<n>*, and *remember for <set>*.
  Replace still makes the next version, then forgets the one current before it unless something
  keeps it; the toast says *replaced v5* or why v5 stayed, and the number is never used again.
  `replace` on `POST /build/edit/save` and `POST /build/frames/derive`, answered as `replaced`;
  a version row records `replaced`. Edit's new **versions** tab lists the set's versions with their
  sizes and why the ones that stay do, makes an older one current, removes the ticked ones through
  the remove dialog, and has *after each save keep the newest N* (off by default).
- **The design atlas**: the page as it is, a Claude Design canvas ("Smidja Studio as is") whose
  235 boards are the page's own markup frozen: every place empty and filled, its steps, tabs,
  dialogs, drawers and menus, every settings section, light and dark. `tests/atlas` captures it (`docker_tests.py --out`), `scripts/design-atlas.py`
  turns the capture into the canvas's files.
- **Removing a frame set's versions** (sets and characters canvas 2026-11-23, D1 and D2; ADR 0004
  amended). The set bar's version select says each version's size and has an × on the ones that
  can go; *this set › remove older versions…* asks with a tick per version and what they free. A
  version stays when it is the first, the current, edit's or the current pick's base, or when a
  sheet, a catalog link or a library entry names it (`versions.in_use`). The disk place's versions
  rule now covers every set with a *keep newest N* knob (2), lists what goes set by set, and the
  disk table's set row offers the same remove. New routes: `GET /build/versions/space.json`,
  `POST /build/versions/forget`, `GET /framesets/versions/space`, `POST /framesets/versions/forget`;
  `/disk/prune-plan` takes `?keep=` and `/disk/prune` `knobs`.
- **A frame set is a catalog row with an id** ([ADR 0007](docs/adr/0007-frame-sets-are-catalog-rows.md)).
  Catalog revision `0002` adds `frame_sets` and reads every set and footage folder of a game into
  it once; links (slots, scenes, assets, backgrounds, portraits, gallery pictures), a library
  sheet's provenance, `sheets.json` and the history name a set by its id. Renaming a set keeps
  every link; removing one makes its links say *removed*, and a new set under the old name starts
  clean. Whose a set is and what it was made from are stored, not guessed. The API answers `id`
  beside each set's name and `set_id`, `version`, `removed` on a link, and still takes a link by
  name and project for one release.

- **Frame sets by character.** Assets › frame sets has a third layout, *by character*: one tree
  of character › its sets (and each variation's) › a set's versions, the sheets packed from it
  (with the version they were packed from and their animations) and what uses it, with *no
  character* last; it is read from what is stored, never guessed, and remembers what is open.
  The set bar's set select groups the sets the same way, and a character in the catalog has a
  *frame sets* section listing its sets. *Belongs to…* (the set bar's *this set ▾*, a tree row's
  menu) says whose a set is: `POST /framesets/character`, refused with
  `frameset.unknown_character`. The overview answers each set's `versions`, character and what it
  was made from, and the game's `characters`; a sheet row its `version` and `animation_names`.
  A new shared part, `TreeRow`.

- **Anthropic as an LLM provider.** Settings › LLM offers Anthropic (Claude) beside OpenAI and the
  rest, on Anthropic's own API: its key, its model list with names, and a board chat that shows
  Claude the board's pictures. A provider says which API it speaks (`providers.json`'s `api`).

- **What a model can do, written down.** `model_catalog.json` documents the common model families:
  whether each calls tools, looks at pictures, takes a temperature and thinks, and its window,
  each with its source. It replaced the guess by name for pictures; a model that refuses a
  temperature (Claude, OpenAI's o-series and GPT-5) is sent none. `settings.json`'s `llm_models`
  still corrects any of it.

- **Docs for running from the repository.** The guide, the README and the site say how to get
  the app with git and run it with uv, and how to update it (`git pull`, `uv sync`); they name git
  and Node.js 18 or newer, and say the first start needs the internet. They no longer point users
  at the setup program, which stays in the repository for now. The guide's generate page has
  *Setting up ComfyUI*: each starter's model files and folders, that no custom nodes are needed,
  the H3 starter's card, and why a new game needs a text-to-image workflow of its own.
  `THIRD_PARTY_NOTICES.md` lists the vendored code, and Preact's licence sits beside it.

- **Edit: play the frames in place.** The filmstrip ends in play controls (the shared
  Transport, the frame shown of how many, fps 6 / 12 / 24, all or the checked): the canvas plays
  the set where you edit it. K plays and pauses; a click or stroke on the canvas, another tool or
  another frame stops it on the frame shown.

- **Edit: background removal saves the set's next version.** The background tab's *save as*
  chooses *v<n> of <set>* (the default) or *a new set* (as before, `<set>-nobg`). The version
  choice removes the background from this frame, the checked or all on the page, undoably, and
  saves them as edit's save does, with the hand work; the version reads *background removed ·
  <method>* and the set stays open. The choice is kept. API schema: `POST /build/edit/save` takes
  `made` (`{op, knobs}`), which the version says it was made by.

- **The board's list follows the screen, or takes the width you drag.** The list beside the
  board is 16% of the window at first (248 to 400px). Drag its right edge to set your own width
  (200 to 480px), kept on every board and game; a double-click on the edge lets it follow the
  screen again, and the focused edge takes ← and →. The edge is a new shared part, `PanelGrip`.

- **A game inside its Godot project.** Opening a folder that holds `project.godot` shows a card
  with the project's name and Godot version, and keeps the game's renders, frames and state in
  `smidja/` inside the project, which Godot skips (a `.gdignore`); a tick adds them to the
  project's `.gitignore`. A new **Godot** tab in the game place sets the art folder (`art/` by
  default) and syncs: every approved sheet with its SpriteFrames, and every saved level, written
  into the art folder by `res://` path, never over a file changed in Godot. About shows how many
  files changed since the last sync, and a game made before can be moved into a Godot project
  from there. The game and level exports start on the art folder and the project
  (ADR 0006; API schema: `/catalog/export/godot`, `/projects/godot`). The title bar's status
  panel shows the Godot game under *this game*: how many files wait for a sync, counted by the
  icon until they are synced.

- **One list of models, with links.** Settings › **models** lists every model the app knows by
  licence, the supported ones (a starter pipeline runs them) first, each with what it is for,
  what its licence lets a studio in the EU or elsewhere do, and links to its page and its
  licence. Game › licences gains a *the models* view of the models the game's files came from.
  The guide's *Models and licences* tables are now built from the same list
  (`model_licences.json`), so the three cannot disagree.

- **What it is for.** The README, the docs overview and the site say that Smidja Studio is a free,
  open-source, mostly vibe-coded hobby project for developers who want to make games without the
  time for art, and for quick prototypes, and that it is not meant to replace artists.

- **What the game's files may be sold with.** A new **licences** tab in the game place lists the
  sheets the game export put in the game's folder, each traced up its frame set's history to the
  pipelines it was rendered with, and says what those pipelines' models' licences allow: *commercial
  ok*, *with a condition*, *not for games you sell*, *not in the EU*, or *model not known*. It opens
  on the files to look at, and gives the credits a licence asks for and a Steam AI disclosure to
  copy. Settings › appearance keeps **where your studio is** (in the EU, the default, or
  elsewhere). The guide's new page *Models and licences* groups the models by what their licence
  lets a small studio do. The app knows about 35 models (`model_licences.json`, read 2026-11-21);
  a summary, not legal advice.
- **Agent tools fill the catalog.** The board's chat and an MCP agent can make a character
  (`create_character`), a variation of one (`add_variation`), put tags on and take them off
  characters, backgrounds, assets, saved prompts and library entries (`tag`), and read the
  game's tags first (`list_tags`). A name the catalog has already is refused; a turn that only
  proposes is not offered the writes.
- **The catalog's relations map is worked like a board.** A card pointed at shows the board's
  relate dot: drag it onto another card and a menu asks the kind, each with its line, and saves
  the tie (one way, opened in the editor beside the map); a refusal such as *already have a tie*
  is said. A right-click on a tie changes its kind, reverses it, makes it both ways, opens its
  label and note or removes it; on a card it opens the character, relates it through the form
  or takes it off the map. Shift-drag draws the board's box and the cards selected move
  together; the board's minimap sits in the corner. Beside the map, the cast: find a character,
  drag it onto the map (onto a card: beside it, and the two are tied), or put it on and take it
  off with its button. Who is on the map is remembered for the game (`catalog.relations.cast`).
  *relate two…* stays. The relate dot, its ghost line, the box and the minimap are shared parts
  (`shared/plane_parts.tsx`, `shared/minimap.tsx`) the board draws as before.
- **The project page says what it is and what it takes.** Its first screen names 2D game art, leads to
  the guide and says what the app needs, over a hero video cut again from the guide's runs (it
  plays by itself only on a wide screen). A new section, *What you bring*, covers ComfyUI, the
  LLM, the chat's web search and what leaves the machine. The bar reads
  Features, Guide, Tools, Docs and *get it*; the five stages moved down beside the tools.
- **Comfy Cloud as the ComfyUI host, experimental and off by default.** Turned on in settings ›
  features (`comfy-cloud`, under generate), settings › ComfyUI has an **API key** row under the
  host, marked *experimental*: with `https://cloud.comfy.org` as the host and a key from `platform.comfy.org`, every
  render, describe, split and pipeline check goes to Comfy Cloud. The key is kept in the OS
  keyring once per host (`comfy:<host>`), sent as `X-API-Key` to that host only, and is never in
  `settings.json`, an answer, the log or the audit trail. A host that will not take it is said
  as that, by code (`comfy.key_refused`, `comfy.key_needed`: the title bar's mark reads *key
  refused* or *needs a key*, not *offline*). `batch-comfy` takes `--api-key` or the
  `COMFY_API_KEY` environment variable. What the cloud does differently (routes under `/api`, a
  job record in place of `/history`, outputs redirected to its file store and fetched without
  the key, the key as the websocket's `token`) is `comfy_batch/cloud.py`; a ComfyUI of your own
  is asked exactly as before. Written from Comfy Cloud's published API reference and tried
  against a stand-in only, hence experimental: while it is off there is no key row, the host's
  hint does not name the cloud, and the app sends no key to any host (one stored stays in the
  keyring) nor says one was refused or is needed. A row of an experimental feature in settings
  now carries the experimental badge (web search's rows too).
- **Forges: target models of your own.** prompt-forge's per-model rules are *forges*, one
  Markdown file each (TOML front matter between `+++` lines: `id`, `name`, `description`,
  `kind` = image, video or song; then the rules). `qwen`, `h3` and `music` are forge files now,
  and `forge-prompts --forge PATH` (a file or a folder, repeatable) adds more; `--target-model`
  takes a loaded id or a forge file, and `--check FILE` says whether a file is a forge. A forge
  that is no forge is a coded `ForgeError` (`forge.missing_field`, `forge.duplicate`, ...). The
  JSON reply contract stays prompt-forge's own, after the forge's rules. A skill's SKILL.md is
  not read. The workbench imports forges in settings › LLM (a read-only preview, then *add
  forge*), keeps them in the home's `forges/`, lists them with an *imported* mark and a
  remove, and offers them in the writer and the target-model setting, both now fed from
  `GET /forges.json` (`POST /forges/check`, `POST /forges/import`, `DELETE /forges/{id}`). A
  forge's text never reaches the board chat, the recipes planner or any turn that offers tools.
- **Picking skips blurred frames.** Grouping near-duplicates kept a quick move's smeared frames:
  each differs most from the frame before it, so it is a run of its own, and the frame opening the
  pose after the move is still settling, which `first` keeps. Every frame now also gets a blur
  score (`FrameStats.blur`, after Crete-Roffet: how little a second blur softens its edges, 0
  crisp .. 1 smeared), which unlike the Laplacian's variance does not grow with how much the
  picture holds. `pick-frames --skip-blur` (with `--blur-margin`, default 0.03) never keeps a
  frame scoring more than that above the crispest of its own run; a frame alone in its run is
  measured against the nearest held run (two or more frames) on each side too, and a run that is
  all blur gives up nothing. Footage where every frame is a run of its own keeps everything. On
  `samples/fox-girl.mp4` the default `--unique` kept 0, 18, 19, 20, 40, 41 and 42 and now keeps
  0, 22 and 45. Pick's **skip blurred** switch (`skip_blur`, on by default, greyed and resting
  while near-duplicates is off) is the same, and a ? beside it and beside **near-duplicates**
  opens the guide's new sections on how the
  suggestion is made, with the clip as the example.

- **An edit sends a big picture smaller (*longest side sent*).** Edit…, change view and a frame
  set's edit with a pipeline have a render option for the longest side the picture is sent at
  (as it is, 768, 1024 or 1536 px), each row saying the size it gives; kept per pipeline, 1024 px
  to start with for a Qwen-Image one. The server uploads a Lanczos copy (`max_side` on the
  render line's `edit`, named `-<side>.png`), `size: "source"` answers that copy's size, and the
  held picture is untouched. The size field reads *size back*; folded, the options say *sent at
  1024 px*, and the picture going in says *1792×2304 → sent at 796×1024*.
- **`pack-sprites` carries a folder's anchors.** A folder with `anchors.json` (the pivots,
  hurt/hitboxes and points edit places) packs with them in the atlas under each frame's `data`,
  as the workbench's pack already did; `--no-anchors` leaves them out. The file and its checks
  moved from sprite-workbench into sprite-packer (`sprite_packer.anchors`); sprite-workbench's
  `anchors` says the tool's `AnchorError` as an `Invalid` with the same code.
- **frame-sizer, a new tool (`size-frames`)** between `remove-background` and `pack-sprites`.
  On a folder of cutouts it lists each frame's character height and drift from the median and
  flags the frames off it; `--normalise` brings those to one height with the feet on one line
  (`--keep`, `--rescale`, `--reference`, `--target`, `--grow`), and `--to WxH|art` brings the set
  to one size (pixel snap, one crop, `--fit`). It writes `sized/<folder>/` and a manifest. Edit's
  measure, normalise and resize moved out of sprite-workbench into it; `sprite_workbench.size` and
  `resize` are facades that key an uncut frame with background-remover as before and say the
  tool's `SizeError` as an `Invalid` with the same code.

### Changed

- Agent tools: `create_character` no longer takes `variant_of` (`add_variation` makes a variation), and its
  answer no longer has `variation_of`. The `board` argument's words are shorter and no longer speak of the chat;
  `give_item`'s `layer` says *its* body.

- **The bar that asks is narrower, and your words have a line of their own**, with the controls under them: for an
  edit in assets, on a picture's page and its sides, and for redrawing frames with AI. When ComfyUI does not
  answer, the bar says so without squeezing the box you write in.
- **Connections are asked as the app starts**, the language model and the web search with ComfyUI, so one that
  does not answer is known before you need it. Each is asked once it has its model or key. The interval that was
  *never* is now *only at start*: a hosted model or search is asked that once and not again until you choose
  an interval. `Check.is_set_up`, `Scheduler.ask_at_start`.
- **The tray-and-browser start is gone.** `asset-workbench-desktop` and `task workbench:desktop`,
  which served a checkout with a tray icon of its own and opened the browser, are removed with
  pystray: the installed app's window keeps the tray, `task run` shows a checkout in the window,
  and `asset-workbench` still serves to the browser.
- **The project site shows the window.** The browser bar with a localhost address drawn over its
  pictures is gone, and *Insert coin* says to install the setup, the repository being for macOS,
  Linux and changing the code, as the guide's overview does; the root README says the same.
- **The guide is filmed in the Smidja Studio window.** Every run and edit clip was recorded again in
  the desktop window (`demo-record --window`, ffmpeg's desktop grab of the window's place), and a
  new run, *the window*, shows its title bar, its buttons and where *about the app* says it runs.
  The overview's *Install* leads with the Windows setup, the repository second (macOS, Linux and
  changing the code); the shell page's *Starting and stopping* tells the window, the tray and
  quitting. The runs follow set versions: the walk's picks, its cut and the edit page's saves are
  the set's next version, not new sets.

- **The desktop window stops acting like a browser.** A plain link to another site opens in your
  browser instead of taking the window away, WebView2's right-click menu (back, reload, save as,
  print) shows only on text, and a file dropped outside a drop area is refused instead of opening
  in place of the app.
- **Closing the desktop window hides it into the tray.** × (and Alt+F4) hides the window once the
  page shows: no taskbar button, the server and its renders go on, and a click on the tray icon
  brings it back. The tray's *Quit* quits, bringing the window back to ask first when work would
  be lost.
- **One title bar, and a status bar at the foot** (desktop look canvas 2026-12-04, T5). The
  desktop window is frameless: the app's title bar is its caption (drag it, double-click to
  maximise, the edges resize) and ends in the window's own minimise, maximise and close. The
  title bar's middle is *search or run a command*, which opens ctrl+K. The status icon moved to a
  26 px status bar along the bottom, in the window and in a browser: the place's count and
  selection on the left (assets, board, prompts, levels), and on the right ComfyUI and the LLM,
  each with a dot and what is in use and each opening the status panel, an item for anything
  else that needs a look or is new, and the version, which opens settings › about the app.
  Windows 11's snap layouts flyout on maximise is not offered.

- **Every dialog is as big as its fields** (desktop look canvas 2026-12-04, row G). A medium
  dialog no longer stands at one height whatever it holds: small, the new `form` (560) and medium
  grow with their fields up to the old ceiling, the body scrolling past it, and only a medium one
  with tabs (and the open dialog) keeps that height. Enter presses a dialog's filled yes,
  everywhere, unless a field or a button took the key. Export game assets, export level, import
  frames and add an LLM connection are one column: the engine, the source and the export way are
  chips with one hint for the one chosen, where they were cards with a sentence each; rarely
  changed settings (an id pattern, the variations, what a taken name does) fold under *more*
  (`MoreFold`, new), and what an export will write under *what will be written*. The LLM
  provider is a select, its key shown only when it needs one, and *test* sits beside its answer
  in the body. Export images, export the board, the gaps hand-off, crop and open a game take
  chips for their cards too; the asides of a few dialogs went to the guide. What is left is
  listed in `docs/design/drift.md` (*Dialogs*).
- **A place whose read fails says so where its content would be** (desktop look canvas
  2026-12-04, A4). `CouldNotLoad` (`ui/empty.tsx`), the seventh kind of empty state: what could
  not be read, why, and *try again*. The board, recipes, assets, frame sets, edit, sheet and
  layers, the catalog, levels, the story and its map, game › disk, licences and Godot, the log's
  sessions and settings › models and › features use it, where before they showed a toast over a
  *reading…* that never ended, a grey line, or a warn note. A read that fails once the place shows
  something is still a toast.
- **htm is gone.** No page module wrote `html` templates any more, so `vendor/htm.module.js`,
  its declarations and `lib/html.ts` are removed (and htm from THIRD_PARTY_NOTICES.md); the
  toast probes in the tests and the atlas render with Preact's `h`. The app's README no longer
  describes the build pages' old `/build-ui/` import map or a page half in `.js`.
- **docs/spec trimmed.** preact-conventions.md describes the page as it is, TypeScript
  throughout (the `.js` left is the locales): the mixed-tree and converting sections and the
  `html` template rules are gone, and the examples in it, component-catalog.md, ui-components.md
  and i18n.md are TSX. agent-tools.md loses its 2026-11-05 plan; preact-structure.md, edit.md,
  level.md and story.md stop naming files that moved or went (the import map test, the old
  migrations, sprite-workbench's copies).
- **docs/design trimmed.** decisions.md loses the entries later ones overturned (settings in
  tabs and as a page, the catalog per project and then global, the offline mark for a failing
  check, the gear's update dot) and names no class the page no longer has, nor do components.md
  and typography.md. The UI review of 2026-11-24 moved into `docs/next-steps.md` with what is still
  open, and its file is gone.
- **Words as voice.md says them.** A folder field's button is *choose…* (*choose files…* where it
  picks a file), not *browse…*; generate's size is `W×H` (768×768; typed with × or x, the page
  sends `768x768`, and the server takes either); key caps are lowercase and spelled as the menus
  spell them (*ctrl Z*, *esc*, *add shift*, *take alt*), read from the keymap; one-line hints and
  empty states, the disk place's prune rules, level play's findings, the catalog's tabs (now
  translated), the export dialog's ways and build sprites' cards are lowercase; the export
  dialog's *send to the build half* is *build sprites*; make moves' *next: the moves…* ends in …;
  catalog's *license* is *licence*; the guide place's head names its start page *guide*.
- **Removing the background, resizing and normalising make the set's next version, not a new set**
  ([ADR 0004](docs/adr/0004-frame-set-versions.md), amended 2026-11-23 b; sets and characters
  canvas 2026-11-22, A1). Fox's background removed is Fox v7, marked `nobg`, no longer a set
  *Fox-nobg* beside it; the versions before it are the way back. Edit's buttons say the version they
  save (*remove background · save v7*, *resize · save v7*, *normalise 6 frames · save v7*), and a
  "…" beside each holds *save as a new set…*, which asks a name; the *save as* row and its setting
  are gone. The version select tags each version with its kind (`import`, `pick`, `edit`, `nobg`,
  `32`, `h64`). A set made the old way is offered once, under the set bar, to fold into the set it
  came from: its frames become that set's next version, the catalog's links, the library and its
  sheets follow, and it is removed; *keep it as a set* is remembered. Duplicate, mirror, recolour,
  layers → set and split still make new sets. The derive takes `into` (`version`, the default, or
  `set`) and `name`, and answers the `version`; `POST /build/frames/sets/{name}/fold`; a version
  row has a `mark`; catalog revision `0003` adds `frame_sets.fold_kept_at`. Recipes' `remove_bg`
  answers the version it saved.
- **Prune counts a sheet started from a set by its id.** Since sets became catalog rows a sheet
  of a name of its own records its set's id; prune read it by name only, so the set's picks and
  cutouts looked unbuilt and were never offered.
- **Edit: each background method says what it is for, in the guide's words.** The line under
  the method tiles is the chosen method's help line from the background-remover page (what it
  suits, when to try another), with *read more in the guide →* to its section; the *method*
  caption has a ?. The guide page has a section per method now.

- **Choosing a frame set's version just switches to it.** The set bar's version select, and
  *make v<n> the current* in the assets band and the frame set viewer, make that version the
  current without making a new one; each choice used to add a *back to v<n>* copy on top, so
  looking at old versions filled the list. The later versions stay, and the next pick or edit save
  is the newest number plus one, made from the version switched to; edit works on what an edit
  save was made on, else on the version itself. A version's number is never made twice, also when
  the newest was forgotten (`versions.json` keeps `last`). ADR 0004 amended (2026-11-22); API
  schema: `/build/versions/{n}/current`, `/framesets/versions/{n}/current` (`made` is the version's
  row).

- **Pick frames on a clip opens the pick step, not a dialog.** A clip's *pick frames…* (its menu,
  its player's range, *build sprites* on one clip) reads the frames into a new set under a free
  name and opens pick on it, with everything the pick step has (likeness, normalise on save, one
  foot). A line at the top says what was made, with *change the range…* (back to the clip's
  player), *remove <set>* (back to the assets) and, when the clip made sets before, *or a new
  version of <set>*; it goes once the picks are saved. The pick frames dialog is gone. Pick also
  has *select all* (ctrl+A in the grid): every frame shown picked at once.

- **The page tightened.** One `useElementSize` (lib/hooks.ts, `{width, height}`, guarded where
  there is no ResizeObserver) for the board, the planes and the players. Settings › forges
  chooses its file through `useFileInput`; the picker reads a file through lib/base64; the
  plane's shift-pick uses lib/collections' `toggled`. The history rail shows the events the shell
  already reads (read again when it opens) instead of fetching its own. `SelectBox multiple`
  answers `onPick(values)` rather than an array dressed as an input's value. Catalog › relations'
  head counts only the ties between characters on the map. The build sheet no longer repeats style.css's scrollbars.

- **Tools and libraries tidied after a review for duplicates.** remove-background reads a folder
  in natural order (`frame_9` before `frame_10`), with the sanctioned `images.py` copy. sprite-packer's
  `--cell` and `--background` grammar is a public `sprite_packer.parsing` (`ParseError` carries a
  code) that sprite-workbench reads its knobs with. Every atomic writer in the tools and libraries
  (sprite-packer, palette-extractor, sprite-workbench, workbench-sync) does as workbench-core's: a
  temp name per write, flushed to disk, a short retry on Windows, the temp removed on a failure;
  CONTRIBUTING lists the copies. sprite-workbench's own error handlers are one table and no longer
  answer a bare `ValueError`/`TypeError` 400 or `IndexError` 404 (a bug is a 500 `internal`, as in
  the app); a knob that is not a number is `pack.not_whole`, a picked frame that is not a whole
  number `pick.no_frame`, exports that are not a list `pack.engine_unknown`. sprite-workbench gains
  `knobs.py` (the knobs' numbers) and `thumbs.LockedLRU` (the stages' caches); compose's layers are
  typed and an atlas it cannot read is logged. Smaller folds in prompt-forge, comfy-batch,
  animation-builder and workbench-audit.
- **The sheet step's cards keep one height.** On the sheet step both cards are as tall as the
  window leaves below the page head: the settings scroll inside their card with **save sheet**
  always at its foot, and the sheet is fitted inside the preview, a 1-column strip as well as an
  8-column one, so no knob, sheet shape or view (sheet, animations, data) changes the cards or
  scrolls the page. Stacked on a narrow window, each card takes its own height again.
- **The pipeline filter reads like the chips beside it.** In assets and the pickers' scope bar it is
  captioned *pipeline*; its list starts with *any pipeline*, then each pipeline with its kind's mark,
  its name cut with … and its count on the same line, and no longer grows wider for a long name.
  Chosen, the chip is lit like the kind chips, without the blue ring.
- **ComfyUI being down is said one way, everywhere a render starts.** One `ServiceNotice` (a
  warn band: not reachable, key refused, untested, paused, saved values, and a one-line compact
  form) replaces the render bar's, describe's, refine's and the split's boxes, the grey *showing
  saved values* lines, the paused lines' own note and the model's line. The render bar's state
  says *ComfyUI offline* instead of *ready* and its button is off until ComfyUI answers; edit with
  a pipeline, change view, make moves, make's describe, likeness and the prompts list, which said
  nothing, now show the compact notice with their render off. The words are *not reachable*
  throughout (*stopped answering* and *did not answer* are gone).
- **The guide scrolls like the app.** The guide drawer and the guide place show the app's slim
  themed scrollbar instead of the browser's default one.
- **The rail's runs sit further apart.** The cards of make, kept and plan are 12px apart
  in place of 8px, so the runs read apart at a glance; a short window still scrolls the rail.
- **The starter pipelines are Qwen and MiniMax.** asset-workbench bundles the Qwen-Image 2.1
  edit, MiniMax H3 image-to-video and MiniMax Music 3 text-to-song workflows from
  `samples/workflows/` as starters, beside the Qwen3-VL describe one; the SDXL txt2img starter
  is gone.
- **One migration each for the catalog and the audit file.** The catalog's revisions 0001-0030
  and the audit's 0001-0004 are flattened into a single `0001` each, which builds today's
  schema and seeded lists; a later change is `0002` onwards. A file at the old head is
  restamped `0001` by hand, and its tables stay as they are. An older file is refused. Gone with
  them are the readers of state from before: the gallery's `kept.json`, tags kept in
  `looks.json` or `images.json`, catalog dumps with looks, a settings file without `grid_rows`,
  a `versions.json` without `edit_base`, and the page's localStorage keys from before the server
  kept preferences.
- **One status icon in the title bar** (canvas 2026-11-21, S3). ComfyUI's always-shown mark,
  the red mark per connection that stops answering and the gear's update dot gave way to one
  pulse icon: grey while everything answers, red with a count while some need a look, blue
  while a newer version waits to be looked at. It opens the status panel, a row per source
  under *connections*, *this game* and *the app*, each with a dot, a state line and one action
  (*check again* and *change host…* for ComfyUI, *check now* for a check, *see what's new →*
  for an update). The rows are a registry on the page (`state/status_sources.ts`), so a new
  source is one feed registered.
- **The project page shows today's places and what the app does.** Its places follow the rail
  (edit, sheet and layers in place of compose's steps; levels and story added) with pictures
  taken again, and a new section under them has a card for each of twelve features, recolour,
  animate, layers and moves from one picture among them, each opening its page in the docs.
- **The user docs, corrected and filled in.** A clip can become frames, a few keys are fixed,
  the sheet's switches are called what the page calls them, *refine a picture* is not run from
  recipes, a GIF frame lasts 20 ms at least. Added: what the pages left out of animate (undo, the
  strip's menu, where a preview file lands), layers (flip, between keys, no point, speed), edit
  (resample, trim, work not kept), pick's likeness check, a variant and the export's id pattern
  in the catalog, and settings (the LLM providers, programs, themes, updating). Ten pages show a
  still of their place (`docs/guide/figures/place-*.png`), the pages name the guide run that
  shows them, and the tool pages say the tools need the cloned repository and uv.

### Fixed

- **The x beside "1 selected" sits level with the words.** An icon button given a size of its own kept its icon
  in its top left corner; every one centres it now.
- **The window could close itself at start**: where WebView2 was slow to come up, painting the window's
  background before it was there ended the app. Only the frame is painted until the page shows.
- **In the desktop window, a viewer's close no longer closes the window.** The viewer (opening a
  file in assets), compare, review and the whole-page dialogs such as settings reached up under
  the window's own buttons, so their close was the window's close. What they hold now starts
  under the title bar.
- **Quitting the desktop window leaves an editor open.** A picture opened in Krita, Aseprite or
  another program leaves the window's job, so quitting the app (or an update) no longer kills it
  with unsaved work. After *Restart the server* the splash and a failed start's page show on a
  page of their own, so the failed page's buttons answer and the old page stops. Show in Explorer
  selects a file whose name has a comma, and says a missing file manager as an error, not as a
  missing picture. Settings › about copies the ComfyUI address without a user, password or query,
  and counts the catalog's write-ahead log in its size.
- **ComfyUI down said once by the render bar.** Its notice already says it, with ComfyUI settings…
  and check again; the *ComfyUI offline* pill beside the render button is gone (the button stays
  off).
- **Settings › connections no longer squeezes a row.** A check that found no answer says *no
  answer* beside the controls and why on its own line under the row, so the name and what it is for
  stop wrapping a word a line.
- **A kept or dropped asset leaves *to review* at once.** Keeping or dropping in the assets place
  (k, d, the tile's button, the viewer, *keep shown*, the selection bar) takes the tiles that no
  longer fit the state shown out of the grid straight away, without reading the list again, so
  the scroll stays; the counts move with them, and an open viewer goes on to the next one.
- **The ComfyUI notice no longer fills the prompts table.** A service notice takes its own height
  in a column; only the render bar, a wrapping row, gives it a line of its own.
- **Edit's saves are one split button.** The size tab's *resize · save v<n>* no longer drops its
  "…" under it: the edit foot's save, the background tab's, the size tab's and the normalise
  dialog's are the shared split button (`SaveSplitButton`), whose caret holds the save choices,
  and the button says *replace v<n>* when replacing is chosen.
- **Edit's filmstrip ends on a long set.** The batch box and the play controls now sit flush with
  the strip's edges: the first tile is no longer half under the batch box, and the tiles no longer
  show through a gap to the right of the play controls as they scroll. With measuring off, *off
  for this set* sits on the line beside its box.
- **What the UI review of 2026-11-24 found broken** ([docs/next-steps.md](docs/next-steps.md), *The UI review of 2026-11-24*).
  The rail packs its places tighter on a window under 940px tall, so game and guide stay in view;
  settings › connections keeps the check interval's select its width however long the state reads;
  the prompts place's empty styles say where a style is saved, with a way to generate; a help tip
  opened from an upper-case head reads in sentence case; edit's "character N px" chip is legible in
  the light theme; the page editor takes nearly all of a board shortened by the pinned chat; the
  feature switches stand in one column; the disk table's "remove older versions…" sits under its
  size; the sheet's save button is centred. comfy-batch says a refused connection, an unknown host
  and a timeout in words ("nothing answers there: is ComfyUI running, and on that port?"), not
  Windows' error text.
- **Choosing another version, set or game in edit no longer has a look refused.** The size
  survey or a keyed frame asked a moment before the switch could reach the server after it, on
  the old revision or with no folder open, and was refused (409). A switch now waits for the
  looks on their way, and a look asked during it goes only if its frames are still the open ones
  (`lib/looks.ts`).
- **A frame set's older versions no longer turn into the newest in edit.** Edit kept one set of
  hand work for the whole set, so after saving v2, v3 and v4 from edit, choosing v2 showed v4's
  work laid on it, and saving there made another v4. The version folders themselves were never
  written. An edit save now keeps its hand work with its version, and choosing a version gives
  edit that version's cutouts and work (none for a pick or the set's own frames); work no version
  keeps (not saved yet, or an older save's) is set aside in `cutouts/<set>/.unsaved/`. An edit save made before this kept no work, so
  edit works on its cutouts as they are. ADR 0004 amended (2026-11-23).

- **Edit: a background method that cannot work on the frame is greyed, its hover says why.**
  checker is greyed on a frame that is no painted checkerboard; on a frame already cut out,
  smooth, pixel and halo are greyed until a colour key is picked (outline still works). Keying
  such a frame by a sampled colour was an internal error; it is refused as `edit.edge_clear`
  now. API schema: `GET /build/edit/methods/{index}` answers which methods are refused and why,
  and the error codes gain `edit.edge_clear`.
- **Edit: *saved size* shows the frame at the size it is saved at.** It was blown up to fill the
  window (a 32 px sprite at 16x) and a big one ran out of it; now one saved pixel is one pixel of
  the page, smaller only when the frame would not fit, and the chip says the scale.
- **Edit: the filmstrip's play controls are two tidy rows.** Play and the frame counter on one,
  the fps (its unit beside it, where it floated off below) and *all · checked* on the other, at
  the panel's compact size.
- **Edit: a long set name in *save as* is cut short.** *v<n> of <set>* ran over *a new set* when
  the set's name was long; it ends in an ellipsis now, the whole of it in its tooltip.
- **Edit: the background preview shows what the knobs remove.** *preview* showed the cut mask, so
  it never showed what the method and knobs now set would take, as the guide said it did. With it
  on (or **shift+P**) the canvas shows the frame keyed as the knobs say, again as a knob moves,
  what goes tinted red over the see-through squares, and a before / after split over the frame to
  drag or move with the arrows. The split is a new shared part, `SplitHandle`.
- **The board's list no longer scrolls sideways.** A long line under a row's name (a swatch's
  colour names) made the row wider than the strip; it ends in an ellipsis now, and the
  row's tooltip holds the whole of it. Edit's and compose's layers strips get the same.
- **Animate: an unsaved animation survives a reload made straight after an edit.** The draft was
  held for the session only after two effects past the paint, so a quick reload lost the last
  change (and made `test_animate_new`'s reload test flaky); it is held as it is set now.
- **Krea 2 is free under US$1M a year**, not non-commercial: its licence text (22 June 2026)
  allows commercial use, worldwide, while the studio makes under US$1M a year. The list, the
  licences tab and the guide say so.

- **The assets and a level's split stay on the game their request began on.** The asset routes
  and the split's render lookup asked for the open game again mid-request, so a switch in
  another tab could pair one game's catalog with another's files. A picture brought in from
  disk, an imported forge file and a board picture are written whole (no half file after a
  crash); *character:* reads the catalog's characters once rather than twice per character.
- **A failed refine round is said in the page's language.** The loop's `failure` carries the
  refusal's code and params (else `refine.step_failed`), which the panel and its row show
  through the error translations instead of the raw English.
- **Server tidy-ups from the code review:** a stored source gone, a describe's picture, a story
  name's limits, `one_of`, the board's number clamp and a failed chat turn's error are each
  said once; the agent route files a refusal by its type; a forge upload is no longer decoded
  in its route; a file too large for the board says the limit; the assets place no longer runs
  SQL over the catalog's tables (`catalog/repository/library_uses.py`), and forgives no missing
  table: a catalog is brought to the head before it is read, so one is a broken catalog.
- **Game › licences is no longer logged as a change.** Its read of the game's folder
  (`POST /catalog/export/game/licences`) writes nothing, like the export's plan.
- **A character's name is checked wherever it is saved.** Only the agent tools refused a name
  the catalog had (`character.exists`); the catalog's form, the new-variation dialog and a
  recolour's variation made a second one. The repository now refuses it for all of them, any
  case and spaces folded, among the bases or among a base's variations, as `catalog.name_taken`
  (`character.exists` is gone). The board tools find an animation type or a thing to tag by a
  name folded on both sides.
- **Game › licences reads a project's own pipeline from the project its render is in**, not
  from whichever game is open, so two projects' pipelines of one name are told apart.
- **Server tightening:** a model's terms, credit and licence link are put on a use, a row and the
  licences tab's model by one helper (`model_licences.add_terms`), the studio's regions are
  listed once (`model_licences.REGIONS`) and read through one `studio_region(settings)`. A frame
  set's entries and manifest are typed (`frameset.Entry`, `Manifest`) and its odd sizes counted
  once; ComfyUI's graph nodes, shape rows and Error objects are typed where they are made.
- **The catalog lists a project's frame sets once per read.** A linked set's stages read every
  set's manifest again for each link to tell whether it was cut out; the link check, the stages
  and the cut-out now share one listing per project.
- **Anchors are checked wherever they are read.** `pack-sprites` runs a hand-written
  `anchors.json` through the same checks as edit (a mark off its frame stops the pack), refuses
  `--recursive` while carrying one, and no longer copies marks onto an unmarked frame of another
  size. Frames that are not an object answer `edit.anchors_frames_not_object` instead of a 500;
  NaN or infinite numbers are `anchors.not_whole`; a frame's point names are lowercased like the
  set's.
- **`size-frames` neither crops nor overwrites silently.** `--grow` sizes the cell from where every
  frame and rescaled character lands (it was cut at the top, or padded far too tall); frames of
  mixed sizes without it are refused (`size.mixed_sizes`); two frames sharing a name (`a.png`,
  `a.webp`) are refused; a survey refuses the flags only a normalise or resize uses, and `--to 64x`
  is refused. A shrunk measure scales its box back per axis, and the trim box ignores alpha of 8
  or under.

## 1.0.0 — not tagged yet

The first release; nothing before it was published. Versioning starts here for every
project and for the API schema, which counts its own versions from here on. How it got here
is in git (`git log -p CHANGELOG.md`). What it holds:

### Smidja Studio (`apps/asset-workbench`)

A localhost page, with a Windows installer, that takes a game's assets from an idea to the
game folder. ComfyUI renders and an OpenAI-compatible LLM writes; both stay outside, set in
settings › connections. A project is a **game**: its folder, the footage it reads, and its own
place in one `catalog.sqlite3`. `asset-workbench` stays the code name of the folder, package,
command and data folders.

**Make**

- The **board** of the game's ideas, several boards as tabs: notes, pictures, sounds, swatches
  with named colours, pages that rise from the foot as a document, relations with a note,
  groups, drawing, a character's card, and animations and sheets that play. Anything on it
  can be made into something; a board exports as a zip it comes back from, or as Markdown.
- The **board chat**: a model that reads the board and changes it through agent tools,
  asking first when you want it to, with sessions and token use kept. Its *web* chip searches
  and reads pages through Tavily or a smidja-search service (experimental, off by default).
  The same tools reach any MCP client through `workbench-mcp`.
- **Recipes** (experimental, off by default): named plans of steps the server runs, a board
  planned into prompts, renders and what you keep; a refine loop is one too.
- **Generate**: pipelines (image, video and audio ComfyUI workflows, each checked against the
  ComfyUI it runs on), named run tabs, prompts written or drafted by the writer, render options
  in one fold, review one at a time, and the refine loop. A **jobs bar** shows everything
  running or waiting.
- **Make from a picture**, from anywhere it is shown: a variant, an edit with a pipeline,
  recolour, change view (a character's other sides, from seeds), make character, **make
  moves** (each clip written for MiniMax H3), match size, and turn, flip or crop in the viewer.

**Frames**

- A **frame set** comes from footage, renders or imported pictures, and every save of its
  frames is a version. **Edit** cuts out (several background-removal methods), paints with a
  pixel pencil, resizes, recolours, shows onion skins and keeps layers. **Sheet** packs frame
  sets into a sprite sheet with its animations, and **layers** lays sets over each other into
  a new one.

**Kept**

- **Assets**: everything the game made and keeps: renders to review, kept pictures, sounds,
  sheets and animations, with tags, lineage, history and an import of your own files. A long
  grid draws only what is near the view. Removing anything says first where it is still used.
- **Prompts**: saved prompts, styles, variations and versions, editable through a chat.
- **Palettes**, saved for every game, from `extract-palette` or picked by hand.

**Plan**

- The **catalog**: what the game needs and which of it exists. Characters have a family
  (variations and looks), relationships, a gallery, a story view and a reel of their
  animations. Scenes play and compose fills them.
- **Levels**: each of the catalog's areas as a level, with parallax (split and seam mended),
  tile layers, who stands where and a budget.
- **Story**: acts, quests and their steps, and what each beat still needs.
- **Game**: what the game takes on disk and what can be pruned, its pipelines, its footage.

**Everywhere**

- The **game export** writes sheets, animations and levels into the game folder through one
  adapter per engine (Godot, Unity, Aseprite, Tiled, JSON), keeping what was edited there.
- **Settings** is a page of its own with a search. Places can be turned off, an experimental
  one says so wherever it is met, every key is in one rebindable keymap, and the places' knobs
  are settings too. **Model prompts** are files you can override in settings.
- The **guide** is inside the app: a place with the docs, nine recorded runs and short clips,
  and a ? after each setting. A run's step opens the place it happens in.
- The **log dock**: the activity history, the audit trail of every change and model call,
  agent sessions, and token use by period and by day.
- **English and Czech**. Every refusal names its own code in one error shape,
  `{code, message, params, errors}`, said in the page's language (`docs/spec/errors.md`,
  `docs/spec/i18n.md`). Three themes; ctrl+K.
- **A Windows installer** (embedded Python, a launcher, Inno Setup, a tray icon) and an
  **update check**: settings › updates reads the GitHub releases, shows the notes, and on
  Windows downloads the setup, checks its `.sha256`, backs up the home's databases and
  installs it quietly, starting the app again.

### Tools (`tools/`)

- **The sprite chain**: `extract-frames` (an mp4 to PNGs), `pick-frames` (thin frames down by
  pipeline or by hand), `remove-background` (key a flat background out, with hard-edged
  methods for pixel art), `pack-sprites` (a sheet and an atlas, engine formats through the
  export adapters; `recolour-sprites` beside it) and `build-animation` (gif, apng or animated
  webp). Each stage writes a folder the next reads, plus a manifest.
- **The generation lane**: `prompt-forge` (variation prompts from an LLM), `comfy-batch`
  (render them through ComfyUI: images, clips and tracks) and `contact-sheet` (one sheet of
  what came back).
- `extract-palette` (`palette-extractor`): any images to a named palette.

### Libraries, schema and the MCP server

- `sprite-workbench`: the pick, edit, sheet and layers stages and a set's versions.
- `workbench-core`, `workbench-events`, `workbench-audit`, `workbench-flags`,
  `workbench-files`, `workbench-sync`, `workbench-export`: the server scaffolding, the activity
  events, the audit trail, the feature flags, the check of a file handed in, documents with
  more than one writer, and the export writer.
- `workbench-agent` (on PydanticAI, ADR 0001), `workbench-llm`, `workbench-prompts`,
  `workbench-websearch`: agent tools and a chat's turn, the LLM providers, model prompts as
  files, and web search behind one interface.
- `export-model` with `export-godot`, `export-unity`, `export-aseprite`, `export-tiled` and
  `export-json`: an export in no engine's words, and one adapter per engine.
- `workbench-api`: the app's HTTP API and its agent tools as an OpenAPI 3.1 schema, tested
  against the running app.
- `workbench-mcp` (Go): an MCP server that relays the running app's agent tools.

### Working on it

- Python is formatted and linted by ruff (the root `ruff.toml`) and type-checked by
  basedpyright; the page is TypeScript, compiled per file by esbuild. A test fails otherwise.
- The tests run in Docker; `scripts/affected-tests.py` runs what a change can break, and
  asset-workbench's import rules are a test (`tests/core/test_boundaries.py`).
- `task --list` names the common commands; `task release` makes a release
  (CONTRIBUTING.md, *Releasing*); gitleaks scans before a push and before a build.
