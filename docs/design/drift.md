# Drift

Where the stylesheets break the system today, recounted on 2026-12-23 (first
counted 2026-10-27). Nothing here was changed when it was written down: the system
was codified as it runs, and each item is a small change of look to be made on
purpose, one at a time, with a look at the page. Strike an item when it is fixed;
`test_design_system.py` keeps new font sizes and odd spacings from joining the
list unannounced.

Counts are rules in `apps/asset-workbench/.../style.css` (aw) and the build steps'
`build.css` beside it (bw); line numbers are as of the recount and
move with every edit, so search for the selector.

## Colour

Fixed 2026-11-05: pictures' washes and marks, edit's HUD, the selection's ants and the anchors'
handles take the `--on-media-*` pair; a level's markers and play box take `--mark-*`; warn washes
mix `--accent-warn`; code wells take `--bg-panel-raised`; light theme's brand text is dark
(6.2:1 on the orange) and dark theme's `--accent-info` is `#5e8cf5` (4.6:1 on a hovered panel,
5.2:1 on a panel). What is left:

| what                                                                                        | where               | do                                                                         |
| ------------------------------------------------------------------------------------------- | ------------------- | -------------------------------------------------------------------------- |
| `#fff` on a solid accent (danger button, switch thumb, a round mark's initials on `--id-*`) | aw, bw              | allowed (see colour.md); a `--on-accent` token would make it themable      |
| `#17181c` on the warn fill (a frame off its height, `.film-height`)                         | bw                  | allowed: text on a solid accent, as above                                  |
| `#101012` / `#f1f1ee` behind an animation                                                   | aw `.anim-behind-*` | kept: a backdrop the viewer picks, said so in a comment                    |
| the animation player's pixel grid, `rgba(128, 128, 128, .25)` (`shared/anim_play.tsx`)      | aw JS               | kept: it shows on any backdrop the viewer picks, which no theme token does |

## Type

| size   | rules       | do                                                                                        |
| ------ | ----------- | ----------------------------------------------------------------------------------------- |
| 11.5px | aw 33, bw 7 | per rule: a secondary line is 12, a caption 11                                            |
| 10px   | aw 8, bw 15 | 10.5 (edit's HUD, badges, `.dd-group`)                                                    |
| 9px    | aw 1, bw 3  | 10.5 bold for a badge                                                                     |
| 9.5px  | aw 1        | `.place-badge`: 10.5 bold                                                                 |
| 8px    | aw 1        | the flow arrow becomes an icon                                                            |
| 13.5px | aw 2        | 13                                                                                        |
| 15px   | aw 7        | 14 for a section head (catalog and drawer h2, `.shape-title`, empty state, `.cmdk-input`) |
| 17px   | aw 1        | 16                                                                                        |
| 18px   | aw 1        | the empty glyph's box; the icon sets it, drop the font size                               |
| 26px   | aw 1        | 24                                                                                        |

## Shape

| radius                          | rules         | do                                                                                                                                                                      |
| ------------------------------- | ------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 10px, 12px                      | aw 16, bw 1   | a chip or tag drawn round with a fixed radius (`.fchip`, `.tag-chip`, `.cmp-tag`) is a pill: 999px; a panel (`.anim-stage`, `.pt`, `.clip-panel`) is 8                  |
| 14px                            | aw 3          | 14 is the empty glyph's square, keep; the rest take their role's radius                                                                                                 |
| 7px                             | aw 3          | an inner radius is the outer minus the border (8 − 1 = 7, right)                                                                                                        |
| `4px` written out               | aw 62, bw 19  | kept: an inner radius. No 6 or 8 is written out since 2026-12-23                                                                                                        |

## Spacing

The stylesheets use 6 and 10 as often as 8 and 12, so the scale in
[`foundations/layout.md`](foundations/layout.md#spacing) is the 2px grid they use.
`18px` is between the drawer's parts, its own step (see layout.md); elsewhere take
16 or 20. No odd value is left in `gap`, `padding` or `margin` (2026-11-05: each one went
to the even step below it, 22 to 20 and 26 to 24, so nothing grew); the test fails when one
comes back (a value let back in is a row here, `| 3px | aw N | why |`).

## Stacking and motion

- `.newer-pop` (aw 3728) takes z 20, the drawer's rung.
- Kept: bw `.cp-point` takes 99 and `.cp-box .anim-grid` 98. A scene's layers carry their order as
  an inline `z-index`, so a rung of 6 would sink under the seventh; `.cp-box` is `isolation: isolate`,
  so neither leaves the box.
- bw's selection ants march at .6s, the one loop under .7s.
- The same `jspin` turn runs at .8s on a job's spinner (`.jspin`, aw 1733) and
  1.1s on the jobs ring and the loading ring (aw 1620, 3010): one speed.

## Dialogs

What the concise-dialog rules ([patterns](patterns.md#a-dialog), desktop look canvas 2026-12-04,
G) still find, after the sweep of 2026-12-04. Each needs more than a layout change.

| dialog                                                                                        | rule it breaks                         | do                                                                                                                                                          |
| --------------------------------------------------------------------------------------------- | -------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- |
| add to the catalog (`shared/make_dialog.tsx`)                                                 | a long list of choices is a select     | its kinds are a settings-like side list with a search, groups, nesting and describe's mark: a `SelectBox` with groups, and the form one column, drawn first |
| build sprites (`shared/handoff.tsx`)                                                          | chips with one hint, not `OptionCards` | its own redesign (desktop look, row B) waits for a pick                                                                                                     |
| settings › appearance, the themes (`panels/settings/controls.tsx`)                            | none: kept                             | `OptionCards` stay, each card carries a small window of its theme                                                                                           |
| normalise, missing directions, edit with a pipeline, split into layers, describe, own prompts | at most one hint line under a field    | a paragraph on what a knob or a step means beside each; each moves to the guide or goes, with a look at the step                                            |
| story's steps from a sentence, make moves' sheet, prompts from the board                      | at most one hint line under a field    | two hint lines (what it does, how to write it); one goes to the guide                                                                                       |
| make moves' steps (`stages/build/moves_*.tsx`)                                                | a foot drawn by hand                   | each step's foot onto `DialogFoot` (back buttons, a status line: a look first)                                                                              |
| describe's answer (`stages/prompts/describe_dialog.tsx`)                                      | a foot drawn by hand                   | `AnswerFoot` holds a field and two tonal ways: the style name moves to the body                                                                             |

## Elsewhere

- **The build steps' stylesheet.** `build.css` holds only the edit workspace's six stage
  tokens and reads every shared one from `style.css`, which always loads first; its fallbacks
  (`var(--accent-warn, #e0a93b)`) went on 2026-11-06. It is served under `.build-scope`
  (`web/scopecss.py`). Its copies of the shared controls went on 2026-11-17 (review UI-S5);
  what is left defined in both sheets differs on purpose, and is drift where it draws a shared
  control another way: `.btn.small` is square (`padding: 6px`) in the build pages and
  `6px 10px` elsewhere, `.hint` is 11.5px under a 10px 24px padding (which also lands on
  shared rows drawn there: `.layers-empty`, `.ask-peek-sent`), `.card-label` 12px,
  `.fields` a 110px grid with 11px knobs. Each is a change of look in edit, pick and pack,
  made with a look at those pages.
- **Reads that fail as a toast.** Desktop look canvas 2026-12-04 (A4) moved the places' first
  reads to `CouldNotLoad`: the board, recipes, assets, frame sets, edit/sheet/layers, the catalog,
  levels, the story and its map, game › disk, licences and Godot, the log's sessions, settings ›
  models and › features. Still a toast, with `Loading` left standing or the card closed: one
  level's editor (`panels/level/editor_doc.ts`) and its seam, budget and split
  (`inspectors.tsx`, `budget.tsx`, `split.tsx`), a quest's and a dialog's card in the story
  (`quest.tsx`, `dialog.tsx`: a toast, and back to the outline on a 404), and the log's usage
  tab (`usage_state.ts`). Parts inside a dialog keep their toast (copy from another game, the
  make dialog's catalog, the engines, the workflow lists, a set's versions, the prompt browser's
  versions, recolour's plan (`shared/recolour_picture.tsx`), the game export's and the gaps
  export's previews (`stages/catalog/game_export.tsx`, `gaps_export.tsx`): each is a change of a
  dialog's body, made with a look at it. The sources, the picker's places and file-under draw
  `CouldNotLoad inline` with a retry.
- **Tables not on `DataTable`.** `DataTable` (`ui/data_table.tsx`, 2026-12-04) is the page's
  one table, `.ptable`'s look. Still written by hand: the prompts table (`stages/prompts/table.tsx`,
  `.ptable`: a `tbody` a prompt with its editor under it, which `DataTable` would need a row's
  fold for), the disk's (`panels/disk.tsx`, `.disk-table`), the game's export, lineup and a level's
  budget (`.game-table`), a model's uses (`.use-table`, settings › models and the licences tab), the
  pipelines' and the tags' tables. Each moves onto `DataTable` when it next needs a sort, keys or
  a selection, and takes its look then.
- **Matrices drawn as div grids.** Seven places draw a matrix (rows by columns of cells) as a
  hand-made CSS grid of `div`s, each with its own grid rules and roles set by hand: the catalog's
  coverage and backgrounds (`.cat-mx`, `stages/catalog/coverage.tsx`, `backgrounds.tsx`), a
  family (`.fam-grid`, `family_grid.tsx`), the lineup (`.lineup-grid`, `lineup_every.tsx`), a
  scene's cues (`.cat-cues`, `scenes.tsx`), the directions dialog (`.dirs-table`,
  `directions_dialog.tsx`), the story's steps (`.story-steps`, `panels/story/quest.tsx`,
  `sentence.tsx`, `stages/catalog/story_view.tsx`) and refine's seen list (`.rf-seen`,
  `stages/prompts/refine_parts.tsx`). There is no shared matrix part. They are one part to make
  when the catalog is redesigned: a grid with row and column heads, its roles and its keys
  once, and each of the seven moves onto it then.
- **Glyphs.** The rail's flow arrow (`.place.flow::after`, "▾", aw 676) is a text
  glyph, which [`foundations/icons.md`](foundations/icons.md) rules out.
- **The guide and the project site** (`docs/guide/style.css`) are a hand copy of plum dusk, not checked
  by any test; see [`README.md`](README.md#the-project-site).
