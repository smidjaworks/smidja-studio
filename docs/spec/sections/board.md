# Board (the place)

## Purpose
The game's idea board, the first stage: a free canvas (PureRef-like) of reference pictures, notes
written in markdown, colour swatches and groups, with named relations drawn between things ("Fox
Girl → favourite weapon → Lantern blade"). It is where a game starts before anything is generated;
what is on it is meant to be handed on to generate (step 2 of the canvas, *make…*, turns things on
it into characters, prompts and palettes).

## What the person sees
- A **place**, first on the rail (an item in `lib/nav.json`, route `#/board`). Board, generate and compose
  read as one flow (a small ▾ under board and generate, a rule under compose); the shelves follow.
  An existing game opens where it left off; only a game opened *by idea* with nothing made yet lands
  on the board (`app.js`, the open dialog's `onOpened`).
- A `PageHead`: *saved* / *saving…* / *not saved*, undo and redo, zoom out / percent / in, *fit*,
  and a `MenuButton` *+ add* (note, page, pictures…, swatch).
- **The canvas** (`panels/board_canvas.js`), a dotted plane drawn at the view's zoom (10%–400%):
  - the wheel zooms at the pointer; space held or the middle button pans;
  - a press on the plane draws a box that selects; shift adds; a drag moves the selection and what
    selected groups hold; a group is dragged by its title;
  - the corner square resizes (a picture keeps its shape unless shift is held); the round dot on the
    right edge is dragged onto another thing to relate the two;
  - **pictures** (a library entry, a render, or a file dropped or pasted) with their name under them;
  - **notes** drawn as markdown (`lib/markdown.js`: headings, lists, to-dos that tick in place,
    quotes, code, a rule, bold, italic, struck, links, `#hex` shown with its colour, and `[[name]]`
    that selects and shows the thing of that name, dim when nothing has it). A note is a sticky; a
    *page* is a bigger card with a title head, edited side by side, and shows only its title below
    45% zoom. Double-click or Enter writes; Escape stops;
  - **swatches**: a row of colours;
  - **groups**: a named frame; a thing belongs to the smallest group holding its centre;
  - **relations**: arrows with a label chip; a *loose* one is dashed.
- **Selection bar** over the canvas, what is selected decides it: a relation has its label (a
  `ComboBox` of suggestions: favourite weapon, lives in, rides, enemy of …), a `Switch` *loose*,
  reverse and remove; several things have group / relate / remove; a group or picture its name
  (`TextField`); a picture also *its colours* (a swatch of its main colours); a note a `Segmented`
  note/page and *write*; a swatch a `ColorBox` per colour, + and −.
- **Relations** panel at bottom-left while one thing is selected: its relations both ways; a row
  selects that relation.
- **Minimap** at bottom-right (click to move there), and above it the dashed hand-off **on to
  generate →** with what waits there (prompts, or "write prompts there").
- Right-click menus (`ContextMenu`) on the plane, a thing, a selection and a relation; the empty
  board asks *What is the game about?* with + pictures… / + note / + page. `KeyHints` at the foot.
- **Keys** (`useKeys`): ctrl+Z / ctrl+shift+Z (ctrl+Y), ctrl+G group, ctrl+shift+G ungroup, ctrl+A,
  Delete, Escape, Enter (write a note), F fit, L relate the two selected, N a note. Paste: files
  become pictures, text a note.

## State
- `board.json` in the game's state folder (`projectdir.STATE["board"]`, `board.Board`): `items`
  (`picture`, `note`, `swatch`, `group`; position and size in board units, `group` the id of the
  group holding it) and `edges` (`from`, `to`, `label`, `loose`). The server cleans what it is given
  (`board.clean`): unknown kinds, a group that does not exist, relations to nothing, to themselves or
  repeated in one direction are dropped; colours are lowercased hex.
- Pictures: a library entry is referenced (`source: {kind: "library", ref}`), never copied; a render
  or an upload is copied into `.asset-workbench/board/<12 hex>.<ext>` (`source.kind: "board"`). A
  picture taken off the board stays on disk, so undo brings it back; the disk place's
  `board-pictures` rule (way-back) offers it ([disk](disk.md)).
- The page saves the whole board 500 ms after a change (and on leaving); undo is the page's own (100
  steps, not kept across reloads). The view (offset and zoom) is a preference, `board.view`.

## Routes
`web/routes/board.py`: `GET` / `PUT /board/board.json`, `POST /board/picture` (one of `render_id`,
`library_id`, `upload`), `GET /board/picture/{name}`. Contract: `schemas/workbench-api/schema/`
(`paths/board@*.yaml`, `components/schemas/board.yaml`).

## Code map
- `board.py` (clean, `Board`), `studio.py` (`studio.board`), `services/prune.py` (`board-pictures`).
- `ui/static/panels/board.js` (the place: load, save, undo, keys, menus, the bar, relations,
  hand-off), `panels/board_canvas.js` (`BoardCanvas`, `Minimap`), `panels/board_model.js` (geometry,
  names, relation suggestions, colours of a picture), `lib/markdown.js`.
- Tests: `tests/core/test_board.py`, `tests/e2e/core/test_board_place.py` (`BOARD_SHOTS=<folder>`
  writes screenshots).

## Decisions and open
- 2026-10-25, idea board canvas (https://claude.ai/artifact/8JrGvQe8wsNAQjRyfEwaoS): R2 (board first
  on the rail, the flow marked) + A (free canvas) + N (markdown notes and pages) + E (relations) + M
  (make…) + V (vary) picked. Built in steps:
  1. the board itself (this spec) — built;
  2. M, *make…*: a character, prompts into a new generate tab, a palette for generate, made-from
     chips on the thing (`BoardCanvas`'s `made` prop is ready), "start from a sentence" — open;
  3. V, vary: drafts around a picture, keep, promote — open.
- Kept per game in a JSON file, not the catalog: a board is a sketch, its pictures are references,
  and it needs no migration. `[[links]]` name things on the board only; linking to catalog things
  waits for step 2.
