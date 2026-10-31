# Gallery and library

## Purpose
Cull what generate made: keep the renders worth saving, star and tag it, compare variants, group by
look, and hand the keepers on. **Kept** means "save it to the library"; a **star** is "I like this",
a separate mark. The **library** is the place of every image ever kept in the open game. From here
the work leaves for the build half (build sprites) or the catalog (add to the catalog).

## Gallery (a project step)
- **Layouts**: grid, *by prompt* (under the prompt that made them; earlier takes from before a prompt
  edit stay folded), *by look*, *by sweep* (only when a sweep exists; one table per sweep, rows by
  columns, the same seeds in every cell).
- **Filters** (`shared/gallery_scope.js`): kept / not kept (remembered), the generate tab (every tab
  or one, canvas 2026-10-24 F, shown while renders come from more than one tab), pipelines (one
  `SelectBox multiple` chip, *any pipeline* until some are ticked; a chip each ran off the bar),
  runs, text search,
  star and tag filters; once the full bars scroll away a slim row stands in with a chip per active
  filter (`gallery_top.js`). Sort: rendered, ... (remembered).
- **Keys** (the `gallery` scope of the keymap, `lib/keymap.js`, rebound in settings › keys; the
  hints read it): arrows move, `k` keep, `s` star, `x` select, Del removes, click / shift-click select,
  Enter details, Esc clears, `-` / `=` tile size.
- **Tiles** (`shared/asset_tile.js`, `AssetTile` over `shared/imagetile.js`'s card; the library
  draws the same tile): a square picture on the checker (contain), then a caption row
  (seed, keep at its end) and an icon row (details on the left; on the right *open in* for the
  image programs, then the ⋯ menu: edit with a pipeline (pictures), rotate (a picture), add to the catalog, then a red *remove…* last; remove is offered
  only there). Kept and star state,
  tags, a busy-background warning (the border is not one flat colour, so removing the background
  will leave fringes; measured once per render by `services/backgrounds.py`).
- **Tracks** (`shared/track_player.js`, players canvas 2026-10-23, A2 + A3). The waveform is
  drawn by the page from the track's peaks (`GET /generate/peaks/{id}`, `GET /library/peaks/{id}`;
  any other file is decoded in the browser): the part heard in the accent, the rest grey, never
  the audio kind's teal.
  - Everywhere a track is a picture: the library grid and the batch viewer are the tile below;
    the render lists' squares, the library drawer, pickers, a character's references and any
    other `Thumb` whose item names its media are `TrackWave`, the bars still. Where the page only
    has an id (the activity rail, a row's takes, a saved prompt's row, the landing cards) the
    server's thumbnail is a PNG of grey bars on nothing, so the theme shows through it.
  - Tile: the waveform fills it; *sung* or *instrumental* top left (sung = its lyrics have a
    line that is not a section tag, `shared/song.js`), its length bottom right, a play button on
    hover; `p` plays the track under the cursor. While it plays, the part heard is lit, its time
    shows and a bar runs along its foot; clicking the waveform seeks. One track plays at a time,
    and playing never selects or opens the tile.
  - Viewer: the player (waveform as seek bar with the time under the pointer, play, time, loop,
    speed, mute; loop, speed and mute are remembered; arrows step 5 s), and under it the song:
    the caption and its sections, and for a sung track the lyrics a block per section, each
    copyable. The panel keeps tags, keep and the parameters (no negative prompt or size).
- **Clips** (`shared/clip_player.js`, players canvas 2026-10-23, V3 + V2). The viewer plays a
  clip in the app's own player, a panel under the picture like a track's (`shared/player_keys.js`
  lets the player on the stage take its keys before the viewer's).
  - The seek bar is a strip of the clip's frames (`GET /generate/clip/{id}` for frames and fps,
    `GET /generate/frame/{id}?at=&w=` for any one, frame-exact); a playhead, and two ends that set
    a range (dragged, or `[` `]` at the frame shown); outside the range is shaded and loop plays
    the range. A library file without that info gets a plain seek bar.
  - Controls: first, previous frame (`,`), play (space), next frame (`.`), last; *frame N / M*
    with the time and fps; speed ¼ ½ 1 2×, loop (`l`), mute, zoom fit / 1:1 / 2× (pixelated),
    full screen. Speed, loop, mute and zoom are remembered.
  - *build sprites from a – b…* opens the frame import with the range's start and end seconds
    filled in. Its *then · on to a sheet: pick, remove background, pack* (pref `import.lane`) runs
    the clip lane once the frames are out (canvas C7, `stages/build/clip_lane.js`): four steps in
    a list (extract, pick the frames that stand out, remove background, pack the sheet), each with
    its status and what it did, run with the knobs each build page last remembered
    (`stages/build/lane.js`: pick's grouping, edit's background key, the sheet's knobs). It
    stops at the first that needs a person: fewer than two picks, a refusal, or heights that
    stray past the flag (10 %) from their median; the button then opens that step (*open pick →*,
    *open edit →*, *open the sheet →*). Closed while it runs, it stops after the step under way; *save this frame to the gallery* keeps the frame shown as a new picture (through
    keep-source + to-gallery). Compare and the assign dialog still use the browser's own player.
- **Tile size** (`shared/tilesize.js`): S / M / L beside sort, remembered (`gallery.tiles`); only a
  class on what holds the grids (`tiles-s` ...), which style.css turns into the column width. At S
  a tile is its picture alone.
- **Selection bar**: keep (un-keep once all are kept) / star joined, a tag box with untag, export, a *more* menu
  (edit with a pipeline; rotate, with one picture chosen; add to the catalog, compare), one orange **build sprites**, then a red **remove N…** last. It floats over the grid,
  docked above the key hints (`KeyHints dock=`), and takes no room in the flow: selecting must never
  move a tile, or the second click of a double-click lands on another image. The library and frame
  sets dock theirs the same way.
- **Item dialog** (the lightbox): tabs *details*, *history*, *more like this*; actions in the header;
  an *open in* menu to external programs (Aseprite, Clip Studio Paint, Photoshop, ... from
  `editors.yaml`; the program works on a copy). A program is offered only for the file types it
  opens (each built-in one's list in `services/editors.py`, `opens:` in `editors.yaml`, the common
  pictures when unsaid), so a clip or a track gets only the programs that read it, or no icon; the
  server refuses any other with `editor.cannot_open`. The open image is in the address (`?image=<id>`).
- **Compare** (`gallery_compare.js`): two to four renders, *side by side* (each column keeps
  and stars, shows seed and its prompt with the words the others do not share marked) or *overlaid*
  (a slider, a flicker or the difference; B steps through the rest).
- **By look** (`gallery_looks.js`): the describe pipeline describes each render and the writer's
  model sorts them into groups that each show one character. Groups are stored in `looks.json`, can be
  renamed or merged, and tag their renders (`look-a` unless renamed) so a look filters in any
  layout and goes to the library with a kept render. Renders that arrived since wait under *not grouped yet*.
- **Hand-offs**:
  - *Build sprites* (`shared/handoff.js`): copies chosen renders into a frame set (name, order
    given / prompt / seed, new / add / replace) and opens the build half on it. *Check they match*
    asks the describe pipeline whether they show one character and lets an odd one be left out. A
    clip is decoded into frames instead (`framesource.js`).
  - *Add to the catalog…* (`shared/make_dialog.js`, catalog canvas 2026-10-28, C4; also a look
    group's button): settings' shell, the kinds in a side list on the left (a search, then
    *character*, *asset* with each asset type, *background* with each layer type), the kind's form
    beside it. A character takes a role and every picture (one the portrait, the rest its
    references, *check they match* for renders); an asset or a background takes width, height and
    priority and one picture, its source (the others are left out); a background an area, one there
    is or a new one by name, and whether it tiles. *Describe from the portrait* fills the look (the
    notes) and names a kind on a last line: the list marks it with a blue dot and moves to it until
    a kind is picked by hand. The renders are kept in the library first (one already there is
    reused); the catalog then opens on what was made (a character's form, an asset's or a
    background's drawer). See [catalog](catalog.md).
  - *Edit with a pipeline…* (`shared/edit_pictures.js`, `EditPicturesDialog`; canvas G2), from
    the ⋯ menu, the lightbox or the selection bar's *more*, for pictures (a clip or a track chosen
    with them is left out, said in the banner): one `edit` render (`images`) through an image
    pipeline that takes a picture (pref `frame_edit.workflow`, shared with a frame set's edit), the
    instruction in a text area with the shared preset chips (`EDIT_PRESETS`), 1-8 seeds per
    picture (`picture_edit.seeds`), *start from its seed* for one picture with a seed
    (`picture_edit.same_seed`; off with the reason past `SEED_LIMIT`), snap to its colours (16, from
    the first picture, `picture_edit.snap`) and *skip the prompt enhancer* as rotate has. Each result
    is held as `<its render's name> · edited` (its own label, else its prompt's label in the open
    tab's batch, else `edited`), tagged `edited`, and linked in the history to the render it was
    made from. The dialog then shows the results as they land (`EditTiles`); they are in the gallery
    already, so closing it leaves the render running. Nothing is picked: a render is never changed.
  - *Rotate* (`shared/rotate_dialog.js`, rotate character canvas 2026-10-27, 2A), from one picture's
    ⋯ menu, the lightbox or the selection bar's *more*: the picture in the middle of a compass of the
    eight sides (`shared/views.js`), the one it faces (*this picture faces*, front unless changed)
    greyed. Each side chosen is an `edit` render of the picture (`images: [id]`) through an image
    pipeline that takes one (pref `rotate.workflow`), its instruction ("the same character seen from
    behind, same pose, same outfit, colours and proportions, plain white background"; with the
    game's view set, its camera follows the side, "seen from behind, in an isometric view, the
    camera above at a 30 degree angle", `shared/game_view.js` `cameraOf`) editable for
    the side chosen last; *other direction* adds one written by hand. Seeds each 1 / 2 / 4 / 8
    (`rotate.seeds`); *start from this picture's seed* (`rotate.same_seed`, on; shown when the
    picture has a seed, the others following it, off with the reason under it when seed + seeds
    would pass 2³², `SEED_LIMIT`, the range comfy-batch draws random seeds from), since the
    seed it was made with is the likeliest to keep it; *skip the prompt enhancer* (`rotate.skip_enhancer`,
    on; shown for a pipeline whose `enhancer` is true), which sends `skip_enhancer` so the
    instruction goes to the model as written, past the LLM that rewrites it before every picture
    (the slow part of a Qwen-Image 2.1 edit); snap to the picture's 16 colours (`rotate.snap`). The views are held as
    `<name> · <side>`, tagged `rotate` and the side. Then one view per side is picked (rotate pick
    canvas 2026-10-30, B + H): a column per side, the picture first, each side's renders under the
    one picked (ringed); a side with one render is picked as it lands, and a tile whose thumbnail
    fails is asked again a few times (`ImageTile`'s compact `RetryImg`). *keep N in the library*
    keeps the picks (`POST /library/keep`, apart from what is marked kept; one there already is
    reused) and closes.
    *keep and make clips…* keeps them too, then a column per side with *how it moves* (*draft with
    the writer*, `POST /prompts/motion`) and one clip pipeline (video, takes a picture, pref
    `rotate.clip_workflow`); the picture itself has *a clip too* (on). *make N clips →* is one `edit`
    render per side (`images: [view]`, one seed), labelled `<name> · <side> · clip`; each clip is built
    into its own frame set by hand. The views never make one frame set: each side is animated on its
    own. Closed while the views or clips render, it opens again where it was (by render, not across
    a reload).
  - *Export* (`shared/exportdialog.js`): a zip, a folder copy, a contact sheet, or on to build.
- Keeping is saving: `POST /assets/state` (`kept`) writes the render to the library and records
  `kept` in the activity at once, followed (`X-Progress-Id`) when there are many. There is no
  *save kept* any more.

## Library (a place in the rail)
Every image kept in the open game (`panels/library.js`), outside the steps.
Search by prompt, tag, project and label with the same query terms as the prompt library (`tag:`,
`project:`, `label:`, `-tag:`, `-project:`, quoted phrases; plus `kind:`, `starred:yes`,
`missing:yes`), sort, a kinds toggle, and **collections** (a collection's × asks with the shared
`RemoveDialog`, as do removing renders and library items): a named query saved
with live counts. The star / tag filter, bulk bar and viewer work as in the gallery. A drawer shows
where an image came from: the shared `Drawer`, floating over the grid on a light scrim that
still takes clicks, Escape closes it, its *open the frame set* / *the renders* in its foot. A sheet's or an animation's tile menu has *assign to catalog…*, which
puts it on a character's anim type (`AssignDialog`, [catalog](catalog.md)). A still's ⋯ menu, the
viewer and the selection bar's *more* have *rotate…* and *add to the catalog…*, as in the gallery
(clips, tracks, sheets, animations and missing files are left out): *add to the catalog* links the
library entries as they are (`library_ids`, `fromLibrary`, no *check they match*,
which reads renders); *rotate* copies the picture into the project's sources first (its clip, when asked, starts from
that copy). *copy from another
game…* (`shared/copy_from_game.js`) shows another game's library to tick and copy here (`POST
/library/copy`: the same file, prompt, stars and tags).

The server searches, sorts, pages and counts (`catalog/library_query.py`); the page parses nothing.
Every pick (kind, project, file missing, the star and tag filter) is a term added to the search text,
so a collection is the same query the box holds. The list comes 120 at a time, the next page as the
end is scrolled near, or when the viewer or a deep `item=` link goes past what is loaded. The counts
(kinds, missing, suggestions; the star and tag filter's counts within the other picks) come
from `GET /library/facets`, each collection's from `/library-collections.json`. Selection and the
bulk bar work on what is loaded.
A tile is the gallery's (`AssetTile`, the same card, caption row and icon row, at the library's
tile size), with two differences passed as props: the seed is not shown (`showSeed` false; a
kept picture's seed says nothing in the library, and it stays in the viewer's details), and the
caption says what the image is (its size when known, else its frames, label or kind) with the
date at its end (`showDate`) where the gallery has keep. A sheet or an animation wears its kind
top left, a clip or a track the gallery's media badge. A click opens the drawer (the tile is
outlined while it is open) and the tick on the picture selects, where the gallery's click
selects. The project is in the tooltip and the drawer; the drawer's first line adds the file's size on
disk. The viewer's parameters show *size* (width × height) and *file size* for every render and
library entry, read from the file as it is held or kept (`services/file_facts.py`); the ones recorded
before that are filled in by a background backfill as the game is opened (see
[catalog](../catalog.md#library-revisions-0010-0011)). Remove is the last line of the tile's ⋯
menu, an entry whose file is missing included (its *open in* is not drawn). The tile size is remembered for the whole
workbench (`library.tiles`, global), not per game.

## Item history (lineage)
Each render, library entry and frame set records what it was made from (`lineage.py`, rows of the
game's `catalog.sqlite3`, revision 0012, thumbnails in the game's `.asset-workbench/lineage-thumbs/`;
a record made for a project lands in that project's file, whichever is open). The viewer's *history* tab shows the chain back to the prompt that started it and a strip of
what was made from it; every step opens, and one no longer held shows from the snapshot taken when
it was used. `GET /lineage.json`.

## State
- Whether a render is to review, kept or dropped is the `state` of its row in `library_entries`
  (catalog revision 0021, [review state](../catalog.md#review-state-revision-0021)); the rows of
  renders not kept mirror `images.json` (`services/assets.py`). A project's `kept.json` of before
  is kept once and removed. Marks (star, tags) are on the renders and their rows. The library is two tables in the open game's `catalog.sqlite3`,
  `library_entries` and `library_tags` (`services/gallery_service.py` over
  `catalog/repository/library.py`; see [catalog](../catalog.md#library-revisions-0010-0011)). The gallery
  stays in its project's folder; the library is the game's, kept with its catalog.
  Whether a file still exists is checked per read, never stored: on the page answered, and on every
  entry for the missing count and `missing:yes`. The `library.json` of earlier versions is no longer
  read.
- Auto-tag rules (set up in the catalog) put tags on a render as it is kept; they only add.

## Routes
`web/routes/assets.py` (`assets.json?q=&sort=&limit=&offset=`, `assets/{facets,state,mark,remove}`),
`web/routes/gallery.py` (`library.json?q=&sort=&limit=&offset=`,
`library/{facets,mark,remove,export,export-folder,thumb,image}`), `prompt_library.py`
(`library-collections*`), `looks.py` (`generate/likeness`, `gallery/looks`, `merge`,
`rename`), `generate.py` (`images.json`, `mark`, `delete`, `export*`, `backgrounds.json`, `prompts`),
`lineage.py`.

## Code map
- `static/stages/gallery.js`, `gallery_compare.js`, `gallery_looks.js`, `gallery_sweeps.js`,
  `gallery_top.js`; `static/panels/library.js`
- `static/shared/`: `asset_tile.js` (both grids' tile), `marks.js`, `lightbox.js`, `history.js`, `open_in.js`, `handoff.js`,
  `exportdialog.js`, `make_dialog.js`, `edit_pictures.js`, `edit_render.js`, `rotate_dialog.js`, `views.js`, `gallery_scope.js`, `describe_pick.js`, `track_player.js`
- `services/assets.py`, `web/routes/assets.py`, `gallery.py`, `marks.py`, `lineage.py`, `catalog/library_query.py`,
  `catalog/repository/library.py`, `services/{gallery_service,file_facts,looks,
  likeness_service,backgrounds,lineage_service}.py`, `exports/bundle.py` (the zip, the folder copy
  and the contact sheet; packing is workbench-export's `bundle`)
- Tests: `tests/gallery/`, `tests/e2e/gallery/` (`test_edit_renders.py`), `tests/make/test_frame_edit.py`; the zip and folder export's are `tests/export/test_bundle.py`.

## Decisions and open
- 2026-10-30, generate + compose ideas canvas (https://claude.ai/artifact/RDb7iQSugTfJyhZZPWK6D7), G2 built: edit renders with a
  pipeline, the same sheet a frame set's edit is, named for no model. The library's pictures do not
  have it yet (an edit takes held renders or kept `ref:` pictures; the library would copy first, as
  rotate does). Untried on a real ComfyUI.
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
- Item history: A (the viewer tab) built and on main (c3d0e82); B and C open.
- Gallery tiles canvas (2026-10-22): A3 (today's card fixed: icon actions on their own row),
  B1 (contain on the checker, in a square) and C1 (S / M / L segmented, `-` / `=`) built. A1, A2
  (actions on hover, info on the picture), B2 (the picture's edge colour behind it), B3 (cover),
  C2 (slider) and C3 (one view menu) were not picked.
- 2026-10-29: the gallery and the library draw one tile, `AssetTile` (`shared/asset_tile.js`);
  the library's had its own caption (`seed N` on every kept still, which has no size), a mono
  name, text badges for clips and tracks and no hover. It takes the gallery's look at its width
  and hides the seed. `tests/ui/test_no_hand_rolled.py` sends back a render or library card put
  together from `ImageTile` by hand (the batch viewer's, which has no marks or menu, may).
- Gallery item dialog tabs (22dfbfd) and the selection bar grouping (5181c7b) are the current shape.
- 2026-10-31: most files showed *size: not recorded*. A render's size was the one asked for, which
  is none unless overridden (a workflow's size is mostly wired, so it was not read), and a kept
  render's library entry recorded no size at all; only sheets and animations did. Now the file says:
  `GenerateStage._hold` and `gallery.make_entry` read its bytes and a picture's header, and
  `SizeBackfill` fills the older ones (renders in `images.json`, the library in the catalog) in the
  background, once per game per server.
- 2026-10-22: saving the same kept renders again recorded each one again (500 kept, saved three
  times, left 1500 rows for 500 files; a save took about a minute, with nothing to say it was
  running). A save now skips what the library holds, and is followed (`X-Progress-Id`, one step per
  image) with the button disabled; the library holds a file once (catalog revision 0011).
- 2026-10-31: *save kept* found nothing (or fewer than shown) for renders kept one at a time,
  while *keep shown* worked. The kept ids were held in memory alone, so a server started again (or
  a project closed and opened again) forgot them while the page still showed them kept; *keep
  shown* only worked because it sent every id again. They are kept in `kept.json` now
  (`tests/core/test_server.py`, kept one by one then saved after a restart).
- 2026-10-31, assets canvas (https://claude.ai/artifact/Yb8yx3ZZhxehEorkVy9zib), step 1: the
  review state moved into the catalog (`library_entries.state`) and keeping is saving, so
  `gallery/keep`, `keep-all`, `save` and `kept.json` are gone; `assets.json` lists every state
  with the extended search (`tests/gallery/test_assets.py`).
- 2026-10-23, UI unify 3 (https://claude.ai/artifact/4MNit1AZ4G2fgZgtBE8KQN): the library's head is a `PageHead`, its empty state and the
  gallery's no-match an `EmptyState` (centred, with an icon), its drawer the shared floating
  `Drawer` (3B), the viewer's parameters a stacked `Facts` list (4B).
- 2026-10-23, TODO canvas (https://claude.ai/artifact/HgppAxDjc6D1BtUgLLUATV), 4A: remove left the open-in menu (which only opens
  now) for the last line of each tile's ⋯ menu, and the selection bar's *more* for a red *remove N…*
  at its end; the same in the library, frame sets, saved prompts and the catalog.
- 2026-10-26, UI consistency canvas (https://claude.ai/artifact/CuWEhZbkfKfDPbBHTzbjJc), board 3
  (I2, S2, N2, L2): `NoMatch` lives in `ui/empty.js` (marks.js keeps the filter's words on it); the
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
