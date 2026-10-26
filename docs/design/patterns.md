# Patterns

How the components are put together. Each pattern names the components it is made
of (see [`../spec/component-catalog.md`](../spec/component-catalog.md)) and the
rules that hold it in place. A section's own spec in
[`../spec/sections/`](../spec/sections/README.md) says what a view holds; this
says how every view is laid out.

## The shell

```
┌──────────────────────────────────────────────────────────────────────────┐
│ .title-bar   mark · name · path          activity log · ComfyUI · ☾ ⚙   │ 44
├──────────────────────────────────────────────────────────────────────────┤
│ .tabs-bar    [ fox ● ] [ forest ] [ + open ▾ ]                            │ 44
├──────┬───────────────────────────────────────────────────────────────────┤
│      │ .stepper   1 pipeline — 2 prompts — 3 render — 4 gallery          │ 58
│.places├───────────────────────────────────────────────────────────────────┤
│ 64   │ .stage-head   title · count · hint                     actions    │
│      │ .knobs        the stage's inline controls                         │
│board │                                                                   │
│gen ▾ │ content: the grid, workspace, list or canvas the stage is about   │
│comp ─│                                                                   │
│sets  │                                                                   │
│lib   │ .key-hints   sticky at the foot                                   │
│ ...  ├───────────────────────────────────────────────────────────────────┤
│ game │ .log-dock    (when settings › log is on)                          │
└──────┴───────────────────────────────────────────────────────────────────┘
```

- The **title bar** and **project tabs** span the window in every place. The
  title bar's actions come in scope groups (project, ComfyUI, app) with a 16px
  `.bar-rule` between them.
- The **places rail** is `NavRail` over `lib/nav.json`. The current place is
  brand with a 3px edge bar. Its places come in runs, each under a group head
  (`.place-head`, a rule above all but the first): *make*, where board, generate and
  compose read as one flow (a small chevron under the first two), *kept* and *plan*;
  the game sits at the foot.
- The **stepper** shows only in generate and compose: steps joined by hairlines,
  the current filled, a step that left evidence ticked, one that cannot be
  visited yet disabled with its reason.
- The **activity rail** slides in from under the title bar over `--rail-scrim`,
  or docks beside the stage when pinned. Never blur.
- With no game open there is no rail and no tabs' content: the landing page.

## A place

A place (library, prompts, frame sets, catalog, game) is one column:

1. `PageHead`: title, count and what the page is on line one; its search
   (`QueryInput`), filters (`ChipGroup`, `Segmented`) and tools on line two,
   `.grow` pushing the tools right.
2. The content: a grid of `ImageTile`s, a list of rows, or a table.
3. `KeyHints` sticky at the foot when the content is a grid.
4. An item opens in a `Drawer` from the right; the page under it stays.

## A stage

A stage (a step of generate or compose) is `.stage-head` (16px title, count,
actions on the right, the one `.btn.filled`), an optional `.knobs` row closed by a
hairline, then its content. sprite-workbench's stages sit under the set bar
(`.setbar`, 46px, frame set `SelectBox`, this set's `MenuButton`), scoped under
`.build-scope`.

**One filled button per view**: the action the stage exists for (render, save the
picks, save the sheet). Everything else is tonal or text.

## A dialog

`Dialog` + `DialogHeader` + `.dialog-body` + `.dialog-footer`.

- Sizes: small (480, as tall as it needs), medium (880) or large (1120); medium
  and large keep one height, min(640px, 84vh), on every tab and step, and the body
  scrolls, so nothing jumps.
- Sections are `Tabs` under the header (`.tabstrip`); a dot marks a tab with
  unsaved edits.
- The foot: on the left a quiet extra (`.btn.text.remove`, a hint), then
  `.grow`, then cancel (text) and the yes (filled, or `.btn.danger` when it
  removes) last.
- A remove is asked with `RemoveDialog`: the title is the question ("remove fox?"),
  the body says what goes and what stays, the yes repeats the verb in red. Any
  other question is a `ConfirmDialog`.
- While a job runs inside it, the dialog is `locked` and its close is disabled.

## A drawer

`Drawer`: a side panel over the page's right edge, min(440px, 100%) wide,
`--bg-bar`, `--border-strong` on its left, `--shadow-snackbar`. A head (picture,
title, meta lines, close), a scrolling body of `Facts` and fields, a foot of
actions: `.btn.text.remove` on the left, save on the right. Escape closes it; a
`scrim` dims the page lightly and still lets it be clicked.

## A grid with a selection

The gallery, the library, frame sets and pick are grids of tiles.

- Tiles are `ImageTile` (`.gallery-tile`): `--bg-panel`, `--border-strong`,
  8px corners, the picture contained on a checker or the panel, a caption line
  under it. Hover lifts the border one step.
- A click opens the viewer (`Lightbox`); ctrl or shift click, or the box, selects.
- Selected is an `--accent-info` border; kept an `--accent-ok` border and mark; a
  kind badge in its kind colour.
- With a selection, the bulk bar floats above the key hints (`KeyHints dock=`);
  selecting moves no tile. Its actions are text buttons; one that removes ends in
  "…" and asks first.
- Tile size is the viewer's to choose (`useTileSize`: a `Segmented` S · M · L,
  keys `-` and `=`), remembered per place.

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
- **A choice from a list** is never a menu: it is `SelectBox`.

## Feedback

- `useBanner()` toasts drop from under the title bar, centred, newest last, at
  most three before the oldest fold into "+N more": done (a tick) and info leave
  after 6s, warn after 10s, an error stays until closed and is an `alert`. A
  keyed toast changes in place.
- A long job is shown by the stage that started it (`.job`: title, segment bar,
  stats, stop/pause) and by a line in the title bar's jobs pill elsewhere. State
  colours as in [`foundations/interaction.md`](foundations/interaction.md#status-colours).
- Nothing to show comes in six kinds, each one look from `ui/empty.js`:
  - a page: `EmptyState`, the place's icon in a dashed 56px square in brand, a title, one line,
    one action, centred;
  - a section: `EmptyState inline`, the section's icon (`--text-tertiary`) left of the title and
    the line, where the list would start;
  - a slot: `EmptySlot`, a dashed box at the size its picture will have, the icon of what goes in
    and a word, so nothing moves when it arrives;
  - needs something first: `EmptyState needs`, a note tinted `--accent-warn-bg` with a warn icon,
    whose one action (`GoTo`) goes to the missing thing; never a red error;
  - nothing matches: `NoMatch`, what hid it and the way back (*clear filters, show all N*);
  - loading: `Loading`, a 12px ring in `--accent-info` and what it reads (*reading the sheet…*,
    never a bare *loading…*), on a page, inline or in a slot, drawn after 250 ms.
  A title says what is missing, in lower case; the line says how it gets here.

## The hand-off

A place that leads to the next one in the flow ends on a dashed button
(`.step-handoff`: a dashed `--border-strong` border, no fill, the next place's
icon in `--accent-info`, its name over a note of what waits there): "on to
compose · 3 frame sets not picked yet", the board's "on to generate". A dashed
hairline joins it to the last step. It is the only dashed button.

## Canvases

The board, the level editor and the edit workspace are canvases: the work fills
the space, chrome floats over it.

- A left strip of things or layers, a right panel of the selection's properties,
  folded to summaries (edit's folds).
- Tools in a vertical rail; the current tool on `--rail-on-bg` / `--rail-on-fg`.
- Zoom at the pointer with the wheel, pan with space or the middle button, a
  minimap in a corner, the zoom readout in mono.
- Selection is marching ants or an `--accent-info` box; a selection bar per kind
  floats near it.
- Right-click is the add and act menu; keys are in `KeyHints`.
