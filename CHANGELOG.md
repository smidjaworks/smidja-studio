# Changelog

What has changed in the repository, newest first. Every project carries the same
version in its `pyproject.toml`, and this file records them together. The API
schema (`schemas/workbench-api`) keeps its own version, since it is a contract.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## Unreleased

### Added

- **Updates** (update check canvas 2026-10-28, A + B2 + C1): settings › updates says which
  version this is, asks the GitHub release feed whether a newer one is out (once a day, each time
  it starts, or never; *check now* always asks; nothing is sent but the request), and shows its
  notes, with *skip this version* and *show it again*. A new version is told once, as a toast, and
  the gear keeps a dot until the section is looked at. The Windows install downloads the setup,
  checks it against its `.sha256`, waits until no job and no other copy runs, backs up `catalog.sqlite3` and
  `audit.sqlite3` into `backups/<from>-before-<to>/`, and closes; the launcher starts the setup
  quiet, and the setup starts the app again, which says what it was updated from. A git checkout
  is told the commands to type. API 8.7.0: `/updates` and its posts, the `update_check` setting,
  the `update.*` codes.
- **Rotate and make character from the library**: a library picture's ⋯ menu, its viewer and the
  selection bar's *more* offer *rotate…* and *make character…*, as a render's do in the gallery.
  The character links the library entries themselves (no match check: it reads renders); rotate's
  set holds the picked views and opens in edit.
- **The sentence writer reads the board** (sentence context canvas 2026-10-27, B): *start from a
  sentence…* reads what was selected when it opened, shown as chips under the line (× leaves one
  out, *none* all). *pick on the board…* folds the dialog into a bar over the board, where a click
  ticks a thing or unticks it (a box adds, a group takes what it holds) and nothing moves or opens;
  *done* or Enter brings the dialog back as it was. Pictures read are described first (*describe 2
  pictures, then write*; kept for *write again*), and relations touching what is read go with it.
  The writer builds on what it reads rather than repeating it, and offers no colour the board's
  swatches have. `POST /board/from-sentence` takes `context` (API 8.6.0).
- **Generate tabs have names of their own**: a tab is a run setup, not a pipeline, so several may
  render with one pipeline. A tab is `tab <n>` until renamed (double-click it, or right-click ›
  *rename…*; a duplicate is `<name> copy`), and its pipeline's model and task is its second word.
  *+ new tab* offers the pipelines the open tabs use first, where it used to hide them. The gallery's
  tab filter and badges, *copy to tab* and *also in the line* show the name. API 8.5.0:
  `PUT /generate/tabs/{tab_id}/name`, `name` on a tab and on a new tab's body, refusal
  `tab.name_empty`. Czech words in `lib/locales/cs/generate.js`.

- **Rotate a character** (rotate character canvas 2026-10-27, 2A): a picture's other sides
  through an image edit pipeline (Qwen-Image edit). From one render's ⋯ menu, the lightbox or
  the selection bar's *more*, or *rotate…* beside a catalog character's portrait. The dialog puts the
  picture in a compass of the eight sides (front, front-right, right, back-right, back, back-left,
  left, front-left), the one it faces greyed; each side chosen is an `edit` render of it with 1, 2, 4
  or 8 seeds, its instruction editable, plus an *other direction* written by hand. The views are
  held as `<name> · <side>`, tagged `rotate` and the side. One view is picked per side beside the
  turnaround as it fills; *make frame set →* builds `<name>-turnaround` in turnaround order (the
  picture at its side) and opens it in edit, and from the catalog *add N to <name>'s references*
  keeps them as the character's references (`POST /catalog/characters/add-references`, API 8.3.0).
  The eight sides' words are `shared/views.js`, which make the missing directions now asks with too.
  Czech words in `lib/locales/cs/rotate.js`. Each side starts from the picture's own seed
  (*start from this picture's seed*, on), the others after it. *Skip the prompt enhancer (faster)*,
  on by default in rotate and in edit with Qwen for a pipeline that has one, sends the instruction
  to the model as written: the Qwen-Image 2.1 edit template rewrites it with a 9B LLM, thinking,
  before every picture. An edit takes `skip_enhancer` and a workflow says `enhancer` (API 8.4.0);
  comfy-batch's `find_prompt_enhancer` finds the switch.

- **Start from a sentence lists what the writer wrote before it lands** (sentence dialog canvas
  2026-10-27, B): the notes are ticked rows under the line, the palette last with each colour
  pressed to stay; *write again* asks once more with the line kept, and the yes counts what lands
  (*add 3 notes and the palette*). The line is a textarea with its count.

- **A board page is a document card and opens in a wide drawer** (board page canvas
  2026-10-27, P1 + E1): on the board a page shows its title, the rendered text fading out
  and its counts (to-dos, links, words); double-click, Enter, the bar's *open* or the dock's
  *page* open it in a 760px drawer over the board's right (`Drawer` gains `size="wide"`).
  The board stays beside it, so a `[[link]]` shows its thing. The drawer (page editor
  canvas 2026-10-27, A): the title is its head and the page's first heading, with the
  board, words, to-dos and saved under it; *write | side by side | preview* are icons beside
  close (`Drawer` gains `actions`; a `Segmented` option may be an icon, named by its
  `title`); a row puts markdown in (heading, bold, italic, list, to-do, quote, *link a
  thing…* from the board's names, a colour as `#hex`, and *what the page takes*); ctrl+B and
  ctrl+I are the `board.page` keys. The text under the title is written in a darker well
  with its marks toned down, and no longer repeats the `# title` line. Enter goes on with a
  list, to-do, numbered or quoted line (an empty one ends it) and Tab / shift+Tab indent a
  list's lines; a `` `#hex` `` is underlined in its colour while written, and a colour from
  the picker is taken out by one undo.

- **Every key is in one keymap and can be rebound** (keys canvas 2026-10-27, K1):
  `lib/keymap.js` holds each place's actions with their default keys; settings › keys lists
  them, a group per place, each key a button that takes the new one (Escape cancels, Backspace
  clears, ↺ back to the default, *reset all…*); Escape, Enter, the arrows and a held key are
  listed but fixed; a clash with another key in the place or in the shell is said on the row.
  The hints under a view and the ctrl+K palette show the keys as bound now. The keys are the
  shared preference `keymap` (only what differs). The shell, the board, the gallery, compare,
  the library, the frame sets, the viewers, the players, the level editor and play mode,
  settings itself, and the build stages (pick, edit with its tools, compose, animate) are on it.

- **The places' knobs are settings** (behaviour canvas 2026-10-27, B1): `lib/knobs.js` holds
  what was a number in the code, each declared by the place that reads it; settings ›
  behaviour lists them, a group per place, with the control the kind implies and ↺ back to
  the default. The first set: key hints on or off, the canvases' zoom step, what a double-click
  on the board's plane adds, new note and page sizes, the board's save delay, edit's zoom step,
  brush size step and shift nudge, compose's shift nudge, the players' seek. Kept as the
  shared preference `knobs`.

### Fixed

- **The installed app missed the build step's page**: the setup's package left out
  `ui/static/stages/build/` (hatchling skips what `.gitignore` names, and `build/` matched it), so
  the page asked for `stages/build/build.js` and got 404. pyproject ships it as an artifact; a test
  fails when a tracked source file is gitignored and not shipped.
- **A press on the board closes its sheet**: a board page's or a swatch's sheet (`Drawer
  side="bottom"`) closes, sliding away, when the board around it is pressed, as Escape does; the
  press still reaches the board, and a press on the sheet's own menus and pickers does not close
  it. A side drawer stays and follows the tile picked. What closes what, and how, is now written
  down in `docs/design/foundations/interaction.md` (Closing what is open).
- **The board's swatch sheet, pick bar and reads chips look right**: a swatch's colours open in a
  sheet as wide as a row needs (560px at most), centred at the board's foot and as tall as its
  colours, a row under the other, where it spanned the window in 380px columns. The pick bar's
  button says *done* alone (its keys, Enter and Escape, are in its tooltip), not *done enter esc*.
  A chip with × (the sentence dialog's reads, the gallery's filters) lines its icon, name and a
  bare × up on one line, where the × was a white browser button.
- **A board page's sheet slides up smoothly**: its text took the focus as it opened and the
  board scrolled 312px to reach it, so the sheet jumped into place and the board under it
  moved; it now takes the focus without scrolling. A drawer with a scrim (a page, a swatch's
  colours, the library's and frame sets' drawers, the prompt library) also slides away when
  closed with Escape or ×, as it came (a fade under reduced motion).

- **The colour picker's hex row in a drawer** (a board page's colour): the drawer's field rules
  stacked *hex* over a 36px field and pushed HSV | RGB out of line; the picker now sets its own.

- **A board page's title, views and marks have their corners again**: they asked for a
  `--radius-row` no theme defines, so all three drew square; they take 4px, a row's inner radius.

- **Reduced motion reaches every slide and loop**: a drawer and the bottom sheet fade in rather
  than slide, a toast fades in, and the jobs ring, the indeterminate job bar and refine's live
  dot stand still under `prefers-reduced-motion`.

- **sprite-workbench alone draws its warn colours**: its copy of the tokens had no
  `--accent-warn`, `--accent-warn-bg`, `--accent-danger-bg` or `--accent-info-bg`, so compose's
  "behind" order chip and a warn toast drew nothing on the standalone page.

- **The design system follows the code**: `docs/design/` (components, patterns, the
  foundations, drift recounted, decisions for 10-26 and 10-27, `reference.html`) and the
  component catalog name the keymap, knobs, the settings side list, the bottom sheet, the board
  page and the make dialogs, and each section's class prefix.

- **A swatch's colour picker opens under its colour**: the board's bar was centred by a
  transform, which placed the picker from the bar instead of the window, so it opened far off,
  cut by the screen's edge, and a press on its hidden part closed it.

- **The board's make dialogs overflowed**: *start from a sentence…*, *prompts…* and
  *character in the catalog…* asked their body for 520px inside the 480px small dialog, so
  the sentence field ran out of the right edge. The three take a width of their own, 560px
  (`.bd-make-dialog`), and the body sets none.
- **A board swatch wrapped its last colour out of its box**: the item and the drawing inside it
  were both `.bd-swatch`, so the padding and the border counted twice.
- **A double-click on a board thing opened nothing and added a note instead**: the canvas
  captures the pointer at a press, so the browser aimed the double-click at the plane. The
  canvas now looks up what is under the pointer and writes, opens or names it.

- **Settings › comfyui tests the connection**, as the LLM tab does: a host typed and not yet
  kept is kept, then asked for its version.
- **A pipeline is checked against this ComfyUI for its files too**, not only its nodes: a
  checkpoint, LoRA or VAE (any choice input) set to something ComfyUI's lists do not offer is
  named (`/generate/compat` gains `values`). Importing a workflow answers the same check for
  it (`check`) and the toast warns what is missing; the file is imported either way.
- **A board relation can carry a note** in markdown (why the two are related), drawn under
  its name while it is selected and read by *make… › prompts*.
- **A board is exported as one zip** from its tab's menu: a board zip (`board.json` and its
  pictures, library ones too) that *+ new board › from a board zip…* brings back, or Markdown
  (`board.md` and its pictures) to read anywhere. workbench-export gains `zip_files`.

### Changed

- **asset-workbench's import rules are a test** (`tests/core/test_boundaries.py`): every module
  is base or in one area, base imports no area but the roots that wire them, areas meet only along
  listed edges without a cycle, no route imports another and no `_name` leaves its module.
  `affected-tests.py` runs it for any source change. What the areas shared moved down:
  `Busy` to `busy.py`, the LLM reply readers to `services/llm_reply.py` (`reply_object`,
  `same_words`), the describe pipeline's choice to `services/describe_service.py`, the upload
  body and file serving to `web/wire.py`, a known project's output root and set removal to
  `services/set_admin.py`. No route or answer changed.

- **asset-workbench is called Smidja Studio** (the asset forge): a pixel anvil is the logo
  (the page's mark, the tab icon, the tray and the site), the window title and the title bar
  name it, and the installer installs *Smidja Studio.exe* with its own icon
  (`branding/smidja-studio/`). An install from before upgrades in place (same AppId and
  folder) and loses the old exe and shortcuts. `asset-workbench` stays the code name: the
  folder, the package, the command and the `.asset-workbench/` data folders are unchanged.

- **A board page rises from the board's foot and opens to be written**: its drawer is a sheet
  over the lower two thirds of the board (`Drawer side="bottom"`), the text centred in the well;
  it opens on *write* every time, and side by side or preview last while it is open.

- **A swatch's colours are changed in a sheet of their own** (board palette canvas 2026-10-27,
  C + D3): a double-click, Enter or the bar's *colours…* raise it from the board's foot, as a
  page rises, and the board moves the swatch above it. A row per colour: drag it by its grip
  (or alt+↑ ↓), its picker, its hex, a name (*coat*, *outline*) and ×. *add a colour ▾* holds a
  new colour (its picker opened), the colours of a picture on the board, and shades of the
  chosen one; it is also the bar's +, which no longer copies the last colour. Swatches gain
  `names`, which the writer reads with the palette and the markdown export prints (API 8.2.0).
- **A `#` in a board page lists the board's colours at the caret** (P2): type on to narrow by
  hex or name, Enter puts it in as `` `#hex` ``. The colour button's picker offers the board's
  colours too.

- **All the Python is linted and formatted by ruff** (0.17.3, pinned in the root `ruff.toml`;
  line length 100): one reformat of ~390 files (skipped by blame through
  `.git-blame-ignore-revs`), the safe fixes (sorted imports, `X | None`, `datetime.UTC`) and
  a few by hand, among them two closures that read a loop variable late (compose's layer
  paste, a threads test). Every project's `tests/test_style.py` fails on unformatted or
  unclean code, `affected-tests.py` checks the changed files first, and
  `scripts/git-hooks/pre-commit` (opt in with `git config core.hooksPath scripts/git-hooks`)
  formats at commit. See CONTRIBUTING.md, *Style: ruff*.
- **Settings is a side list with a search** (settings redesign canvas 2026-10-26): sections
  under *services* and *workbench*, each setting one row (name, hint, control, saved ✓;
  `SettingRow` in `ui/setting_row.js`), and a search that finds settings in every section and
  shows them, live, where they can be changed. The ComfyUI host says at its end whether it
  answered; the workflow and library folders are picked through the shared folder field;
  LLM providers are cards that say whether they need a key, and a stored key is a pill with
  *replace…* and *remove…*; themes are swatch cards beside a dark-mode switch; programs are one
  table with a ⋯ menu per row, a program chosen through the folder field (`/browse` gains
  `pick=program`, API 8.1.0). `Tabs` gains `vertical` and heads, `OptionCards` `columns` and
  `art`.
- **Empty and loading look the same everywhere**, in six kinds: a page with nothing, a section
  with nothing (now with its icon), a slot that keeps its picture's size (a dashed box with the
  icon of what goes in), *needs something first* (a warn-tinted note whose button goes to the
  missing thing: *pipelines →*, *catalog →*), *nothing matches* (with *clear filters, show
  all N*), and loading (a small ring and what is read, never a bare *loading…*, shown only
  after a moment). About 70 hand-drawn lines and boxes moved onto them.
- **The project page (`site/`) catches up with the app**, in the same design: the hero
  names pictures, clips and music; make and build list the idea board, sweeps, compare and
  looks, layers, engine files, the catalog and levels; quick start mentions the Windows
  setup exe and opens with no folder. *Docs* leaves the bar until the docs cards open.
- **One folder picker everywhere**: a path to type or paste, *browse…* opening the list
  under it, and *up* as the list's first row. The exports, open, the pipelines, the frame
  import and the game's sources all use it; the sources dialog has one foot (cancel and
  *add this folder* while adding).
- **The places rail reads in three named runs**: *make* (board, generate, compose), *kept*
  (prompts, library, frame sets, now in the order the flow uses them) and *plan* (catalog,
  levels), each with a small heading. A run is a `heading` on its first item in `nav.json`;
  `NavRail` stays generic.
- **The page speaks Czech.** Settings › appearance › language picks English or čeština
  (kept on the server, so another port follows it; picking reloads the page). Every
  refusal is said in Czech by its code and params, and the shell (title bar, rail,
  stepper, settings, palette, open dialog, shared controls and dialogs) and the board
  are translated; the other places still read in English and follow place by place.
  A test holds the catalog to every code and every sentence the page asks for. See
  `docs/spec/i18n.md`.
- **Every failure has a code.** The page's errors were `{"code", "message", "params",
  "errors"}` since 1.0.0 with fallback codes only; now each refusal in asset-workbench
  and the sprite-workbench stages names its own (`board.limit_reached`,
  `catalog.slot_taken`, `edit.layer.wrong_size`, 492 in all), with the values its
  sentence is built from as `params`, so the page can translate it. The words and the
  statuses are as they were. A test reads every refusal in the source and holds the
  codes to the schema's new `ErrorCode` enum (API 8.0.0). See `docs/spec/errors.md`.

## 1.0.0 — 2026-10-26

The first numbered release. Versioning starts over here; the older `v4.0`–`v6.0` and
`asset-workbench-v*` tags stay as history. What exists at this point:

### Tools (`tools/`)

- **The sprite chain**: `extract-frames` (an mp4 to PNGs), `pick-frames` (thin frames
  down by pipeline or by hand), `remove-background` (key a flat background out, with
  hard-edged methods for pixel art), `pack-sprites` (a sheet and an atlas, engine
  formats included) and `build-animation` (gif, apng or animated webp). Each stage
  writes a folder the next reads, plus a manifest.
- **The generation lane**: `prompt-forge` (variation prompts from an LLM),
  `comfy-batch` (render them through ComfyUI: images, clips and tracks) and
  `contact-sheet` (one sheet of what came back).

### asset-workbench (`apps/asset-workbench`)

- A localhost page that drives both lanes. A project is a **game**: its folder, the
  footage folders it reads, and its own `catalog.sqlite3`.
- The rail's places: the **board** of the game's ideas (several boards, as tabs);
  **generate** (pipeline, prompts, render, gallery) with run tabs and the refine loop;
  **compose** (pick, edit, sheet, scene) on sprite-workbench's stages; **frame sets**;
  the **library**; **prompts** (saved prompts, styles, variations, versions); the
  **catalog** of what the game needs against what exists; **levels** drawn from the
  catalog's areas, exported to Godot; and the **game** place (disk and prune,
  pipelines, footage sources).
- Image, video and audio pipelines, each kind shown, collected and played; describe
  from an image; an LLM writer for prompts, songs and edits.
- Game export through `workbench-export` (keeps what was edited in the game folder),
  the activity log (`workbench-events`), the audit trail and log dock
  (`workbench-audit`), ctrl+K, three themes, and one typed error shape.
- A Windows installer (embedded Python, a launcher, Inno Setup, a tray icon).

### Libraries and schema

- `sprite-workbench`: the pick, edit, pack and compose stages as a library.
- `workbench-core`, `workbench-events`, `workbench-audit`, `workbench-export`: the
  server scaffolding, the activity events, the audit marks and the export writer.
- `workbench-api`: asset-workbench's HTTP API as an OpenAPI 3.1 schema, tested
  against the running app.
