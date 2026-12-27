# Frame sets (in assets)

## Purpose
See and manage the open game's frame sets, from its own folder and every footage folder it reads: how
big a set is on disk, what was made from it, which catalog entries use it, the set's versions
(v1, v2, …; not a prompt's versions), and remove it. The frame places (edit, sheet, layers) work
on one open set ([build](build.md)); this is the overview beside them.

## What the person sees
- The **frame sets** kind chip of [assets](assets.md) (build places rethink canvas 2026-11-17, K;
  `stages/assets/sets_in_assets.tsx`), shown while the game has a set, its count the sets': under
  the chips the sets are laid out as they were in the place of their own
  (`stages/assets/frame_sets.tsx`, `inAssets`): the same toolbar, a grid of `ImageTile` cards, the
  key hints, and the one in focus **opened in place** (below). The old address `#/framesets` is respelt
  `#/assets?state=all&kind=frameset` (`respellOld`), and the set bar's *manage sets…* opens it.
  The **viewer** has the set's versions (`SetVersions`, `shared/frameset_versions.tsx`): one
  `VersionSelect` (dialog consistency canvas 2026-11-18, 2B), a `SelectBox` whose options are the
  versions newest first, each with its first frame, *v<n>*, its kind as a small mono tag
  (`.chip.mark`: `import`, `pick`, `edit`, `back`, `nobg`, `32`, `art`, `h64`, `fold`'s suffix; the
  row's `mark`), what made it and its line (*the current*, *edit works on it*, when); a removal, a
  resize or a normalise is a version of the set, not a set of its own (A1, [build](build.md)), and a
  set made that way before is offered once to fold into its source (the build places' set bar); a choice plays that version's frames (`/catalog/frameset/thumb?version=`),
  and on an older one *make v<n> the current* switches the current to it (`POST /framesets/versions/{n}/current`,
  no version made, the open project's stages told). The band opened in place and edit's set bar
  choose the version with the same select (`useSetVersions`, shared with the viewer).
- **Layout** (`Segmented`, pref `framesets.layout`): *grid*, or *by source* (board B): a section
  per clip or folder the frames were taken from (a set's `origin`), else per first set of a chain,
  headed *<source> and what was made from it* with its count; the first of the chain leads, the sets
  made from it follow (`sourceGroups`, `frame_sets_model.ts`). After them the **sheets** packed from
  a set of the group (`SheetTile`: the sheet's picture, `GET /framesets/sheet/thumb`, *N frames ·
  N animations* or *not packed yet*; a click opens it on the sheet place with its set), and
  *also on the sheet <names>* for a sheet packed from another group's set that holds one of these.
  The overview carries each project's `sheets` (`services/sheets.list_sheets`).
- **By character** (third layout, sets and characters canvas 2026-11-23, C1): one tree of
  `TreeRow`s (`ui/tree_row.tsx`), read from stored data only (`setTree`, `sets_tree_model.ts`):
  a character of the game's catalog that has sets (the overview's `characters`), its sets (thumb,
  name, mark *v<current>* or *from <set> v<n>* from `made_from_set`/`made_from_version`, frame
  count), then each variation as *variation · <name>* with its sets; *no character* last. A
  character's sets are its originals first, then the sets made from another, each by name. A set
  row unfolds to its versions line (`versions.json`, newest first, each with its `mark`, A1), its
  sheets (`SheetRow.version`, read from the atlas `source.dir`: *from v6*, and its
  `animation_names`; a click opens the sheet) and *used by*. Branches start open, set rows
  folded; the open rows are the viewer's pref `framesets.tree.folds`. A set row's ⋯ and
  right-click: *show frames*, *open the set*, *belongs to…*.
- **Belongs to…** (`BelongsToDialog`, `shared/belongs_to.tsx`), on a set with an id here and in
  the set bar's *this set ▾* ([build](build.md)): the game's characters in family order (a
  variation after its base), or *no character*; `POST /framesets/character`. The row says
  *belongs to <name>…* when the set has one.
- **Card**: the set's first frame, its name on a line of its own and `N frames · size` under it
  (so sets sharing a long prefix stay apart; the full name, the source and the set it was made
  from in the tooltip), a badge top right (`↩ <set>` when made from another, *folder* for an
  external set), and a tick for selecting. The action row is icons only, as the library's: ↗ on
  the left opens the **viewer**, one `⋯` menu on the right with what the set can become under
  *make from this set* (`setMakeActions`, `shared/set_make.tsx`: *edit with a pipeline…*,
  *mirrored copy…*, *make moves…*, the rows the set bar's *this set ▾* has; gaps canvas 2026-11-15,
  8), then *show frames*, *open the set* (through `openFrameSet`, on the step the set would
  resume at: the one after the furthest step saved for it, `resumeBuildStep` in `app/steps.ts`,
  so a set with picks opens on edit, a cut out or packed one on the sheet, one saved in layers
  on layers, and a set nothing was saved for on pick), then the other rows *this set ▾*
  has, said once in `shared/set_make.tsx`: *duplicate* (`<set>-copy`), *assign to catalog…*
  (the set's newest saved sheet in the assign dialog; *save the sheet first* when it has none;
  only while the catalog is on) and *rename set…*, and *remove…*, so remove is offered once. A folder opened as it is has none of the three. The edit and the mirror open over this place. A click on the card opens
  it in place (below).
- **Chips** (all / made from another / unused), a **search** (`QueryInput`, plain words), a
  **source** select (only when the game has footage: *all sources*, the main folder, each footage
  folder), **sort** (newest first, largest first, name) and **size** (S / M / L, remembered for the
  workbench). The source and the search are kept in the address (`?project=<id>`,
  `?set=<words>`, which the game place's licences open as *show its set →*); the set bar's
  *this set ▾ → manage sets…* opens the chip.
- **Keys** (the `framesets` scope of the keymap, as the library's `library` scope; rebound in
  settings › keys, the hints read it): arrows move, `x` selects, `del` removes (the selection, else the
  cursor's set, else the opened one), `enter` opens it in place, `esc` closes it, then clears the selection, `- =` size.
  By source the cursor and the viewer's `[ ]` follow the sets as the groups draw them (`orderedSets`);
  the tree by character draws no cursor, so there only `esc` answers.
  The key hints sit at the bottom of the view however few cards there are (shared with the library
  and gallery: a body holding `.key-hints` is a column and the bar takes the space left).
- **Viewer** (`shared/frameviewer.tsx`), the enlarge view's shape: every frame of the set at full
  size, a play button and its fps (`NumberField`, 1-60, 12 by default), `frame N / count`, and a
  filmstrip of every frame that follows the one shown. Beside it the set's facts, `History`, *used
  by*, *remove…* and *open the set*. Keys: `← →` step, `home`/`end`, `space` plays, `[ ]` the set
  before / after in the grid's order, `esc` closes. Frames are the thumb route by `index` (640 px
  for the picture, 96 px for the strip), fetched up front so playing does not wait.
- **Opened in place** (board O, `stages/assets/set_band.tsx`, `SetBand`): a click on a card (or
  `enter`) opens a band under the card's row, spanning the grid (`withBand` puts it after the
  row's last tile; `useColumns` measures the grid's columns), so the grid stays in view; a click
  again, *close* or `esc` closes it. It plays the set at 12 fps (`Transport`), says *frame set ·
  N frames · size*, where its frames came from and the set it was made from, its version
  (`VersionSelect` captioned *version*: a choice shows that version's frames; on an older one *make
  v<n> the current* beside it), the frames as a strip (`FrameStrip`), and *open in edit*, *full viewer*,
  *rename…*, *remove…*. The drawer it replaced is gone; history and *used by* are in the viewer.
- **Remove** asks first (`shared/removeset.tsx`, the dialog the set bar uses too, built on the shared
  `RemoveDialog` since canvas 2026-10-24, 1A): the counts of frames, versions, cutouts, sheets
  and animations, the size, and the sets made from it that stay; *remove set* / *remove N sets*, Enter removes.
  A set with hand work in edit, a layers document (`compose/<set>.json`), or that pictures were added
  to (on its sheet, or in layers), has a *frames with hand work*, a *composed scene* and an *added pictures* row: they go too, so a new set of the same
  name starts with nothing. When the catalog links to a set, a second table under a line in the warning
  colour names every entry that loses it (*character Fox (portrait)*, *animation Fox › walk left
  (source)*, *scene Fox › sword swing (source)*; with several sets, each under its set's name) and says
  the game export holds them back until they are given another set. Removing stays allowed.
  (The footprint also counts `hand_work`, the frames edit keeps work for beside the cutouts;
  replacing a set shows it, [build](build.md).)
  Several sets can be ticked and removed together, across sources; their bar ends with a red *remove N…* and floats above the
  key hints, as the gallery's, so ticking moves no card.
- **Rename** (`shared/renameset.tsx`, `RenameSetDialog`, the set bar's too): a `NameDialog`
  titled *rename <set> · N frames*, the name in *new name*, and under it *moves with it*: the
  frames and frameset.json, versions, cutouts, the sheet, its animations, the composed scene (its
  layers document) and
  added pictures (each only when there is one), *N catalog links (names)*, *N other sheets that
  join it*, *N sets made from it*, and *where its frames came from (history)*. The band has
  *rename…* too. A taken name, one an earlier set's outputs still hold, and a set an edit job
  waits to make are refused with what to do.
- A folder of frames opened as it is (an *external* set) is listed but cannot be removed or
  renamed here: it is your own folder and keeps its name.
- **Could not read**: when the frame sets' overview cannot be read, the page is a
  `CouldNotLoad` (*the frame sets could not be read*, the reason, *try again*) (desktop look canvas 2026-12-04, A4).

## State
Nothing of its own. Sets are `<project>/frames/<name>/` ([build](build.md)), each a row of its
game's catalog with an id ([ADR 0007](../../adr/0007-frame-sets-are-catalog-rows.md)); the size is the set
plus what the stages wrote for it (`versions/`, a `picked/` from before versions, `cutouts/`, `sheets/`, `anims/`, `compose/<set>.json`,
`compose/<set>-images/`, `compose/<set>-drawn/` and `pack/<set>-pictures/` under the output
root; `set_admin.outputs` lists them, and all of it goes with the set). *Used by* is read from the links in the catalog of each game that reads the set's folder
(its own, or as footage), whichever game is open (`features/catalog/catalog_links.set_users` and
`used_by`: portrait, references, animation / scene / background / asset sources, a slot and a
scene named under their owner; a link to a removed set of the same name is not one); library sheets
and animations built from a set are counted in the remove dialog, not in *used by*. Removing a set
stamps its row: its links then say *removed*, and a set made later under its name is another row
that inherits none of them.

## Routes
`features/frames/routes/framesets.py`, prefix `/framesets`: `overview.json` (the open game's sets and its
sources', sized, with `used_by`; `?project=<folder>` narrows it), `footprint?project&name` (what
goes, and `used_by`: the catalog entries that lose the set; `/build/frames/footprint` says the same
of a set of the open game),
`DELETE ?project&name`, `POST rename?project&name` with `{to}` (and
`POST /build/frames/sets/{name}/rename` for the open game's set, answering its set list too),
`POST character?project` with `{set_id, character_id}` (whose the set is; `character_id` null
for none; no `project`: the open game, 409 `project.none_open` without one; an unknown character
is 404 `frameset.unknown_character`, an unknown set `frameset.unknown`; answers the row),
`versions?project&name`, `POST versions/{n}/current?project&name`, `versions/space?project&name`
(each version's size and why it stays: its own reasons, or a sheet, a link or the library naming
it, read from its game's catalog; `services/version_holds.py`) and `POST versions/forget?project&name`
with `{numbers}` (all or none; `versions.keep_this_one`, `versions.in_use`; the open project's
stages told): the disk place's set row removes versions through these (sets and characters
canvas 2026-11-23, D2; the set bar uses `/build/versions/*`, [build](build.md)).
`sheet/thumb` is a sheet's picture for the *by source* layout.
The overview gives each set its `versions` (`versions.json`, null for a footage folder), its
`character_id`, `made_from_set` and `made_from_version`, and each project its `characters`
(`SetRows.characters`: id, name, `variant_of`); a `SheetRow` says the `version` it was packed
from and its `animation_names`.
What is known is `registry.known()`: the open game and its sources (with no
game open, every game and theirs); an unknown folder is a 404. Removing in the open project goes
through its `Studio.remove_set` (stage caches, activity log, the open set moves on); in another
project it goes straight to the folder (`services/set_admin.py`, which both share) and logs a
`removed` event there. `GET /catalog/frameset/thumb` takes `index` for the n-th frame. Contract:
`schemas/workbench-api/schema/`.

## Code map
- `static/stages/assets/frame_sets.tsx`, `static/stages/assets/sets_in_assets.tsx`, `static/shared/frameset_versions.tsx`, `static/shared/frameviewer.tsx`, `static/shared/removeset.tsx`,
  `static/lib/api.ts` (`framesets`)
- `services/set_admin.py` (footprint, size, remove for any folder; `project_root`, `remove_in` for a
  known project, which the disk place shares), `features/catalog/catalog_links.py`
  (`used_by`), `services/registry.py` (`studio_at`)
- Rename: `frameset.rename_set` (the folder and its manifest), `set_admin.rename` (the outputs:
  every path under the output root named for the set, moved with the frames all or none
  (`services/carried.py`), the paths and set names inside the
  sheets', animations' and compose's JSON (`renamed_outputs`, which a fold uses too; a layer playing
  one of the set's sheet animations, `anim:<set>:<name>`, follows as well), an engine file's picture name, other sets'
  `source.set`, and the row's name, `SetRows.renamed`), `Studio.rename_set` (benches, the open
  set follows), `features/frames/set_rename.py` (`rename_in`: the queue check, then each game
  reading the folder: the links still kept by name `CatalogRepository.rename_frameset` (a link by
  id needs nothing), library provenance and moved files `LibraryRepository.rename_set`, the
  lineage node's label `LineageRepository.relabel` (an item from before ids: `rename`), recolour
  looks).
- The rows: `set_rows.py` (`SetRows`), `catalog/repository/framesets.py`;
  `catalog_links.with_ids` gives each listed set its id, character and what it was made from.
- By character: `static/stages/assets/sets_by_character.tsx`, `sets_tree_model.ts`,
  `static/ui/tree_row.tsx`, `static/shared/belongs_to.tsx`, `static/shared/set_characters.ts`;
  `services/sheets.packed_version`.
- Tests: `tests/frames/test_framesets_place.py`, `tests/frames/test_set_rename.py`,
  `tests/frames/test_set_rows.py`, `tests/catalog/test_frame_set_rows.py`,
  `tests/frames/test_sets_by_character.py`,
  `tests/e2e/frames/test_frame_sets_place.py`, `tests/e2e/frames/test_rename_set.py`,
  `tests/e2e/frames/test_sets_by_character.py`.

## Decisions and open
- 2026-10-24, project = game (https://claude.ai/artifact/3bsctbMVcF6YnRjPmXVsRh), S2: the place shows the open game only, narrowed by
  source rather than project; another game's sets are reached by opening it.
- Canvas of 2026-10-22: the dropdown stays in the set bar and gains *manage sets…* in its menu
  (not a rich dropdown with thumbnails); the place shows the same list for one project or all.
  Drawn as a table with a detail panel; built as the library's cards and drawer so it reuses
  `ImageTile`, `lib-drawer`, `History` and `RemoveSheet`.
- Where the room went, by kind, and pruning what can be made again: the [disk place](disk.md).
- 2026-11-15: the remove dialog names the catalog entries that link to the set (the export held
  their slots back as *set gone* without a word before), and a set's composed scene and added
  pictures go with it. Another set's sheet these frames were joined into (its atlas's `sets`,
  `joined_into` on the footprint) is named among what stays: the sheet keeps its picture, but
  packing it again will not find the frames.
- 2026-11-23, sets and characters canvas (https://claude.ai/artifact/DzsSbTgnRG5vT1o92MpQuU), B1:
  a set is a catalog row with an id ([ADR 0007](../../adr/0007-frame-sets-are-catalog-rows.md)).
  Rename is the row's name and the folder's move; remove is soft, so links say *removed* and a
  reused name starts clean; footage folders are rows too, a picture's working set is not.
- Same canvas, C1: one tree, character › set › version › sheet, as a third layout, the set bar's
  grouping and the catalog character's *frame sets* line. *Belongs to…* is offered on every set
  with an id (drawn for a set with no character), so a wrong owner can be changed too. The
  versions line names each version's `mark` (import, pick, edit and back in words, a take's own mark as it is: nobg, 32, h64); the grid's cursor keys
  stay bound while the tree shows. A tree row is a new part (`TreeRow`), not a `LayerRow`
  ([decisions](../../design/decisions.md)).
- TODO canvas 2026-11-16 (https://claude.ai/artifact/QekFutkrKfQEzZU3XVquyq), row N, picked A: rename lists what moves
  with the set, and moves all of it, catalog links and history included, rather than leaving
  them to break. A footage set is not renamed (its folder is the person's). Left as they are:
  a recipe run's recorded steps that name the set, a sheet copied into the home library (it
  keeps its file name; its provenance says the new name), and the names of animations saved
  from the set (only their files' set prefix moves).
- Canvas of 2026-10-22 (consistency, https://claude.ai/artifact/NN63tpT48bYCTWZT5JuL6h): the place
  had drifted from the library (text actions and a separate trash on the card, a facts grid in the
  drawer, no sort, size or keys). Picked card A (one `⋯` menu) and drawer B (library head, "made
  from" said by History only, no facts grid).
- Canvas of 2026-10-22 (open a set, https://claude.ai/artifact/XrtSif5SQFAi7dNfL7WKxF): ↗ only
  focused the drawer, the hints floated under a short grid and the size line cut every name to
  `fox-hig…`. Of A (the set opens in the place), B (a viewer over it) and C (the drawer widens),
  B was built: ↗ opens the enlarge view everywhere else (gallery, library), so it does here.
  Thumbnails are JPEG, so the viewer shows frames on white, not a checkerboard.
- 2026-10-23, UI unify 3 (https://claude.ai/artifact/4MNit1AZ4G2fgZgtBE8KQN): the head is a `PageHead` (two lines), the empty states
  `EmptyState`, the drawer the shared `Drawer` floating on a light scrim (3B; docked A and actions in
  the head C not picked), the viewer's facts a `Facts` list.
- 2026-10-26, UI consistency canvas (https://claude.ai/artifact/CuWEhZbkfKfDPbBHTzbjJc), board 3
  (I2, S2, N2, L2): the search and filter hiding every set is a `NoMatch` with *clear filters, show
  all N*; *used by* with nothing is *nothing links to this set* (here and in the viewer); the place
  waits with *reading the frame sets…*.
