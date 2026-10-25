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
  board asks *What is the game about?* with + pictures… / + note / + page / **start from a
  sentence…** (the writer's model turns one line into up to six notes, titled, and a palette, placed
  three to a row and left selected). `KeyHints` at the foot.
- **Make…** (canvas M, `panels/board_make.js`): a thing's or a selection's menu opens with what can
  be made of it. Its *scope* is a group's things (with the things of the groups inside it), or the
  things selected (a selected group counts as its things); what is made is kept on the group, or on
  each thing selected, as `made`, drawn as green chips (→ character Ember, → 6 prompts · tab 2,
  → palette · tab 1) that open it: the catalog on the character, generate's prompts step on the tab.
  - *character in the catalog…* (needs a picture): name (the group's), role, the portrait among the
    pictures (the others are its references), the look started from the notes and *add what the
    portrait shows* (describe). The pictures are kept in the library on the way.
  - *prompts…*: what the writer reads (the pictures, described first by the describe pipeline; the
    notes; the swatches' colours as the palette; the firm relations, `A — label → B`, a loose one
    left out; for a group, the board's notes in no group too), how many, and into *a new tab* (for a
    pipeline chosen there) or an open tab (after its own prompts). The target model follows the
    pipeline's kind. *write, stay here* or *write, open in generate*; the prompts are saved in the
    tab. The hand-off then says "N prompts from M groups wait there".
  - *palette for generate*: the swatches' colours (else up to four pictures' main colours) become
    the active tab's palette, switched on; its other choices (in the words, as a picture, snapped)
    stay as they were.
  - *describe the pictures*: what the describe pipeline sees in each picture, as a note under it.
- **Keys** (`useKeys`): ctrl+Z / ctrl+shift+Z (ctrl+Y), ctrl+G group, ctrl+shift+G ungroup, ctrl+A,
  Delete, Escape, Enter (write a note), F fit, L relate the two selected, N a note. Paste: files
  become pictures, text a note.

## State
- `board.json` in the game's state folder (`projectdir.STATE["board"]`, `board.Board`): `items`
  (`picture`, `note`, `swatch`, `group`; position and size in board units, `group` the id of the
  group holding it) and `edges` (`from`, `to`, `label`, `loose`). The server cleans what it is given
  (`board.clean`): unknown kinds, a group that does not exist, relations to nothing, to themselves or
  repeated in one direction are dropped; colours are lowercased hex. Any item may carry `made`
  (at most 12, newest last): `{kind: character|prompts|palette, label, ref?, tab?}`; the board does
  not check that what a link points at is still there.
- Pictures: a library entry is referenced (`source: {kind: "library", ref}`), never copied; a render
  or an upload is copied into `.asset-workbench/board/<12 hex>.<ext>` (`source.kind: "board"`). A
  picture taken off the board stays on disk, so undo brings it back; the disk place's
  `board-pictures` rule (way-back) offers it ([disk](disk.md)). A board picture made into a
  character is copied into the project's `references/` first and kept in the library from there,
  so the board's pruning never takes a library picture away.
- The page saves the whole board 500 ms after a change (and on leaving); undo is the page's own (100
  steps, not kept across reloads). The view (offset and zoom) is a preference, `board.view`.

## Routes
`web/routes/board.py`: `GET` / `PUT /board/board.json`, `POST /board/picture` (one of `render_id`,
`library_id`, `upload`), `GET /board/picture/{name}`, `POST /board/from-sentence` (`{sentence}` →
`{notes: [{title, text}], colours}`, nothing placed). Making uses routes that were there:
`POST /prompts/describe` (`board`: a board picture's file name), `POST /catalog/characters/from-images`
(`board_pictures`), `POST /generate/tabs`, `PUT /generate/tabs/active`, `POST /prompts/generate`,
`POST /prompts/save`. Contract: `schemas/workbench-api/schema/` (`paths/board@*.yaml`,
`components/schemas/board.yaml`).

## Code map
- `board.py` (clean, `Board`), `studio.py` (`studio.board`), `services/prune.py` (`board-pictures`),
  `services/board_writer.py` (start from a sentence), `services/saves.py` (`library_files`).
- `ui/static/panels/board.js` (the place: load, save, undo, keys, menus, the bar, relations,
  hand-off), `panels/board_canvas.js` (`BoardCanvas`, `Minimap`), `panels/board_model.js` (geometry,
  names, relation suggestions, colours of a picture), `panels/board_make.js` (scope, the prompts,
  character and sentence dialogs, the palette hand-over), `lib/markdown.js`.
- Tests: `tests/core/test_board.py`, `tests/core/test_board_writer.py`,
  `tests/e2e/core/test_board_place.py` (`BOARD_SHOTS=<folder>` writes screenshots).

## Decisions and open
- 2026-10-25, idea board canvas (https://claude.ai/artifact/8JrGvQe8wsNAQjRyfEwaoS): R2 (board first
  on the rail, the flow marked) + A (free canvas) + N (markdown notes and pages) + E (relations) + M
  (make…) + V (vary) picked. Built in steps:
  1. the board itself — built;
  2. M, *make…*: a character, prompts into a generate tab, a palette for generate, describe the
     pictures, made-from chips, "start from a sentence" — built. Left out of M as drawn: *recipe
     batch…*, *music prompt…* (prompts… into a tab on a music pipeline writes those) and *level
     from this…*; *mix* is canvas X, not picked;
  3. V, vary: drafts around a picture, keep, promote — open.
- A generate tab has no name, so a made link says its number (tab 2), not the group's name.
- Kept per game in a JSON file, not the catalog: a board is a sketch, its pictures are references,
  and it needs no migration. `[[links]]` name things on the board only; linking to catalog things
  waits for step 2.
