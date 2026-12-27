# Story (the place)

## Purpose
What the game tells, as acts, quests and their steps, what each beat still needs from the
catalog, and what is said in a step: its dialog, written as a screenplay and read as a flow. It
is the planning and writing half of the story canvas of 2026-10-29
(https://claude.ai/artifact/4TjXmmJ55Khddr3EefoxXd): the place, the quest card, the step's
editor, the map, and the dialog page (row 3, picked as 3E with 3F beside it). The dialog screen,
the Dialogic export (Dialogic is a dialog add-on for Godot) and the languages are later rows of the same canvas and are not built.

The words: an **act** groups quests; a **quest** is the thing (main, side, or a character's
barks); a **step** is one beat of a quest: a goal sentence, where it happens (a catalog area),
who is in it (catalog characters), how it is staged (an overlay, in the world, a bark), how far
it got (planned, in progress, done: the words a quest's status and the catalog use; kept as
`todo`, `begun`, `done`), and the **flags** it needs and gives. A flag is a plain name the
whole story shares (`miller's key`): a quest that gives it and one that needs it are joined by
it. A step may have one **dialog**: a name over its **lines**, each one row of a screenplay of
one kind: a character's words (`say`), a state change (`state`: the background, the music, a
sound), one option of a choice (`choice`; a run of them is one choice), a label that starts a
block (`label`), a jump into another dialog (`jump`), the end with the flags it gives (`end`).
What a step **owes** is what the catalog lacks for it: an area with no background that has a
picture, a character with no portrait, a flag no quest gives, and what its dialog's lines owe: a
speaker no character is named as, a portrait, a background naming an area the catalog lacks or
one with no picture, a jump to a dialog that is not there.

## What the person sees
- A **place** on the rail (*story*, `lib/nav.json`, route `#/story`), under levels. Its head
  (`PageHead`): the counts, the story's owed count (`OwedChip`), a `Segmented` *outline* / *map*
  kept in the address (`?view=map`), *+ quest* and *+ act* (the shared `NameDialog`).
- The **outline** (1D, `panels/story/outline.tsx`), down the left: the acts as group heads (a
  fold, *act n*, the name, how many quests, an `OwedChip`, ⋯ with *+ quest in this act*,
  *rename…*, *remove…*), each quest a row under its act (`StepPips` of its steps' states, the
  name, its kind and step count, an `OwedChip`, ⋯ with *open*, *rename…*, *remove…*). A click
  opens the quest on the right (`?quest=<id>`); rows and acts are dragged by their handle to
  reorder within their group. Removing asks with the shared `RemoveDialog` (what goes: quests,
  steps; the catalog stays). With no quests the place is an `EmptyState` with *make a quest*.
- The **quest card** (1D, `panels/story/quest.tsx`), on the right: the name (a click renames it in
  place, `InlineName`: the name selected, Enter or leaving keeps it, Esc gives up), its kind as a `ChipGroup`, its status read from the steps (planned · in progress ·
  done, drawn as the catalog's `.st`), its act as a `SelectBox` (moving the quest), ‹ › to the
  quest before and after in the outline, ⋯ with *rename…* and *remove…*; the summary (a
  textarea, saved when left); the flags the quest needs (← the quests giving them) and gives (→
  the quests needing them), each a link to that quest; the **steps** as a table (number, the
  state pip and goal with a quote mark when the step has a dialog, where, who, owed) and, under
  them, *+ step* (an empty step, unfolded) and *+ steps from writing…*; the quest's **owed
  strip** (`OwedStrip`) along the foot.
- **A step's row unfolds** (2D): a click on a row (or Enter / Space on it, a tab stop) opens its form right under it, two columns
  wide, the other rows staying: *goal* (textarea), *where* (a `SelectBox` of the areas, *not
  said*), *staging* (`Segmented`), *who* (`Chip`s with an `Avatar` each and a `MenuButton` *+ a
  character…*), *dialog* (the dialog's name as a button that opens its page, how many lines, an
  `OwedChip`; or *none · write one…*, which makes the dialog and opens it); *needs* and *gives*
  (flag chips, a bare `TextField` *+ flag, Enter adds*, a `MenuButton` *known* of the story's
  other flags), *state* (`Segmented`), and what the step owes (an `OwedStrip`). One row at a
  time; ↑ ↓ unfold the step above or below, Escape folds (the `story.step` scope of the keymap).
  A field is saved when it is left, a chip at once. A click on a row's pip moves the step on
  (planned → in progress → done). *remove step…* asks with `RemoveDialog`. A character or an area removed
  in the catalog leaves its steps (without it, or without a place) and its dialog lines (without
  a speaker); the catalog's remove dialog counts both first ([catalog](catalog.md)).
- **Steps from writing** (2B, `panels/story/sentence.tsx`): a `rows` `Dialog` titled *steps from
  writing · <quest>*, a wide row *what happens in the quest?* with a textarea (at most
  2000 characters, Ctrl+Enter writes), over it `ModelNotice` while no model is known to be
  ready ([shell](shell.md)); the writer's model answers steps, listed with what it
  named: a place or character the catalog has is a green chip, one it made up an amber one (the
  step is still added, without it), the flags as chips, in a wide row *what lands in the quest*. Each step is ticked to land; the filled *add n
  steps* saves them after the quest's steps; the tonal *write again* asks once more. Nothing is added that
  was not ticked. What the writer wrote waits on the page until it is added (the dialog closed
  and opened again shows it); a reload would lose it, so the browser asks first while some waits
  (`lib/unsaved.ts`).
- **Make…** on an owed thing goes where it is made: a background to the area's level
  (`#/levels?level=<area>`), an area the catalog lacks to levels, a portrait to the catalog with
  the character that lacks it open (the shell's `openInCatalog`, handed to the place as
  `onOpenCharacter`), a character the catalog lacks to the catalog; a flag nobody gives and a
  dialog that is not there are only named.
- **From the catalog**: a character's *story* view there (`docs/spec/sections/catalog.md`) reads
  the same rows filtered to it and links back here (`#/story?quest=`, `?dialog=`).
- The **map** (1E, `panels/story/map.tsx`): a lane per act, a node per quest (name, kind, step
  pips, count, `OwedChip`, *gives …* chips; a barks quest dashed; a quest needing a flag nobody
  gives outlined in red with a danger chip naming it). A solid edge, arrowed and labelled with the
  flag, is read from the data: a quest that gives a flag points at every quest that needs it. A
  dashed edge is a tie drawn by hand (*relates*). Nodes are laid along their lane in the
  outline's order; a dragged node keeps its place (saved on the quest); *tidy* lays the lanes
  out again, *fit* shows everything; the wheel zooms at the pointer, a drag on the plane pans
  (the shared `usePlane`, `shared/plane.ts`). A click on a node opens its **card** (a popover):
  what it needs and from whom, what it gives and to whom, its ties (each with a clear), *open the
  quest*, *relate to…* (then click the other quest). Escape closes it (the `story.map` scope).
- The **dialog page** (3E, `panels/story/dialog.tsx`, `?dialog=<id>`, in place of the outline and
  card): a crumb (*story › act › quest › step n*, the quest a link back), the name (a click
  renames it in place, `InlineName`), the step's staging as a chip, the counts (lines said, choices, ends,
  jumps), an `OwedChip`, a `Segmented` *script* / *flow* kept in the address (`?view=flow`), a
  *flow beside* `Chip` on the script view, ⋯ with *rename…* and *remove…* (`RemoveDialog`: the
  lines go, the step stays); the owed strip along the foot.
- The **script**: one row per line, drawn by its kind: a character's words under the speaker's
  name in small capitals with the expression and the cue as chips, the intent in words between them, and the speaker's `Avatar`; a
  state change on an info rule (▣ background · ♪ music · 🔊 sound, the value); an option of a
  choice in the choice colour with → where it goes and *if …* its condition; a label as a rule
  across the column (`== name`); a jump (→ the dialog, *open* when it is there); the end (*ends ·
  gives …*). What a row owes rides on it as a warn chip (*no such character*, *no portrait*, *no
  picture*, *no such area*, *no such dialog*). A click on a row (or Enter / Space on it, a tab stop) turns it into its text, the one
  **grammar** (`features/catalog/dialog_script.py`): `Name (expression, intent) [cue]: words`, where the intent is all after the
  first comma, so an expression holds none; `♪ tense theme`,
  `▣ mill yard`, `🔊 door creak` (or `music:`, `background:` / `bg:`, `sound:` / `sfx:`); `‣ "I'll
  clear them." → clear if imps cleared` (`>` and `-` start an option too; no → falls through to
  the next block); `== clear`; `→ the water runs if imps cleared`; `ends · gives miller's favour,
  sluice open`. Enter keeps the row and opens a new row under it, Escape leaves it, leaving the
  field keeps a change and closes that row only; a row the grammar does not read is refused with
  `story.line.unknown` and stays open, its text still in the field. The row at the foot adds lines at the end; × on a row asks first (*remove line n?*, the shared `RemoveDialog`), as every remove of the story does but a map tie's clear, which is drawn again in two clicks.
  Rows typed quickly are saved one after another (`useInOrder`), so a second save never lands
  before the first and the lines keep the order they were typed in.
  A speaker is matched to a character by name (case and spacing aside), a jump to a dialog by
  name, on the server, each time the row is saved; a row already matched stays with its
  character while the name written is still that character's (two characters may share one).
  A **rename is carried into the rows**: renaming a character rewrites the speaker of every line
  it speaks, renaming an area rewrites every background row that named it (area names are
  unique, so the name is the tie), renaming a dialog rewrites every jump that lands on it
  (`catalog/repository/story.py`: `rename_speaker`, `rename_background`, `_rename_jumps`). So a
  rename never makes a row owe *no such area* or lose its speaker at its next edit.
- The **flow** (3E, `panels/story/flow.tsx`): read from the rows, never drawn by hand. A node is a
  block, the rows from a label (or the start) to the next label: its label (or *start*, with a
  brand rule), how many lines are said, its state changes as chips, the first and last line said,
  *… n more*, an `OwedChip`, and its foot (*n choices*, *ends · gives …*). An edge is a choice
  (solid info, the option's words on it and *if …* under them), a jump into another dialog
  (dashed, to a stub that *open*s it), or a block falling through to the next (grey, no label). A
  choice or jump naming a label or dialog that is not there points at a red dashed stub. Nodes
  are laid out by their level from the start (a column per step along the edges, a row per node
  in the column; a node nothing reaches sits in a last column); a dragged block keeps its place
  (saved on the row that starts it); *tidy* lays them out again, *fit* shows everything. A click
  on a block opens its card (*open in the script*, which switches to the script with the block
  lit); Escape closes it (the `story.flow` scope).
- **Flow beside** (3F): on the script view, the flow in a column at the script's side (no bar,
  the same plane). The block of the row being edited, or clicked in the flow, is lit in both: the
  script's rows get a left rule, the flow's node its outline; a click on a block scrolls the
  script to its first row.
- **Could not read**: when the story's overview or its map cannot be read, the body is a
  `CouldNotLoad` (*the story could not be read*, *the map could not be read*: the reason, *try
  again*), not a toast (desktop look canvas 2026-12-04, A4). A quest's and a dialog's card do the
  same (*the quest could not be read*, *the dialog could not be read*); one that is gone is said in a
  toast and gone back from. A read that fails over a card already shown is a toast.

## State
- Everything is in the catalog (`catalog.sqlite3`; `docs/spec/catalog.md`,
  *Story*): `acts`, `quests` (kind, summary, `map_x`/`map_y`), `quest_steps` (goal, `area_id`
  set null when the area goes, staging, state, `needs`/`gives` as JSON lists of names),
  `quest_step_who` (the characters, cascading with them), `quest_relations` (one per pair in
  that direction), `dialogs` (one per step, cascading with it) and `dialog_lines` (cascading with
  the dialog; `kind` checked; `speaker` as written and `speaker_id` set null with the character;
  `expression`, `cue`, `what`, `text`, `target`, `condition`, `gives` as a JSON list; `map_x`/
  `map_y` for the block the row starts). Every change goes to the server and the whole story is
  read again, like the catalog; the page keeps only what is unfolded or being edited, the planes'
  views and a drag in flight, and whether the flow is beside the script.
- Owed, a quest's status, the map's edges and a dialog's flow are derived on the server from the
  plain rows (`features/catalog/story.py`, `features/catalog/dialog_script.py`), never stored. The first quest
  made makes *act 1* when there is none; a dialog made is named after its step's goal.

## Routes
`features/catalog/routes/story.py` (`/story/overview.json`, `/story/quest.json?quest=`, `/story/map.json`,
`/story/dialog.json?dialog=`, `/story/character.json?character=` (where one character is: its
quests with every step, its dialogs with its own lines, the counts); `acts`, `quests`, `steps` each `save`, `remove`, `reorder`;
`steps/from-sentence`; `relations` `save`, `remove`; `dialogs` `save`, `remove`; `lines` `save`
(from `text`, read on the server; `after` places it; `map_x`/`map_y` move its block), `remove`,
`reorder`). Bodies are in `catalog/models.py`; the schema's `Story` tag describes them.

## Code map
- `static/panels/story/story.tsx` (the place), `outline.tsx`, `quest.tsx` (the card) with
  `step_form.tsx` (the unfolding row), `model.ts` (the shared shapes and words, `makeOwed`),
  `map.tsx` with `map_parts.tsx` (lanes, edges, nodes, the card), `sentence.tsx`, `dialog.tsx`
  (the dialog page) with `script.tsx` (its script rows), `flow.tsx` (the flow) with `flow_parts.tsx`
  and `flow_model.ts` (its layout); `static/shared/story_rows.tsx` (the rows the
  quest card, the script and the catalog's story view all draw: `StepsHead`, `StepRow`, `StepPip`,
  `WhoChip`, `QuestStatus`, `ScriptRow`, `SaidLine`, `owedMarks`); `static/shared/owed.tsx` (`OwedChip`,
  `OwedStrip`), `shared/plane.ts` (`usePlane`, `curve`; its wheel zoom `lib/view.ts`), `StepPips` in
  `shared/catalog_status.tsx`;
  `IconStory`, `IconFlag`, `IconQuote`; `lib/api.ts` (`story`); `lib/locales/cs/story.js`; the
  `story-`, `owed-`, `script-` classes of `style.css`.
- `catalog/db/story.py`, in the catalog's migration `0001_schema.py`,
  `catalog/repository/story.py` (a mixin of `CatalogRepository`: `story_rows`, `dialog_rows`,
  the saves, removes and reorders), `features/catalog/story.py` (`step_owed`, `line_owed`,
  `quest_status`, `overview`, `quest_view`, `map_view`, `dialog_view`, `flags`),
  `features/catalog/story_character.py` (`character_view`),
  `features/catalog/dialog_script.py` (`parse`, `format_line`, `flow`), `features/catalog/story_writer.py`
  (`steps_from_sentence`, `resolved`; what the writer is told is the model prompts
  `model_prompts/story/story.writer.*`, see `docs/spec/model-prompts.md`).
- Tests: `tests/catalog/test_story.py` (the routes, owed, order and status, neighbours, the map's
  edges and lonely flags, relations, the dump, the writer), `tests/catalog/test_dialog.py` (the
  grammar both ways, the flow's blocks and edges, dialogs and lines over HTTP, what a line owes,
  a rename carried into the rows),
  `tests/e2e/catalog/test_story_place.py` (the place in the page: a quest made, a step unfolded
  and filled, owed shown, the map), `tests/e2e/catalog/test_story_dialog.py` (a dialog written
  from the step's row, rows typed and edited, the flow, a block lit both ways),
  `tests/catalog/test_story_character.py` and `tests/e2e/catalog/test_character_story.py` (a
  character's part in the story, and its view in the catalog; *make…* on an owed portrait).

## Decisions and open
- Canvas 2026-10-29 (31 boards, 8 rows). The user picked row 1 as **1D + 1E** (outline + card,
  with the map as a second view), row 2 as **2D with 2B** beside it (the row unfolds; free
  writing as the other way in), and row 3 as **3E with 3F as a toggle** (the screenplay is the
  source, the flow its second view, read from the text; *flow beside* keeps it at the script's
  side). 2A (a drawer), 2C (editing in the cells), 3A (a table), 3C alone (a flow edited by
  hand) and 3D (lines by presentation, the barks) were not picked.
- **Rows, not a text file.** The screenplay reads as text but each row is a line of its own in
  the catalog, parsed on the server when it is saved and written back the one canonical way.
  Rows keep an id, so what comes later (translations per line, the screen's playhead, the export)
  can point at a line; a text file would have none. The cost: a row is edited one at a time, and
  a paste of a whole script is not a thing yet.
- **The flow is derived, so it cannot rewire.** A block is a run of rows between labels, an edge
  is a choice or jump row; dragging an edge to another node would mean rewriting a row behind the
  person's back, so the flow only places nodes and opens the script. A dialog with many choices
  is wide; tidy helps and hand places are kept, like the map's.
- **Labels are names** (as flags are): a choice naming a label that is not there, or a jump
  naming a dialog that is not there, points at a red stub and the row carries a warn chip; a
  dialog is matched to a jump by its name; renaming it rewrites the jumps that landed on it.
  A flags-and-labels table with renames is open.
- **What a line owes** stops at what the catalog can hold: a character's expression is only a
  word on the line (characters have no expressions yet, board 4 of the game-asset canvas), a
  music track and a sound cue are only names (the catalog has no tracks). They become owed once
  the catalog has them; the owed kinds (`character`, `area`, `dialog`) joined the three the steps
  had.
- The map and the flow stand on one plane (`shared/plane.ts`), extracted from the map when the
  flow needed it: pan, zoom, drag, fit, pick and clear; each view keeps its own layout, nodes and
  edges. The flow's svg is allowed in `tests/ui/test_no_hand_rolled.py` like the map's.
- The choice marker is `‣`, not `▸`: the latter is a fold's glyph by the design system's rules
  (`test_no_hand_rolled.py`), and the grammar reads `>` and `-` too.
- Not built from the boards: the writer drafting lines from a step's goal (3B's side column;
  `story_writer.py` is ready for it), dragging a row to reorder (the server has `lines/reorder`),
  *add a choice after…* in the flow's card, *+ barks…* and the bark list (3D), *▶ play* (row 4),
  dragging a step row, *export…* in the head (held until the Dialogic export), the map's *show*
  filters, the game merge of the story's tables.
- New parts the design system grew by (AGENTS.md › Design): the script rows, the line input, the
  dialog block node with its jump and missing stubs, the choice / next / jump edges with a
  condition on the label, the plane hook; see `docs/design/components.md` (*The story*) and
  `docs/spec/component-catalog.md`.
