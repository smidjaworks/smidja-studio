# Disk (the game place's first tab)

## Purpose
See what the open game and its footage folders take on disk, by frame set and by what holds the bytes, and free what can
be made again. The [frame sets](framesets.md) chip of the assets says what one set is; this one
says where the room went.

## What the person sees
- The first tab of the [game place](game.md) (`#/game`; the old `#/disk` lands there), one table
  (`panels/disk.tsx`, `DiskTab`). A source (the game's folder (for a game in a Godot project its
  `smidja/`, where its work is, [ADR 0006](../../adr/0006-a-game-inside-its-godot-project.md)),
  each footage folder) is a raised row with its total and a `prune N MB…` button; its
  sets sit under it, largest first, one column each for *frames*, *versions* (a set's versions after its first, and a `picked/`
  from before versions; with any, *remove older versions…*, the set bar's question for that set,
  `RemoveVersionsDialog` on `/framesets/versions/*`, sets and characters canvas 2026-11-23, D2), *cutouts*, *sheet*
  (sheets and animations), *total*, then *can be made again*. A set that holds nothing in a column
  shows `–`; a folder opened as it is shows `a folder`. A last row, *caches the stages keep*, holds
  what belongs to no set.
- **Can be made again**: in the warning colour what a prune would tick for you (safe and costly
  rules); `+ N MB source, not ticked` for what is only the way back to something.
- **prune…** (the tab's tool row; `shared/prunesheet.tsx`) asks a question through the shared
  `RemoveDialog` (the one set's D6, 2026-12-19): *prune <game or source>?*, one row per rule that
  found something: label, hint (what redoing it costs), item count, size, a tick. Rules whose risk
  is `way-back` start unticked and dashed. The solid red button ("prune 3 MB") says what it frees and removes only what
  is ticked; the foot says *all of it can be made again* while no way-back rule is ticked, *cannot
  be undone* once one is; afterwards a banner says how much went and the table re-reads. The sheet is scoped to
  one source when opened from that source's row. A rule with a knob shows it on its row (the
  versions rule's *keep newest*, a `NumberField`, 2 by default); a change asks the plan again with
  it, and the prune is sent with it. A rule whose items name what of a set goes (`parts`) lists
  them by set, largest first: the set, *· v2 v3 v5*, *3 of 6*, the size, then *and N more sets*.
  Nothing is pruned on its own.
- **Could not read**: when the folders cannot be measured, the tab is a `CouldNotLoad` (*the
  folders could not be measured*, the reason, *try again*), not a toast (desktop look canvas 2026-12-04, A4).

## Prune rules (the part meant to grow)
A rule is one `@rule(id, label, hint, risk)` function in `features/core/prune.py`. It only *scans*: it
answers `Candidate`s (key, owning set, paths, bytes, `whole` when the candidate is a set). The page,
the plan route and the event need no change for a new rule. `risk` is `safe` (redrawn on use),
`costly` (redo takes a run) or `way-back` (the only copy of a step); only `way-back` starts unticked.
A rule may take one `Knob` (`id`, `default`, `low`, `high`), sent by its id with the plan
(`?keep=1`) and the prune (`knobs`), read from `Target.knobs`. A candidate may carry `parts` and
`of` (what of its set goes, of how many) and `remove`, the owner's own removal, done before the
paths left are deleted (a set's versions go through `Versions.forget_all`, so `versions.json`
keeps `last`). `Target.holds(name)` says which of a set's versions something names
(`services/version_holds.py`).

| id               | risk     | what it finds                                                                                                                              |
| ---------------- | -------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| `compose-cache`  | safe     | `compose/<set>-drawn/` (`-images/` is the person's and is never touched)                                                                   |
| `thumbnails`     | safe     | `.asset-workbench/thumbs/` of the game: every thumbnail the page was shown, each made again on use (`services/thumbs_cache.py`)            |
| `built-versions` | safe     | older versions of every set, its newest *keep* (a knob, 2) of those that can go kept: never v1, the current, edit's, the current pick's base, nor one a sheet, a catalog link or the library names; plus a `picked/<set>/` left from before versions of a set that has a sheet or an animation. The id is from when it cleared only built sets |
| `built-cutouts`  | costly   | `cutouts/<set>/` of a set that has a sheet or an animation, unless it holds edit's kept work or hand-placed points (`anchors.json`)        |
| `source-sets`    | way-back | a set others were made from that no catalog entry uses, nothing was built from and that is not open; removed through the host's own remove |
| `board-pictures` | way-back | pictures dropped or pasted on a board and since taken off it, held by no board, removed or not ([board](board.md))                         |
| `board-vectors`  | way-back | drawings' vector files (`vectors/`) no board, removed or not, names: rubbed out, changed or removed ([board](board.md))                    |
| `voice-recordings` | way-back | wavs in the game's `voices/` that no take names: their line, dialog or character was taken out (`features/catalog/voice_files.py`)          |
| `sound-takes`    | way-back | wavs in the game's `sound-takes/` that no sound take names, as its file or its original: their sound, animation or character was taken out (`features/catalog/voice_files.py`) |

Renders, the kept assets (the library) and sets used by a catalog entry are never candidates. What uses a set is
read from the catalog of each game that reads its folder (its own, or as footage), whichever game
is open, or none (`features/catalog/catalog_links.set_users`).

## State
Nothing of its own. Bytes are read from disk on each load (`services/set_admin.breakdown`,
`disk_bytes`; a set's composed scene counts with its animations, the pictures added to its
sheet with its sheet); the project's sets and output root are the frame sets'
(`features/catalog/catalog_links.project_sets_of`, `services/set_admin.project_root`).

## Routes
`features/core/routes/disk.py`, prefix `/disk`: `overview.json` (`?project=<folder>` narrows it; otherwise the
open game and its sources, `registry.known()`), `prune-plan` (same narrowing, a rule's knob by its id, `?keep=`;
rules that found something and every rule with a knob, with their items), `POST prune {items: [{project, rule, key}], knobs}`. Nothing but those three comes from the
request: the server scans again and deletes only candidates the rule finds under that key, and
`prune.prune` refuses a path outside the project's folder or output root. A project or a rule there is not
refuses the whole request before anything is deleted. A whole set goes through
`set_admin.remove_in` (the open project's studio, else the folder). A prune logs one `pruned` event
per project (`freed`, `rules`) and drops the open project's cached stages for the sets it touched
(`Studio.forget_bench`). Contract: `schemas/workbench-api/schema/` (`disk.yaml`).

## Code map
- `static/panels/disk.tsx`, `static/shared/prunesheet.tsx`, `static/lib/api.ts` (`disk`)
- `features/core/prune.py` (rules, `scan`, `prune`), `services/set_admin.py` (`breakdown`, `path_bytes`),
  `features/core/routes/disk.py`
- `libs/workbench-events/.../kinds.py` (`Pruned`), `static/panels/activity/shapes.ts` (`pruned` shape)
- Tests: `tests/frames/test_disk.py` (each rule's finds, prune deleting only those and never a
  root, registering, the three routes and the `pruned` event), `tests/frames/test_version_removal.py`
  (the versions rule's knob and what holds a version), `tests/e2e/frames/test_set_versions_remove.py`.

## Decisions and open
- Canvas of 2026-10-22 (https://claude.ai/artifact/8NAShhTNnpm8nUZpVFgWQP): A (a usage strip on the
  frame sets place) and B (a place of its own) were drawn; B was built. A drawer block per set (C)
  and a card chip were not; the table's last column says the same.
- 2026-10-24, project = game (https://claude.ai/artifact/3bsctbMVcF6YnRjPmXVsRh): the place is the open game's, a footage folder a row
  of its own.
- Rules are code, not settings: the person ticks what a prune does, not which things count.
- 2026-11-23, sets and characters canvas (https://claude.ai/artifact/DzsSbTgnRG5vT1o92MpQuU), D2:
  the versions rule covers every set with a *keep newest N* knob (counted after the versions in
  use), lists what goes set by set, and the set row has *remove older versions…* (D1's question).
  Its id stays `built-versions`. No automatic pruning.
- 2026-10-24, delete / game settings / pipelines canvas (https://claude.ai/artifact/6Vo81qc9LfrKQFgZKnW61G), 2A: disk left
  the rail for the game place's first tab; the page head is the place's.
- Open: unkept renders (dropped assets: a rule for them is not one `@rule` function like the
  others, since a rule only names paths inside the project and a dropped asset is a row of the
  library, a render of `images.json` and sometimes a file in the library folder outside the
  project, removed through `AssetsService.remove`; it needs a candidate that is removed by its
  owner, as a whole set is, and the core area reaching the gallery's), finished refine sessions and orphaned library thumbnails as rules; a
  per-set prune button in the frame sets drawer; sorting the table by a column.
- 2026-10-23, UI unify 3 (https://claude.ai/artifact/4MNit1AZ4G2fgZgtBE8KQN): the head is a `PageHead` (two lines, prune in its tool row),
  loading a `Loading` and no projects an `EmptyState`.
- 2026-10-26, UI consistency canvas (https://claude.ai/artifact/CuWEhZbkfKfDPbBHTzbjJc), board 3
  (I2, S2, N2, L2): nothing to prune is *nothing to make again* (inline, the disk icon) on the place
  and *nothing to prune* in the sheet; the place waits with *measuring the folders…*.
