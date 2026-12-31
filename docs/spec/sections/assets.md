# Assets

## Purpose
Review what generate made and keep what the game holds, in one place of the rail (assets canvas
2026-10-31, https://claude.ai/artifact/Yb8yx3ZZhxehEorkVy9zib, U1 + U4). A render arrives **to
review**; **keep** saves it (there is no separate save), **drop** puts it aside, restorable or
removed for good. A **star** is "I like this", a separate mark. What is kept is what the library
was: every picture, clip, track, sheet and animation kept in the open game. From here the work
leaves for the build half (*build sprites →*) or the catalog (*add to the catalog…*). The gallery
step and the library place of before are this one place.

## The place (`stages/assets/assets.tsx`)
- **Rail**: `assets` first in the *kept* run (`lib/nav.json`, grid icon, `aliases: ["#/library"]`), with
  a badge of what waits for review in the open game. Game-wide: every project's renders, `project:`
  narrows to one.
- **Follows the render line**: a render that ends while the place is open (in the open project's
  line, `JobContext`) reads the list and its counts again, so what it made shows without a
  reload (`useRendersLanded`, `use_assets_list.ts`).
- **Head** (`PageHead`): *assets*, a count line (*N to review · N kept*), *import…* (files from
  disk, below), *copy from another game…*,
  *keep shown (N)*, and a filled *review N →* that opens the review stage on what waits within the
  search (off while nothing does).
- **Review state** (`Segmented`, `?state=`): *to review* (orange dot on each tile), *kept*,
  *dropped*, *all*, each with the server's count within the other picks. With none asked for the
  place opens on what waits, else on what is kept. A dropped tile is dimmed; its right-click menu restores it.
- **From disk** (`Chip`, after the kinds, with its count): what was imported, the search's
  `imported:yes`. It is there while anything was, or while it is on; its count, like the kinds', is
  within the search and the state.
- **Kind** (`ChipGroup`, `?kind=`, each chip with its count within the search and the state; *frame sets*, `kind=frameset`, shows the game's frame sets under
  the chips instead of the assets, see [frame sets](framesets.md)), **pipelines** (`PipelinePick`, a *pipeline* caption and a chip
  `SelectBox multiple`, writes `pipeline:` terms, shown while more than one made what is listed; its list
  is *any pipeline* with the count of all, then each pipeline's kind mark, name cut with … and count on
  one line, no wider than 320 px; chosen, the chip is lit like the kind chips), **search** (`AssetsSearch`, below), sort
  (*newest first*, *oldest first*, *starred first*; the server's fourth, `kept`, is the order kept in,
  which the pickers read and the place does not offer), tile size, layout. Review state,
  kind and pipelines share the filter bar's first row at one height (28 px, `.fbar-row`), so their
  middles line up.
- **Layouts** (`assets.layout`, remembered): *by run* (the default: a group per run, newest first,
  its date and generate tab as the head and *keep these N*), grid, *by prompt* (under the prompt
  that made them), *by look*, and *by sweep* while a sweep exists (one table per sweep, rows by
  columns, the same seeds in every cell).
- **Search** (`shared/assets_search.tsx`, `AssetsSearch` over `ui/query_input.tsx`): one text, the
  server's grammar (`catalog/library_query.py`): a word is looked for in the prompt, the label, the
  tags and the name of another game an entry came from, never in this game's own name, which nearly
  everything here has (`project:` asks for it); a finished `key:value` term is a chip (key dim, value
  bright, ×; a minus term `-tag:old` drawn as one that takes away). As a word is typed the box
  offers the keys (`tag:`, `project:`, `pipeline:`, `tab:`, `run:`, `seed:`, `starred:`, `busy:`,
  `missing:`, `date:`, `size:`, `w:`, `h:`, `bytes:`, `used:`, `character:`, `media:`, `set:`,
  `sung:`), then each key's values with how many hold it (↑↓, Enter, Tab takes the lit one). A run or
  a tab in a chip is said by its day or its name. `state:` and `kind:` typed here stand in the
  pickers' stead, and picking one takes the term out.
  A term the server could not read (`problems` in the answer) is an amber dashed chip with a warning
  sign once it is finished, never while it is typed, and a line under the box says why and what it did
  (an unknown key is searched as words, a value the key cannot take finds nothing), with *use …* when
  something near it was likely meant, and *take it out* (`shared/search_problems.tsx`).
- **Filters** (`shared/assets_filters.tsx`; *filters* wears a count of the filter terms) is a `Drawer`
  of folded groups: character, run, tags, generate tab, pipeline, project, marks, date, size, used.
  Folded, a group says what the search asks of it (*sora or fox*, *not old*, else *any*); one the
  search asks of starts open. Open, it is a list to tick, each with how many the search would find with it, the first 12 with *n of m*
  and *show more* under them, a find above 8 (a run by its day or its prompt too, asked of `/assets/facets?find=`), and
  how the ticks count: *any of* (one term, commas between), *all of* (a term each; the tags and size,
  which narrow further) or *none of* (one minus term); changing it moves the ticks. A mark is a
  term of its own. What is ticked and not among the listed stands first.
- **Saved**: *saved ▾* lists the collections (a saved search with its
  count), *save this search…* (a name already used takes the new search, and the toast says *replaced*) and
  *remove a saved search…*. Every control writes terms into the one
  text, so a saved search is what the box holds. The state, kind, search and sort are in the address
  (`?state=&kind=&q=&sort=`); one written from outside while the place is open (a link, Back) is
  followed.
- **Keys** (the `assets` scope of the keymap, `lib/keymaps.ts`, rebound in settings › keys; the
  hints read it): arrows move, `k` / space keep, `d` drop, `s` star, `x` select, `p` plays a track,
  Del removes, Enter details, Esc clears, ctrl+A selects all shown, Shift+F10 (or the menu key)
  opens the menu on the tile under the cursor (these two and `x` not in the hints), `-` / `=` tile size (in the
  details view, row height), `i` folds the details pane, ctrl+1 / ctrl+2 tiles / details (not in
  the hints). `k`, `d` and `s` act on the whole selection when the cursor is on one of it. The same
  keys in both views.
- **Selection** (`use_grid.ts` `useTilePicks` over `lib/range_pick.ts`): a file explorer's, over
  tiles and rows. A click picks one alone; ctrl-click adds or takes one; shift-click picks from the
  last one clicked up to here, and the next shift-click measures from the same start; ctrl-shift-click
  adds the range. A press between the tiles, or Esc, picks none. An arrow carries a tile a click
  picked along with the cursor, shift and an arrow extend from it; what ctrl, shift or `x` put
  together stays while the cursor walks on. The key hints say the four presses (`GESTURES`).
  A filter that hides selected items takes them out of the selection (`useMarked`), so a bulk
  action never acts on what is not shown.
- **Right-click menu** (`asset_menu.tsx`, the board's `ContextMenu`; assets menu canvas 2026-12-16,
  1B), on a tile or a row. On one that is not selected it selects that one first; on one that is it
  acts on everything selected, headed *N selected*. One: *open*, *open in* (a submenu of the programs
  that open its kind of file, the one used last ticked, left out when there is none), the make list
  (below; a clip's *decode frames…* first), *keep*, *star*, *add to the
  catalog…* or *assign to catalog…* (a kept sheet or animation), *export* (a submenu of the bar's three ways), *drop* or *restore*, and a
  red *remove…* last. Several: the make list as *make from these N* (what takes one picture stays,
  disabled, with the why), *compare N* (2 to 4), *match size to one picture…*, *build sprites →*,
  then the same keep lines, *deselect* (the bar's x and Esc: the selection let go; TODO 2026-12-22, 5)
  and the remove lines. Every row wears an icon (TODO canvas 2026-12-19, 8; the make
  list's own, the catalog's checklist, *open* expand, *open in* external, *compare* columns, *match*
  a ruler, *build* layers, *export* download, *drop* and *deselect* an x); keep, star, drop, deselect and remove have their key
  at the right. *open in*'s programs are a submenu of names.
- **View** (desktop look canvas 2026-12-04, L2; `Segmented` *view* after the tile size, a grid
  and a list icon; `assets.view`, remembered for every game): *tiles* or *details*, a table of the
  same rows (`stages/assets/assets_table.tsx` over `ui/data_table.tsx` `DataTable`, the prompts
  table's look). Its columns (`assets_columns.tsx`, L4): the picture (a `.dt-pic` at the row height,
  S/M/L 22/32/64 px; a clip plays over it while pointed at, as on a tile; a track is its
  waveform; the review dot on what waits), then what *show…* ticks, in its order: title, seed,
  kind, *made* (the date), size, file size, pipeline, tab, and *kept and star* as a state column
  and a star; kind also while more than one kind is shown, and size while a track is (L9-L11: its
  play and length stand there, `TrackLine`, so `p` plays it). Size says what fits each kind: a
  picture's pixels, a sheet's frames and pixels, an animation's frames. Each row's keep and drop
  (restore) show while it is hovered or under the cursor; the check column and its
  heading's tick select. The layout's groups are heading rows with the tiles' own heads (L5-L8):
  by run a run's or an edit's head with *keep these N*, by prompt the prompt row's with *more like
  this* and its earlier take, by look the looks bar above the table and each look's head (renamed
  where it stands) and a *look* column, by sweep a sweep's head and each setting swept a column,
  the rows in the sweep's own order (row by row, cell by cell: `sweepGroups`' `items`, which the
  tiles walk too). The cursor, the selection, the right-click menu, Enter (the viewer) and the
  selection bar are the tiles': the rows carry `data-at`, so `useGridCursor` walks them. The cursor
  stays on its asset when a column's sort moves the rows under it; unticking the heading's
  check leaves only the rows shown.
- **Sorting by a heading** (`lib/table_sort.ts`): *made* turns newest and oldest first about and
  the star is starred first, the sort menu's own, which the server sorts; any other column sorts
  the rows read so far (a page at a time: the next page is sorted into them as it comes), a second
  click turns it around, values of none last; *tab* and *pipeline* sort by the names they show. While a column sorts, the sort menu says *by
  <column>* and the headings light it (`aria-sort`); picking one of the menu's own hands the sort
  back to the server. The column sort is not remembered. A look's rows keep the look's order.
- **Details pane** (L1, L3; `assets_pane.tsx` over `ui/details_pane.tsx` `DetailsPane`): a 300 px
  pane at the right under the filter bar, beside the tiles or the table (the list narrows; nothing
  is covered), sticky as the place scrolls. One asset in focus (the cursor's, else the one selected):
  its picture, title, prompt (clamped), star and keep (`StarButton`, `KeepButton`), facts (`Facts`:
  kind, size, seed, pipeline, run, state, file), its tags as the viewer edits them (`TagEditor`,
  with *suggest tags* for a picture), *details ↵* (the viewer), *open in…* (`OpenIn`) and, only in
  the desktop window (`lib/shell.ts` `inDesktopWindow`), *show in folder* (`POST
  /editors/reveal`). Several selected: a strip of the first three, *N selected*, each fact once,
  *(all)* when they share it, else each value with how many; the tags on all and on some (dashed,
  with how many); *act on them in the bar below*: the selection bar acts, the pane does not. With
  none, a line says how to pick one. `i` folds it to its chevron and back (`assets.pane`,
  remembered).
- **A row that leaves the state shown** (`use_states.ts`, `useLeave`): kept, dropped or sent back to
  review by any way (a key, the tile, the viewer, *keep shown*, a group's head, the selection bar),
  the rows that no longer fit the state shown (*all* keeps them) go from the loaded page and the
  selection at once, and the page's total with them (`usePages`' `forget`, so the next page's
  offset still lines up); nothing is read again, so the scroll stays. The counts are asked again.
  An open viewer moves on to the row that took the first one's place, and closes when none is left.
  A render whose copy into the library folder failed stays to review and is said in an error toast,
  so keeping it again copies it.
  A group some of whose rows were kept away (`keptGroups`, by `groupKeyOf`) still offers an
  edit's band its *drop the rest* for what waits beside them.
  A remove goes the same way, then reads the page again.
- **Review stage** (`stages/assets_review.tsx`, `ReviewStage`; canvas U2): what waits within the
  search, one picture at a time. A `Dialog` that fills the window (`.review-shell`): the picture
  on the checker, its prompt and facts at the right with *drop* / star / *skip* / *keep* (filled),
  and the queue as a strip at the foot (`.review-cell` kept green, dropped dim, skipped grey, the
  one now ringed; a cell goes to it) with *N still to do*. Keys, the `review` scope (rebindable):
  `k` keep, `d` drop (the grid's key: `x` selects there, so it is no key here), `s` star, → skip, ← back, Esc back to the assets. → and ← step one each way, so going back
  and on again returns where it was: skip marks only one with nothing said (a keep or a drop gone
  back to stays), while `k` and `d` go on to the next one not yet decided. *one / side by side*
  (`review.mode`, remembered) shows the next one beside. The queue is read once as it opens (every
  one that waits), so a decision never moves what is shown; deciding the last says *kept N · dropped N
  · skipped N*. It is in the address (`?review=1`); leaving waits for the decisions still on
  their way, then reads the assets again. A render that ends well says so in a toast (`app/review.ts`,
  key `review`) whose *review N →* opens the stage on that run.
- **Review of one run** (`shared/run_review.ts`; TODO canvas 2026-11-16, RA): `?review=1&job=<id>`
  (several jobs with commas) reviews only what those jobs of the render line made: the queue is the
  search shown plus `job:<ids>` (catalog/library_query.py), which the server answers from the
  line's own file, `render_queue.json` (an ended job's `result.run_image_ids`, a running or cut-off
  one's items), so it holds after a restart until the line drops the job with its oldest ended
  ones. The run is the job, not a folder: a retry makes a folder per image. The head reads *review
  · <the run's name> 1 of N · this run* (the name is the dialog's that asked for it, else the job's
  label) with a `Chip` *this run only* (on, with ×): its × drops `job` from the address, the queue
  is read again with everything that waits, and the counts are everyone's. Esc and *back to the
  assets* take `review` and `job` out together. It is opened by the toast of a render that ended
  (its jobs), a finished render's card on the jobs page ([shell](shell.md)) and generate's *this
  run* ([generate](generate.md)).
- **Show…** (`shared/show_menu.tsx`, `ShowMenu`; canvas 7A) beside the tile size: an eye and a tick
  row per tile part (title, seed, kind, date, size, file size, pipeline, tab, kept and star), then
  *reset to defaults* and *defaults for every place in settings › tiles and viewer…*. A change is this place's
  and remembered (the global pref `show.tiles.assets`); reset hands it back to the settings
  (`tile_parts`, a check grid in settings › tiles and viewer). `lib/show_parts.ts` (`useShown`) reads the
  pref, else the settings, else its own copy of the server's defaults (seed, pipeline, kept and star
  here). The pipeline badge still shows only while more than one pipeline made what is listed.
- **An asset opened** (in the window canvas 2026-12-16, row p): Enter, a double-click, the enlarge
  button, *details ↵* or `?item=<id>` opens it **in the window, not over it** (`shared/viewer_page.tsx`
  `ViewerPage`): the page covers the place's column (`.work-col`), the title bar, the rail and the
  status bar stay, and the place underneath is kept as it was, inert, so Esc or back finds the same spot. Left and
  right go to the next one in the order listed; the app's own keys still answer.
  - **Head**: back, the name and *3 of 8*, the views *picture · recolour* (a still picture only;
    `?view=colours`; an old `?view=sides|moves` opens the picture), the eye, star, *open in*,
    *sides and moves…*, ⋯, *keep* and *open in the editor →*, the edit page of one picture
    (`#/assets?edit=<id>`, [edit](edit.md)). ⋯ has *open full file*, *add to the catalog…*, *drop*
    or *restore*, *assign to catalog…* and *remove…*.
  - **Sides and moves… are a character's** (sides and moves belong to a character 2026-12-18,
    `character_first.tsx`): a character's portrait in the catalog goes straight to its page on
    *sides*, with no banner; any other still picture puts *as a character first* in the foot in the
    ask bar's place: *its name* (the picture's), the role, *then open* (*its sides* · *its moves*),
    *make it*, which makes the character with the picture as its portrait (`from-images`, a render of
    the open project not kept yet kept on the way) and opens its page on that view, saying *made
    <name>*. Back closes the bar. The sides and the moves themselves are the character's page's
    ([catalog](catalog.md), *sides*, *moves*).
  - **picture** (`stages/assets/assets_viewer.tsx`, the `Lightbox` given a `page`): the picture with the
    quick turn and before / after; under it its edits (`EditsLine`: what it is an edit of first, then
    every edit of either, then what is on its way), a click opening one in its place; at the foot the
    ask bar (below), without back and the pictures, since the page says both. No key hints under the
    stage, a clip's or a track's neither (no viewer says its keys: settings › keys lists them). Space held shows what it was made
    from. One the list does not hold (an edit that waits to review while *kept* is shown) opens all
    the same, a guest after the one it was reached from (`use_viewer.ts`).
  - The pane beside: *details* (above the folds and never folded, *again, new seed* and *keep*; *file*: size, file size, kind, saved; *metadata*: id, *kept from
    render*, game, *prompt row*, file path, with *copy id*, *copy path*, *show in folder* (the
    window only, through `editorOf`) and *copy as JSON*; tags, prompt with *copy*,
    negative prompt, parameters; each of these a fold saying on its line what it
    holds (`shared/viewer_folds.tsx`, viewer folds canvas 2026-12-20, A2), the prompt's and the
    negative prompt's copy an icon in the bar that works folded; which are open when the viewer opens is
    `viewer_open` (default file + tags); one opened or folded holds while the viewer stays open, the next
    picture too, and *t* opens the tags' fold; for an edit whose prompt was written first, *you
    asked* with the words and *the prompt written from it*, each copyable; a prompt stops at six lines
    and *show all* opens it, with its length beside, `ClampText`, TODO canvas 2026-12-19, 3), *history*
    (the prompt it began from stops at three), *made from* (History `part="back"`,
    the chain alone) and *more like this*. The eye ticks the sections for this place
    (`show.viewer.assets`, defaults `viewer_sections`); one with nothing to say is left out. *Make
    from this* is not one of the page's: the views, the bar and ⋯ are.
  - **recolour** (`picture_colours.tsx`, `?view=colours`): recolour's work (below) on the page, the picture changing as a
    group is dragged. The bar: how many changed, *undo* (a drag is one step,
    and so is a look worn, a join, a split; the groups come back with their moves, `shared/colour_undo.ts`),
    *hold to see before*, *save a copy*, which stays on the picture.
  - `GET /assets/picture/{id}/page.json` answers the picture, its `source`, `edits`, `sides`
    (`{side: {chosen, takes}}`), `others` and `moves` (`{move: clips}`, oldest first): what the history
    says was made from it, a render tagged `rotate` being a side, a clip tagged `moves` and with an
    animation type's name being that move's. Only the take chosen is kept (`picture_sides`, `POST /assets/picture/side`,
    `{library_id, side, take}`; `features/gallery/picture_page.py`); the side the picture faces is the
    one whose take it is itself, and no other may stand there (`picture.side_is_its_own`). The
    character's page reads it for its portrait. Tests: `tests/gallery/test_picture_page.py`,
    `tests/e2e/gallery/test_picture_views.py`, `tests/e2e/catalog/test_character_sides.py`,
    `tests/e2e/catalog/test_character_moves.py`.
- **Quick turn** (`shared/turn_strip.tsx` `TurnStrip`, `shared/use_turn.ts`, `shared/turn_model.ts`,
  `shared/lightbox_turn.tsx`; TODO canvas 2026-11-16 (2), VB): on a still picture in the viewer a
  strip floats at the foot of the picture: *turn left*, *turn right*, *flip left to right*, *flip
  upside down*, *crop* (drag a box on the picture; Enter or its *crop* button keeps it, Esc gives
  up). Each step shows on the picture at once (the page draws it on a canvas; nothing is sent).
  Once something changed the strip says what (*turned left · cropped to 120 × 80*, *back as it
  was* when the steps cancel out), with *undo* (the last step), *replace this one…* and *save as a
  new asset*. Keeping sends the steps in order (`POST /assets/picture/turn`, `{library_id, steps:
  [{op, x, y, w, h}], keep: new|replace}`, worked in `features/gallery/picture_turn.py` with
  Pillow: a quarter turn and a flip move whole pixels). **As a new asset**: a PNG in the game's
  references, in assets as *<label> · edited*, the source's tags and `edited`, linked to its
  source (lineage op `edit`, role *edited from*, the detail the steps' words). **Replace** (a kept
  asset only, else `picture.replace_kept_only` and the button is off with the why) asks first
  (`ConfirmDialog`: nothing is lost, so not the red remove ask): the entry keeps its id, star, tags
  and whatever uses it, and shows the new file, its `edited` stamp set (the viewer and thumbs ask
  for the file by it, and a render held here is shown from the library's file and history from
  then on); the picture it showed is kept as *<label> · before*, dropped, restorable, and linked
  as what the entry was made from (role *before the edit*). An entry never shares its file: where
  another one shows the same picture (the same turn kept as new, a turn there and back), the
  replace takes a copy under the next free name. Steps that leave the picture as it was
  are refused (`picture.nothing_changes`), a crop outside it too (`picture.crop_outside`); a sheet,
  clip or track is not offered the strip (`picture.not_a_picture`).
- **Before / after** (`shared/lightbox_compare.tsx` over the shared `BeforeAfter`,
  `ui/before_after.tsx`; canvas Fn4GGNfo, S1): a still made from another picture (an edit, a
  variant, a change of view, a turn kept as new) gets *show: this · before / after · side by
  side* (a Segmented) on its stage's strip, after the turn row (a viewer with no quick turn, the
  job panel's, gets the strip with the switch alone). The source is what the item's history
  (`GET /lineage.json` for what `historyOf` names, or a render by id where the viewer has no
  history tab) gives as its first parent that is a picture: a frame set and a *more like* are
  left out; held here it is shown from its own address, else from `/lineage/file`, and one gone
  has none. *Before / after* lays the source under the picture, cut at a `SplitHandle` (before on
  the left, after on the right, each named by a small chip on the `--on-media-*` wash); *side by
  side* shows the two scaled the same. The choice is a pref (`viewer.compare`, *this* first) that
  holds from picture to picture; `c` (viewer scope, *before / after*) turns before / after on and
  off. With no source
  the switch is not shown and `c` does nothing. A step of the quick turn shows the turned picture
  as before.
- **Tiles** (`shared/asset_tile.tsx`, `AssetTile` over `shared/imagetile.tsx`'s card; one tile for
  every state): a square picture on the checker (contain), then one caption row (the words,
  cut short where the column is narrow, then keep at its end), then the tags.
  The picture is the thumbnail (`/library/thumb/{id}`, `loading=lazy`, `decoding=async`), drawn
  only while the tile is within about two screens of the view (`useNearView`, one
  IntersectionObserver per scrolling container): a tile further off keeps its square, empty, so a
  grid of a thousand holds only the pictures near the view and the scroll height never moves. A
  clip plays over its still while pointed at or focused (`useClipHover`), and so does an
  animation (kind `animation`: its thumbnail is the first frame, the file itself is drawn over
  it, `img.clip-hover-anim`, without the clip's line or readout). Its frames are see-through, so
  once the file has loaded the still under it is hidden (`.is-ready`), or the first frame would
  trail through every other like an onion skin; the file is asked for as the pointer arrives,
  not after the 120 ms wait.
  While the tile is pointed at or focused its picture's lower right corner holds
  the enlarge button (not at S, where the tile is its picture alone). Everything else is the
  right-click menu's. Remove is offered only there and in the selection bar; its `RemoveDialog` (`remove_assets.tsx`) first asks `/assets/uses` and, when the
  catalog links to the asset, or a board shows it, says so in the warning colour
  with how many of the chosen each uses, since those are left with a missing picture or sound; a
  frame set built from one keeps its frames; a file another game lists too stays on the disk, said
  with how many; when `/assets/uses` cannot be read it says it does not
  know what uses them, never that nothing does. One asset and a selection ask the same way, and
  removing stays allowed). Kept and star state,
  tags, a busy-background warning (the border is not one flat colour, so removing the background
  will leave fringes; a magenta or green may shade further, since edit offers a key that clears it;
  measured once per render by `features/make/backgrounds.py`), or *other bg*, for
  a flat border that is not the colour the render was asked for (`missed`).
- **Tracks** (`shared/track_player.tsx`, players canvas 2026-10-23, A2 + A3). The waveform is
  drawn by the page from the track's peaks (`GET /generate/peaks/{id}`, `GET /library/peaks/{id}`;
  any other file is decoded in the browser): the part heard in the accent, the rest grey, never
  the audio kind's teal.
  - Everywhere a track is a picture: the assets grid and the batch viewer are the tile below;
    the render lists' squares, pickers, a character's references and any
    other `Thumb` whose item names its media are `TrackWave`, the bars still. Where the page only
    has an id (the history rail, a row's takes, a saved prompt's row, the landing cards) the
    server's thumbnail is a PNG of grey bars on nothing, so the theme shows through it.
  - Tile: the waveform fills it; *sung* or *instrumental* top left (sung = its lyrics have a
    line that is not a section tag, `shared/song.ts`), its length bottom right, a play button on
    hover; `p` plays the track under the cursor. While it plays, the part heard is lit, its time
    shows and a bar runs along its foot; clicking the waveform seeks. Playing never selects or
    opens the tile.
  - Viewer: the player (waveform as seek bar with the time under the pointer, play, time, loop,
    speed ¼× ½× 1× 2× as a clip's, `VolumeControl`; loop and speed are remembered, the volume and
    mute are every player's, below; arrows step settings › playback's seek, 5 s, Home and End go to
    the ends: the clip's `SeekSlider` and `SpeedChoice`, `shared/play_controls.tsx`), and under it the song, the two in one 720
    reading width centred (TODO canvas 2026-12-19, t12b):
    the caption and its sections, and for a sung track the lyrics a block per section, each
    copyable. The panel keeps tags, keep and the parameters (no negative prompt or size).
- **One thing heard at a time** (`lib/now_playing.ts`), page-wide: every track and clip player
  registers there (a track's tile, row and board card, the viewer's track and clip, a clip in
  compare, review or assign). Starting one with its sound on, or turning its sound on while it
  plays, pauses whatever else was heard. A muted clip (a tile's hover preview, a viewer clip with
  mute on), or one at volume 0, is not heard: it stops nothing and nothing stops it. A player that
  goes is paused, so closing the viewer stops its clip or track.
- **One volume** (`lib/sound.ts`, TODO canvas 2026-12-19, t12a-t12c): every clip and track plays at
  one volume (0 to 100, 100 at first) and one mute, global prefs `sound.volume` and `sound.muted`:
  the viewer's clip and track players (`VolumeControl`, `ui/volume.tsx`), a track's tile and row,
  the board's sound note and character card, the catalog's sounds, and a clip in compare, review
  or assign as it opens. A change in one player, or in settings › playback, redraws every player shown.
  With *a clip opens muted* (`sound.clip_opens_muted`) on, a viewer clip opens muted and its mute
  is its own: unmuting it neither changes the shared mute nor carries to the next clip. With
  *hover previews play sound* (`sound.hover_sound`, off at first) on, a tile's hover preview plays
  aloud at the shared volume, unless the shared mute is on or anything registered is heard
  (`isAnythingHeard`); heard, it is registered, so a track started over it pauses it.
- **Clips** (`shared/clip_player.tsx`, players canvas 2026-10-23, V3 + V2). The viewer plays a
  clip in the app's own player, a panel under the picture like a track's (`shared/player_keys.ts`
  lets the player on the stage take its keys before the viewer's).
  - Opening a clip (or stepping to one) plays it at once, at the shared volume and mute (or muted,
    when a clip opens muted, above). A browser that
    will not start it with sound gets it muted instead, mute lit to turn the sound on (that clip
    only; the remembered mute is untouched), never an error. Under prefers-reduced-motion it waits
    for play, as a tile's hover preview does. Elsewhere (compare, review, assign) a clip is the
    browser's own player and waits for its play: two to four columns would talk over each other.
  - The seek bar is a plain bar (TODO canvas 2026-11-16, SA): the part played lit, a playhead,
    and two ends that set a range (dragged, or `[` `]` at the frame shown); outside the range is
    shaded and loop plays the range (`GET /generate/clip/{id}` gives frames and fps). Pointing at
    the bar shows that frame floating above the pointer, with *frame N · m:ss.cc* under it
    (frames counted from 1; `GET /generate/frame/{id}?at=&w=160`, frame-exact). A picture is
    asked for only when the frame pointed at changes, one at a time, and the one before stays
    shown while the next loads. A library file without that info has no range, and its preview
    says only the time. The keyboard never shows a preview. Focused, the bar takes ←/→ (a frame,
    or the players' *seek* seconds for a clip with no frame facts) and Home / End, so the viewer's
    arrows do not step the item; it says *frame N of M* (or *m:ss of m:ss*) to a screen reader.
  - The player is as wide as the clip is shown (measured, it follows the viewer and the zoom), at
    least 640 and never wider than the stage, centred under the clip (TODO canvas 2026-12-19, t12a).
  - Controls, on one line: first, previous frame (`,`), play (space), next frame (`.`), last (the
    keys in settings › keys, never in a title);
    *frame N / M* with the time and fps; speed ¼ ½ 1 2×, loop (`l`), `VolumeControl`. Zoom fit /
    1:1 / 2× (pixelated) and full screen sit on the clip's top-right corner (`ClipCorner`). Speed,
    loop and zoom are remembered; the volume and mute are every player's.
  - *decode frames…* (TODO canvas 2026-12-19, item 5: one entry in place of *pick frames from
    a – b…* and *every frame as a set…*, which both decoded through the same route) closes the
    viewer and opens the decode frames dialog ([build](build.md), *Sheets*) with the range's start
    and end seconds filled in. The end handed over is half a frame past the range's last frame,
    since the decode keeps a frame at the end's time. The clip's right-click menu › *make from this
    clip* › *decode frames…* opens the same dialog on the whole clip.
  - The dialog's *decode · go on to pick →* decodes the clip, or the range, into a new frame set
    (`POST /build/frames/import`), its stop saying *nothing is added if you stop*. Then the pick
    step opens on the set (the shell's `built`) under the band its note asks for ([build](build.md),
    *Clip band*; `holdDecoded` in `stages/assets/pick_from_clip.ts`): the set, the range, the sets
    made from the same clip before (the same `origin`), and the ways back, the assets' address,
    and the same with `item` the clip, to set the range again. *start the pick with* (pref
    `import.pick_start`) chooses whether pick opens on its suggested frames or on every frame.
  - *build sprites* on one clip opens no dialog: the clip is decoded under a free name (the prompt,
    `-2`, `-3`… when taken) as a job of the jobs page (*stopped: nothing was added*), and pick
    opens on it under the same band. One decode at a time.
    The dialog's *then · on to a sheet* (pref `import.lane`) runs
    the clip lane once the frames are out (canvas C7, `stages/build/clip_lane.tsx`): four steps in
    a list (extract, pick the frames that stand out, remove background, pack the sheet), each with
    its status and what it did, run with the knobs each build page last remembered
    (`stages/build/lane.ts`: what the pick page would open the set on, edit's background key, the sheet's knobs). It
    stops at the first that needs a person: fewer than two picks, a refusal, or heights that
    stray past the flag (10 %) from their median. The steps work on the open set, so each reads
    which one is open first and names its revision: with another set opened meanwhile the lane
    stops there and touches nothing. The button then opens that step (*open pick →*,
    *open edit →*, *open the sheet →*). The lane is a `rows` dialog (680), the set's name over its steps. Closed while it runs, it stops after the step under way; *save this frame to assets* keeps the frame shown as a new picture (through
    keep-source + to-gallery). Compare and the assign dialog still use the browser's own player.
- **Tile size** (`shared/tilesize.tsx`): S / M / L beside sort, remembered for the whole workbench
  (`assets.tiles`, global); only a
  class on what holds the grids (`tiles-s` ...), which style.css turns into the column width. At S
  a tile is its picture alone.
- **Selection bar**: keep (un-keep once all are kept) / star joined, a tag box with untag, *export N ▾* (a menu, below), a *more* menu
  (edit; change view and make moves, with one picture chosen; *match size to one picture…*; add to
  the catalog, compare; each with its icon), one orange
  **build sprites →** (it opens the build bar, below), then a red **remove N…** last. Build, compare and edit take
  the open project's renders; what else was chosen is left out, said in the banner. It floats over the grid,
  docked above the key hints (`KeyHints dock=`), and takes no room in the flow: selecting must never
  move a tile, or the second click of a double-click lands on another image. Frame sets dock
  theirs the same way.
- **A frame set from the selection** (`shared/build_bar.tsx`, dialog review 2026-12-17): *build
  sprites →* (the bar's, a tile's menu, a group's) selects the pictures it
  builds and puts the build bar in the selection bar's place (`buildingBar`). The frames arrive in
  the order the pictures were selected (`buildOrder`, sent as `order: "given"`), and each tile among
  them wears its number (`.tile-order`); selecting another adds it at the end, and the bar goes when
  none is left. It asks the set's name (*free* / *taken* beside it), where to go next (*pick · edit ·
  pack*, the `handoff.then` pref the dialog shares) and *build the set*; the chips *add to it ·
  replace it · new name* stand in the bar only while the name is taken. *other ways…* opens the
  build dialog (`handoff.tsx`) on the same pictures. It is D9 (approved 2026-12-19), a tool (1120)
  in two panes: on the left the frames as they will arrive, *arrives as N frames* and the order in
  words, the pickers' grid (`ImageTile pick`, number and seed) with its S M L switch (`TileSize`,
  remembered as `handoff`), scrolling on its own; on the right a 320 column in the order it is
  decided: the name (*free* / *taken*), *if the name is taken* (add to it · replace it · new
  name), *order*, *do they match* (`MatchField`: every frame, read in even batches of at most 32, `CHECK_MAX`, one
  after another, the field and the foot saying *batch 2 of 3*; each batch is compared within
  itself; the game's default describe pipeline reads them, no picker), *then
  open*. After the check the frames that differ are marked where they stand (a warm border and
  *differs*), and *all N · differ N* beside the count shows only them, each with why and *leave
  out*; a frame left out can be put back from the bar. The foot says where the frames go (*N frames
  in a new set*, *N frames added to <set>*, *N frames in place of <set>*) and that the renders stay;
  the commit says the same (`setCommitWords`, `shared/replace_set.tsx`): *make <set>*, *add to
  <set>* or a red *replace <set>*. One clip chosen by itself still opens pick on its frames.
- **Item dialog** (the lightbox): tabs *details*, *history*, *more like this*; actions in the header;
  an *open in* menu to external programs (Aseprite, GIMP, Krita, on Windows Photoshop and others, more from
  `editors.yaml`; the program works on a copy). A program is offered only for the file types it
  opens (each built-in one's list in `features/core/editors.py`, `opens:` in `editors.yaml`, the common
  pictures when unsaid), so a clip or a track gets only the programs that read it, or no icon; the
  server refuses any other with `editor.cannot_open`. The open item is in the address (`?item=<id>`).
  A render held in the open project shows its render's history, kept or not (keeping made no new
  item: the row has the render's id); anything else the library entry's.
- **Compare** (`shared/compare_view.tsx`): two to four renders, *side by side* (each column keeps
  and stars, shows seed and its prompt with the words the others do not share marked) or *overlaid*
  (a slider, a flicker or the difference; B steps through the rest). A maker's results open it
  too (*compare N…*, `RunCompare`): there it only shows, with no keep and no star.
- **By look** (`gallery_looks.tsx`): the describe pipeline describes each render (each in its
  turn on the render line, `generate.md`; taken off, the grouping stops as a stop does) and the
  writer's model sorts them into groups that each show one character. One run takes the ticked
  pictures, or all shown when none is ticked, any number up to 300 (`MAX_GROUPED`: the writer
  reads every description in one message, about all a local model's context holds; past it the
  first 300 go and the rest wait for the next run, and the server refuses more with
  `looks.group_count`). They are described 32 at a time (`BATCH`; the jobs page row and the
  layout's bar say *described 64 of 150 (batch 3 of 5)*), stoppable between pictures, and grouped
  together once all are described; a stopped run's descriptions are kept, so the next run
  describes only the rest. *Add to the looks* takes the same numbers from one picture up; a
  look renamed, merged or tagged while it runs keeps the change, and pictures filed under a look
  merged away meanwhile stay in no look. The pick
  page's likeness check stays at 32 (`MAX_FRAMES`): it finds the odd ones out against the rest in
  one message, which batches would split. The hand-off sheet's check asks the server 32 at most at
  a time too, but the page sends every frame in batches until all are read (Q16, 2026-12-19). Groups are stored in
  `looks.json` (who is in each, its summary, name and id; its tags are the catalog's rows,
  `look_tags`, so renaming or removing a tag reaches a look with no file written), can be
  renamed (the group's tag chip is an `InlineName`: Enter keeps, Esc or leaving gives up) or merged, and tag their renders (`look-a` unless renamed) so a look filters in any
  layout and stays on a kept render. Renders that arrived since wait under *not grouped yet*. When
  `looks.json` cannot be read the looks bar says so with *try again* (`CouldNotLoad`), never offers
  grouping afresh over looks it could not see.
  - *A look's name and tags* (canvas K4dmxgN4 2026-11-16, GB; `gallery_look_tags.tsx`): the writer
    also names each character (*fox noble*; none shows *look A*) and picks up to 6 tags for what
    makes it that character (hair, outfit, accessories, colours; never a `look-…` tag), and a
    grouping or an adding puts them on the look's renders with its look tag. A look's head shows
    its name (an `InlineName`, saved at once: it touches no picture) and, under it, its tags as
    `KeptTagChip`s: ✕ strikes a kept one (drawn through, kept in the head so its ✓ takes it
    back), *+ tag* adds one (Enter; the game's tags that match are offered as `+ tag` chips, an
    old spelling is added as the tag kept for it), at most 8 kept. Strikes and additions wait in
    the head, counted (*2 changes not applied*), until *apply to N* (N: all the look's renders,
    shown or not) sends them in one `POST /gallery/looks/edit`, which puts the kept tags on the
    look's renders and takes off the ones no longer kept. The group the model could not place
    has no tags. Merging moves a render onto the other look's tags; grouping again takes the old
    looks' tags off first. A look's tag is no tag a look keeps (`looks.tag_is_a_look`,
    `looks.tag_taken`), since a render moving between looks would mix them. A tag the render
    carried before the look also gave it comes off with a strike. A look's tags go on as the
    app's, so they never push out one typed: a render with too little room takes its look tag
    first, then what fits, and is named in `untagged`.
- **Recolour…** (`shared/recolour_picture.tsx`, `RecolourPictureDialog`; make from canvas
  2026-11-15, 5A): from a board, the catalog or a run's viewer (here it is the page's *recolour* view,
  the same work, `useRecolour`): the make list's entry after *make moves…*, on one still (a clip, a track or a sheet keeps it
  disabled with the why: a recoloured sheet would lose its atlas). A `tool` dialog in two panes: the
  picture big on the left, its size (and character) in the pane's bar (`recolour_view.tsx`:
  *recoloured*, *as it is* or *side by side*, in that bar too; a click on it picks
  the group of the pixel under it, a hovered row lights its group), and on the right the colour
  work edit's colours tab does (`shared/colour_panel.tsx`: the groups by hue, the picked group's
  *becomes*, hue, saturation and lightness, the looks). The groups are found as the dialog opens
  and kept nowhere; one renamed, locked, joined or split is only read back
  (`POST /recolour/picture/groups`). The preview is the page's (the look laid over the picture's
  pixels, read at 1024 px on the long side at most); the server writes the real one at full
  size. *keep the recolour* (off until a group is moved) makes a new picture beside the old one:
  a PNG in the game's references, in assets under *<label> · <look>* (*recoloured* when the look
  has no name), with the source's tags and `recolour`, linked to what it was made from (lineage
  op `recolour`, so *made from* shows it). The source is never changed; a held render is kept in
  assets first. The same recolour made again answers the picture there already; one that moves
  no pixel is refused (`recolour.nothing_moves`). It renders nothing on the line, so the dialog
  stays open while the server writes and its session is forgotten when it closes; the toast
  names what was made and *show it* opens the new picture's history. Looks kept here are the
  game's (`recolours.json`, `set` `library:<id>`, `picture` the label), offered to pictures that
  share a root in the item history. For a picture a catalog character shows (its portrait, else
  a reference; a variant answers for its original) the side adds, under the colour work, *a variant in the catalog*
  (`<character> · <look>` with the new picture as its portrait) and *also its sets (N)*: the
  look laid on the frame sets made from this picture and the character's animations' sets, each
  as a new set (the derive op `recolour`, nothing opened, no sheet packed). The place reads its
  list again when one is kept. Routes: `features/frames/routes/recolour_picture.py` under
  `/recolour/picture` (`plan.json`, `groups.json`, `POST groups`, `POST looks`,
  `DELETE looks/{look}`, `POST ""`), the work in `features/frames/picture_recolour.py`. Tests:
  `tests/frames/test_recolour_picture.py`, `tests/e2e/gallery/test_recolour_picture.py`.
- **Make from this picture** (`shared/make_list.tsx`, `MAKE_LIST`; make from canvas 2026-11-15,
  1A + 1B): what a picture can become is one list, read by every surface, so the entries, their
  order and their words are the same everywhere: *edit…* (one entry since TODO canvas
  2026-11-18, E1, for what were *a variant…* and *edit with a pipeline…*; it keeps the variant's
  icon), *change view…*, *make moves…*, *recolour…*; *again, new seed* leads it where the place
  offers it (assets alone, `MakeContext.again`) and *missing directions…* ends it where the place
  knows them (the catalog). It is in a tile's right-click menu (*make from this picture*)
  before the keep lines; and it is in the selection bar. In this place, as on the board
  (`MakeContext.plain`), *change view* and *make moves* are left out: they are a character's
  (*sides and moves…*, above); *recolour* is a view of the picture's page and *edit* is the bar's
  (`MakeContext.colours`, `edit`), so none opens a dialog. In a run's viewer (generate, the jobs page) it is the *change it · make from it* block
  (`shared/make_block.tsx`; TODO canvas 2026-11-16 (2), VB): a `SplitButton` whose face runs the
  entry used last (`viewer.make_last`, a global pref, *edit…* until one is used; a stored `variant` is
  read as `edit`) and whose caret lists every entry grouped as *change it* (edit, recolour) and *make
  from it* (change view, make moves), the last used ticked. An entry that cannot run stays in its place,
  disabled, with the why under it (a button's title in the viewer): *takes pictures; a clip, a
  track or a sheet is not one*, *takes one picture; choose one*. Picking an entry in the viewer
  closes the viewer, so the dialog is over the place. The dialogs are the shell's
  (`app/session_dialogs.tsx`), not this place's: see [shell](shell.md), *a dialog that renders*.
- **The bar asks** (in the window canvas 2026-12-16, rows a and b): the selection bar starts with the
  pictures selected (`AskOn`) and the make list's entries as words with their icons, *edit* and
  *recolour* (`makeVerb`; *colours* until TODO canvas 2026-12-19, 7), which a tile's right-click menu
  says too. *Edit*, from the bar, the
  menu or the key, opens no dialog here (`MakeContext.edit`): the pictures become the selection
  and the bar takes the words (`shared/ask_bar.tsx`, `AskBar`). It is the edit dialog's form
  (`useEditForm`), so the pipeline, seeds and settings are the same prefs.
  - Two rows, 760px wide (ask bar redesign 2026-12-17, A). The words on a line of their own (seven lines, then they
    scroll); under them back, what it acts on, *a change* or *whole prompt* (below), **+** (the next
    free reference of the pipeline, by the same picker), one chip that says the pipeline, how many
    and each changed setting, and *render N*, N being what it will make of all the pictures. Enter
    renders, shift+Enter is a new line. Esc or back gives the actions back; the words stay with those
    pictures (`askDrafts`) while the page is open.
  - The chip opens `AskHow` over the bar (`shared/ask_how.tsx`): pipeline, pictures, seed (*new each
    time* or *from its seed*), longest side sent, the two ticks, and *N more*, the pipeline's own
    settings and *size back*, with *put it back* for the changed ones.
  - **The prompt** (canvas *the prompt in the bar* 2026-12-16, A; `shared/ask_prompt.tsx`): the switch
    `AskSays` says what the words are. Pointing at *whole prompt*, or reaching it with Tab, shows a
    card over the bar with the prompt the picture was made with and *copy*; it stays while the pointer
    or the focus is on it, and Esc shuts it before the bar. With a change typed it says that the change is
    not in that prompt. Pressing *whole prompt* puts the prompt in the box, with the words
    added and taken out under it (`AskDiff`) and *put it back*; the render is then a variant, sent as it
    stands (`skip_enhancer` always, and no tick for it). Each way keeps its own words. With
    several pictures *whole prompt* is off: each has its own.
  - **Write it with my change** (the same canvas; `shared/ask_written.ts`, `useWritten`): on that card,
    for a pipeline with an enhancer, whatever *skip the prompt enhancer* says. `POST
    /generate/written-prompt` runs only the enhancer on the pictures the edit would send
    ([generate](generate.md)); the card stays open with *the pipeline is writing it…* and *stop*, then
    shows the prompt with *copy* and *write it again* (another seed, so another prompt). The render
    sends exactly that (`written`), and *whole prompt* opens on it once, to change it first. It
    belongs to the words, the pipeline, its pictures and their size: anything of those changed, it is
    not used, and one still being written is stopped, as it is when the bar closes. Rendered, it goes
    with the words.
  - Asking clears the words and keeps the bar. A tile for each picture on its way stands after its
    source (`stages/assets/beside.ts`, `useBeside`), queued or running, and what was made lands there,
    in the *grid* and *by run* layouts, until the page is loaded again; then it is under its band.
    With *kept* or *dropped* shown the results are out of sight, so a toast leads to them.
    That tile is a coming card (TODO canvas 2026-12-19, item 2; `ComingTile`): a card of the others'
    size, its source's picture dimmed under a ring and *waiting* (*held*), or *rendering* with the
    sampler's bar and *step n of m*; its caption says what it is (*again · new seed*, else *from
    <source>*), and its *stop* takes the ask off the line while it waits and stops it while it renders
    (`stopAsk`). Nothing on it can be selected.
  - ComfyUI not answering is said where the chip was, with *connections…*, and *render N* is off; the words keep
    their width.
  - Every bar that takes words has this shape (`AskFrame`'s `words`): also the one at the foot of a picture's page,
    its *sides*, and the editor's *with AI*. One with no words (match size, colours, moves) is a single line.
  - The edit dialog stays for a band's *again, with changes…*, the catalog and the board.
- **Again, new seed** (`stages/assets/use_again.ts`): one more render of one picture, clip or track,
  asked as it was, at once and with no question: **R**, the right-click menu (dice) and, on its
  page, above the details' folds. `POST /generate/again` with a new
  seed ([generate](generate.md)); its tile stands beside the first. The toast says so for 10 s with
  *undo*: off the line while it waits, stopped while it renders; made already, it says that instead.
  Off, with the why, when no pipeline made the row (`whyNotAgain`); a picture gone since is refused
  by the server, in a toast.
- **Again, with other words** (TODO canvas 2026-12-19, 1; `shared/again_words.tsx`): for one row a
  pipeline made with words it recorded (a picture, a clip, a track's caption), the details pane holds
  its prompt in a field (`.again-words`, in place of the prompt under its title): *prompt* with
  *change it to render other words*, the field, then tonal *again, new seed* (the same as **R**) and
  filled *render these words →*, on while the words differ from its own (ctrl+Enter in the field
  does the same). Under them what stays: its pipeline by its title and *same start picture and size*
  (made from a picture) or *same settings and size*. The render is `POST /generate/again` with
  `prompt`; the toast says *… again, with other words*, with *undo* as above. The selection bar's
  *again…* (dice, first of the verbs, one selected row that can be asked again) opens the pane and
  puts the cursor at the end of its words; a row with no words to change is asked again with a new
  seed at once.
- **Render options** (gaps canvas 2026-11-15, 5A; `shared/render_options.tsx`): edit… (either
  way its words are), change view, make moves and a frame set's edit ask for the same knobs the same
  way, in one fold under their own fields: seeds as buttons (1, 2, 4, 8; *seeds each* where a
  maker renders several things), *start from its seed*, *snap to its colours (16)* and *skip the
  prompt enhancer (faster)*, and *background* (`BackdropField`, see [generate](generate.md); canvas
  2026-12-23): the setting's colour until another is chosen for these renders, or *keep its
  background*, which *change a colour…*, *remove…* and *fix hands* start from, as a redraw in the
  frame editor does. A see-through picture is sent laid on the colour. In make moves it shows *the
  picture's own* and cannot be changed: a clip starts from its picture. The same control stands in the
  ask bar's panel (`AskHow`) and the missing directions. A knob a maker lacks is left out (clips are not snapped; a source
  without a seed has no seed tick; only a pipeline with an enhancer has its tick), and make moves
  adds *not wanted, in every move* when its pipeline takes one. Folded (the default; one choice
  for every maker, `render_options.open`), its bar says what is set: *4 seeds · from its seed ·
  snap off · enhancer skipped*. The values stay each maker's own preferences. *Start from its
  seed*, *snap to its colours* and *skip the prompt enhancer* each have a ? (`HelpTip`, design
  canvas 2026-11-16, TA; their tooltips became it) leading to its section of the guide's assets
  page, *Render options*. Edit… (a variant and an edit
  are one dialog), and change view, also carry generate's knobs (variant canvas VA,
  `shared/edit_knobs.tsx`, one hook `useEditKnobs` for both), drawn under the seeds in one grid:
  **longest side sent** (canvas R2, `shared/send_side.tsx`: a `Select` of *as it is*, *768 px*,
  *1024 px*, *1536 px*, each row saying the size it gives the first picture, *1024 px ·
  796×1024* for a 1792×2304 one, read from the picture at its own size; kept per pipeline,
  the preference `send_side`, a side by pipeline ref; 1024 to start with for a pipeline whose loader names a Qwen-Image model and
  *as it is* for any other; sent as `max_side`), **size back** (a `Combo` of generate's
  sizes, empty is *as the source*, or *as sent* with a side: the first picture's own size as it
  is sent, sent as `size: "source"`),
  **seed strategy** (*increment* or *random*, `picture_edit.strategy`, change view's
  `rotate.strategy`; *fixed* would render one
  picture several times) and the pipeline's **optional parameters** (steps, cfg, sampler,
  scheduler, denoise, negative: generate's own fields, `shared/render_params.tsx`, read from the
  workflow with `GET /generate/params` once a pipeline is chosen, shown only when it exposes
  them). Only a changed parameter is sent, as `overrides`. The bar then reads *2 seeds · from its
  seed · sent at 1024 px · 768 × 768 · 20 steps · snap off*: the side sent, the size (or *as the
  source* when nothing is sent smaller), *random seeds* when so, and each changed parameter. A
  hint under them says the side is kept for this pipeline, that a Qwen edit keeps the character
  best with 1024 px or less going in, and that what comes back is the size sent unless size back
  says another. When the picture is sent smaller, the picture under *what goes in* carries an
  on-media chip (`.bd.kind`), *1792×2304 → sent at 796×1024*. A frame set's edit has the longest
  side sent alone (its rows say no sizes: a frame has no address at its own size; no chip);
  make moves has none of them (its canvas decides the size, and `max_side` is ignored with one).
  The server makes the smaller copy only for the upload (`features/make/sent_size.py`, Lanczos,
  aspect kept, never larger, rounded half up as the page rounds), named `-<side>.png` so ComfyUI's
  file of the picture at its own size is never taken for it; the held picture is untouched.
- **Edit…, rewrite its prompt: a variant** (make from canvas 2026-11-15, 2A + 2B; one entry with
  edit since TODO canvas 2026-11-18, E1; `shared/edit_pictures.tsx` in its variant
  mode, `shared/edit_modes.ts`, `shared/variant_prompt.tsx`, `shared/edit_words.tsx`): one picture goes in as the source of
  a pipeline that takes a picture, and the text box is the **prompt**, opened holding the prompt
  that made the picture, to be changed where the variant should differ. It is the edit dialog,
  not a second one: the same pipeline choice, picture rows, presets (added to the end of the
  prompt here; they replace an edit's instruction), seeds, generate's knobs, *start from its
  seed*, *snap to its colours* and *skip the prompt enhancer*. Under the box: *back to its prompt* (the prompt as it was read) and
  *draft with the writer* (`POST /prompts/variant`: the writer varies the picture's own prompt,
  or the box's words when it has none; nothing is kept; `variant.original` is what it is told).
  The foot has *open in generate →* (see below), *cancel* and **render N variants**: an `edit`
  render with `variant: true`, so the results are `<label> · variant`, tagged `variant`, linked
  to the picture as an edit's are (the history's *render* link, role *source image*), and their
  prompt is the whole prompt sent. Launched, it closes and the jobs page follows it (*see the
  variants…*), as every make dialog. It is one session with the picture's edit,
  `edit:<the picture's key>`; what was asked keeps `variant: true` (`asked.variant`), from which
  the jobs page's row says *a variant of …* and *see the variants…*, and its results are searched by
  `tag:variant`. A session kept before E1, `variant:<the picture's key>`, is still drawn,
  followed and opened again (by its kind) in this way.
  - **The picture's own prompt** (`GET /generate/own-prompt?render=` or `?library=`,
    `features/make/variant_service.py`): a render's `prompt`. The result of an edit with a
    pipeline holds only its instruction as `prompt`, so every new one also keeps the prompt that
    made the picture it was edited from, as `edit.prompt` (an edit of an edit passes it on), and
    answers that (`origin: source`; the hint says *the prompt of the picture it was edited from
    is filled in*). A result from before that is walked back through `edit.image` while those
    renders are still held. A variant's prompt is its own. A kept picture is looked up as its
    render when it is one of the open game's, else by the library entry's `prompt`. A picture
    with none (brought in from disk, a frame's edit) opens on an empty box whose hint says so.
  - **open in generate →** (`app/variant_generate.ts`): the picture and the prompt as it stands
    become a new row of generate's prompts (`variant · <name>`, the picture as the row's
    `source`), in the active tab when its pipeline is an image pipeline that takes a picture,
    else in an open tab that is, else in a new tab on the first such pipeline; a game with no
    such pipeline is told so. A kept picture is copied into the project's references first
    (`POST /generate/sources/keep`) and is the row's `ref:` source. The prompts step opens with
    the row marked new and a toast, *a variant is row NN: its picture as the source, its prompt
    as the words. Change them, then render.*, whose **render it** renders that row. Nothing was
    put on the line from the dialog, so its session is let go.
  - **more like this** (TODO canvas 2026-12-19, 11: the viewer's tab, a prompt group's button, and
    *more like this…* on the asset menu beside *again, new seed*, every row with an icon) hands the
    words to the prompts step of the pipeline that made the asset (`params.workflow`;
    `app/variant_generate.ts`, `sendMoreLike`): the active tab when it is on that pipeline, else an
    open tab on it, else a new tab on it (`POST /generate/tabs`, `blank` with its `pipeline`). A
    pipeline no longer in the game lands in a tab of the same kind (image, video, audio; the active
    one first), else the active tab, and the toast says so. The words go (a track's lyrics too), and the tab takes the asset's settings, never its seed
    (TODO 2026-12-21; before, only the words went): `POST /generate/tabs/{id}/settings` writes the
    tab's recipe from the asset's `made_with` (`features/make/more_like.py`: size, changed knobs,
    node map, snap, pictures by node), an open tab's own giving way, and the toast says *with its
    settings*. An asset from before `made_with` was kept, or whose pipeline is gone, leaves the
    tab's. The row's source is the picture itself when the landing pipeline takes one (`canEdit`),
    and for a clip the picture it started from, while the project holds it and the pipeline needs
    exactly one; with several (a first and a last frame) they fill generate's slots instead.
    Several assets: each row its own picture, the settings the first one's. With several
    selected, the menu's *more like these N…* adds one row each, one tab per pipeline: the active
    tab's group is shown, the others are written into their tabs first (a new tab with
    `prompts`, an open one by `PUT /generate/tabs/active` and `POST /prompts/edit`), and a toast
    counts them. An asset without recorded words is left out, saying why. The viewer's tab says
    where the row goes: *goes to* with the pipeline and the tab (`goesTo`).
- **Hand-offs**:
  - *Build sprites* (`shared/handoff.tsx`): copies chosen renders into a frame set (name, order
    given / prompt / seed, new / add / replace) and opens the build half on it. *Check they match*
    asks the describe pipeline whether they show one character and lets an odd one be left out. A
    clip is decoded into frames instead (`framesource.tsx`).
  - *Add to the catalog…* (`shared/make_dialog.tsx`, catalog canvas 2026-10-28, C4; also a look
    group's button): settings' shell, the kinds in a side list on the left (a search, then
    *character*, *asset* with each asset type, *background* with each layer type), the kind's form
    beside it. It is a chooser (880, one height: `chooser`) and stays that size whichever kind is picked; while the
    catalog is read only *character* is offered, and under *asset* a loading line (*loading the
    kinds…*) and grey rows stand where the kinds arrive (TODO canvas 2026-12-19, 6). A character
    takes a role and every picture (one the portrait, the rest its references, *check they match*
    for renders); an asset or a background takes width, height and
    priority and one picture, its source (the others are left out); a background an area, one there
    is or a new one by name, and whether it tiles. *Describe from the portrait* fills the look (the
    notes) and names a kind on a last line: the list marks it with a blue dot and moves to it until
    a kind is picked by hand. The renders are kept in assets first (one already there is
    reused); the catalog then opens on what was made (a character's form, an asset's or a
    background's drawer). See [catalog](catalog.md).
  - **Edit…** (`shared/edit_pictures.tsx`, `EditPicturesDialog`; canvas G2, once *edit with a
    pipeline…*; a `tool` dialog, 1120), from the make list, for pictures (with a clip or a track among them it is disabled, saying so): a
    held render as it is, a kept or a board picture copied into the project's references first
    (`POST /generate/sources/keep`); one `edit` render (`images`) through an image
    pipeline that takes a picture (pref `frame_edit.workflow`, shared with a frame set's edit).
    **Pictures** (variant canvas VA, `shared/edit_slots.tsx`): a row per Load Image of the
    pipeline, *<title> · <node>*. The one it works on (comfy-batch's role `edit`) says *← the
    render · edited*; one with no role says *← the render*. A **reference** (role `reference`) has
    a `Segmented`: **nothing** (the default; *a reference; left empty, it is taken out*: the node
    and its wires leave the graph, as generate does with an unfilled reference), **the render**
    (the picture again) or **another picture…**, which opens generate's source picker
    (`ImagePicker`: a render, or a picture from assets or disk kept first, a `ref:`); chosen, its
    thumb and name stand in the row and choose again. A new pipeline starts with nothing chosen.
    **What you write** (TODO canvas 2026-11-18, E1; `shared/edit_words.tsx`, `EditWords`): a
    `Segmented` over the text box, **say what to change** | **rewrite its prompt**, with a hint
    beside it (*an instruction to the edit pipeline: what to change, the rest stays*; *the prompt
    that made it is filled in; change what should differ*). Saying what to change is the edit
    below; rewriting its prompt is the variant above (its prompt filled in, *back to its prompt*,
    *draft with the writer*, *open in generate →*, `variant: true`, `· variant`). The title, the
    hint in the foot and its button follow the way (*edit N renders with a pipeline* / *a variant
    of …*; *render N edits* / *render N variants*). Each way keeps its own text, so switching back
    finds it as it was left, and so does opening the same pictures again after closing the dialog
    (`editDrafts`; asked for, it is forgotten); the picture's prompt is read as the
    dialog opens on one picture, whichever way it shows. The last way chosen is the person's
    (`picture_edit.words`, a global pref, *say* until one is chosen, or *prompt* for one whose
    `viewer.make_last` was still *a variant…*). With more than one picture *rewrite its prompt*
    is disabled, its title saying why (*takes one picture: each picture has its own prompt*), and
    the words say what to change. *Again, with changes…* and an edit that failed open the way
    they were asked, whatever was chosen last.
    The dialog always sends `slots` (`{node: "picture" | "none" | <id>}`); a body without it (a
    frame set's edit, the catalog's directions) still gives every node the picture. Each result
    is linked to every picture it was given, each by its node's title. The
    instruction in a text area with the shared preset chips (`EDIT_PRESETS`), and in its render options 1, 2, 4 or 8 seeds per
    picture (`picture_edit.seeds`), *start from its seed* for one picture with a seed
    (`picture_edit.same_seed`; off with the reason past `SEED_LIMIT`), snap to its colours (16, from
    the first picture, `picture_edit.snap`) and *skip the prompt enhancer* as change view has. Each result
    is held as `<its render's name> · edited` (its own label, else its prompt's label in the open
    tab's batch, else `edited`), tagged `edited`, and linked in the history to the render it was
    made from (a library picture's: see [item history](#item-history-lineage)). *render N edits* closes the dialog (see [shell](shell.md), *a dialog that renders*) and
    it has no results step (gaps canvas 2026-11-15, 6B): *see the edits…* (*see the variants…*)
    leads to assets, *to review*, searched by the tag, where the results wait as they land.
    Nothing is picked: a render is never changed. An edit that failed opens on its words
    again, with why (*the edit failed: …*).
  - **The band over an edit's results** (`SourceHead` in `stages/assets/assets_groups.tsx`; by
    run only). One edit's or one variant's results are a group of their own, by the words asked
    (`groupByRun`: each of its renders is a run of its own on the line, so the run cannot group
    them; a row carries its render's `edit`). Its head names what they were made from, *variants
    of <picture>* or *edits of <picture>: “<instruction>”* (*N pictures* for more than one), with
    the picture's thumbnail in front, and has **again, with changes…** (the same dialog on the
    same picture with the words it was asked with and the same way, `openAgain`; disabled while
    its renders are still on the line, the picture's one session's or an old variant session's), **drop the rest** (drops what still waits of the group, shown once
    something of it is kept or dropped) and the group's *keep these N*. A picture copied in from
    the library (`ref:`) has no thumbnail here, and *again* does not offer its own seed.
  - *Change view…* (`shared/rotate_dialog.tsx`, *rotate* in the code, prefs and tags; rotate character
    canvas 2026-10-27, 2A), from a run's viewer, the catalog or a board (here the page's *sides*). Its ask (change view canvas 2026-11-17,
    C2a, `shared/rotate_ask.tsx`, `shared/rotate_sides.tsx`) is a `tool` dialog that is `wide`: on
    the left, about 440px, *what goes in*, the picture large and square (its full image, contained
    on the raised panel) with *this picture faces* under it (front unless changed); on the right the
    pipeline, then the **direction pad** (`DirectionPad`, `shared/direction_pad.tsx`): the eight
    sides (`shared/views.ts`) as a 3×3 grid of buttons, each an arrow pointing its way and the
    side's name, round a small thumb of the picture that is not a button. The side the picture
    faces is dashed and disabled, *front (this)*; a chosen side is on (a chip's on look); the arrow
    keys move across the pad, Space or Enter chooses; its caption counts them, *sides to render ·
    N chosen*. Beside it, a row per chosen side, clockwise from the back: its arrow and name, a
    field for its own words (placeholder *the back view of the same character*) and an × that
    leaves it out. Each side chosen is an `edit` render of the picture (`images: [id]`) through an
    image pipeline that takes one (pref `rotate.workflow`); its instruction is its row's words as
    written, or, left empty, the side's own ("the same character seen from behind, same pose, same
    outfit, colours and proportions"; with the game's view set, its camera
    follows the side, "seen from behind, in an isometric view, the camera above at a 30 degree
    angle", `shared/game_view.ts` `cameraOf`). *+ another direction…* adds one more row whose
    name is typed (*e.g. seen from above, looking down*), sent as the view in the same words unless
    its own words are written; its × takes it away again. Seeds each 1 / 2 / 4 / 8
    (`rotate.seeds`); *start from its seed* (`rotate.same_seed`, on; shown when the
    picture has a seed, the others following it, off with the reason under it when seed + seeds
    would pass 2³², `SEED_LIMIT`, the range comfy-batch draws random seeds from), since the
    seed it was made with is the likeliest to keep it; *skip the prompt enhancer* (`rotate.skip_enhancer`,
    on; shown for a pipeline whose `enhancer` is true), which sends `skip_enhancer` so the
    instruction goes to the model as written, past the LLM that rewrites it before every picture
    (the slow part of a Qwen-Image 2.1 edit); snap to the picture's 16 colours (`rotate.snap`);
    and a variant's knobs, the size, the seed strategy (`rotate.strategy`) and the pipeline's
    parameters, sent as the variant sends them (`size`, `seed_strategy`, `overrides`). The form
    is in a variant's order: the pipeline first (each option says how many pictures it takes,
    `editPipelineChoices`), then the pad and its rows, then the render options; each field is
    captioned by its own `label`. The views are held as
    `<name> · <side>`, tagged `rotate` and the side. Then one view per side is picked (rotate pick
    canvas 2026-10-30, B + H): a column per side, the picture first, each side's renders under the
    one picked (ringed); a side with one render is picked as it lands, and a tile whose thumbnail
    fails is asked again a few times (`ImageTile`'s compact `RetryImg`). The renders are
    **result tiles** (`EditTiles`, `shared/edit_tiles.tsx`; todo canvas 2026-11-15, 3A), the same
    in make moves, the missing directions and a frame set's edit: the tick in a tile's corner
    picks it (`PickTick`, one per column; the picked tile keeps its `--accent-info` ring), a
    click on the tile or its enlarge button opens it in the viewer (`RenderLightbox`), Space
    picks and Enter enlarges, and a column with two or more renders has *compare N…* in its
    head (`RunCompare`: the compare view on up to four of them, which only shows there). A
    tile that holds a clip plays it in place while pointed at or focused, looping and muted (aloud
    only as settings › playback allows, *One volume* above),
    with a line at its foot and a readout (`1.2 / 3.0 s`); the `<video>` exists only while it
    plays, and under reduced motion a play mark plays it on a click instead
    (`shared/clip_hover.tsx`, which the assets' own clip tiles and the render lists use too,
    through `ImageTile`'s `playSrc`). A tile's caption is its seed and, for a clip, its length
    (`seed 362603485 · 3.0 s`, the length from `GET /generate/clip/{id}`), *image N* only when
    it has neither. *keep N in assets*
    keeps the picks (`POST /library/keep`, apart from what is marked kept; one there already is
    reused) and closes.
    *keep and make clips…* keeps them too, then a column per side with *how it moves* (*draft with
    the writer*, `POST /prompts/motion`) and one clip pipeline over the columns (video, takes a picture, pref
    `rotate.clip_workflow`); the picture itself has *a clip too* (on). *make N clips* is one `edit`
    render per side (`images: [view]`, one seed), labelled `<name> · <side> · clip`; each clip is built
    into its own frame set by hand. The views never make one frame set: each side is animated on its
    own. *render N directions* and *make N clips* close the dialog, which the jobs page's row
    (*pick the views…*, *see the clips…*), the toasts and the picture's own entry open again where
    it had got, across a reload too (see [shell](shell.md), *a dialog that renders*).
  - *Make moves…* (opened from a run's viewer, the catalog, a board or a frame set; here it is the page's
    *moves*; `stages/build/moves.tsx`, what its steps read `use_moves.ts`, with `moves_seam.ts`; moves canvas 2026-11-02, M1, M3,
    M4): one picture, a clip per move, in a `tool` dialog that is `wide` (one height, the body
    scrolling). The asking is two steps (TODO canvas 2026-11-16, P2 + W1),
    said by the header's step line, and every open starts on the first; the pick's *← moves*
    comes back to the second.
    **1 / 2 · the picture** (`moves_picture.tsx`, `moves_canvas.ts`, `moves_canvas_view.tsx`): on
    the left the clip's canvas, scaled to fit, filled as chosen, with the picture (read whole from
    `/generate/image/<id>` or `/library/image/<id>`) at its own size inside it, never scaled
    against the canvas, placed by the anchor, its own frame dashed; under it a mono line, *the clip
    1152 × 1060 · the character 768 × 768, as drawn · feet on the bottom edge*. On the right
    (400 px) *the clip's canvas*, with a ? (`HelpTip`, to the guide's *The clip's canvas*): a Segmented of *as the picture* (the clip is the picture, nothing
    sent round it: what make moves always did, and the default), *square* (its longer side both
    ways), *16:9* (the smallest 16:9 it fits in: the height at least the picture's and the width's
    9/16, the width that height's 16/9, at least the picture's) and *own*; width and height
    (`NumberField`, px), filled from the preset and typed under *own* (which starts from the size
    shown), never under the picture's side nor over 4096 (the field says so and fits it when
    left); *where the character sits*, an `AnchorGrid` of all nine cells (bottom middle by
    default: feet on the bottom edge), and *fill*: *its corner colour* (the picture's
    top-left pixel; the default), white, or transparent (kept as alpha; its title says most clip pipelines see it as
    black). Anchor and fill show only when a canvas is chosen. Under them what every move shares
    (below). The foot: *next: what each move does*, *cancel*, *next: the moves…*.
    **2 / 2 · the moves** (`moves_ask.tsx`): the moves form full width, led by the first step in
    one line: the canvas small, *every move starts from <name>*, and a hint, *clip 200 × 100 · in
    the bottom left corner · its corner colour · faces right · the character not said · 4 sprite
    rules*, with *← change* back to the first step. The foot adds *at W × H* (the canvas) to its
    count, and *← the picture* before *cancel*.
    The moves are the catalog's anim types, each a row: a tick
    (the first five, or from the catalog the ones the character owes), *loops* or *once*, a length
    (2, 4 or 6 s, only when the pipeline has a duration or frames-and-fps knob; sent as the edit
    body's `overrides`) and *how it moves*, prefilled from the way the picture faces (*this picture
    faces* right, left, front, back) and the anim type's name; it stays the short plain move.
    Four ticks add to every move (the camera does not move, in place, whole body in frame, plain
    background, said as the first frame's colour).
    **What is sent** (make from canvas 2026-11-15, 3A; `moves_row.tsx`, `SentText`): a row's
    chevron unfolds it to *what is sent · <move>*, the whole text its clip is asked with in one
    field, put together from the parts: the character's words as a sentence of their own (when any
    are said), then `the character <how it moves>`, then the ticks' words, each after a comma
    (`sentOf` in `moves_model.ts`; the pieces are the `move.*` model prompts). A change makes it
    *yours* for that move (`sent` on the row; the parts no longer rewrite it) until *back to the
    parts*. **Written for MiniMax H3** (TODO canvas 2026-11-16, MA; `moves_h3.ts`): a row is sent
    in those plain words, its caption saying *the plain words, not written for H3 yet* with *write
    for H3* in its foot, or as the writer's H3 document. The head's *write all for H3* asks
    `POST /prompts/motion` for every ticked move at once: `still` is the character's words (the
    field below; empty, the picture's own prompt read as *from its prompt* does, else the
    catalog's description, else the picture's name) with the way it faces (`rotate.still` and
    `view.*`), `note` is `the character <how it moves>`, and `keeps` the ticks left on, in the
    `move.keep.*` words, which the writer states inside H3's own structure (`motion.keeps`). The
    answer, prompt-forge's `h3` document (integrated_multimodal_description, overall_soundscape,
    non_diegetic_music), is the row's `h3` and what is sent, as it is: no character's sentence or
    ticks are put round it. The row unfolds to it, mono, captioned *written for MiniMax H3*;
    changed, it is *yours* (`h3Own`); *write again* asks once more, *back to the plain words* drops
    it. Each row's button says *writing…* while it is asked, the head's while any is; a failure is
    said in the banner, once, and while a row is written or being written the model's state is
    said above the rows (`ModelNotice`). The writer is offered when the clip pipeline's kind
    writes for H3 (`media.json`: a video pipeline's target model is `h3`, which every clip
    pipeline is today); otherwise its buttons are not shown and a written row keeps its text.
    The way the picture faces and the ticks do not rewrite a written row: *write again* does.
    *show what is sent for each* unfolds every ticked move,
    *fold what is sent* folds them. A text over 4000 characters (the edit body's limit) is said
    in the foot and holds the render. Under it, *not wanted*: what this move's clip should not
    show, sent as the pipeline's negative prompt, an `overrides` entry on the node and widget
    `GET /generate/params` names `negative` (as generate's optional parameters send it), merged
    with the length's; a move's own words come first, then *not wanted, in every move*. Left
    empty, nothing is sent and the pipeline's own negative stays (it is the fields' placeholder).
    A pipeline whose graph has no negative input (MiniMax H3) shows neither field.
    **The words every move shares** (3B; `moves_shared.tsx`, `moves_said.ts`), on the first step
    under the clip's canvas, after *this picture faces*: *the character, said in every move*, a text with three
    choices under it. *from its prompt* reads the picture's own prompt (`GET /lineage.json` and
    the held renders: an edit's result is walked back to the picture it was made from, a kept
    picture to its render; empty for a picture with none, which the field says), *from the
    catalog* the description of the character the dialog was opened for, or of the one whose
    portrait the picture is (disabled without one), *none* says nothing, which is the default:
    an untouched dialog sends what it always sent. Whatever is chosen can be changed; changed, it
    is the person's own text. *keep these as the game's moves setup* writes the pref
    `moves.setup` (`{from, text?, keeps, unwanted, canvas}`): where the words come from, the ticks,
    what is not wanted in every move and the clip's canvas (`{preset, own: {w, h}, anchor, fill}`;
    a setup kept before it reads as *as the picture*). Words read from a prompt or the catalog are one
    character's, so only `from` is kept and the next character's dialog reads its own; words
    written by hand (`from: "own"`) are kept as `text`. A new dialog starts from the setup; one
    already begun is not changed by it. One clip pipeline (video, takes a picture,
    pref `moves.workflow`), seeds each (1, 2, 4, 8, `moves.seeds`), *start from its seed*
    (`moves.same_seed`). Each move is one `edit` render (`images: [picture]`; a library picture is
    copied to the project's sources first), labelled `<name> · <move> · clip` and tagged `moves`,
    the move and the character. With a canvas the body carries `canvas: {w, h, anchor, fill}`:
    the server places the picture on it (`features/make/clip_canvas.py`; over white or the corner
    colour a picture with alpha is laid over the fill, on transparent its pixels stay as they
    are), keeps the copy as a reference of the project and sends that in the picture's place; the
    render is asked at the canvas's size, and a pipeline that sizes its clip by an aspect ratio
    (H3's ResolutionSelector) for the ratio nearest the canvas's (from ComfyUI's node info; offline
    only its saved ratio is known). The results still name the picture as what they were made
    from. A canvas under the picture (`render.canvas_smaller`), with `size`
    (`render.canvas_with_size`) or with `set` (`render.canvas_pictures_only`) is refused. Then a column per move (as change view's pick, the same result
    tiles: a clip plays where it is pointed at, its tick picks it, a click enlarges it, the
    head compares them), the clips two to a row and as wide as the column, so they grow with
    the dialog (`.moves-picking`); the move with one
    clip is picked as it lands; a looping move's pick shows its *seam*, how far its last frame is
    from its first (measured on 32 px copies of the two frames in the page, `.seam.warn` past 10 %),
    and past that *find the loop in it* ends the move where a later frame comes closest to the
    first (*use the whole clip* undoes it). *keep N in assets* keeps the picks; *keep and build the
    sheet…* runs each picked clip through the clip lane's steps (`lane.ts` knobs: extract at most 48
    frames of its range as a new frame set `<name>-<move>`, pick, remove the background, check the
    heights) and packs the moves that went through onto one sheet, the first set's, the others
    joined (`own_animation` and `sets`). A move that needs a person, or whose set is not the one
    open any more, stops (*needs you*, with *open
    <set> →*) and the others go on. The build is the page's own work, so it is a row of the jobs
    page while it goes (*build the sheet · <name>*, counted in moves, under *here, on this page*;
    [shell](shell.md)): *open* opens the dialog again and *stop* is heard between two moves (the
    frame sets made so far stay, the sheet is not packed, and the dialog says *stopped before
    <move>*). Then *into the catalog*: each move whose name is an anim type is
    assigned to a character (`POST /catalog/animations/assign`, the library's newest sheet of that
    set, the direction the picture faces, or the one slot of a one-direction character; a taken
    slot turns the button to *replace and assign*). *open the sheet →* opens pack.
  - *Export* (`shared/exportdialog.tsx`, approved D10 as A): a menu on the selection bar, not a dialog, its
    rows each with an icon and one line. *download a zip* downloads at once (`assets.zip`, the images and
    a `manifest.json`). *copy to a folder…* opens the system's folder window in the desktop window
    (`lib/shell_pick.ts`) and copies into the folder picked; cancelled, nothing happens. In a browser it is
    a small `rows` dialog where the folder is typed (`FolderDialog`: one wide *folder* row, its hint *made
    if missing; nothing there is overwritten*). *contact sheet…* is the one way that asks
    (`ContactSheetDialog`, *contact sheet of N images*, a `rows` dialog of `FormRows`): *columns* (1 to 12),
    *tile* (64 to 1024 px; a number out of range says *from 1 to 12* or *from 64 to 1024 px* under its row),
    *under each* (prompt + seed, seed only, nothing), the foot *one PNG, downloaded* and *download the
    sheet*; its knobs are remembered. *layout* (2026-12-26, canvas WmxaWTcH, A) is *a grid*, or *one
    scale*: cut-out figures on a line, for who is taller. Its rows are *measured against* (a select of
    the pictures; that one stands first, and its height is the dashed line), *its height* (64 to 1024
    px), *in a row* (1 to 12) and *the pictures*, a table (`FigureTable`) with each one's *top of the
    head*, *soles* and *how tall* (5 to 2000 %). The rows are found by `POST /library/figures` as the
    layout is chosen, by the sheet's own measure (*measuring the figures…*, or *could not measure the
    pictures* with *try again*); *how tall* starts at the figure's drawn height beside the first and
    follows what is typed. Only what was typed is sent, a field emptied is found again, and no height
    is remembered. A picture with its background still, an empty one, one gone from disk or a number
    that cannot be is named under the table before anything is asked, and *download the sheet* waits.
    The sheet is `POST /library/export-contact`: any kept picture, whatever it came from, in the order
    chosen. Its refusals are `export.sheet_uncut`, `sheet_empty`, `sheet_height`, `sheet_against` (the
    one measured against is not among them) and `sheet_too_large` (over 16384 px a side or 100
    million pixels). `POST /generate/export-contact` draws the same for renders by their names, for
    whoever calls the API. Building a frame set is no longer one of export's ways.
- Keeping is saving: `POST /assets/state` (`kept`) writes the render to the library and records
  `kept` in the activity at once, followed (`X-Progress-Id`) when there are many. There is no
  *save kept* any more.
- **Could not read**: when the counts cannot be read as the place opens, it is a `CouldNotLoad`
  (*the assets could not be read*, the reason, *try again*); a failed read once they are shown
  is a toast (desktop look canvas 2026-12-04, A4), and the pictures shown stay. A search that
  could not be read at all says the same in place of the tiles, never *Nothing here fits.*

## Match size

TODO canvas 2026-11-18-b, S1 + S2 + S4. A picture whose character got bigger (a video that zoomed
in) is scaled so its character's silhouette is as tall as a reference's, on the canvas it had: the
box's anchor line (feet, centre or top) stays on its row and the box's centre on its column; room
that opens is see-through, what passes the edge is cut (`sprite_workbench.size.match_height`).

- **The dialog** (`shared/match_size.tsx`, `MatchSizeDialog`): a tool (`Dialog size="tool"`,
  `TwoPane`; approved 2026-12-19, D21), the tool's one height as every tool. The title
  names the picture (*match <label> to another picture*). The left is what you look at, the right
  a 320 column of what is decided, in order: *match to*, a switch of *a picture* or *the standing
  height* (S4); *place* (an `AnchorGrid` of three cells: top, centre, feet, with *feet kept*,
  *centre kept* or *top kept* beside it); *resample* (nearest, smooth); the facts (this one,
  reference or target, scale, canvas); the rule in one line. A match that fails is said under
  them (`DialogError`). The foot (`DialogFoot`) says what happens as the picture is saved.
- **The reference** is a slot on the left, beside this picture: until it is filled it holds *choose
  from assets…* (any other still, a picker, one click) and, for a picture of no catalog
  character, why it is chosen by hand; filled, the reference with its line, its height and
  *choose another…*. A picture of a catalog character fills it with the first of that
  character's pictures (`character:<id> kind:still`, the ones being matched left out), and those
  stand in a strip under the stage. The standing height is the character's own, else its base's,
  drawn beside this picture; a picture of no character, or a character with none, says so there.
- **One picture** (the edit page of one picture, S1): *match size to another picture*, this
  picture and the reference on the stage, each with its character's box and the line at its
  top; this one's caption says the height it becomes. *match size* (off until there is a
  reference) hands the choice back; it is laid on as the picture is kept (`edit/keep`'s `match`,
  before the crop; see [edit](edit.md)).
- **Two** (the selection bar's *more* or the menu, with exactly two pictures selected;
  `shared/match_bar.tsx`, `MatchBar`): said in the bar. The first one picked is the measure, the
  other is made as tall, as a new asset: *make it N px*. One chip says what holds still (feet,
  centre, top); *other ways…* opens the dialog below.
- **Several** (the selection bar's *more*, S2): *match size to one picture*, the reference's slot
  over a table of the pictures on the left (measured, → the target, the scale or *kept*; the
  table scrolls on its own), *keep as* new assets or in their place in the column,
  and *match N pictures · new assets*. Anything but a picture is left out, saying so. A picture
  already at the height is left as it is; one with nothing to measure refuses the lot
  (`size.no_character` or `picture.figure_not_found`, naming it), before anything is kept.
- **Measuring** (`POST /assets/picture/measure`): each picture's character box
  (`sprite_workbench.size.measure`: its cut, else what a cut would keep, on a magenta or green
  painted to be keyed with room for the corners a model shades, tolerance 48, on any other ground
  the default 12; that colour is read along the top alone when a figure drawn to the waist fills the
  lower edge; on a copy at most 1024 px a side, answered in the picture's pixels), and the catalog character the first is of
  (`AssetsService.character_of`, as `character:` finds it), with its standing height.
  A picture not cut yet whose box comes out as the whole canvas is one whose background was not
  found: it has no height, and its `error` (`picture.figure_not_found`) says to cut the background
  out first, in the dialog and in the bar, before anything is scaled by the canvas.
- **Keeping** (`POST /assets/picture/match`): as the quick turn keeps, a new asset *<label> ·
  edited* or in the picture's place; the item history says *matched to N px tall (×s)*.

## Import from disk (`stages/assets/use_import.ts`; import canvas 2026-11-15)
Pictures (png, jpg, jpeg, webp, gif; 64 MB each) and sounds (wav, ogg, mp3, flac; 20 MB each) the
person already has come in as kept assets of the open game: there is nothing to review in a file
they chose. No clips.
- **Three ways in, one path**: *import…* in the head (the file chooser, offering the suffixes of
  the kinds switched on), a **drop** of files anywhere on the place, and a **paste** (a copied
  picture, files copied in the file manager) while no field, dialog or settings has it. The palette
  has *import into assets*, which opens the place and the chooser.
- **The veil** (`DropVeil`, `usePlaceDrop`): while files are dragged over the place it is dimmed and
  the picker's drop box says *drop to import into assets*, with how many files, what is taken and
  the game they are kept in. A drag over a dialog open on the place is the dialog's.
- **Straight in** (the default): the files are read, sent, kept, and said in a toast (*3 imported
  and kept · 1 was already here*); the refused are named in a warning toast, three by name and then
  *and N more*. The place then shows *kept*, where they are, newest first. While the files go,
  the jobs page has a row for them (*import into assets*, counted in files, under *here, on this
  page*; [shell](shell.md)). The files go twenty to a request (a turn), fewer when
  they come to more than 128 MB (`turnsOf`). A turn that fails
  ends the import there (`sendTurns`): what the turns before it brought in is said and shown
  as ever, and a warning toast says *the import failed with N files left:* and why. An import
  of more than one turn has *stop* on its row: it ends after the turn being sent, and says
  *the import was stopped with N files left*.
- **The list first** (settings › assets › import, *list the files first*): the same three ways open
  a dialog (`ImportDialog`: `FileRows` of each file's picture, name, size, and *new*, *already in
  assets* or why it is left out; *tags for all of them*; *N of M will be imported and kept*).
  It is a form of rows (`rows`, 680; *files* a wide row, *tags* a row), *N of M…* in the foot.
  Nothing is taken until *import N*; the check is the server's own (`POST /assets/import/check`).
- **What import takes** (settings › assets › import, *import takes*: pictures, sounds; at least one
  stays on): a kind switched off is not offered by the chooser and is refused by name.
- **What a file becomes**: a file whose content the game already holds is not copied again (*was
  already here*; the entry it has is kept if it waited). A new one is copied into the assets folder
  (`<game>/<name>-<hash>.<suffix>`), labelled by its file name, kept, and marked `imported`. The
  viewer's file facts say *from disk · imported <date>* in place of *saved*. One activity event per
  request (`imported`: *imported 3 files · kept*).
- **What a file is** the server reads from its bytes (`uploads.MEDIA`, a `workbench_files`
  registry; [ADR 0002](../../adr/0002-uploads-checked-by-workbench-files.md)), not from its
  name. A jpeg called `fox.png` comes in as a jpeg, stored as `.jpg` and labelled *fox*. A
  picture is one Pillow opens; a sound is one the waveform's reader (`thumbs.reads_as_sound`,
  PyAV, the reader behind `/library/peaks`) reads, so a sound that comes in is one whose tile
  can draw. An mp3 with no ID3 tag, which no magic number marks, is taken by its `.mp3` name
  and that reader. The page still goes by the name before it reads a file (it offers and
  sends only the suffixes of the kinds switched on).
- **Refusals** are per file, and the others still come in: not a picture or a sound
  (`assets.import_not_media`), a picture's suffix on something that is not one
  (`assets.import_not_picture`), a sound's suffix on something that is not one, or a sound
  file the reader cannot read (`assets.import_not_sound`), a kind switched off
  (`assets.import_pictures_off`, `assets.import_sounds_off`; a sound called `.png` is still a
  sound), unreadable or empty (`library.upload_unreadable`), too large
  (`library.upload_too_large`). The page says the first, the switched-off and the too-large ones
  itself, before reading the file; the server decides all of them again.
- More than 20 files go in turns of 20 (the route's limit), one after another.

## Tags (`shared/tag_editor.tsx` `TagEditor`, `TagSuggestions`; tags canvas 2026-10-31, board 9)
- The viewer's tag box offers the open game's tags (`shared/tag_vocab.ts`, `GET /tags.json`, read once
  and shared by every tag box: the catalog's forms, a saved prompt's row) under *this game's tags*,
  then the ones the place knows of. A tag typed as an old spelling (kept by a rename or a merge in
  the game place's [tags tab](game.md)) says *foxgirl is written fox-girl in this game* and is
  added as the kept tag; the server maps it the same way on every save, whatever wrote it
  (`TagRepository.resolve`, the one place a tag is cleaned and read through the old spellings).
- **suggest tags** (`btn tonal small`, sparkles; a picture in the assets and generate viewers,
  `Lightbox suggestOf`): `POST /tags/suggest` (`{library_id}` or `{render_id}`) asks the describe
  pipeline, in its turn on the render line, for short tags with the game's tags in the question,
  used where they fit
  (`features/gallery/tag_suggest.py`). Its words are sorted by spelling first (`catalog/tag_words.py`
  `sort_words`: a tag as written, an old spelling, a look-alike); the words left go to the
  writer's model when one is set up, which only names the game's tag a word means (`kimono` is
  `robe`) and never makes one up; without it (no model, no key, the host down) the spelling alone
  sorts them (`sorted_by`). The answer comes as rows under the box: *suggested from this game's
  tags* (`+ tag` chips), *said as kimono, goblet: kept as robe, wine*, *new to this game* (as tags
  are written: lower case, words joined by hyphens), and *add the N from the list* adds the
  game's ones at once. Nothing is added without a click. It is not logged as a change
  (`NOT_CHANGES`); the ComfyUI and model calls are.

## What is kept
A sheet's or an animation's tile menu has *assign to catalog…*, which puts it on a character's anim
type (`AssignDialog`, [catalog](catalog.md)). *Add to the catalog* links kept entries as they are
(`library_ids`, `fromLibrary`, no *check they match*, which reads renders) and renders here through
`fromRenders`; *change view* copies a kept picture into the project's sources first (its clip, when
asked, starts from that copy). *copy from another game…* (`shared/copy_from_game.tsx`) shows another
game's kept items to tick and copy here (`POST /library/copy`, `SaveFlow.copied_entries`). Each comes
as an entry of its own, with a new id, the label, prompt, star and tags, how it was made, and a copy
of its file: in this game's references, and in the assets folder when one is set, as an import is; a
sheet's or an animation's manifest goes beside it. So an edit, a pack or a remove in one game never
reaches the other. A picture this game keeps already is skipped and nothing of it changes: it is
known by its bytes (and its kind), since the copy's path is another than what it was copied from; one
edited in place in either game since is another picture and comes as a new one, and one dropped here
comes back. One copied before copying brought the file still shows the other game's own: copied
again, that entry gets a file of this game's (`_point_at_copy`) and is counted as copied, all else
of it as it was. One whose file is gone is left out. The toast says how many were copied and how many were
already here, a warning how many had lost their file. It is
a picker in two panes (the one set's D16, approved 2026-12-19; `TwoPane`, 880 for prompts, 1120 for pictures): the game it copies from on its own line (*1 of 2 other games*), then the search, how many there are and *tick all* (S M L for pictures), then a ticked list of prompts or the pickers' grid; the right column shows the one pointed at in full and what is chosen so far (a picture clicked there is left out). With no other game the button is off and says *no other game yet* (`CopyFromGameButton`).
Removing asks with the shared `RemoveDialog`: a render held here is deleted with its file, a kept
item is forgotten (its file stays). Copies made before copying brought the file still list the other
game's own, so a render's file that another listed game's library has a row for, in any state, stays
on the disk (`shown_elsewhere`, for `assets/remove` and `generate/delete` alike), and the dialog says
how many do. The other catalogs are only read, never made, upgraded or written; every file counts as
listed when one cannot be read, and a game whose folder is not there is not asked.

The server searches, sorts, pages and counts (`catalog/library_query.py` reads the search,
`repository/library_search.py` asks the database; [the search](../catalog.md#the-assets-search)).
Every pick (kind, project, file missing, the star and tag filter) is a term added to the search text,
so a collection is the same query the box holds. The list comes 120 at a time, the next page as the
end is scrolled near, or when the viewer or a deep `item=` link goes past what is loaded. The counts
come from `GET /assets/facets`: the states within every other pick, the rest (kinds, marks, the box's
offers) within the state shown, and the tags a picture may be given over every state; each collection's from `/library-collections.json`. Selection and the
bulk bar work on what is loaded.
A tile is `AssetTile`; a kept item wears its kind top left when it is a sheet or an animation,
a clip or a track the media badge, a busy background (*busy bg*) or another than was asked (*other bg*) its warning, and while more than one pipeline
made what is listed each render the pipeline that made it. The viewer's parameters show *size*
(width × height) and *file size*, read from the file (`services/file_facts.py`); the ones recorded
before that are filled in by a background backfill as the game is opened (see
[catalog](../catalog.md#library)).

## Item history (lineage)
Each render, library entry and frame set records what it was made from (`lineage.py`, rows of the
game's `catalog.sqlite3`, thumbnails in the game's `.asset-workbench/lineage-thumbs/`;
a record made for a project lands in that project's file, whichever is open). The viewer's *history* tab shows the chain back to the prompt that started it and a strip of
what was made from it; every step opens, and one no longer held shows from the snapshot taken when
it was used. `GET /lineage.json`.

A render made from a picture of the library (change view, make moves, edit with a pipeline, a
generate source or a character's references) loads a copy of it from the project's `references/`
(`POST /generate/sources/keep`, `ref:<name>`). The copy remembers the entry it is
(`references.json` in the project's `.asset-workbench/`, `services/references.py`), so the render is
linked, with the role the picture played (*source image* or the pipeline's title for it), to the
render the entry was kept from while this project still holds it, else to the library entry. A
picture dropped from disk links to nothing.

## State
- Whether a render is to review, kept or dropped is the `state` of its row in `library_entries`
  ([review state](../catalog.md#review-state)); the rows of
  renders not kept follow `images.json` (`features/gallery/assets.py`) for the star and the
  fields: a row whose render was deleted goes with it. One that only left `images.json`, which
  holds the newest 500, stays, and is the render from then on: its star is the row's, *keep*
  copies its file and *remove…* deletes it, as for a newer one. A kept asset whose render is
  deleted is marked `render_deleted`: the render is not listed again, and the asset is shown from
  its own file. An asset kept once and then sent back to review or dropped is the
  exception: its row's file is the library's copy, and its catalog links stay, so when its render
  is removed in generate the row stays an asset (dropped or to review, its file there) rather
  than leaving a library file nothing lists and a catalog link to nothing; *remove…* then asks
  with who uses it, as for any asset. A render's star is in `images.json` and on its row; its
  tags are its row's alone: the row is made when the render is held and `images.json` carries
  none. So a tag added while an asset was kept
  stays when it goes back to review. An edit's result (edit with a pipeline, a variant, a
  variation, rotate, make moves) carries its picture's tags (those typed or put by a rule) and
  then the edit's own words (`edited`, `rotate` and the side, `moves` and the move, the
  character's name) as the app's; a word too long to be a tag is left off. The library is two tables in the open game's `catalog.sqlite3`,
  `library_entries` and `library_tags` (`services/gallery_service.py` over
  `catalog/repository/library.py`; see [catalog](../catalog.md#library)). The gallery
  stays in its project's folder; the library is the game's, kept with its catalog.
  Whether a file still exists is never stored: it is read for each row answered. The missing count
  is what was last found (`features/gallery/missing_files.py`): looked up again in the background once
  half a minute old, and waited for by `missing:yes` itself. The `library.json` of earlier versions is no longer
  read.
- Auto-tag rules (set up in the catalog) put tags on a render as it is kept; they only add.

## Routes
`features/gallery/routes/`: `assets.py` (`assets.json?q=&sort=&limit=&after=&rows=&strict=`,
`assets/facets?q=&of=&top=&find=`, `assets/search-keys`, `assets/{state,mark,remove}`, `assets/uses` (`{ids}` in, `{catalog, board,
frameset, other_games}` out: how many of them each still uses, what `used:` finds, and how many
files another game lists; it changes nothing and is
not in the audit trail), `assets/import` and `assets/import/check`: `{files: [{name,
data}], tags?}` in, `{files: [{name, outcome: new|held|refused, kind?, id?, error?}]}` out, in the
order sent; the check keeps nothing and is not in the audit trail), `gallery.py` (`library.json` and
`library/…`, the `Library` tag of the API schema), `picture.py`
(`POST assets/picture/turn`, the quick turn; `assets/picture/edit`, `edit/keep`, `edit/close`,
the edit page of one picture, see [edit](edit.md); `assets/picture/{id}/page.json` and
`assets/picture/side`, its page; `assets/picture/measure`, `match`, match size), `looks.py` (`generate/likeness`,
`gallery/looks`, `merge`, `rename`, `edit`), `lineage.py`, `tags.py`. `features/core/routes/editors.py`: `editors/reveal` (`{kind, id}` in, the
file shown in the file manager: the pane's *show in folder*). `features/make/routes/`: `prompt_library.py`
(`library-collections*`), `generate.py` (`images.json`, `mark`, `delete`, `export*`,
`backgrounds.json`, `prompts`).

## Code map
- `static/stages/assets/assets.tsx` (the place; its parts beside it: `assets_model.ts`, `use_address.ts`, `use_pages.ts`, `use_assets_list.ts`, `use_viewer.ts`, `use_states.ts`, `use_handoffs.tsx`, `use_grid.ts`, `use_import.ts` (with `import_model.ts`, `import_ask.ts`, `import_parts.tsx`, `import_dialog.tsx`), `assets_facets.tsx`, `assets_groups.tsx`, `assets_table.tsx` and `assets_columns.tsx` (the details view), `assets_pane.tsx` (the details pane), `assets_dialogs.tsx`, `remove_assets.tsx`, `assets_viewer.tsx` with `picture_sides.tsx`, `picture_colours.tsx`, `picture_sides_model.ts` and `use_picture_page.ts` (an asset opened)), `static/stages/assets_review.tsx` (the review stage), `lib/show_parts.ts` and `shared/show_menu.tsx` (what a place shows), `static/stages/gallery_looks.tsx` (with `static/stages/gallery_look_tags.tsx`, a look's tags in its head), `static/stages/gallery_sweeps.tsx`
- `static/shared/`: `assets_search.tsx` (the search box, saved; its offers `assets_search_model.ts`), `assets_filters.tsx` (the filters panel; how a tick is written, `assets_filters_model.ts`), `search_problems.tsx`, `asset_tile.tsx`, `marks.tsx` (with `bulk_bar.tsx`, `star_button.tsx`, `tag_editor.tsx`, `filter_bar.tsx`, `selection_bar.tsx`), `tag_vocab.ts`, `lightbox.tsx` (with `lightbox_details.tsx`, `lightbox_tools.tsx`), `history.tsx` (with `history_model.ts`), `open_in.tsx`, `handoff.tsx` (with `handoff_match.tsx`, `handoff_model.ts`),
  `exportdialog.tsx`, `contact_sheet.tsx` (with `contact_figures.tsx`, `contact_model.ts`), `make_dialog.tsx` (with `make_parts.tsx`, `make_model.ts`), `edit_pictures.tsx` (with `edit_workflows.ts`), `edit_render.tsx` (with `edit_tiles.tsx`, the result tiles, `pick_column.tsx`, a column of them to pick from, and `clip_hover.tsx`), `compare_view.tsx`, `rotate_dialog.tsx` (with `rotate_ask.tsx`, `rotate_pick.tsx`, `rotate_model.ts`), `views.ts`, `gallery_scope.tsx` (with `gallery_scope_model.ts`), `describe_pick.tsx`, `track_player.tsx` (with `track_audio.ts`), `clip_player.tsx` (with `clip_controls.tsx`); `static/stages/build/moves.tsx` (with `moves_picture.tsx`, `moves_canvas.ts`, `moves_canvas_view.tsx`, `moves_ask.tsx`, `moves_pick.tsx`, `moves_sheet.tsx`, `moves_assign.tsx`, `moves_model.ts`, `moves_row.tsx`, `moves_shared.tsx`, `moves_said.ts`) and `moves_seam.ts` (make moves)
- Match size: `static/shared/match_size.tsx` (the dialog, `useMatch`), `match_size_side.tsx` (the
  two panes), `match_size_parts.tsx` (`ReferenceStrip`, `MatchFigure`, `MatchTable`);
  `features/gallery/picture_match.py`, `AssetsService.character_of`; `sprite_workbench.size.match_height`
- `features/gallery/`: `asset_facts.py` (what a search asks that the rows do not say: uses,
  lineage, looks, jobs), `missing_files.py`, `asset_card.py` (a row as a list draws it), `picture_turn.py` (the quick turn's steps and keep; the replace is
  `services/saves.py` `SaveFlow.replaced_picture`), `assets.py` (`AssetsService`), `importing.py` (`AssetsImport`: the kinds, the
  refusals, what each file became; the keeping is `services/saves.py` `SaveFlow.imported_files`), `looks.py`, `likeness_service.py`,
  `lineage_service.py`, `tag_suggest.py`, and the routes above under `routes/`; tags are
  `services/tag_service.py` (`TagService`), `routes/tags.py` and `catalog/repository/tags.py`; what
  likeness, looks and the tag suggestions ask the models is the model prompts
  `model_prompts/likeness/` and `model_prompts/tags/` (`docs/spec/model-prompts.md`)
- `gallery.py`, `marks.py`, `lineage.py`, `catalog/library_query.py`,
  `catalog/repository/{library,library_search}.py`, `catalog/db/words.py` (the word index),
  `services/{gallery_service,asset_search,file_facts}.py`, `features/make/backgrounds.py`,
  `exports/bundle.py` (the zip, the folder copy
  and the contact sheet; packing is workbench-export's `bundle`)
- Tests: `tests/gallery/` (`test_assets.py`, `test_library_search.py`, `test_contact_sheet.py`, `test_assets_import.py`, `test_tags.py`, `test_picture_turn.py`), `tests/e2e/gallery/` (`test_quick_turn.py`, `test_contact_sheet.py`, `test_make_from.py`, `test_tags_tab.py`, `test_assets_page.py`, `test_assets_import.py`, `test_assets_review.py`, `test_assets_show.py`, `test_assets_details.py`, `test_ask_bar.py`, `test_moves.py`), `tests/make/test_frame_edit.py`; the zip and folder export's are `tests/export/test_bundle.py`.

## Decisions and open
- 2026-11-15, [ADR 0002](../../adr/0002-uploads-checked-by-workbench-files.md): import's own
  `Kind`, suffix test and Pillow check became a `workbench_files` registry with probes. A sound
  is no longer one by its suffix alone (`assets.import_not_sound`). Clips are declared in the
  library and still not taken here.
- 2026-11-15, import canvas: both boards built, a setting chooses (1A straight in is the default,
  1B lists the files first). Pictures and sounds, no clips. An imported entry is marked `imported`
  in its entry (no column, so no migration) and has no lineage link: a link needs a parent, and a
  file from disk has none, so the viewer says where it came from out of the mark. A picture added
  from disk in generate's *add to gallery* carries the same mark. The check is a route of its own
  (not a flag on the import) so that it stays out of the audit trail. The too-large sentence is the
  library's (`library.upload_too_large`). Open: clips; a folder dropped whole (its files are not
  walked); the paste is untried on a real clipboard of files.
- 2026-10-30, generate + compose ideas canvas (https://claude.ai/artifact/RDb7iQSugTfJyhZZPWK6D7), G2 built: edit renders with a
  pipeline, the same sheet a frame set's edit is, named for no model. The library's pictures do not
  have it yet (an edit takes held renders or kept `ref:` pictures; the library would copy first, as
  change view does). Untried on a real ComfyUI.
- **Badge**: while the renders came from more than one pipeline, each tile wears the one that made
  it top left (`.pipeline-badge`, its model and task: `qwen image · text to image`, else the file
  name; cut short with an ellipsis). It was the tab's name until 2026-10-28, which read `tab 1` on
  every tile of a tab never renamed and changed when a tab did; a render's pipeline never changes.
- Generate tabs (canvas 2026-10-24): one gallery for the project, F built: the tab is a filter,
  not a gallery per tab. A render's `tab` is where it was made; one from before tabs
  is the first tab's.
- Pick / pack / gallery canvas: all eight boards built (v2.1 / v3.0).
- Ideas canvas (2026-10-12): 1A, 2B, 3A, 3B and 3C were built (the refine table, background
  refine, likeness on pick and hand-off, the gallery by look); its sweep boards were not picked.
- Item history: A (the viewer tab) built and on main (d8781c3); B and C open.
- Gallery tiles canvas (2026-10-22): A3 (today's card fixed: icon actions on their own row),
  B1 (contain on the checker, in a square) and C1 (S / M / L segmented, `-` / `=`) built. A1, A2
  (actions on hover, info on the picture), B2 (the picture's edge colour behind it), B3 (cover),
  C2 (slider) and C3 (one view menu) were not picked. 2026-11-16: the icon row went, since a
  clip's (no *open in*) was the enlarge button and ⋯ alone on a line of their own: ⋯ ends the
  caption row, enlarge and *open in* sit in the picture's corner as the star does.
- 2026-10-29: the gallery and the library draw one tile, `AssetTile` (`shared/asset_tile.tsx`);
  the library's had its own caption (`seed N` on every kept still, which has no size), a mono
  name, text badges for clips and tracks and no hover. It takes the gallery's look at its width
  and hides the seed. `tests/ui/test_no_hand_rolled.py` sends back a render or library card put
  together from `ImageTile` by hand (the batch viewer's, which has no marks or menu, may).
- Gallery item dialog tabs (543c3ad) and the selection bar grouping (3b02653) are the current shape.
- 2026-10-31: most files showed *size: not recorded*. A render's size was the one asked for, which
  is none unless overridden (a workflow's size is mostly wired, so it was not read), and a kept
  render's library entry recorded no size at all; only sheets and animations did. Now the file says:
  `GenerateStage._hold` and `gallery.make_entry` read its bytes and a picture's header, and
  `SizeBackfill` fills the older ones (renders in `images.json`, the library in the catalog) in the
  background, once per game per server.
- 2026-10-22: saving the same kept renders again recorded each one again (500 kept, saved three
  times, left 1500 rows for 500 files; a save took about a minute, with nothing to say it was
  running). A save now skips what the library holds, and is followed (`X-Progress-Id`, one step per
  image) with the button disabled; the library holds a file once.
- 2026-10-31: *save kept* found nothing (or fewer than shown) for renders kept one at a time,
  while *keep shown* worked. The kept ids were held in memory alone, so a server started again (or
  a project closed and opened again) forgot them while the page still showed them kept; *keep
  shown* only worked because it sent every id again. They are kept in `kept.json` now
  (`tests/core/test_server.py`, kept one by one then saved after a restart).
- 2026-10-31, assets canvas (https://claude.ai/artifact/Yb8yx3ZZhxehEorkVy9zib), step 1: the
  review state moved into the catalog (`library_entries.state`) and keeping is saving, so
  `gallery/keep`, `keep-all`, `save` and `kept.json` are gone; `assets.json` lists every state
  with the extended search (`tests/gallery/test_assets.py`).
- 2026-10-31, assets canvas, step 2: the gallery step and the library place are one place,
  *assets* (U1 + U4). Gone: the slim folded filter row (`gallery_top.js`; the search's chips and
  the *filters* count stand in), the *as rendered* sort (*oldest first*), the library's drawer
  (the viewer's history tab), the library's own tile click (a click selects, as the gallery's
  did), and the `gallery` and `library` keymap scopes (one `assets` scope; their rebinds are not
  carried over). The generate stepper's gallery step went; its last step hands over to the
  assets. The review stage (U2) and one viewer with *show…* menus (7A + 6A) are steps 3 and 4.
- 2026-10-31, assets canvas, step 3: the review stage (U2). Drop is `x` there, as the canvas has
  it, while the grid keeps `d` (`x` selects in the grid); the two are separate scopes. The queue
  is read once as the stage opens, not followed, so a render finishing meanwhile waits for the
  next review.
- 2026-11-16: drop is `d` in the review stage too. `x` dropped there and selected in the grid, so
  the same key did two things a step apart; a rebind of the old default is kept.
- 2026-10-31, assets canvas, step 4: one viewer (7B), *show…* (7A) and settings › gallery (6A).
  The grid has two places, *assets* and *pickers*: the gallery and the library are one place now,
  and a frame set's card shows a set, not a picture, so the canvas's four columns became two.
  *history* keeps both directions and *made from* is the chain back alone, so the two overlap
  where an item has both; *made from* is there for an item reached from what it went into.
  `AssetTile`'s `showSeed` / `showDate` went for `parts`; a kept render shows its seed now (the
  defaults), not the day it was kept, until *date* is ticked.
- 2026-10-31, tags canvas (https://claude.ai/artifact/1XifN6anxgxS2YauT41kdS), board 9 built: describe suggests tags. See *Tags* below.
- 2026-10-23, UI unify 3 (https://claude.ai/artifact/4MNit1AZ4G2fgZgtBE8KQN): the library's head is a `PageHead`, its empty state and the
  gallery's no-match an `EmptyState` (centred, with an icon), its drawer the shared floating
  `Drawer` (3B), the viewer's parameters a stacked `Facts` list (4B).
- 2026-10-23, TODO canvas (https://claude.ai/artifact/HgppAxDjc6D1BtUgLLUATV), 4A: remove left the open-in menu (which only opens
  now) for the last line of each tile's ⋯ menu, and the selection bar's *more* for a red *remove N…*
  at its end; the same in the library, frame sets, saved prompts and the catalog.
- 2026-10-26, UI consistency canvas (https://claude.ai/artifact/CuWEhZbkfKfDPbBHTzbjJc), board 3
  (I2, S2, N2, L2): `NoMatch` lives in `ui/empty.tsx` (`filter_bar.tsx`'s `FilterNoMatch` puts the filter's words on it); the
  library waits with *reading the library…*, and a picture's history says *no history yet* inline.
- 2026-10-27, rotate character canvas (https://claude.ai/artifact/CNqmom61RNe4MMFCHU17ta): 2A (the
  compass around the picture) built; 2B (a row per side) and 2C (a turnaround strip) not picked.
  Each side is its own `edit` render, so the render line, pause and stop, and the API stay as they
  are; no turnaround model. *Mirror the opposite instead* (board 3) and *4 more* of one side are
  not built. Never run on a real ComfyUI: Qwen-Image-Edit invents the unseen side, and the back
  (180°) holds worse than a three-quarter turn, so the seeds are there to pick from.
- 2026-10-30, rotate pick canvas (https://claude.ai/artifact/KJTwdANrYniqYijVKrS4AZ): B (a column
  per side) + H (keep in the library, a clip of each side only when asked) built. The turnaround
  frame set is gone: views of several sides in one set made no sense, each side is animated by its
  own clip. A, C, D (pick layouts), E (clips only), F (each side a clip prompt) and G (keep only)
  not picked. The blank tile until clicked was never reproduced on the fake ComfyUI; the retry is
  a guess at it.
- 2026-11-17, change view canvas (https://claude.ai/artifact/SmEEXN2MouBnJ7btxh9LR5), round 2,
  C2a: the character larger. The 400px compass of chips round a 140px picture went for the picture
  large on the left and the direction pad on the right, with a row of words per chosen side; the
  one text box for the side clicked last and the separate *other direction* field went with it.
  The bodies sent are as before; a side's instruction is now its own row's, left empty its own words.
- 2026-10-31, words: the page no longer says *gallery* or *library* for pictures. Every sentence
  that pointed there says *assets* (*open in assets*, *kept N views in assets*, the pickers' *assets*
  tab); settings' *library* and *gallery* sections read *assets* and *tiles and viewer* (ids and
  stored keys unchanged). The server's English (refusals, API descriptions) still says library.
- 2026-11-01, *rotate…* became *change view…* (dialog: *change the view of <name>*): rotate read as
  edit's pixel rotate and flip. Only the words changed; the `rotate` ids, prefs, tag and file names
  stay. The ⋯ menu, the viewer's *open full file* and the selection bar's *more* give every row an
  icon (change view a new `IconCompass`). The filter bar's first row lost the kind chips'
  leftover bottom margin and took one height.
- 2026-11-02, moves canvas (https://claude.ai/artifact/DDkUwTtJAZomyDoX9kZXMY): board 0 (*make
  moves…* in the ⋯ menu and the selection bar's *more*), M1 (the ask), M3 (pick with the seam), M4
  (the sheet and into the catalog) and M5 (the catalog portrait's *make ▾*) built. Not built: M2
  (a sheet per direction), the mirrored other way (by hand on the sheet step), expressions (12A).
  The moves' length is the edit body's `overrides`; a pipeline with no length knob uses its own.
  Untried on a real ComfyUI.
- 2026-11-15, make from canvas (1A, 1B, 4A): the ⋯ menu's flat rows became the make list under
  *make from this picture* and a *keep* group; the viewer got the *make from this* block; the
  selection bar's *more* reads the same list, and says why an entry cannot run instead of a
  banner after the pick. *add to catalog…* (a kept sheet or animation onto a slot) reads *assign
  to catalog…*; *start from this picture's seed* reads *start from its seed* in every dialog.
  Edit with a pipeline now takes kept pictures too. The three dialogs no longer hold the window
  while they render and are no longer mounted here. *A variant…* (2A + 2B) is built: the edit dialog in a variant mode, `open in generate`
  and *more like this* carrying the picture. The writer's button is not switched off when no
  writer is set up (the page is not told); its failure is said under the box. Stored `viewer_sections` gain *make* once (settings.py,
  `grid_rows`); a place's own *show* choice (`show.viewer.<place>`) made before this does not,
  until it is reset or the section is ticked.
- 2026-12-19, approved D22: *edit…* is a tool (`Dialog size="tool"`, `TwoPane`): the pictures
  the pipeline takes stand on the stage with their node names (`EditStage`, `SlotStage`), each
  reference a slot with its switch under it; with several pictures a strip under the stage
  chooses the one shown. The column holds the pipeline, the words, the presets and the render
  options; *open in generate →* is the foot's one second way.
- 2026-11-16, variant canvas VA: the variant dialog (and edit with a pipeline) says what each
  picture slot gets, a reference starting with *nothing*, and its render options carry
  generate's size, seed strategy and optional parameters. A body without `slots` keeps giving
  every node the picture, so a frame set's edit and the catalog's directions are as they were;
  the dialog always sends it. *as the source* is the first picture's size for several pictures.
  Untried on a real ComfyUI.
- 2026-11-16, TODO canvas (2), VB with the quick turn: the viewer's make block became *change it
  · make from it*, a split button repeating the entry used last with every entry under its caret,
  grouped; the ⋯ menu stopped repeating them. A still picture gets the quick turn strip on the
  stage. A replace keeps the old picture as a dropped entry rather than as a version of the same
  entry: the library has no versions, and a dropped entry is already restorable, searchable and
  shown in *made from*. Only a kept asset is replaced, since a render waiting for review is its
  render's file. EA, the edit page of one picture, is built too: the viewer's *edit…* and the
  strip's *open in the editor →* open the edit stage on the picture alone ([edit](edit.md)).
- 2026-11-18, TODO canvas 2026-11-18, E1: *a variant…* and *edit with a pipeline…* became one
  entry, *edit…*, with the variant's icon: one dialog whose words are switched (*say what to
  change* | *rewrite its prompt*), the last way remembered (`picture_edit.words`). The two
  were the same dialog, pipeline, rows, presets, options and render, apart in the words only.
  The pictures have one dialog session; a stored `viewer.make_last` of `variant` is read as
  before (a `variant:<key>` session kept before then was read too, until 2026-12-18). Results, tags, lineage and the API are
  unchanged. The viewer's make block now has *edit…* twice when the place has the edit page
  of one picture (the filled button, and the split button's face before another entry is used).
- 2026-11-30, feature canvas R2 (*longest side sent*): a big picture goes to an edit pipeline
  smaller, since Qwen-Image edits drift with large ones. A per-pipeline side rather than a
  per-dialog one: the side belongs to what the model copes with. The app resizes the upload
  itself (Pillow, as `services/picture_size.py` shrinks its measuring copy) rather than through
  frame-sizer: nothing is kept, it is one aspect-kept resize of what is sent. The design's rows
  said 797×1024 for 1792×2304 at 1024; 1792 × 1024 / 2304 is 796.4, so both sides round it to
  796. The bundled Qwen-Image 2.1 edit starter renders at the size of the picture it is sent (its
  latent comes from the encoder through a `ComfySwitchNode`; comfy-batch finds no width and height
  to set), so for it *size back* changes nothing and the side sent is the size that comes back.
  Untried on a real ComfyUI.
- 2026-11-18, TODO canvas 2026-11-18-b, S1 + S2 + S4: match size. The target is a height in pixels
  the page reads from the reference (a picture measured, or the catalog character's standing
  height), so the server keeps one rule for both; the picture keeps its canvas rather than
  growing, since a frame of a clip has to stay the clip's size.
- 2026-12-16, assets menu canvas, 1B: the ⋯ button and the corner's *open in* left the tiles and the
  rows, and a right-click menu took their place, the one the board has; the selection became a file
  explorer's, since the app is a desktop window now and a click that only ever added was read as
  broken. Icons only where the page shows the action as an icon, against the every row or none rule
  ([patterns](../../design/patterns.md)): the menu is long, and an icon on each made none stand out.
  Reversed by the TODO canvas 2026-12-19, 8: every row wears one.
  The frame sets' cards and an opened asset keep their ⋯.
- 2026-12-16, in the window canvas, rows a and b: edit and again left their dialogs in this place.
  The dialog covered the pictures being compared, and *again* was nearly always confirmed as it
  stood, so it asks nothing and can be undone. The presets and *draft with the writer* are not in the
  bar; the edit dialog still has them where it is used.
- 2026-12-16, in the window canvas, row p: an opened asset is a page in the window. The viewer over a
  scrim hid the app to show one picture, and what could be made of the picture opened yet another
  dialog over that. The page stands on the place rather than replacing it, so the list, its scroll
  and its selection need not be kept and restored. A side's takes are found by the history and not
  stored, so renders from before the page count; only which take is the side's is a row of its own.
  *Keep and make clips…* stays in change view's dialog until the moves view is built.
