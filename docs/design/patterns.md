# Patterns

How the components are put together. Each pattern names the components it is made
of (see [`../spec/component-catalog.md`](../spec/component-catalog.md)) and the
rules that hold it in place. A section's own spec in
[`../spec/sections/`](../spec/sections/README.md) says what a view holds; this
says how every view is laid out.

## The shell

```
┌──────────────────────────────────────────────────────────────────────────┐
│ .title-bar   anvil · smidja studio · fox › render › tab 1 history ☾ ⚙ │ 44
├──────┬───────────────────────────────────────────────────────────────────┤
│      │ .stepper   1 pipeline — 2 prompts — 3 render   (generate only)    │ 58
│.places├───────────────────────────────────────────────────────────────────┤
│ 64   │ .stage-head   title · count · hint                     actions    │
│board▾│ .knobs        the stage's inline controls                         │
│rcp ▾ │                                                                   │
│gen ▾ │ content: the grid, workspace, list or canvas the stage is about   │
│edit▾ │                                                                   │
│sheet▾│                                                                   │
│lyr ▾ │                                                                   │
│assets│                                                                   │
│prmpt │ .key-hints   sticky at the foot                                   │
│ ...  ├───────────────────────────────────────────────────────────────────┤
│ game │ .log-dock    (when settings › log is on)                          │
└──────┴───────────────────────────────────────────────────────────────────┘
```

- The **title bar** spans the window in every place. There are no game tabs (a window per game,
  ADR 0009): its middle names the game, whose name opens the game's menu (`.game-crumb`), and
  where the window stands. Its actions come in scope groups (game, ComfyUI, app) with a 16px
  `.bar-rule` between them.
- The **places rail** is `NavRail` over `lib/nav.json`. The current place is
  brand with a 3px edge bar. Its places come in runs, each a card of its own
  (`.place-run`, hairline border on `--bg-panel`, 8px corners, 12px apart) with its
  group head (`.place-head`) at its top: *make*, where board, recipes,
  generate and the frame places (edit, sheet, layers) read as one flow (a small chevron
  under each), *kept* (assets, prompts) and *plan*; the game sits at the foot.
- The **stepper** shows only in generate (pipeline, prompts, render) and on a recipe's
  steps: steps joined by hairlines,
  the current filled, a step that left evidence ticked, one that cannot be
  visited yet disabled with its reason.
- The **history rail** slides in from under the title bar over `--rail-scrim`,
  or docks beside the stage when pinned; it is a `Rail`. History holds what ended; what
  runs or waits is the **jobs page** (`#/jobs`), opened from the title bar's pill. The board's chat rises from the foot of its
  canvas instead, clear of the rail, and pins as a band under it. Never blur.
- The **guide drawer** (`GuideDrawer`) hangs from the same edge: the project site's docs in the
  app, opened at a section by a setting's ? or at the overview from the palette. It is over the
  dialogs too (settings among them), so a ? in one opens it beside it, and it never pins.
  Opening it closes a rail open as a drawer, and a rail opened closes it.
- With no game open there is no rail: the games page.

## A place

A place (assets, prompts, catalog, levels, game) is one column (the
board is a canvas, below):

1. `PageHead`: title, count and what the page is on line one; its search
   (`QueryInput`), filters (`ChipGroup`, `Segmented`) and tools on line two,
   `.grow` pushing the tools right.
2. The content: a grid of `ImageTile`s, a list of rows, or a table.
3. `KeyHints` sticky at the foot when the content is a grid.
4. An item opens in a `Drawer` from the right; the page under it stays.

A thing seen several ways in a place (a catalog character) heads its form with its name on
a line of its own: the portrait, the name and its one-line facts, then its actions on the
right (*make ▾*, remove, the one filled save); under it, when it has any, its family as a strip
of `VariationChip`s; then the view switch (`Segmented`) on its own line. The views never share
the name's line, so a long name never wraps a word a line.

## A stage

A stage (a step of generate or compose) is `.stage-head` (16px title, count,
actions on the right, the one `.btn.filled`), an optional `.knobs` row closed by a
hairline, then its content. The build steps sit under the set bar
(`.setbar`, 46px, frame set `SelectBox`, this set's `MenuButton`), scoped under
`.build-scope`.

**One filled button per view**: the action the stage exists for (render, save the
picks, save the sheet). Everything else is tonal or text.

## A dialog

`Dialog` + `DialogHeader` + a body (`FormRows`, `TwoPane` or `.dialog-body`) + `DialogFoot`
(`.dialog-footer`).

Concise (desktop look canvas 2026-12-04, G):

- A dialog is as big as its fields (the sizes below); a form is one column of rows (`FormRows`).
- Two to four short choices are chips (`ChipGroup`, or `Segmented` for views) with one hint
  line for the chosen one, never `OptionCards` with a sentence each. Cards stay where a card
  carries a picture (a theme), or where more than a sentence is truly needed
  ([drift](drift.md#dialogs) names the few left).
- A long list of choices (providers, kinds) is a `SelectBox`, not cards or a wall of chips.
- One caption per field and at most one hint line under it. A footnote, an aside, a *what this
  means* paragraph goes to the guide, through the dialog's `?` where it has one, or is cut.
- Rarely changed settings fold under one *more* line (`MoreFold`), held open while a choice in
  it must be made now.
- A file or folder is the shared `FolderField` (the path to type; in the desktop window *choose…*,
  the system's own file window; the page draws no folder list) and the picker's drop box, as
  they are.
- The foot: cancel and one filled verb that says what happens, with the count where there is
  one (*export 12 sheets*, *import*, *add the connection*). Enter presses it, Esc cancels
  (`Dialog` does both).

- The header's only icon is its close (and icon `actions` beside it, where a dialog has
  them). A footer's buttons are words: no icon, except a direction arrow that is part of the
  words (*open in generate →*). `tests/ui/test_design_system.py` holds it, in every foot.

- Sizes: the one set (approved 2026-12-19, "Dialogs, one set"), every dialog on it since
  2026-12-20 (the picker last, until it moves): a question is `question` (440: the title is the
  question, the red commit names what goes; a name asked is one too); a form is `rows` (680), its
  body `FormRows`, one decision a row, the control in a 300 column; a tool is `tool` (1120) and a
  picker `chooser` (880, or `tool` with pictures), its body `TwoPane`: what you look at on the left,
  scrolling on its own, the decisions a 320 column on the right. A question and rows are as tall as
  they need, up to min(760px, 90vh), the body scrolling past it; a chooser and a tool keep that one
  height on every tab and step, so nothing jumps. Their width does not follow the window: a form
  or a table gains nothing from a longer line. Each closes on `DialogFoot`: the outcome sentence
  left, *cannot be undone* once there, cancel, one tonal second way at most, the filled commit
  with its count. The title is the verb and the thing (*export the hand-off*), or the question; no
  subtitle, no key hints.
- A chooser or a tool whose body is a grid of pictures or clips is `wide` too (a `Dialog` prop):
  its width follows the window, min(1600px, 94vw). The pickers (`PickerDialog`, a picture for
  the board, a level, the sheet, refine), make moves, change view, missing directions and
  normalise are.
- Only the ctrl+K palette (620px, near the top) sets its own width, and review and compare take
  the whole window; settings is `page`. Nothing else sets a width or a height:
  `tests/ui/test_design_system.py` lists these and fails on a new one.
- Sections are `Tabs` under the header (`.tabstrip`); a dot marks a tab with
  unsaved edits.
- One caption style (D1): every field's caption sits above its control in `label.field`'s look
  (12px, `--text-secondary`, 4px over it). It is the control's own `label` where that draws above
  (`TextArea`), `Captioned` (`ui/fields.tsx`) where the control has none (a `SelectBox`, a bare
  `TextField`, a `Segmented`, an `AnchorGrid`), and `.field-cap` over a group that is no single
  control (*what goes in*, *pictures*). No select goes without one (*pipeline*). The upper-case
  micro head is for a group outside a form, never a dialog's field. A control kept in the foot
  keeps its caption beside it (a `Select`), so the foot stays one row, as a stage's or a panel's
  knob row does (`Select`, `Knob`).
- What went wrong is one `DialogError` (`ui/dialog_error.tsx`) at the end of the body, or of the
  form's column where the body has two: a danger-tinted block with a warning icon, `role=alert`,
  the words through `errorText`. Never a red line among the fields or in the foot, so nothing
  above it moves when it comes, and never a toast: a dialog whose request can be refused runs it
  through `useAction({ inline: true })` and stays open on its `problem`. `tests/ui/test_no_hand_rolled.py` holds the captions and the errors.
- The foot: on the left a quiet extra (`.btn.text.remove`, *open in generate →*, a hint), then
  `.grow` (a hint may be it, `.hint.grow`, with any text extra before it), then cancel or
  close (`.btn.text`, never tonal) and the yes (filled, or `.btn.danger` when it removes)
  last; another way to finish (*write, stay here*) is tonal, between cancel and the yes. While
  a job runs, its stop stands where the yes was. A last step that leaves nothing to do ends on
  *close* alone, never *done*; a dialog whose choices are its yes (send to a board: a tonal
  button per board in the body) has cancel alone; a read-only one (a batch, a turn's calls) has
  *close*. The foot holds words only: a tick, a choice or
  a field that changes what the yes does is the body's. `tests/ui/test_design_system.py` holds
  both, its `FOOT_CONTROLS_KEPT` the few feet not moved yet.
- An export dialog (a level, game assets, the board, images, the gaps hand-off) chooses its
  engine or format in the body, first, as chips under a caption (*engine*, *format*, *how to
  export*), with one hint for the chosen one on what it writes; never a select in the header,
  and the title stays plain (*export level*). What it will write folds under *what will be
  written*, its line the counts. Where it writes into a game's folder, a file changed
  there since is asked under one caption, *files changed since the workbench wrote them*
  (`ConflictChoice`, `shared/exportdialog.tsx`). Dialog consistency canvas 2026-11-18, 4A.
- A frame set made under a name (build sprites, import frames, a mirrored copy, an edit's
  results) says what a taken name does with `IfTaken`: *add to it · replace it · new name*; the
  choice is the answer, never asked again (3A).
- A remove is asked with `RemoveDialog`: the title is the question ("remove fox?"),
  the body says what goes, what uses it and is left without it (`used`: a table under a line in
  `--accent-warn`, counted by the server, never a guess) and what stays, the yes repeats the verb
  in red. A thing still in use can be removed all the same: the dialog says so, the person
  decides. Any other question is a `ConfirmDialog`. One prompt of the batch is removed unasked and a
  toast offers *undo* (it is only text, and nothing else goes with it); several at once are asked.
- While a job that cannot outlive it runs inside it (a save, a write), the dialog is
  `locked` and its close is disabled.
- A dialog that launches renders never holds the window for them. It is opened through
  `openDialog` (`state/dialog_sessions.ts`) and drawn by the shell over whatever place is
  shown; its renders go on the render line and it can be closed at once. Its strip in
  the jobs page names it with one text button (`.jstrip-open`: *see the variants…*) and a `done`
  toast says when it is ready; either opens it again where it was, from any place and
  after a reload. What it holds is its session, kept with the project, not in the page.
  When its results wait in assets for review (a variant, an edit), the finished strip leads
  with a tonal *review N →*, the review of just its renders, and its own button stays text.
- A dialog that waits for a model instead (steps from writing, prompts from the board,
  describe an image, split a picture into layers) can be closed the same way, but its wait
  is the page's: it is not opened again after a reload. Its strip has **hide** and **stop**.
  It never ends silently: stopped, stopped because another game was opened, or cut off by a
  reload, a toast names it and says which (*…: stopped*, *…: stopped, another game was
  opened*, *…: cut off by a reload; ask again*), and the server stops with it and keeps
  nothing of it.

## A drawer

`Drawer`: a side panel over the page's right edge, min(440px, 100%) wide,
`--bg-bar`, `--border-strong` on its left, `--shadow-snackbar`. A head (picture,
title, meta lines, then its `actions` and close), a scrolling body of `Facts` and
fields (padded 18 by 20, head 16 by 20, foot 14 by 20), a foot of actions:
`.btn.text.remove` on the left, save on the right. It slides in from the right (.22s)
and out again (.18s) when Escape or × close it, or when its `open` turns false; a
parent that stops drawing it after a save just removes it, and one taking over from a
drawer already open is drawn `still`, in place. Escape closes it; a `scrim` dims the
page lightly and still lets it be clicked. A drawer that may stay is pinnable
(`PinButton` in its head): pinned, it is `docked`, a column of its page (the history
rail, the shelf) or a band under it (the board's chat). `side="bottom"` makes it a sheet over its
page's foot for the one thing it opened on (a board page, a swatch's colours): a press on the page
around it also closes it, as Escape would, and still reaches the page; a side drawer
stays and follows the tile picked (see [`foundations/interaction.md`](foundations/interaction.md#closing-what-is-open)). What it focuses on opening takes the focus with
`preventScroll`, or the page scrolls to it mid-slide; and nothing on it is
transformed or `will-change: transform` once still, since a `ColorBox` or menu list
inside would be placed from it.

- An editor that wants the page's width is a sheet: `side="bottom"`, over the lower
  68% of the page (at most 760px), rounded at the top, rising from below. The board
  page is one; a swatch's colours are a shorter one (min(46%, 420px)).
- An editor that saves as it is typed has no foot and no second close: its views
  are icon `actions` beside close (a `Segmented` of icons named by their titles),
  its title is the head itself.

## Settings

Settings (`panels/settings/settings.tsx`) is a `Dialog` of size `page` (nearly the window: 96% wide,
at most 1440px, 92% tall; it had shrunk as a large one, TODO 2026-11-18) over whichever place
is shown, which stays in view behind the scrim. Its header says *settings* and,
quieter, *the same for every game*, since what it holds is the app's. The body is
a side list (`.settings-nav`, 256px: the search, then the sections, a vertical
`Tabs` under the heads *services* and *workbench*, each section with its icon, a
status dot and, while searching, its count of hits) beside the open section in one
column, at most 760px wide; each scrolls on its own, so the side list stays. The
foot says *each change is kept as you make it* and has one text button, *close*.

- It has an address, `#/settings/<section>`; ×, *close*, Escape (from a field too),
  a press on the scrim and the browser's Back all return to the address it was
  opened from. The gear is pressed while it is shown.
- A question it asks (`RemoveDialog`, `ConfirmDialog`) is drawn beside it, not in
  it, and stacks over it.

- The search (`/` focuses it) matches every setting's name and hint without
  accents or case and shows the hits live under a crumb (*behaviour › board*);
  Enter goes to the first hit's section, Escape clears.
- A section opens with its head: its icon in a tile, its name over what it is
  for, its tools at the right (test, detect again, reset all…).
- Every setting is one `SettingRow` in a `SettingGroup`: name and a short hint on
  the left, the control on the right, a saved ✓ by the name, the server's reason
  as an alert under it. The control is the shared one its value implies: `Switch`,
  `Segmented` or `SelectBox`, a `NumberField` with its unit, a `FolderField`,
  `OptionCards`.
- **Behaviour** lists every place's knobs (`defineKnobs`), a group per place, in
  the rail's order; a changed knob has ↺ back to its default, and *reset all…*
  asks through `ConfirmDialog`. **Keys** lists every scope's actions
  (`defineKeys`), each key a `KeyCapture`; a fixed key is shown locked; a clash is
  said on the row, not prevented.
- The server's rows are drawn from one list, `settings_registry.py` (each setting's
  name, hint, kind and where it is kept, a file or the keyring, sent as
  `settings.described`); the page puts the rows only it keeps (programs, theme,
  language, check now) after the row each follows, in the same `SettingRow`, so the
  two look alike and the search reads both.
- **Updates** says the version, what the feed said, and, when a newer one is out,
  an info-washed panel with its notes and *get it*; until it is looked at, the
  status bar has a `--accent-info` *something new* (its panel has an *updates* row), and the
  toast says so once.
- Only what differs from a default is stored.

## Help for a setting

A setting says its name, and a hint under it when a few words fit on its row. When it needs
more than that, it gets a `HelpTip` (design canvas 2026-11-16, TA): a small ? after its label
that opens one or two sentences, a line on what is wrong here when something is, and *read
more in the guide →*, which opens the guide drawer at its section.

- **When.** A setting whose name does not say what it changes or where (*send it as a
  picture*, *seed scope*), one whose effect is only seen after a render, or one a pipeline
  decides (*skip the prompt enhancer*). Not one the name already says (*images per prompt*,
  *size*), not every row of a section, and never a ? for words a hint can say in its row.
- **Where.** Right after the label: `help` on a `Check` (outside its `<label>`, so the ?
  never ticks it) or a `Select`, after a section caption's words otherwise. One ? per setting;
  a choice's options keep their own `title`s.
- **Words.** The popover's title is the setting's name as it reads on the page, through `t()`.
  The sentences are the guide's, written once: the help line its section opens with
  (`> help: …` under the heading in `docs/guide/src/`, plain words), which the page reads from
  the built guide's `help.json` ([guide](../guide/README.md#help-lines)). They say what it does
  and what it costs, present tense, as the voice says ([voice](foundations/voice.md)), and read
  as well in the popover as atop the section. Their Czech is in `lib/locales/cs/help.js`, in the
  same commit. What is wrong *here* (this pipeline has no such picture) goes in `note`, not in
  the sentences.
- **The guide.** Every ? names its section as a literal: `guide={{ page: "…", anchor: "…" }}`,
  a page of `docs/guide/src/` and a heading's id on it. A setting with a ? has a heading in the
  guide (a `####` under its section, written for a user) that opens with its help line; add
  both with the ?, and rebuild the guide (`python docs/guide/build.py`). A ? without a section
  is a ? with nothing more to say: then it is a hint.
- A `title` that holds sentences on a setting is a ? waiting to be made; a `title` stays for a
  word or two on a button or an option.

## A grid with a selection

The assets (and their frame sets chip) and pick are grids of tiles.

- Tiles are `ImageTile` (`.gallery-tile`): `--bg-panel`, `--border-strong`,
  8px corners, the picture contained on a checker or the panel, a caption line
  under it. Hover lifts the border one step.
- What a click does is the grid's own, since each is there for another thing: in assets a click
  selects and Enter opens it in the window (`ViewerPage`); in pick a click picks and
  `l` or a double-click enlarges; a frame set's card opens its drawer. Tiles shown to look at (an
  edit's results, a dialog's renders) enlarge on a click and are picked by their tick.
- A grid beside a detail panel picks one; a grid that gathers toggles (dialog consistency canvas
  2026-11-18, 10B; `useRangePick`, `lib/range_pick.ts`). Where the panel shows the one picked (a
  character's gallery) a plain click shows it alone, ctrl- or cmd-click adds or drops it, and
  shift-click picks the range in its place, since the panel follows what was clicked, and a
  double-click opens it in the viewer (`Lightbox`). Assets select as a file explorer does, the same
  way: a click one, ctrl-click adds or takes one, shift-click up to here, the space between none. Where the
  grid gathers for a pick (the sources picker, the references dialog, pick's frames) a plain click adds or drops one and shift-click adds the range to what is
  gathered. The assets' grid says what a click does in its `KeyHints`, whose `dock` is the
  selection bar; the catalog names no keys, so its gallery floats the bar alone (TODO 2026-12-21).
- A tile that holds a clip plays it in place while pointed at or focused (`useClipHover`,
  through `ImageTile`'s `playSrc`): muted, looping, a thin line at the tile's foot and a mono
  readout on the `--on-media-*` wash. Nothing is loaded before that, and under reduced motion
  it waits for a click on its play mark.
- Selected is an `--accent-info` border; kept only an `--accent-ok` mark (no border: a grid of kept
  tiles all ringed green is clutter); a
  kind badge in its kind colour.
- With a selection, the bulk bar floats above the key hints (`KeyHints dock=`);
  selecting moves no tile. Its actions are text buttons; one that removes ends in
  "…" and asks first.
- Tile size is the viewer's to choose (`useTileSize`: a `Segmented` S · M · L,
  keys `-` and `=`), remembered per place.

## A thing opened in the window

What a place lists and the person works on for a while opens **in** the window, as a page over the
place's column (`ViewerPage`), not in a dialog over the app (in the window canvas 2026-12-16, row p).

- The rail, tabs and status bar stay; the place underneath is kept, inert, and back or Esc finds it
  where it was. The page is in the address.
- Its head: back, the name, its views as a `Segmented`, then tools, then the place's actions.
- What can be made of it is a view or the bar at its foot (`AskBar`, `AskFrame`), never a dialog;
  what is made lands on the page, where it was asked for.
- A viewer that only shows (a picker's, a run's) is still `Lightbox` over a scrim.

## Lists and rows

A list is one structural panel (`--bg-panel`, `--border-subtle`, 8px corners,
`overflow: hidden`) with hairline-separated rows, never a stack of cards. A row is
index (mono, tertiary) · body · actions; it expands in place to edit, with an
`--accent-info` edge and `--accent-info-bg` behind it while editing. Status rides
on a 2px left edge in the state colour.

## Menus

- **A menu button** (`MenuButton`, with `caret`) opens a list of actions: "this
  set", "+ add".
- **Right-click** (`ContextMenu`) opens the same `.dd-list` where the pointer is:
  an optional head (what it acts on), rows with an icon, a label and a key on the
  right in mono, groups split by a hairline, a danger row last.
- **What a picture can become** is the make list (`shared/make_list.tsx`), never a
  place's own rows: the same entries in the same order under the head *make from this
  picture*, first in a picture's menu, then a hairline and the place's own lines. An
  entry that cannot run stays, disabled, with the why under it. A menu that holds
  nothing else (*make ▾* on a board picture's bar or a catalog portrait) may say what
  each makes on a second line.
- **A choice from a list** is never a menu: it is `SelectBox`.
- **Icons: every row of a menu, or none.** A row without one among rows that have one reads
  as less. Which it is goes by the menu:
  - an item's ⋯ menu (`ItemMenu`), a selection bar's *more*, the make list and a menu of
    things to add or open: every row an `md` icon (`sm` in a small list beside a field), the
    same icon for the same action everywhere (`foundations/icons.md`). A place's own lines
    after the make list get one too;
  - the right-click menus whose right edge holds keys (the board, edit, a tab, a run in
    animate) and the plain lists under a named button (*this set*, *+ import…*): words only.
    The board takes the make list's icons off to stay so (`board_menus.ts` `becomes`);
  - a tick row (`check`) has its box and no icon; a group's caption never has one; a swatch
    of the row's own colour (edit's *use as the colour*, *fill*) is the row's value, not an
    icon, and may stand alone;
  - the assets' right-click menu has an icon on every row, the make list's among them, and the
    selection bar's make words wear the same icons (TODO canvas 2026-12-19, 8). There is no
    exception left;

  `tests/ui/test_menu_icons.py` reads every list of rows for a mix.

## Feedback

- `useBanner()` toasts drop from under the title bar, centred, newest last, at
  most three before the oldest fold into "+N more": done (a tick) and info leave
  after 6s, warn after 10s, an error stays until closed and is an `alert`. A
  keyed toast changes in place.
- A long job is shown by the stage that started it (`.job`: title, segment bar,
  stats, stop/pause) and, wherever you are, by a strip on the jobs page, which the title
  bar's pill counts and opens: *running*, *here, on this page*, *waiting on the line*,
  *waits for you*. A job has one row, on the page; nothing else lists it (a working toast
  says it while no place shows it, with *jobs →* to its row). State
  colours as in [`foundations/interaction.md`](foundations/interaction.md#status-colours).
- Nothing to show comes in seven kinds, each one look from `ui/empty.tsx`:
  - a page: `EmptyState`, the place's icon in a dashed 56px square in brand, a title, one line,
    one action, centred;
  - a section: `EmptyState inline`, the section's icon (`--text-tertiary`) left of the title and
    the line, where the list would start;
  - a slot: `EmptySlot`, a dashed box at the size its picture will have, the icon of what goes in
    and a word, so nothing moves when it arrives;
  - needs something first: `EmptyState needs`, a note tinted `--accent-warn-bg` with a warn icon,
    whose one action (`GoTo`) goes to the missing thing; never a red error;
  - nothing matches: `NoMatch`, what hid it and the way back (*clear filters, show all N*);
  - loading: `Loading`, what it reads (*reading the sheet…*, never a bare *loading…*), drawn after
    250 ms: on a page under the anvil struck (`.anvil.small`, 48px) in the middle of its room, with the
    bar and the count when known, and never a toast saying the same; a game opening is the opening
    cover, the anvil in the middle of the window; inline or in a slot beside a
    12px ring in `--accent-info`;
  - could not load: `CouldNotLoad`, what could not be read (*the levels could not be read*), why
    in the person's words (`errorText`) and *try again*, tinted `--accent-danger-bg`, where the
    answer would have been; never only a toast while the place waits on `Loading`. A read that
    fails once something is shown stays a toast.
  A title says what is missing, in lower case; the line says how it gets here.

## The hand-off

A place that leads to the next one in the flow ends on a dashed button
(`.step-handoff`: a dashed `--border-strong` border, no fill, the next place's
icon in `--accent-info`, its name over a note of what waits there): generate's
"review 3 in assets →". A dashed
hairline joins it to the last step. The board's is the same idea floating over its canvas
(`.bd-handoff`, a dashed `--accent-brand` border): it carries the board on, so it reads "make
from the board… →" over what the make would read, and only once the board has made prompts
"6 prompts wait in generate →". These two are the only dashed buttons.

## Canvases

The board, the level editor and the edit workspace are canvases: the work fills
the space, chrome floats over it.

- A left strip of things or layers, a right panel of the selection's properties,
  folded to summaries (edit's folds).
- Tools in a vertical rail; the current tool on `--rail-on-bg` / `--rail-on-fg`.
- Zoom at the pointer with the wheel, pan with space or the middle button, a
  minimap in a corner, the zoom readout in mono.
- What is put on it comes from a **shelf** beside it (`Shelf`: pictures, sounds, characters), never
  a dialog over it: the canvas stays in view, a click adds, a drag places, and the shelf stays open
  for the next. A dialog is for filling one field (a portrait, a source, another picture for a
  prop). The shelf is the right column, in the place of an inspector where there is one.
- Selection is marching ants or an `--accent-info` box; a selection bar per kind
  floats near it.
- Right-click is the add and act menu; keys are in `KeyHints`.
- Drawing (the board's *draw*) turns the floating dock into the pen's bar in place:
  pen or eraser, size, colour, done; nothing else on the page moves. The plane's
  cursor says the tool (crosshair, `cell` for the eraser). What is drawn becomes a
  thing like any other, selected, moved and removed as one.
- Text written on a canvas (a board page) sits in a darker well under a row of
  marks (`role=toolbar`, icon buttons in groups split by a hairline, a
  `MenuButton` and a `ColorBox` among them). The marks are put in at the caret or
  round the selection, as markdown. The text is a transparent `<textarea>` over a
  layer drawing the same text with the marks toned down, colour only, so both
  wrap alike and the browser's own undo, selection and spelling stay.

## What a maker makes waits in assets

A dialog that puts renders on the line closes when it does, and shows no results of its own
unless something must be picked from them (a side per direction, a clip per move, the frame a
set is made of). Those results are `EditTiles`: the tick in a tile's corner picks it, one per
column, a click enlarges it in the viewer, a clip plays where it is pointed at, and a column
of two or more has *compare N…* in its head. A click never picks: looking closer must not
change the choice. An edit's and a variant's results wait in assets, *to review*, as one group
under a band that names the picture they were made from: *again, with changes…* asks the same
with its words to change, *drop the rest* drops what was not kept, *keep these N* keeps what
waits. A dialog that waits for a model and not the line is left the same way: the jobs page has
its strip, which can be hidden while it works, or stopped. What such a dialog waits for lives
in the page: a reload or another game ends it, said in a toast, and nothing of it is made.
