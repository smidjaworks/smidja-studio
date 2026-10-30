# Story (the place)

## Purpose
What the game tells, as acts, quests and their steps, and what each beat still needs from the
catalog. It is the planning half of the story canvas of 2026-10-29
(https://claude.ai/artifact/4TjXmmJ55Khddr3EefoxXd): the place, the quest card, the step's
editor and the map. Dialogs and their lines, the dialog screen, the Dialogic export and the
languages are later rows of the same canvas and are not built; a step gets its dialog then.

The words: an **act** groups quests; a **quest** is the thing (main, side, or a character's
barks); a **step** is one beat of a quest: a goal sentence, where it happens (a catalog area),
who is in it (catalog characters), how it is staged (an overlay, in the world, a bark), how far
it got (to do, begun, done), and the **flags** it needs and gives. A flag is a plain name the
whole story shares (`miller's key`): a quest that gives it and one that needs it are joined by
it. What a step **owes** is what the catalog lacks for it: an area with no background that has a
picture, a character with no portrait, a flag no quest gives.

## What the person sees
- A **place** on the rail (*story*, `lib/nav.json`, route `#/story`), under levels. Its head
  (`PageHead`): the counts, the story's owed count (`OwedChip`), a `Segmented` *outline* / *map*
  kept in the address (`?view=map`), *+ quest* and *+ act* (the shared `NameDialog`).
- The **outline** (1D, `panels/story_outline.js`), down the left: the acts as group heads (a
  fold, *act n*, the name, how many quests, an `OwedChip`, ⋯ with *+ quest in this act*,
  *rename…*, *remove…*), each quest a row under its act (`StepPips` of its steps' states, the
  name, its kind and step count, an `OwedChip`, ⋯ with *open*, *rename…*, *remove…*). A click
  opens the quest on the right (`?quest=<id>`); rows and acts are dragged by their handle to
  reorder within their group. Removing asks with the shared `RemoveDialog` (what goes: quests,
  steps; the catalog stays). With no quests the place is an `EmptyState` with *make a quest*.
- The **quest card** (1D, `panels/story_quest.js`), on the right: the name (a click renames it in
  place), its kind as a `ChipGroup`, its status read from the steps (planned · in progress ·
  done, drawn as the catalog's `.st`), its act as a `SelectBox` (moving the quest), ‹ › to the
  quest before and after in the outline, ⋯ with *rename…* and *remove…*; the summary (a
  textarea, saved when left); the flags the quest needs (← the quests giving them) and gives (→
  the quests needing them), each a link to that quest; the **steps** as a table (number, the
  state pip and goal, where, who, owed) and, under them, *+ step* (an empty step, unfolded) and
  *+ steps from writing…*; the quest's **owed strip** (`OwedStrip`) along the foot.
- **A step's row unfolds** (2D): a click on a row opens its form right under it, two columns
  wide, the other rows staying: *goal* (textarea), *where* (a `SelectBox` of the areas, *not
  said*), *staging* (`Segmented`), *who* (`Chip`s with an `Avatar` each and a `MenuButton` *+ a
  character…*); *needs* and *gives* (flag chips, a bare `TextField` *+ flag, Enter adds*, a
  `MenuButton` *known* of the story's other flags), *state* (`Segmented`), and what the step owes
  (an `OwedStrip`). One row at a time; ↑ ↓ unfold the step above or below, Escape folds (the
  `story.step` scope of the keymap). A field is saved when it is left, a chip at once. A click
  on a row's pip moves the step on (to do → begun → done). *remove step…* asks with
  `RemoveDialog`.
- **Steps from writing** (2B, `panels/story_sentence.js`): a `Dialog` with a textarea (at most
  2000 characters, Ctrl+Enter writes); the writer's model answers steps, listed with what it
  named: a place or character the catalog has is a green chip, one it made up an amber one (the
  step is still added, without it), the flags as chips. Each step is ticked to land; *add n
  steps* saves them after the quest's steps; *write again* asks once more. Nothing is added that
  was not ticked.
- **Make…** on an owed thing goes where it is made: a background to the area's level
  (`#/levels?level=<area>`), a portrait to the catalog; a flag nobody gives is only named.
- The **map** (1E, `panels/story_map.js`): a lane per act, a node per quest (name, kind, step
  pips, count, `OwedChip`, *gives …* chips; a barks quest dashed; a quest needing a flag nobody
  gives outlined in red with a danger chip naming it). A solid edge, arrowed and labelled with the
  flag, is read from the data: a quest that gives a flag points at every quest that needs it. A
  dashed edge is a tie drawn by hand (*relates*). Nodes are laid along their lane in the
  outline's order; a dragged node keeps its place (saved on the quest); *tidy* lays the lanes
  out again, *fit* shows everything; the wheel zooms at the pointer, a drag on the plane pans.
  A click on a node opens its **card** (a popover): what it needs and from whom, what it gives
  and to whom, its ties (each with a clear), *open the quest*, *relate to…* (then click the other
  quest). Escape closes it (the `story.map` scope).

## State
- Everything is in the catalog (`catalog.sqlite3`, revision 0019; `docs/spec/catalog.md`,
  *Story*): `acts`, `quests` (kind, summary, `map_x`/`map_y`), `quest_steps` (goal, `area_id`
  set null when the area goes, staging, state, `needs`/`gives` as JSON lists of names),
  `quest_step_who` (the characters, cascading with them), `quest_relations` (one per pair in
  that direction). Every change goes to the server and the whole story is read again, like the
  catalog; the page keeps only what is unfolded, the map's view and a drag in flight.
- Owed, a quest's status and the map's edges are derived on the server from the plain rows
  (`services/story.py`), never stored. The first quest made makes *act 1* when there is none.

## Routes
`web/routes/story.py` (`/story/overview.json`, `/story/quest.json?quest=`, `/story/map.json`;
`acts`, `quests`, `steps` each `save`, `remove`, `reorder`; `steps/from-sentence`; `relations`
`save`, `remove`). Bodies are in `catalog/models.py`; the schema's `Story` tag describes them.

## Code map
- `static/panels/story.js` (the place), `story_outline.js`, `story_quest.js` (the card, the
  unfolding row, `makeOwed`), `story_map.js`, `story_sentence.js`; `static/shared/owed.js`
  (`OwedChip`, `OwedStrip`), `StepPips` in `shared/catalog_status.js`; `IconStory`, `IconFlag`;
  `lib/api.js` (`story`); `lib/locales/cs/story.js`; the `story-`, `owed-` classes of
  `style.css`.
- `catalog/db/story.py`, migration `0019_story.py`, `catalog/repository/story.py` (a mixin of
  `CatalogRepository`: `story_rows`, the saves, removes and reorders), `services/story.py`
  (`step_owed`, `quest_status`, `overview`, `quest_view`, `map_view`, `flags`),
  `services/story_writer.py` (`steps_from_sentence`, `resolved`).
- Tests: `tests/catalog/test_story.py` (the routes, owed, order and status, neighbours, the map's
  edges and lonely flags, relations, the dump, the writer), `tests/e2e/catalog/test_story_place.py`
  (the place in the page: a quest made, a step unfolded and filled, owed shown, the map).

## Decisions and open
- Canvas 2026-10-29 (24 boards, 8 rows). The user picked row 1 as **1D + 1E** (outline + card,
  with the map as a second view) and row 2 as **2D with 2B** beside it (the row unfolds; free
  writing as the other way in); 2A (a drawer) and 2C (editing in the cells) were not picked.
  Built first, as agreed: the place, the card, the unfolding row, the writer, the map; dialogs
  and the rest later.
- Owed is kept to what steps can owe without dialogs: a background, a portrait, a flag. Expressions,
  tracks and sounds arrive with dialog lines (rows 3 to 5 of the canvas).
- The map is its own small plane, not the idea board: its edges come from the data and are not
  drawn, its nodes are quests, not board things. The board's pan and zoom arithmetic is reused as
  code, its svg is allowed in `tests/ui/test_no_hand_rolled.py` like the board's.
- Flags are names, not rows: a typo makes a second flag, and the map shows it as one nobody gives.
  A flags table with renames is an open step.
- Not built from the boards: dragging a step row to reorder (the server has `steps/reorder`;
  ↑ ↓ and the order of making stand in), *export…* in the head (held until the Dialogic export),
  the map's *show* filters, a label on a hand tie other than *relates*, the game merge of the
  story's tables.
- New parts the design system grew by (AGENTS.md › Design): `OwedChip`, `OwedStrip`,
  `StepPips`, the quest node, the map lane and its data edge, the node popover; see
  `docs/design/components.md` (*The story*) and `docs/spec/component-catalog.md`.
