# Edit

## Purpose
Turn a frame set's frames into clean cutouts: paint by hand, remove the background, resize,
level the character's height across the set, and place anchors (pivot, boxes, named points).
Edit reads the version it works on (`edit_base`, [build](build.md) *Versions*) and writes `cutouts/<set>/`, one RGBA
PNG per frame; its save copies them in as the set's next version, which the sheet and layers
read next.

**One picture** (TODO canvas 2026-11-16 (2), EA): the same stage edits one picture of the assets,
from the viewer's *edit…* or the quick turn's *open in the editor →*, at `#/assets?edit=<id>`
(`stages/assets/picture_editor.tsx` hosts it; `EditStage`'s `single` prop, `edit/single.tsx`).
The server makes the picture a working set of one frame, `picture-<id>` (`POST
/assets/picture/edit`, `Studio.import_picture`), and opens it; the page drops it as it leaves
(`edit/close`), opening the set that was open before, so the frame sets chip never lists it.
In this mode there is no filmstrip; a turn row (`TurnRow`, the quick turn's)
sits under the options bar: turn left or right and flip are the editor's own steps on the frame
(undone with the rest), *crop* is a box dragged on the frame, laid on last as the picture is kept
(*cropped to W × H as it is kept*, *no crop* drops it; a turn after it drops it too), and *match
size to…* (the ruler; TODO canvas 2026-11-18-b, S1 + S4) opens match size
([assets](assets.md#match-size)) on the picture: its choice is laid on as the picture is kept,
before the crop (*matched to the reference's N px as it is kept*, *no match* drops it). The panel's
foot is *replace this one…* (a kept picture only; asks first) and *save as a new asset*: the
frame is saved as edit always saves it, then kept (`edit/keep`) as the quick turn keeps
([assets](assets.md): a new asset *<label> · edited* made from it, or in its place with the old
picture kept dropped), and the page goes back to where it was opened, the viewer open again. A
frame that is the picture as it was is refused (`picture.nothing_changes`).

## What the person sees
- **The way** (window canvas 2026-12-16, rows *redraw*; `edit/redraw/`): a switch first in the options
  bar, *by hand* | *with AI*, on a set kept in versions (`canRedraw`; not on one picture). By hand is
  everything else on this page. *With AI* the rail, layers strip
  and panels are gone; the frame, a bar docked under it and the filmstrip (its head too) are left. A drag moves the frame whatever tool was in
  hand, the canvas has no right-click menu (a filmstrip cell has), and of the keys only the ones that move about or look are heard
  (`AI_KEYS`, `editkeys.ts`; hold *show original* is *before*). The bar (`RedrawBar`) is in one of three phases:
  - *ask*: *this frame* | *checked (n)* (two or more, not all) | *all N* (at most 64), the words, a
    reference, the chip with how it renders. One frame goes as many times as *pictures* says; several go
    once each from one seed. What goes is the frame as shown, hand work and all: `keepWork`, then
    `POST /build/frames/shown` keeps the composed frames as source pictures, and the edit render names them
    (`shown`), so a later change never changes what is on the line. The words are kept per set.
  - *rendering*: how many, how many are ready, *stop*. By hand is open meanwhile; the switch
    says *n new* once they are in. Elsewhere the jobs pill and a toast (*choose the frames…*) lead back; on
    the page itself neither toast shows (`watchSession`).
  - *choosing*: the new frames stand in their frames' places, on the canvas and the filmstrip (*new*),
    *before* | *after*; a stepper when a frame has several; *use frame N* off leaves that frame as it was;
    *frame N again* asks the same for it with another seed; *drop them* marks them dropped in assets and
    keeps the words; *use N frames · save vN* (a `SaveSplitButton`) derives `op: "redraw"` with
    `redraw: {frame: render}`.
  A new frame follows its frame by name, so one removed meanwhile moves nothing. Each is fitted to the
  frame's size (`sprite_workbench/redraw.py`: snapped when it has a pixel grid, else scaled smoothly,
  centred). A model answers without see-through: the backdrop is taken off by hand afterwards.
  What was asked and chosen is a dialog session (`redraw:<set>`), so it outlives a reload.
- **Options bar** (top) follows the tool in hand: brush size, hardness, opacity, pen pressure,
  colour; magic wand tolerance and contiguous, and for the wand and the lasso `new | add |
  take`; for anchors, the shape row, follow-the-feet for the pivot; for the transform, the flips and
  quarter turns (icon buttons), the angle, *edges* (grow canvas / crop) and *pixels* (nearest /
  smooth). The tool's part scrolls sideways when the window is narrow (`.tool-options`); undo and redo
  are pinned at the right end. No key is written on the page: the rail's letters and the options' key
  words are gone, a tooltip still names its key. What the tool in hand does is said at the window's
  foot (`edit_status.ts` over `lib/place_status.ts`), beside where the work goes (*4 frames checked:
  what you do goes to them*), the play and the last save.
- **Tool rail** (left): hand `h`, restore brush `b`, eraser `e`, colour brush `c`, magic wand
  `w`, lasso `l`, pencil `p`, picker `i`, anchors `a`, transform `t`, canvas size `s` (`k` plays the frames). Space holds the hand, the middle button pans
  under any tool, alt turns the eraser into the restore brush and the pencil and the colour brush
  into the picker, `[ ]` resize the brush. The colour brush paints on the layer picked in the
  layers strip; the eraser and the restore brush fade every paint layer as well as changing the
  mask, so what is erased is gone from the frame (F1), whichever layer is picked.
- **Transform** (canvas 2026-10-30, 11A + 11B; `transforming.ts`, the arithmetic in
  `model/transform.ts`): flip across `shift+H`, flip down `shift+V`, turn left 90° `ctrl+[`, turn
  right 90° `ctrl+]`, keys of the edit scope heard with any tool in hand. They act
  on the selection when this frame has one, else on this frame and the checked (`byKey`). Flips and quarter turns land at once. A free angle (typed in the options bar, or
  dragged round the frame, shift in 15° steps) shows a dashed box with a rotate handle over a
  preview of the turn; `enter` applies it, `esc` drops it, a change of tool or frame drops it.
  Positive is clockwise. *nearest* keeps the frame's own colours (flips and quarter turns are exact
  either way); *smooth* is bilinear on premultiplied colour. A frame's source and every layer turn
  with it, its anchors (pivot, boxes, points; a box turned by other than a quarter becomes a
  polygon) and its selection too. *selection* turns only the selected pixels: lifted as they show,
  their hole cut as *erase* cuts it, turned about the selection's middle and laid on the paint
  layer, the frame's size kept. **A set keeps one size**: with *grow canvas* a turned frame takes
  its turned bounding box (sides swapped for a quarter turn; other angles rounded up to the
  original side's parity, never smaller); when any frame's size changes, the whole set is loaded
  and every frame grows to the largest width and height, centred, in the same step. *crop* keeps
  every size. Several frames turned at once are one undo step on all of them; a frame worked on
  since keeps the turn under that work (a toast names it), and a step that changed the size is then
  not undone at all until that work is, since a set's frames are of one size. A merge taken back
  leaves what other frames had drawn on them since (`model/merge.ts`).
- **Canvas size** (canvas 2026-12-23, A; `tools/canvas.tsx`, the work `canvas_sizing.ts`, the arithmetic
  `model/canvas.ts`, the box `canvas_box.tsx`): room added round the picture, or cut off it, nothing
  scaled. What waits is what each side gains. Drag an edge or a corner (alt: the opposite one as far;
  *sides land on* off / 8 / 16 / 32 rounds the dragged side's whole length), or drag inside to move
  the canvas over the picture. The old edge is dashed, what is left out dimmed, each side's gain on a
  chip (warn when it cuts). `enter` or *set the canvas on N frames* sets it, `esc` or *cancel* drops
  it, another tool drops it too; another frame does not, since it is the set's. Every side is kept
  at 1 to 4096 px with a pixel of the frame in it. Picking the tool shows the size tab, whose
  *canvas* half has the numbers. *new room* is *see-through* or the *backdrop*, the colour most of
  the frame's edge has, read on each frame; it starts as the backdrop while the frame shown has one
  (a frame of the set without one gets see-through room). It lands on every frame of the set as one
  undo step, with the layers, the anchors and the selection moved along (`transforming.ts` `land`),
  and goes up as a turn does, the frame's picture as its source. So the background is removed before
  it, or after a save. With the heights measured, a chip says *cuts the character on n of N*: said,
  not refused.
- **Layers strip** (left of the picture, next to the rail; `layers_strip.tsx`, canvas 2026-10-25,
  B2; the strip itself is the shared `LayersStrip`, `shared/layers_strip.tsx` (its rows `shared/layers_row.tsx`; with the build stages' opacity, `stages/build/layers_strip.tsx`),
  which compose's layers use too, and edit's file gives it edit's rows): one row per layer of the set's layout, top drawn on top, the source locked at the bottom.
  Each row has a thumbnail of the layer on this frame, its name (double-click or F2 renames), its
  kind, its opacity when under 100 % and "on N" (frames held that have pixels on it), and an eye
  (alt+click: show only this layer, with a "showing only" chip and *show all* on the picture).
  The highlighted row is the one the tools paint on. Rows drag to reorder. The foot has the
  picked layer's opacity, *+ mask*, *merge ↓* (two shown layers of one kind) and `⋯`, which opens
  the row's menu: new paint layer / mask above, duplicate, rename, merge down, show only this,
  hide, clear on this frame or on the checked frames, delete (a set keeps one mask and one paint
  layer). `+` in the head adds a paint layer, `‹` folds the strip to a tab (remembered). Keys
  (the `edit` scope of the keymap, `editkeys.ts`; every key of the editor is rebound in
  settings › keys, the tool rail's and the menus' kbd read it): `shift+N` new layer, `ctrl+J`
  duplicate, `ctrl+E` merge down, `/` hide or show, `alt+[ ]` the layer below or above, F2 rename.
  The tools' shortcuts are the `edit.tools` scope, one action per tool (`tool.pencil`…, its
  default key in `stage_keys.ts`); a tool's own keys while it is in hand (the pencil's `[ ]`, the
  arrows nudging, the anchors' Enter, Backspace, Delete, ctrl+D) are listed there as fixed.
  Edit's knobs (settings › behaviour, the `edit` scope of `lib/knobs.ts`): the zoom step of + and
  -, the brush size step of `[ ]` (a percent), how far shift nudges a selection or a mark. The filmstrip marks the tiles where the picked layer has
  pixels; a hidden picked layer puts "… is hidden; strokes won't show · show it" on the picture.
- **Pixel tools**: the pencil lays down whole pixels, 1 to 4 wide (options bar: size, colour,
  draw / erase), with a straight line between the pointer's samples; a right drag erases (a still
  right click is the frame's menu). The picker takes the colour of a pixel. Their pointer is a square on the pixel they act on.
- **Nearby shades**: while the picker is in hand, the options bar shows the shades around the
  pointer (`pixels.ts` `nearbyShades`: every distinct colour in a `window` x `window` square, kept
  when within `close` of the pixel's own, a CIE Lab distance, about a percent of the lightness
  range). The ten most common are chips in the bar (the pixel's own ringed, the current colour
  edged); `+N more` opens a tray of all of them, lightest first with the hex under each. A click on a
  chip takes it. The shades stay where the pointer left off when it goes to the bar. Settings
  `pickerWindow` (3-31, odd) and `pickerClose` (1-30 %).
- **Colour**: every colour (pencil, picker, colour brush, the background's key colour) is a
  `ColorBox`: a swatch that opens a square, H/S/V or R/G/B sliders with numbers, the hex, *in
  this frame* (its ten most used colours, `pixels.ts` `topColours`, read as it opens), the
  last ten picked anywhere (browser storage) and, under them, the *saved palettes* kept for every
  game (canvas 2026-11-16, LA; `ColorPalettes`, each palette's name over its chips, a colour's
  name in its title; read as it opens from `GET /palettes.json`, `lib/saved_palettes.ts`, and left
  out while none is saved). A chip takes its colour. A pipette beside the hex (`onSample`) takes the colour
  from the frame without leaving the tool in hand: armed, the picker stays open and follows the pixel
  under the pointer, a click takes it (a see-through pixel keeps it armed, a click off the frame gives
  up), Esc puts the colour back.
- **Right-click menus** (`menus.tsx`, the shared `ContextMenu`), each only a way in to what edit
  already does:
  - *on the frame*: the pixel under the press (swatch, hex, x and y), then *use as the colour*,
    *key this colour out* (sets the key colour and removes the background, not for `checker` or
    `outline`), *select this region* or *this colour everywhere* (the wand at the tolerance in the
    settings); with a selection *deselect* and *invert* first, then its actions (erase, fill, recolour, darker,
    lighter); without one *deselect* while only other frames have pixels selected, *select the whole sprite* and *its edge* (band 1 px); undo, redo, real
    size, fit, pixel grid, and *transform ›* (a submenu: flip across, flip down, turn left 90°,
    turn right 90°, turn 180°, *turn by…* — the shared dialog asking the angle, edges and pixels —
    and *on every frame…*, the same dialog asking which transform too; a `rows` dialog, 680, its
    yes counting the frames: *turn N frames*, *flip N frames*), and *canvas size*, which picks the tool. A right press that moves is the tool's right drag instead.
  - *on an anchor mark*, while the marks show (anchors tool or section): copy it to the next frame,
    the checked or every frame; snap a pivot to the foot line; a box's other shapes (rect, ellipse,
    capsule) or *make convex*; delete. The press selects the mark too. Undone with the marks' undo.
  - *on a filmstrip tile*: check or uncheck it, check from it to the end, check every frame, *uncheck every frame*
    while any are checked (TODO 2026-12-22, 5); copy
    anchors from the frame before, take its anchors off, remove the background on that frame alone,
    *undo its hand work* (its key too, one undoable step, after which it counts as not worked on;
    *undo the checked frames' hand work* with some checked); copy it as a PNG; *flip the N checked frames* and *turn the N checked
    frames…* (*flip this frame*, *turn this frame…* with none checked); then, after a line and only
    in a host that keeps versions, *remove this frame…* (key hint *del*; off, *a set keeps at least
    one frame*, on a set of one) and, with two or more checked, *remove the N checked frames…*
    (*saves v<n> without them*): both ask the remove dialog of [removing frames](#removing-frames).
- **Canvas**: the frame at its own pixels on a checkerboard; zoom 0.25x-32x (`+ - 0 1`, wheel; from
  1x up in whole steps), `1:1` in the zoom box for the real size, and a pixel grid switch (`#`,
  drawn from 8x). HUD chips for the frame's size, the character's
  height, the pixels selected and a readout of the pixel under the pointer (x, y, colour); the frame's
  number and the checked count are the filmstrip's. While the size tab shows and a size is picked, a
  chip says *preview 32×32* (a save does not resize; on one picture, whose save does, *→ 32×32* always).
  The *resized / source* toggle swaps the canvas for the frame at that size
  (`resized.tsx`), drawn at that size (one saved pixel to a page pixel, the canvas's 100%; until
  2026-11-23 it was blown up to the largest whole zoom), smaller only when it would not fit; its
  chip says the size and the scale (`32×32 · 100%`).
- **Panel** (right), docks of tabs (`ui/panel_tabs.tsx` `PanelTabs`, canvas 2026-10-31 9B): the
  tabs **background**, **selection**, **size**, **anchors**, **history**, **versions** sit in docks
  stacked down the panel, each dock showing its one active tab: two on screen at once in a tall window, and in a window under
  1000 px high one, the other docks folded to their strips (`oneOpen`, `lib/low_window.ts`): a tab of a
  folded dock opens it and folds the open one, so the open one has the height. The person's own folds
  are kept and come back in a taller window
  (**colours** is a *solo* tab, make from canvas 2026-11-15 5B: picked, or shown by *this set ›
  recolour…*, it takes the whole column, the other docks waiting untouched behind *back to two
  docks* on its strip; back, the docks are exactly as they were, and a click on the tab or its
  menu's *take the whole column* gives it the column again. Another tab of its dock picked, its
  dock folded, or a tab of a waiting dock asked for (the HUD's chips) ends it. It is kept with
  the layout, `solo` in `edit.docks`). They
  start as background, selection over size, anchors, history, versions (a layout kept from
  before versions gains it at the end of its last dock). A tab drags to another
  dock's strip (a line shows where) or onto the bar between two docks (or above the first, below
  the last, while dragging) to make a dock of its own; a dock left empty goes. A tab's menu
  (right-click, the menu key or shift+F10 on it) moves it to the dock above or below or to a new
  one, and folds its dock or the panel. A dock folds to its strip; the bar between two unfolded
  docks shares their height (drag it, or the arrow keys on it); the whole panel folds to a column of
  icons with the save button under it, an icon opening the panel on its tab. Tabs that do not fit
  a strip wait behind `» N` at its end; the active one is always on the strip. The layout (docks,
  order, active tab, folds, heights) is a pref, `edit.docks`, global: the person's in every project.
  A tab's title says what it is set to (what a folded head said). A **dot** on a tab: blue on
  selection while this frame holds selected pixels, amber on anchors while this frame has no mark and
  other frames of the set do.
  Each tab body scrolls on its own, a tab's one button standing at the foot of the tab in sight
  (`TabFoot`, tonal); the save foot is under every dock, always, and holds the page's one filled
  button: *save v<n+1>*, which saves and stays; once saved it reads *open the sheet →* until something
  changes. A menu a tab's foot opens (the size tab's save caret) is drawn over the save foot, the
  foot rising over it while the menu is open (TODO 2026-12-22, 4: it was drawn under the save).
  - **What a save makes** (TODO canvas 2026-11-24, 3A; `save_choice.ts`, ADR 0004 amended
    2026-11-24). In a host whose set keeps versions the save foot's filled button is a
    `SplitButton` with its caret (*more save choices*; `SaveSplitButton`, `new_set_menu.tsx`), the
    same one the takes have: *save as v<n+1>* (*a new
    version on top; v<n> stays to go back to*, the default), *replace v<n>* (*the work goes into
    v<n+1> and v<n> is removed; kept if a sheet or a link uses it*), both radio rows ticking the
    chosen; *save as a new set…* (on the foot a derive `op: "edit"`, *<set>-edit* offered: the frames
    with the hand work baked in, without the anchors, as every take into a new set); on the foot also
    *save v<n+1> and open the sheet →*; and a tick row
    *remember for <set>*, which keeps the choice for that set in the pref `edit.save.how` (a choice
    per set, the project's). Not remembered, the page starts on a new version every time (it is
    made again after every save). The choice is the page's (`SaveChoiceProvider`), so the foot's,
    the background tab's, the size tab's and the normalise dialog's caret say and change the same
    one, and every save and take of the page sends `replace` with it (a take *as a new set* never
    does). On *replace* the filled button reads *replace v<n>* over the
    small line *v<n> goes, its number is not used again* (`.btn.stacked`); the takes' buttons say
    it too, *resize · replace v<n>*, *remove background · replace v<n>*, *normalise N frames ·
    replace v<n>* (they are saved as v<n+1> all the same). The toast says what came of it: *saved v6 ·
    replaced v5*, or *saved v6 · v5 kept: edit works on it* (`keptText`), the server's `replaced`
    ([build](build.md)).
  - **Keep the newest N** (3B; `stages/build/version_keep.ts`): with the versions tab's switch on,
    after an edit save or a take (the set's next version) the page reads `GET
    /build/versions/space.json` and removes, in one `POST /build/versions/forget`, the versions
    past the newest N (newest first, every version counted) that nothing holds, so the all-or-none
    forget is never refused for a held one; the toast adds *removed N older versions*. A trim
    refused meanwhile leaves every version and the save stands. Global pref `edit.versions.keep`
    (`{on, n}`, off, 3).
  - One **scope row** (`ScopeRow`, *work on*) stands over the docks (`PanelTabs`' `head`): *this frame |
    N checked | all N*, which is the batch itself (the filmstrip's checks): "this frame" unchecks,
    "all" checks every frame, "checked" puts back the last partial batch. Every tab and tool reads it;
    no tab or tool has an *apply to* of its own. A selection made, inverted or acted on waits for the
    checked frames to load first (`selecting.ts` `onTargets`), so a frame checked a moment before is
    never left out. History keeps its own *this frame / the set*, which chooses what is listed.
  - *background* (9C): method as **method tiles** (a `Segmented` `tiles`, each the active frame
    keyed that way, small; fetched while the tab shows, once the frame and the knobs have stood
    still for a moment, never while busy, and only for a frame with no see-through pixel; checker is never
    fetched, a frame not on a painted checkerboard is refused, so its tile is the checkerboard);
    each tile has a hover card (TODO canvas 2026-11-24, 2A: a `HoverTip` as the option's `wrap`,
    opened by 400 ms of hover or a keyboard focus, no `title` on the tile): the method's name, its
    section's help line and *read more in the guide →* to that section;
    a method that cannot key the frame is greyed (`Segmented` option `disabled`, `aria-disabled`
    so it can still be hovered and focused, a press doing nothing; still named by its name), its
    card's warning note the reason in the person's words: `GET /build/edit/methods/{i}` (color,
    border) samples each method's key off the frame as it came and answers the refusals it would
    get, `edit.not_a_checkerboard` for checker, `edit.edge_clear` for a colour sampled off an edge
    already see-through (smooth, pixel, halo with key auto on a frame cut before; outline and a
    colour key still work), asked 150 ms after the frame, the colour or the sample depth stood still,
    the method's line (canvas RpGRbqPZ, B3: the help line of its section of the guide's
    background-remover page, `soft-edges` / `pixel` / `checker` / `outline` / `halo`, and a *read
    more in the guide →* link to it; the caption's `HelpTip` names `pixel-art-and-other-methods`;
    never words of the code's), key auto / colour key with its `ColorBox`, tolerance, edge feather,
    defringe, despill as a switch, the method's own knobs (halo width / tolerance, outline
    darkness / gap; `sample_from`, the top edge alone, is the agents' and recipes' only), and behind
    *more*: sample depth, everywhere, pixel grid / cell. A frame on a magenta or green
    (its border's main colour, `keyBackdrop`; a cut frame has none) is offered *use settings for this
    background* above the knobs it sets (`BACKDROP_KEY`: key auto, tolerance 48, feather 16, despill, everywhere, the method
    kept), until *everywhere* is on with a raised tolerance: nothing in the character is that colour. At the foot
    *compare methods…* and *preview*, then the tab's button, *remove background · save v<n>*
    in a host whose set keeps versions (*remove background* without a host), a `SplitButton` whose
    caret (`SaveSplitButton`, `stages/build/edit/new_set_menu.tsx`: drawn with the host's
    `MenuButton`, in its island) holds what the save makes (*save as v<n+1>* / *replace v<n>*, *remember for
    <set>*, above) and *save as a new set…* (sets and characters canvas 2026-11-22, A1; the
    *save as* row of canvas RpGRbqPZ, B2, and its pref `edit.background.save_as`, are gone). *save
    as a new set…* asks a name in a `NameDialog` (*<set>-nobg* offered; a name taken is said there)
    and derives with `into: set`. *Compare methods* swaps the canvas for the frame keyed
    every way, side by side, with linked zoom and pan; "use this" sets the tab to that method and
    keys the frames.
  - **Background preview** (canvas RpGRbqPZ, B1; `bg_preview.ts`, `bg_preview_layer.tsx`): with
    *preview* on (or `shift+P`, since `p` is the pencil), the canvas shows the frame as the method
    and knobs now set would cut it: the keyed frame from `edit/frame/{i}`, the route the tiles use,
    asked 250 ms after the knobs or the frame stood still, the last one shown until the next comes
    (one the knobs moved past is dropped). What the key takes (the original's alpha less the keyed
    frame's) is tinted `--accent-danger` at 40% over the see-through squares. A `SplitHandle`
    (`ui/split_handle.tsx`) stands over the frame, at the middle to start: left of it the frame as
    it is (the canvas, hand work and all), right of it the keyed one; it drags, or moves with ←/→
    (shift: further), Home and End, and its press never reaches the tool. *before* and the knobs'
    summary label the halves; a key refused (checker on a frame that is no checkerboard) says why
    in the right one. Nothing is shown for a turned frame (the key is of the original) or while
    comparing. The preview changes nothing: the canvas under it takes strokes as ever. Before
    2026-11-22 *preview* showed the cut mask, which the layer strip's alt+click on its eye still does.
  - *strays* (canvas 4iZcsUGqedUDkCD4tNUeX3, A; `panel_strays.tsx`, `strays.ts`, `stray_marks.tsx`),
    between background and selection, only for a host that derives (one picture's edit has no such
    tab): what a background removal left behind, found by sprite-cleaner through
    `sprite_workbench.strays`. While the tab is on screen, the frames the work goes to are looked at
    (`POST edit/strays`, 300 ms after the knobs, the hand work or the kept finds stood still, not
    while busy; an older look is aborted) with the hand work laid on. The count and its pixels; a
    hint (the refusal; the frame not cut yet; no colour to read; how many patches inside the
    character are left alone); *look for*, a `Check` a kind with its colour and count: *background
    left on the edge* (`leftover`, --accent-danger), *loose specks* (`speck`, --accent-warn),
    *pinholes* (`pinhole`, --accent-info), *single odd colours* (`odd`, --accent-ok, off at first);
    *background* as removed / colour with its `ColorBox` (moving it chooses the colour), tolerance,
    speck size (pinholes' too), and behind *more* leftover size, inside the character too, pixel
    grid / cell. *As removed* is `EditStage.background_of`: the commonest colour on the edge of the
    frame edit works on, else, once that is cut (under half its edge still opaque), of the set's
    first version's frame of the same name (of the name it had before `sequence` put its place in
    front, `_own_frame`); with neither, leftovers are not looked for. A leftover
    is a patch near that colour on the cut, or the fringe: an edge pixel mixed of it and the sprite
    behind it (grey round a dark outline cut from white), found since 2026-12-22 with no knob of
    its own; the tolerance is how far off the mix it may be.
    - On the canvas each find has a 1.5px box in its kind's colour, 10px at least; a click keeps it
      (dashed) or gives it back, a press anywhere else is the tool's. Kept finds are held by frame
      until the set's version changes. HUD chips say the frame's strays and the kept; each frame
      looked at has its count on its film tile. *next find* goes through every frame's finds in
      order, opening the frame and bringing the find to the middle at 8× at least.
    - *preview* shows the cleaned frame under background's `SplitHandle`, the marks hidden.
    - The foot's *take out N strays · save v<n>* (`SaveSplitButton`; *replace v<n>*) derives `clean`:
      the frames in `indices` cleaned but for the kept finds, the rest copied with their hand work,
      anchors kept, the version's mark `clean`; *save as a new set…* offers *<set>-clean*. With
      nothing to take out the button is off, and the server refuses `clean.nothing_found`.
  - *selection*: the count (`N px`, where), *pick by* the rule (see [Selection](#selection)) as
    tiles drawn as background's methods are (`Segmented` `.tiles`, 2026-11-25, canvas
    Av9UErvhCUZhjEPSGzscG4 B): each this frame, dimmed, with the pixels the rule would take lit in
    `--accent-info` (`rule_thumbs.ts`: the take as a mask the tile paints, so a theme recolours it).
    The take is worked out here by select.ts's `selectOn`, on the frame made small first
    (nearest-neighbour, its longer side 32 px) at the width scaled down and never under 1, as a thin
    take worked out at full size would vanish at tile size: at least one tile pixel of it shows, and
    so the width hardly shows in the picture. Drawn 250 ms after the frame (index, version) or
    width, tolerance or keep outline stop changing; the last pictures stay up meanwhile. A frame with
    no see-through pixel greys every tile (aria-disabled), its card's warning saying to remove the
    background first. Settings › appearance's *selection tiles show* (S2, [shell](shell.md)) can
    draw instead each rule on a small pixel sprite (`rule_glyph.tsx`, select.ts's own `distances`
    at width 1, option A); `SelectionTabProps.ruleTilePicture` overrides the setting. Over its
    name, a `HoverTip` on each with the rule's guide section (`app-edit#band`,
    `#mismatch`, `#outside`; `MODES` names them), under the tiles that section's help line and
    *read more in the guide →* (`GuideLine`, shared with background), and a `HelpTip` on the caption
    (`app-edit#selection`); then width, tolerance for mismatch, *combine* new / add / take
    (the wand's and lasso's `selectHow`, which *select by <rule> · on <target>* also lays its pick on
    by; shift and alt on the button still add and take),
    keep outline colour with its swatch, then *do to it*: erase, fill, recolour, darker,
    lighter, invert, deselect, with the shared colour and the step.
  - *size*: *canvas | scale*. *canvas* picks the canvas tool and has its numbers (`panel_canvas.tsx`):
    width, height, a 3×3 anchor grid saying where the picture stays as those are typed, what each side
    gains, *+16 all round*, *make it square* and the set button; *scale* puts the hand back. Scale: preset *source / art / side / custom* (a side is 256…16 in a list, 64 first; custom is
    width × height), fit (`pad`, `crop`, `stretch`), anchor as an **anchor grid** (3×3; only
    centre and feet are offered, what `resize.py` knows) with a caption, resample (`snap` by
    default, `nearest`, `smooth`), trim, a before → after at one scale and the readout. On
    *source* (the default) one line says the size the frames came at and there is no button; with a size
    picked the foot has
    *resize · save v<n>* (the set's next version; *resize · replace v<n>* on *replace*), the same
    `SaveSplitButton` with its caret on one row, *save as a new set…*
    (*<set>-art*, *<set>-32*, *<set>-32x48* offered); under it *crop…* (below).
  - *crop…* (frame sets TODO canvas, C2; `crop_dialog.tsx`, `crop_model.ts`), from the size tab
    and a filmstrip tile's menu (*crop… · one box, found around the character*), for a host that
    keeps versions: a tool, titled *crop <set>* (`Dialog size="tool"`, `TwoPane`; approved
    2026-12-19, D19). Left, *frame N of M · the box every frame takes* in the pane's bar, the
    frame on a `DialogStage` as large as the dialog allows, at its own aspect, with the box over it (`CropVeil` held: the scrim
    outside, an accent-info border, eight handles; drag the box to move it, a handle to resize it,
    outside it to draw one), its size on a chip, the other cropped frames' boxes dashed, a hint, and
    the strip of frames (`FrameStrip`, scrolling sideways at 30 frames), each with the box drawn when the crop takes it; a click
    shows that frame large. Right, the 320 column in the order it is decided: *find the box* (chips, one hint for the chosen): *find the character* (the
    default; the box edit's size chip measures, `size.measure`, so it works before the background
    is removed), *everything that shows* (every pixel not see-through, specks too), *your own box*
    (a box dragged or typed is this from then on); *crop*: *this frame* · *N checked* (only when
    some are) · *every frame (N)*, the checked when some are, else every frame (one frame: its own
    box; several: the union of theirs); *room around it* (px, 4, 0-512; not for one's own box) and
    *box* (`W×H at X, Y`, typed, read on Enter or blur); *after the crop*, three short words with
    the chosen one said in full under them: *box size* (*the set takes the box size, <box>*; only
    when every frame is cropped, a set keeping one size; disabled with the reason otherwise),
    *scale back* (the default, by the character resample; *the crop is scaled back to <cell>*),
    *centre* (*the crop is centred in <cell>*). The foot (`DialogFoot`): *N frames · a new version, vK stays as it is* (or *vK goes…* when the save
    choice replaces), *cancel*, and the `SaveSplitButton` *crop N frames · save v<n>* (*· replace
    v<n>* on *replace*) with its caret, as edit's other saves (*save as a new set…* offers
    *<set>-crop*). The boxes come from
    `POST edit/crop/find` (every frame's box with the page's hand work, grown by the room, their
    union and the cell), asked again only when the way of finding or the room changes; the union of
    the frames in scope is worked out on the page. The crop is the host's derive, `op: "crop"`,
    always with the box in pixels: the hand work is baked in first, so it moves with the crop, and
    the set's anchors are moved with the frames (`sprite_packer.anchors.moved`: a mark the box cuts
    off goes, the pivot stays inside) and written beside the version.
  - *anchors*: `+ add ▾`, *copy previous* (ctrl+d), `clear ▾`; a list of marks in their colours
    with one inspector for the selected one (shape, x · y, w · h); named points (hand, head,
    muzzle); a line on how many frames carry anchors.
  - *history*: the frame's steps with their times (an op's `at`), the current lit, later ones
    faded, a click jumps there; *the set* lists every frame held's steps and the layers' changes,
    oldest first, a click on a frame's step opens that frame at it; a step taken on several frames
    at once (a transform's `group`) is one row, and a click takes every one of them there. Undo and redo are the options
    bar's.
  - *versions* (TODO canvas 2026-11-24, 3B; `panel_versions.tsx`, title *v<current> of <count>*):
    a head line *<set> · N versions · <bytes>*, then the set's versions newest first, two
    lines each (`.version-tick`): a `Check` (disabled on one that stays), *v<n>*, its mark (`.chip.mark`), what made it, its size (`GET /build/versions/space.json`), and at the
    end why it stays (`keptText`: *kept: the current*, *kept: the set's own frames*, *kept: sheet
    <name> uses it*, …) or, on an older one, *make current*, the set bar's switch (`POST
    /build/versions/{n}/current`, the hand work kept first). The current row is lit, the others that
    stay dim. *remove N versions…* at the tab's foot (*remove…*, off, with none ticked)
    asks with the host's `RemoveVersionsDialog` with the ticked ones
    ticked (`ticked`). The hint *tick older versions to remove them; the current, the set's own
    frames and what a sheet uses stay*, and the switch *after each save keep the newest* with its
    number (*versions kept*, a `NumberField`). On a picture's own edit page the tab says it keeps
    no versions. No thumbnails: the canvas drew none. The set bar's version select stays as it is.
- **Colours tab** (recolour, canvas 2026-11-13 F1; in the top dock after selection). Before the
  first find it offers *find the colours*: the server reads every frame with the kept hand work
  laid on and gathers the colours into groups by hue (at most 12; blacks, greys and whites
  apart). A set of more than 4096 colours (a render) is first counted at 5 bits a channel and
  the head's note says so (*the set has many colours, so they were gathered into shades first;
  each group still changes as one*): its groups recolour as any others. Then a row per group:
  its shades as a strip and its name (what its hue is called until it is renamed), one button
  that picks the group, what its colour becomes once moved, its share of the set's pixels, a
  lock and a ⋯ menu (*rename…*, which makes the name a field where it stands, *split in two*,
  *lock*, *reset*, *join with …*). Hovering a row lights the group on the canvas and dims the rest; the pipette
  in the head picks a group off the frame. The group picked has its knobs under the rows:
  *becomes* (a `ColorBox`; *keep the shading* on by default, off fills the group flat), hue
  (−180..180°), saturation (0..200%) and lightness (−100..100). The canvas shows the look as
  it goes (a *recolour preview* chip in the HUD turns it off; holding **O** shows the frame as
  it is), and the tab carries a dot while a look is in hand. *Looks*: a chip per look the game
  keeps for this set and the sets made from the same source (a click wears it), *keep as a
  look* by name, *forget*. The foot stays in sight at the tab's bottom edge while the rest
  scrolls under it: *preview on the canvas*, *on this set* (every frame in place, one undo step)
  and, in host mode, *recolour · new set…*. Until a group is changed both ends wait, and the foot
  says why: *nothing to recolour yet: pick a group above and give it a colour or turn its hue*. The rows, the knobs and the looks are
  `shared/colour_panel.tsx` (`ColourPanel`), the same part the recolour dialog of a single
  picture draws ([assets](assets.md)); the tab adds the empty state, the pipette and its foot.
- **Recolour dialog** (*recolour · new set…*, F2): a tile per look (the frame on the canvas in
  its colours; the look in hand is *as on the canvas*), the look's name, the sets it is laid
  on (the open one always; every other set made from the same source, ticked or not, each
  with its new name `<set>-<look>`), *pack the sheets too* and *a variant in the catalog*.
  Makes the sets, keeps the look and opens the open set's new one. A form of rows (`rows`, 680:
  *look*, *look name*, *frame sets*, *also*), titled *recolour as new sets*, its yes *recolour N sets*.
- **Filmstrip** (edit page review canvas 2026-12-21, A; `filmstrip.tsx`, its head `film_head.tsx`): one
  head over one cell a frame, the same by hand and with AI.
  - *Checking*, at the head's left: *check ▾* (*every frame*, *the N off size*, *the N not cleaned* (no
    background removed and no hand work), *turn the checks round*, *uncheck*), *4 of 30 checked* (or
    *30 frames*) and *uncheck*. A shift-click on a check or on a picture checks the range from the last
    one checked (`useRangePick`). What is checked is the batch: tools, tabs and the transform act on it
    and the open frame.
  - *Playing*, beside it (canvas RpGRbqPZ, E1; `film_play.ts` over lib/player.ts): the shared
    `Transport`, `quiet` (no filled button: the page's one is the save), *n / N* of what plays, fps 6 /
    12 / 24, *all · checked* (checked needs two or more); kept as the global pref `edit.play`
    (`{fps, over}`). Each tick makes the next frame the open one, so the canvas plays the set in place
    with every layer and no onion skin (edit has none); frames are loaded as play starts. **K** plays
    and pauses (`playFrames`; space pans). A pointer down on the canvas (any tool's click or stroke),
    another tool, a cell picked or a key's frame step stops it on the frame shown.
  - *Heights*, at the right: the median, *N off size* (a chip that checks those frames, pressed again
    it unchecks them; *even* with none), *normalise…*, and `…` with *guides on the canvas* (median,
    foot line and the frame's character box), *measure the character* (off for a set that holds an item
    or a tile: nothing is measured, kept per set in `edit.measure`) and *copy the heights* (a markdown
    table).
  - *A cell*: the picture (edited pixels once touched) and under it a caption: the check, the number,
    the character's height (↓ or ↑ and amber when it is off), and marks for hand work or a key
    (`.has-work`) and anchors (`.has-anchors`), each only when there is one. Nothing lies over the
    picture but *new*. The open frame is outlined and always in view: the strip scrolls to it when a
    key, play or a tab moves it.
  - The strip takes the focus (a cell clicked, or Tab; a ring only for the keyboard), and its keys are
    heard before the editor's while it has it: **Del** removes the checked frames when two or more are,
    else the frame on show (the keymap's `edit.filmstrip` scope, `removeFrames`; on the canvas Del still
    erases the selection, and a press on the canvas takes the focus off the strip, `leaveFilmstrip`).
- **Normalise dialog** (host): target height (the median, a typed height, the catalog
  character's `standing`, or *a frame*: one frame's own height, TODO canvas 2026-11-18-b, S3;
  frame 001 first, a click on a frame's number in the table makes it the reference, its row
  marked *reference*, so the frames a zoom made big go back to it; the knob is `reference`, a
  frame outside the set or with nothing in it refused, `size.reference_range`,
  `size.reference_empty`), anchor line (feet, centre, top), drift band, resample (`nearest`,
  `smooth`), grow the cell (as far as every frame and rescaled character reaches; frames of mixed
  sizes are refused without it, `size.mixed_sizes`), a before/after strip with feet aligned, and
  a tick per frame to force or keep it (a crouch stays short by being unticked). Its button is
  *normalise N frames · save v<n>*, the set's next version, the same `SaveSplitButton` (*save as a new
  set…*, *<set>-h<height>* offered; the dialog closes and the name is asked).
  A tool, titled *normalise <set>* (`Dialog size="tool"`, `TwoPane`; approved 2026-12-19, D20):
  left, the before/after strips (*side by side* · *onion skin* in the pane's bar; a few frames
  drawn at 190 px, more at 96) and under them the table, scrolling on its own with its head held,
  its bar *frames* · *all N* · *rescaled N* (only the rows that change) and *tick a row to rescale
  it, untick to leave it*; right, the 320 column: target, place, flag past and resample, grow the
  cell, the band's hint. The foot (`DialogFoot`) says *a new version at <h> px · the versions
  before it stay*, or, when no frame would change, why: *every frame is within <band>% of <h> px
  · tick one to rescale it anyway*, the button held at *normalise 0 frames*.
  Reached from the filmstrip's head or the set bar's *character size…*, and opened once after a pick saved with *normalise on save*.

## Removing frames

F1. A frame leaves the set from its filmstrip tile's menu or Del on the strip, never by picking
again. The ask is the one remove dialog (`RemoveDialog`, `remove_frames_dialog.tsx`): titled
*remove frame 2 from <set>?* (*remove 3 frames from <set>?*), the set's frames as small tiles with
the ones going dimmed in a danger border (`.remove-frames`, `.remove-frame.gone`), *frame 2 goes;
the frames after it move up one. Its hand work and anchors go with it.*, the line of what the save
does to the current, then cancel and a red *remove frame 2 · save v8*: edit's own save button
(`SaveSplitButton` with `danger`, in `RemoveDialog`'s `confirm`), whose caret is the save choice
every save of edit reads (`save_choice.ts`: *save as v8* / *replace v7*, *remember for <set>*),
so the button reads *remove frame 2 · replace v7* when that is chosen. The red button is held when
every frame would go.

The page keeps the work not kept yet, then sends the indices, its anchors (as a save sends them),
the stage revision and `replace` (`remove_frames.ts`, `POST edit/remove`); the toast says *removed
1 frame, saved v8*, what the replace came to and the older versions trimmed (as a save), and the
page is made again on the new version. On the server (`remove.py`, `remove_frames`) the frames
kept are copied as they are into the set's next version (`by` `remove`, mark `remove`, made on
edit's base; [build](build.md), *Versions*), and edit works on it. The hand work (`.edit/<stem>.json`)
and the anchors (`anchors.json`) are kept by the frame's name, so they carry over as they are and
the frames after a removed one move up with theirs; the removed frames' work, cutouts and marks go.
The page's own state by position (the checked frames, the frame on show) starts again on the new
version. When the current version is an edit save on edit's base (the hand work baked in, what
pack reads), the frames kept are cut out again at once, a second version (an edit save on the
first) and the current, so the sheet keeps the hand work: the page names that number
(`removalNumber`). Refused, nothing written: no frame named (`frameset.nothing_to_remove`), a frame
the set has not (`frameset.no_such_frame`, counted from 1) and every frame
(`frameset.last_frame`).

What counts the set's frames by position follows them, so nothing after a removed frame shifts by
one. In the same request, compose's layers made of the set's frames, in every compose document
of the output root (`compose.frames_removed`), follow: a window (`use`) shrinks to its frames kept,
`start` and `pin` (counted in the window) move with their frames, a `pin` on a frame gone hides the
layer at that position (`null`), and a layer whose window has no frame left stays, on the whole set
and hidden (`visible` false), for the person to choose again; the set's own document loses the
keys of the frames gone. The answer's `compose` names the documents written. The set's saved sheet
is left as it is: it still holds every frame as packed, and its animations play them (the sheet is
*behind*). Packed again, the sheet carries its animations' frames by file name (build, *a sheet
packed again*): the removed frames drop out of every animation, its parts (`_start`, `_loop`,
`_end`) and flips, the knobs' `frames`, `runs`, `holds`, `repeats` and `durations` follow, and an
animation left with no frame goes, named in the save's `animations_changed` (as for frames left off
the sheet); none is kept empty, since an engine cannot play one. A layer playing a sheet animation
(`anim:`) and compose's `holds` count the composed positions, which change only when the sheet is
packed again, and are not moved.

## Selection
`select.ts`, pure functions over the frame as it shows (base, mask and paint composited); a pixel
with any alpha is part of the sprite. Rules, each `width` (1-8) steps wide, 4-neighbour:
- **band**: opaque pixels within `width` of see-through; the image's edge counts as see-through.
- **mismatch**: band pixels unlike *every* pixel one step further in (Lab distance over
  `tolerance`), the fringe or halo a key leaves. A drawn dark outline is always unlike the fill, so
  **keep outline colour** (on by default) never takes the band's commonest colour; the panel shows
  which colour that was.
- **outside**: see-through pixels within `width` of the sprite (the image's edge is not), to fill
  as a new outline.

Two tools select too, as in Photoshop:
- **magic wand** `w`: a click selects the colour region under it (within `tolerance`, `contiguous`
  or the whole frame), on the composited colours; see-through never matches, so a click there picks
  nothing. It replaced the magic eraser: erasing a region is now a click and Del.
- **lasso** `l`: drag a loop; pixels whose centre it encloses (even-odd) are selected.

Each is worked out again on every checked frame. A new pick replaces the selection, shift adds to
it and alt takes from it (or set the default in the options bar, `selectHow`); `select.ts`
`combine`. With either tool in hand the arrows nudge the selection (shift = 8 px); with no selection
they step frames as before.

The selection is a 0/1 array on the frame record (`frame.selection`), drawn as marching ants (an SVG
of its outline, `antsPath`, over the canvas; still under reduced motion), with a `N px selected ✕`
chip in the HUD: the count shows the selection tab, the ✕ clears it (*deselect*; the frames
are *unchecked*). It stays through every tool and colour
change, and while it is held every tool paints inside it only (`paint.ts` `inside`; there is no
switch). Making, inverting or dropping it is not a history step; every action on it is one
(an edit session on `cut` and `paint`, one patch). Erase clears mask and paint as the pencil does; fill, recolour, darker
and lighter write the paint layer at the pixel's own alpha (the mask is cleared under a pixel that
is not whole, so its alpha stays); fill also covers see-through pixels. Keys: Del (or Backspace)
erases the selection, Esc or ctrl+d drops it, ctrl+shift+i inverts it, unless the tool in hand takes
the key first (anchors keeps its ctrl+d). Ctrl+a stays *check every frame*, the one place edit
differs from Photoshop. Chrome may keep ctrl+shift+i for its DevTools; the section's *invert* does
the same.

## Anchors
Per frame, in the frame's own pixels before any trim: a **pivot**, a **hurtbox**, a **hitbox**
and named **points** (up to 16, `[a-z][a-z0-9_-]{0,23}`).
- Box shapes: `rect`, `ellipse`, `capsule` (a box), `polygon` (clicked corners; Enter or a click
  on the first corner closes it; Backspace drops a corner; drag a corner to move it), `freehand`
  (draw a loop, a *simplify* slider and *make convex* set the corners; accept). Up to 64 corners.
  Concave is kept as drawn; crossing itself is refused. *Make convex* is optional per box.
- Keys with the tool in hand: arrows nudge (shift = 8 px), Del removes the selected mark,
  shift+Del every mark on the frame, ctrl+d copies the previous frame's, Esc drops a half-made
  shape. Undo/redo of marks is separate from stroke undo and only active with the tool in hand.
- Saved as `anchors.json` beside the cutouts. A frame without anchors takes the first frame that
  has some; a set with none still gets a bottom-centre pivot in the atlas. Pack writes them into
  the atlas under each frame's `data`.
- A save with a resize **and** anchors is refused: anchors are in the frames as they are, so save
  the resize first, then place them. (In the host a resize is a derive, so this rarely meets.)

## State
- **The frame model** (`model/`, the same on the server in `layers.py`): a frame is a read-only
  **source** (the original, or what a source operation made of it: the key, `sourceOp`) and an
  ordered **stack of layers** over it, each `{id, kind, data, visible, opacity}`. A layer kind is a
  record (`model/layers.ts` `KINDS`): `mask` (one channel, replaces the alpha under it; starts
  again from a new source's alpha) and `pixels` (RGBA, laid over). `composite` folds the stack
  generically (a layer shown alone is a view of it: a mask as a tint, pixels as they are). Tools
  never name a layer: they ask for a **role** (`ROLES`: `cut` and `paint`, the active layer when it
  is of the kind, else the topmost of it; `paints`, every pixels layer), so the strip moves what
  they paint on. The selection is a mask (`model/mask.ts`).
- **The set's layout** (`model/layout.ts`, the store entry's `layout`): which layers every frame
  of the set has, bottom first, `{id, kind, name, visible, opacity}`, and `active`, the one painted
  on. It starts as `mask` ("cut") then `paint`. Every frame held is laid out by it (`conform`: its
  order, visibility and opacity, a layer it no longer has left out, one it lacks started as its
  kind starts); what is painted on a layer is each frame's own. A change to it is an op on its own
  history (`LAYOUT_OPS`: add, remove, props, move, merge; cap 40), numbered from the same count as
  the frames' ops, so ctrl+Z takes back whichever came last. Duplicating and merging load the
  whole set first, since they change every frame's pixels; deleting keeps the held frames'
  pixels in the op, and a frame not held keeps its own on disk, where the layout leaves them out.
- **History** (`model/history.ts`): per frame, ops with a cursor (cap 40). An op type is a
  record in `OPS`; there are three: `patch` (a rect of some layers, before and after: a stroke, a
  pencil line, an action on the selection), `swap` (the whole source and stack: a key, a reset,
  kept work laid on) and `transform` (a swap that changes the frame's size too, and carries its
  anchors and selection with it). An op may carry a `group`: undo and redo step every frame holding
  that group at once (`stepGroup`), so a transform of several frames is one step. A tool records through an **edit session** (`model/session.ts`): it keeps
  each target's before, grows the rect it touched, draws it and commits one patch per frame.
- Per-folder frame store (`store.ts`), module state on purpose, so a stage switch remounts the
  component without losing work. Dropped when the folder's revision moves on. Tool settings
  survive remounts (`SETTINGS`) and are remembered between visits.
- **Kept work** (`work.py`): the hand work is kept on disk as it goes, so a reload, a restart or
  a day off loses none of it. Each finished op schedules a send 600 ms later (a burst of strokes is
  one; what is still waiting goes on the way out of the page or the step, and before another game
  or another set is opened, `api.beforeProjectChange`: sent after the switch it would be refused as
  work on other frames) of the frames whose `version` moved past `kept`: `POST edit/work`, the same per-frame
  entries as the save, null for a frame with nothing left. One file per frame,
  `cutouts/<set>/.edit/<stem>.json`, holding a stamp of the frame it was made on, and
  `.edit/.state.json` (when the work changed, when the cutouts were saved). The set's layout goes up
  with the frames when it changed (`layout` in the body), kept as `.edit/.layout.json`. Opening the
  page reads `edit/work.json` (always as stacks; a work file of another version than 2, such as
  one kept in the first format, is set aside rather than read),
  takes its `layout` first, and lays each frame's work over it as one "kept work" swap, leaving out a
  layer the layout does not have: undo goes back to the
  frame as it opened, but strokes from before the reload are not in the history. The page is busy
  until that is done. Work whose frame changed (or left the set) is not put back; a banner names it,
  and new work under its name moves it to `.edit/aside/`. Picks saved again never delete it: work
  on a frame no longer picked waits in `.edit/` and is laid on again when the frame is picked
  again. A pick save is a new version that edit then works on ([build](build.md), *Versions*). The one thing that takes hand work away is removing or replacing its
  set, and both ask first, counting it. The foot says "work kept · 12:04"
  ("keeping work…", or "work not kept: …" in red). Not in the audit log, being sent on every stroke.
- The wire: a frame's work is `{source: {op, knobs} | null, layers: [{id, kind, png, visible,
  opacity}]}` with only the layers that differ from how they start; a turned or flipped frame's
  source is `{op: "transform", png}`, the turned source baked in (its own size; the server takes
  it as the frame's base, checks the layers and anchors against its size, and keys it when a key
  is asked for; the page's in-place key refuses a turned frame); the first format
  (`{key, mask, paint}`) is still read, as the stack it stands for (`layers.upgrade`), and writes
  byte-identical cutouts. At most 16 layers, ids `[a-z][a-z0-9_-]{0,31}`. The layout is
  `{layers: [{id, kind, name, visible, opacity}], active}` (`EditLayout`, `edit.decode_layout`;
  names 1-40 characters). Every composition (save, a new set, the size survey and preview) lays a
  frame's stack out by the kept layout (`layers.conform`): a mask a frame has no pixels for is its
  source's alpha, as the page starts one; no layout kept, the stack as it is.
- Save sends every touched frame's work (after the last kept-work send). The server lays them over the kept work, so a frame the page has not
  loaded still carries its own, keys again with the same library call, bakes the layers in, and
  writes. A frame with a key and no hand work equals what `remove-background` writes; a frame with
  no work is an RGBA copy, so the folder is whole. Saving again with nothing touched writes the
  same cutouts. The cutouts it replaces are not backed up (no `.previous/` since 2026-11-18): the
  save before is a version to go back to. So a
  save is never refused for the cutouts there and asks nothing (`BuildFlow.edit` always writes over
  them; `save.not_empty` stays for sprite-workbench's other callers).
  Cutouts saved from fewer frames drop the old ones. Each save is the set's next version
  (`note_saved_edit`). Once saved, the foot's button reads *open the sheet →*. A save may name
  `made` (`{op, knobs}`): what the page laid on the frames for it, which the version says it was
  made by (`operations.made_line`: *background removed · smooth*), checked before anything is
  written (`edit.op_unknown`).
- **Host mode** (`onDerive`, set by asset-workbench): *resize* and *normalise* leave these frames
  alone and hand the hand work plus the size to the host, which saves them as the open set's next
  version (see [build](build.md)). Without it the key lands in place, undoably, and the size is
  applied on save. *Remove background* (the host passes `version`: the open set and its versions'
  `next`, the newest number ever made plus one) keys the frames of the scope (this frame, the
  checked, all) in place, one undo step each, as without a host, then saves them as edit's save
  saves (the kept work first, the hand work with it), `made` naming the key, so the set stays open
  at its next version, marked `nobg`. A turned frame is refused as in place. *save as a new set…*
  beside any of the three is the derive with `into: set` and the name asked (`newSetAsk`,
  `NewSetNaming` in `dialogs.tsx`); the new set opens.
- **Recolour** (`colours.ts` over `shared/colour_work.ts` `useColourWork`, which holds the table,
  the moves, the looks and the look in hand for whatever `ColourSource` it is given: the open
  set here, one picture in the recolour dialog; in the editor, so it outlives a tab switch but
  not the page): the
  group table is the server's (`cutouts/<set>/.edit/.colours.json`, beside the kept work; a
  rename, lock, join or split is a `PUT` of the whole table, answered as read again), the moves
  per group id are the page's until they are kept as a look. A pixel belongs to the group of
  the shade nearest to its colour in OKLab, so the table alone decides it; `colour_math.ts`
  mirrors `sprite_packer.recolour` so the canvas shows what the server writes (a rounding step
  apart at most). The preview is laid over the picture on its way to the canvas (`over`),
  never into `display`, which the tools and the pipette read. A locked group is left out of
  every look, here and on the server. *On this set* paints the moved pixels on the paint layer
  of every frame (a partly see-through pixel is cut away under its paint) as patch ops sharing
  a `group`, so undo takes all back at once; the moves rest and the groups are found again,
  the moved groups' names and locks carried to where their colours landed. Undoing it leaves
  the found-again table as it is: *find the colours again* reads the frames once more. A look
  carries its own table (the groups it was made on), and wearing one adopts that table, so the
  same colours move on every set it is laid on. Looks are the game's
  (`.asset-workbench/recolours.json`, at most 200), offered to the set they were made on and
  to every set sharing a root with it in the item history.
- Server caches: sources (512 entries), keyed frames for the resize preview (32), measured
  frames once per state of their work.

## Routes
`libs/sprite-workbench/.../web/routes/edit.py` (under `/build` in the host): `edit/frames.json`,
`edit/source/{i}`, `edit/frame/{i}` (a keyed preview; the knobs ride in the query), `edit/methods/{i}` (the
methods that would be refused), `edit/resize`
(preview, POST because the set's hand work rides along), `edit/size` (the survey), `edit/crop/find`
(each frame's box for crop…, POST for the same reason), `edit/strays` (the strays tab's finds and its preview, the same), `edit/work.json` and `edit/work` (the kept
work), `edit/save`, `edit/remove` (frames taken out as the next version).
Host: `/build/frames/derive`, `/build/frames/shown` (frames kept as shown, for a redraw), and recolour's `features/frames/routes/recolour.py` under
`/build/recolour`: `groups.json`, `groups/find` (watchable), `PUT groups`, `looks.json`, `looks`,
`DELETE looks/{look}`, `plan.json` (the sets of the family, the looks, the catalog character) and
`sets` (watchable; see [build](build.md)). One picture's recolour is `/recolour/picture`
([assets](assets.md)). All writes carry the stage `revision`; stale frames get 409. The
resize preview and the size survey are not asked while a derive is busy, and one still on its way
when the page moves past it (a new set, other knobs) is aborted, so its stale 409 never comes back.

## Code map
- With AI: `edit/redraw/`: `session.ts` (what is remembered), `redraw.ts` (`useRedraw`: send, results,
  use, drop), `bar.tsx`, `centre.tsx`, `way_switch.tsx`. Tests: `tests/e2e/frames/test_edit_redraw.py`,
  `tests/frames/test_redraw.py`, sprite-workbench's `tests/test_redraw.py`.
- One picture: `edit/single.tsx` (`SingleBar`, `SingleFoot`, `useSingleSteps`: the crop and the
  match size laid on at keep; the match size dialog is `shared/match_size.tsx`),
  `stages/assets/picture_editor.tsx` (the host), `features/gallery/picture_edit.py` and its routes
  in `features/gallery/routes/picture.py` (`/assets/picture/edit`, `edit/keep`, `edit/close`).
  Tests: `tests/gallery/test_picture_edit.py`, `tests/e2e/gallery/test_picture_editor.py`.
- `static/stages/build/edit/` (strict TypeScript): `index.tsx` (`EditStage`, the only module the
  host imports, lays the workspace out). Its state is `editor_state.ts` (`useEditorState`, a hook
  per part in `state_parts.ts`), its effects `editor_effects.ts`, and `editor.ts` (`useEditor`)
  wires the work: each concern is a `make<Name>(env)` (`useView`, `useKeptWork`, `useEditKeys` for
  the hooks), its functions taking a typed env, and a name made further down comes through
  `env.late()`. The concerns: `pointer.ts` (press, drag, wheel, `finishOps`; what it reads off the
  canvas `pointer_reads.ts`), `keptwork.ts`, `selecting.ts` (the selection's actions, undo, redo,
  reset), `frame_menus.ts` (the right-click menus opened and answered, save; what their items do
  `frame_menu_acts.ts`), `editkeys.ts`, `actions.ts` (remove background, resize as the next
  version, either asked as a new set, the heights copied), `view.ts` (zoom and pan), `placing.ts` (the anchors tool's placing work; the marks held
  and `put` `placing_marks.ts`, the anchors section's buttons `placing_acts.ts`), `layering.ts`,
  `transforming.ts` (flips and turns; its preview `turn_preview.ts`). `editor_ctx.ts` is the tools'
  `ctx`, `editor_derived.ts` and `editor_panel.ts` what the layout reads off the editor.
  Rendering, props only (`{ editor }` for the workspace's own parts): `viewport.tsx` (the frame and
  what is drawn over it, compare, the resized frame), `hud.tsx` (the corner chips), `dialogs.tsx`,
  `toolbars.tsx`, `panel.tsx` (`EditPanel`) with a file per tab (`panel_background.tsx`,
  `panel_selection.tsx`, `panel_size.tsx`, `panel_anchors.tsx`, `panel_marks.tsx`, `panel_history.tsx`,
  `panel_versions.tsx`, shared rows `panel_parts.tsx`; the save's split button `new_set_menu.tsx` with its
  choice `save_choice.ts`, and `../version_keep.ts` for what follows a save), `filmstrip.tsx` (its head `film_head.tsx`, its play `film_play.ts`), `edit_status.ts` (the line at the
  window's foot), `resized.tsx`, `compare.tsx`,
  `overlays.tsx` (freehand popover, size guides, transform box), `bg_preview_layer.tsx` (the
  background preview over the frame; its pictures `bg_preview.ts`), `anchor_layer.tsx` (the marks over
  the frame), `select_ants.tsx` (the ants), `pills.tsx` (a captioned `Segmented`), `layers_strip.tsx`
  (edit's rows for the shared `../layers_strip.tsx`), `transform_dialog.tsx` (`TurnDialog`),
  `remove_frames_dialog.tsx` (`RemoveFramesDialog`; what it sends and says `remove_frames.ts`); the
  menus' items `menus.tsx` (frame, tile), `mark_menu.tsx`, `layer_menu.tsx`. Also `store.ts` (frame
  store, loading, kept-work bookkeeping), `settings.ts` (`SETTINGS`, the knobs), `live.ts` (the
  `live` ref's shape), `routes.ts` (`api.edit`, typed), `pixels.ts` (raw RGBA, rects, colours),
  `select.ts` (the selection's rules; what is done to the picked pixels `select_paint.ts`),
  `anchors.ts` with `anchor_shapes.ts` (the marks' arithmetic), `set_steps.ts`, and `inputs.ts`
  (what the shared `ui/slider.tsx` hands a handler); the zoom box is the build pages' `../zoom_box.tsx`
- `static/stages/build/edit/model/`: `types.ts` (the frame record and its layers), `layers.ts`
  (kinds, roles, composite, the wire), `history.ts` (op types, the cursor, the op count), `layout.ts`
  (the set's layout, `conform`, its ops), `session.ts` (a tool's edit), `mask.ts` (mask arithmetic),
  `transform.ts` (flip and turn geometry, resampling, the anchors' mapping)
- `static/stages/build/edit/tools/`: one record per tool (`hand.ts`, `brush.tsx` for restore /
  eraser / colour, `wand.tsx`, `lasso.ts` (and the arrows' nudge), `pencil.tsx`, `picker.tsx`,
  `anchors.tsx`, `transform.tsx`), `paint.ts` (the maths), `options.tsx` (swatch, combine), `types.ts`
  (the record and its `ctx`, documented there) and `index.ts` (`TOOLS` in rail order)
- `panel.tsx` `EditPanel`: the tabs are one list (`TABS`, with `DEFAULT_DOCKS`) and one part each;
  `editor_panel.ts` hands each its props as `parts[id]`, the dots as `dots`, the layout, the scope row as
  `head` and the save row as `foot`, so a new tab is one entry and one part. The docks themselves are
  `ui/panel_tabs.tsx` (`PanelTabs`, `ScopeRow`, `TabCap`, and the layout's arithmetic: `conformDocks`,
  `moveTab`, `showTab`, `shownTabs`, `laidOut` (one dock open); a solo tab's `soloDock`, `pickedTab`, `backToDocks` are
  `ui/panel_tabs_layout.ts`); the size anchor is `ui/anchor_grid.tsx`
- `libs/sprite-workbench/src/sprite_workbench/`: `edit.py` (EditStage), `layers.py` (layer kinds and
  the fold), `operations.py` (what a set can be made by), `work.py` (kept work), `resize.py`, `size.py`,
  `place.py` (each frame cut at its own place, frame-placer), `warp.py` (laid on a floor or a wall, or
  pulled to four corners, frame-warper) and `sequence.py` (the frames named, in
  order, frame-sequencer), three set operations the page has no button for, `anchors.py`, `compose.py` reads the same anchors
- `tools/background-remover` is the key; `tools/frame-sizer` is the measure, the normalise and the
  resize (`size.py`, `resize.py` here are facades; `size-frames` runs the same); `tools/sprite-packer`'s
  `anchors.py` is the anchors file and its checks (`pack-sprites` carries it too)
- `static/stages/build/normalise.tsx`
- Recolour: `colours.ts` (the open set's source and the preview on the canvas), `colour_over.ts`
  (the look laid on frames), `colour_acts.ts` (the two ends), `panel_colours.tsx` (the tab),
  `recolour_dialog.tsx`; shared with the recolour of one picture, in `static/shared/`:
  `colour_work.ts` (the state), `colour_math.ts` (OKLab, membership, a move), `colour_table.ts`
  (rename, lock, join, split), `colour_paint.ts` (the picture shown in a look), `colour_panel.tsx`
  with `colour_rows.tsx`; their rules are `style.css`'s; `sprite_workbench/colours.py` (the kept table, the
  `recolour` operation), `features/frames/recolour.py` (the family, the looks, the sets, the
  packs), `features/catalog/variations_made.py`; the arithmetic is `tools/sprite-packer`'s `recolour.py`.
  Tests: `libs/sprite-workbench/tests/test_colours.py`, `tests/frames/test_recolour.py`,
  `tests/e2e/frames/test_edit_recolour.py`
- Tests: `libs/sprite-workbench/tests/{test_edit,test_edit_work,test_size,test_anchors}.py`,
  `tools/frame-sizer/tests/{test_size,test_resize,test_cli}.py`;
  `tests/e2e/frames/{test_edit_panel,test_edit_methods,test_edit_resize,test_undo,test_anchors,
  test_anchor_shapes,test_character_size,test_edit_after_new_picks,test_pixel_pencil,
  test_edit_tools,test_edit_select,test_edit_context_menu,test_edit_work,
  test_edit_layers,test_edit_transform,test_edit_bg_preview,test_edit_bg_save_as,
  test_edit_method_help,test_edit_film_play,test_edit_filmstrip,test_edit_methods_refused}.py`;
  the model's arithmetic, in Node: `tests/ui/unit/{edit_layers,edit_history,edit_layout,edit_transform,colour_math}.test.ts`.

## Adding a tool
A tool is one record in `tools/`: its name, glyph and hint, its options-bar part, and what a
press, a drag, a key and an undo do (`down` returns a gesture that follows the drag). The editor
knows tools only through these records, and a tool imports nothing from the editor or the store:
it gets a `ctx` in groups (`tools/types.ts` says what each holds): `doc` (the frame, the targets,
`edit(frames, roles)` and `commit(session, label)`), `view`, `settings`, `selection`, `anchors`,
`ui`. A painting tool opens an edit session on the roles it changes (`cut`, `paint`, `paints`), writes the
target layers' pixels, says where with `touched`, and commits one step; a selecting tool goes
through `ctx.selection` (`pick`, `nudge`, `loop`). A new tool is a file there, a line in `TOOLS`,
its key in `stage_keys.ts` (`edit.tools`), its defaults in `settings.ts` `SETTINGS`, and a test in `tests/e2e/frames/`. The server never sees a
tool, only the layers it leaves.

## Adding a layer kind
An entry in `model/layers.ts` `KINDS` (channels, how one pixel is laid over what is under it,
how it starts, when it reads as untouched, whether a new source resets it) and the same kind in
`layers.py` `KINDS` (PIL mode, how it is folded, `follows_source`, and in `conform` what a frame
with no pixels for it starts as), plus its name in the `LayerWork` and `EditLayout` enums of the
schema. A page test pins its composite to the server's fold. The strip's `+` buttons and
`freshId`/`freshName` (`model/layout.ts`) name the kinds a person can add.

## Adding an operation
A set operation (the set's next version, or a new set made from this one, through the host's
derive) is a record in `operations.py`: its scope (`frame` or `set`), how it runs over the hand
work, how the version or the new set is named, marked and described (`version_words`, `made_mark`), its source's role in the lineage and the derive field its knobs come in.
`Studio.derive` and `frameset.DERIVED` read the registry. A frame's source operation (the key) is
also in `edit.py` `SOURCE_OPS`; one op type more in the history is an entry in `model/history.ts`
`OPS`.

## Decisions and open
- With AI (2026-12-17): the user picked *redraw frames with AI* and *choosing the redrawn frames* for the
  frame sets only. *This set › edit with a pipeline…* stays: it makes a new set. Open: the same switch
  on one picture and in assets; a redraw that keeps the frame's see-through.
- Tools as records (`tools/`), so adding one touches one file.
- Recolour (2026-11-14, canvas SxSWPBxr row F, F1 + F2 picked): groups by hue in OKLab, a look
  as moves per group, in place or as new sets. Open: a row's eye (a group's move switched off
  without losing it) was drawn and not built; the `ColorBox` offers the frame's colours and,
  since canvas 2026-11-16 LA, the saved palettes kept for every game; the filmstrip's tiles do not show the preview; the catalog has no *recolour
  it* for a variation whose sets are not all recoloured (`variations_made.lacking` answers which).
- Make from canvas 2026-11-15, 5B: the colours tab takes the whole column (a solo tab of
  `PanelTabs`). 5A moved the colour work's page modules to `static/shared/` and `Slider` to
  `ui/slider.tsx`, so a dialog of the host draws them. Open: *back to two docks* is for this
  showing only (the tab picked again takes the column again); nobody has asked for a tab that
  stays among the docks.
- Editor core (2026-10-25): asked whether the editor had a generic structure (layers, masks, tool
  interfaces, APIs), it had only the tool records; the user picked an internal model first, a
  layers panel later. Built in steps: operations as a registry, a source and a layer stack on the
  server and the page (both wire formats read), two generic op types, edit sessions and roles
  behind a narrow tool `ctx`, the anchors' placing work out of `index.js` (`placing.js`) and
  `index.js` split by concern (1642 -> 766 lines). Open: the op history kept across reloads.
- TypeScript (2026-11-04): the folder is strict `.ts`/`.tsx`. `EditStage` (935 lines) became
  `useEditorState` + `useEditor` and props-only parts taking `{ editor }`; each `make<Name>(env)`
  became module functions over a typed env; no function is over 50 lines. It found that
  `doLayout` stamped an op's `at` with the time, overwriting a remove's or a merge's insert index,
  so an undone remove or merge put the layer back on top. Fixed: a layout op's time is its `time`,
  and `at` stays the layer's place.
- Layers strip (canvas 2026-10-25): placements A (a fold in the sidebar), B (a strip between the
  picture and the sidebar), C (a chip on the options bar) and B2 (B on the left, asked for by the
  user) were drawn; **B2** picked, with one layout for the whole set (picked before the canvas) and
  **F1** (the eraser cuts through every paint layer, as before) over F2 (the active layer only).
  Not built from the boards: a mask's keep / cut pills on the colour brush (the restore brush and
  the eraser already paint a picked mask), "clear" on the delete key (it stays the selection's).
- Panel redesign: A (fold to a summary) built and merged; B tabs, C nodes, D contextual bars and
  E layers not picked then. On 2026-10-31 (canvas https://claude.ai/artifact/Yb8yx3ZZhxehEorkVy9zib,
  boards 9B and 9C) the user overturned the one-open-at-a-time fold of 2026-10-15: the panel is
  docks of tabs, Photoshop's way (9B), with 9C's tab contents (scope rows, method tiles, the anchor
  grid, before → after, the frames grid, timed history). Not built as drawn: 9C's extra *pick by*
  rules (colour, similar, inside, whole sprite) and *grow 1*, which edit does not have; the anchors
  row reads *this frame / checked / all* (the tool's *apply to*) where the board said *copy to:
  next / checked / all*, there being no "next" state; W × H is not linked; *reset checked* asks
  nothing, being undoable. Open: a splitter only between unfolded docks; the method tiles ask the
  server once per method.
- Resize and remove background make a new linked set (since 18a4a42), never an in-place edit.
- Kept work (2026-10-25): the hand work lived only in the tab, so a set reopened the next day
  started from its frames, and its save wrote 13 cleaned cutouts back to their sources. Of
  reopening from the cutouts, keeping the work on disk, a new set per save, or only refusing the
  overwrite, the user picked keeping the work: cutouts are only ever an output. The op history is
  not kept across a reload (one "kept work" op stands for it).
- Character size moved from the panel to the strip over the filmstrip (4c324f1), with a measure
  switch; its knobs live in the normalise dialog.
- Anchors: shapes and clearing (6ed1f0d); the shape row is always in the options bar (eb9d29d);
  outlines as drawn, convex optional, and the fold as a list of marks (2c0b096).
- Pixel pencil: A (a tool in the rail, the grid in the zoom box) built; the "pixel mode" switch (B)
  was not picked. A pencil stroke is one history step that can change mask and paint together
  (one edit session's patch); erasing clears both. `[ ]` step the pencil through its sizes (1-4, its own
  `onKey`), where for the brushes they size the brush.
- Background-removal method picker: dropdown (A) and compare grid (C) built; the tiles (B) came
  later with the panel's 9C, in the dropdown's place.
- Selection (canvas 2026-10-24): C, a fold in the panel, built; A (a select tool in the rail with a
  floating action bar) and B (a selection menu in the options bar) not picked, nor the panel
  redesigns P1-P3 (tabs, an icon dock, one scrolling inspector): the folds stay. Fold heads lost 4 px
  so six fit with background open. Then, more like Photoshop (canvas row W/L/S/K): W1, one magic
  wand that selects (the magic eraser goes), with the lasso, ants, the chip's ✕ and Photoshop's
  keys, built; W2 (a wand with an erase | select mode) and W3 (wand and eraser in one rail slot)
  not picked. Open: picking the kept outline colour by hand, a rectangle marquee.
- Right-click menus (canvas 2026-10-25): B (a list headed by the pixel's colour), D (filmstrip tile)
  and E (anchor mark) built; A (a plain list) and C (radial) not picked. The pencil's right button:
  R2, a still click is the menu and a drag erases; R1 (the menu always) and R3 (shift+right) not
  picked. Not in the menus as drawn: opening a tile in the frame viewer (edit has none) and renaming
  a point (it needs a dialog).
- Colour pipette: P2, inside the picker beside the hex, built; P1 (beside every swatch) and P3 (both,
  plus Chrome's screen eyedropper) not picked.
- Item history (lineage): A built; B, C open. See [assets](assets.md).
- Colour picker: C (square + H/S/V sliders + the frame's colours) built as the shared
  `ColorBox`, drawn by hand rather than with iro.js, whose single SVG stack has no room for a
  number beside each slider. A (square + hue) and B (wheel, foreground/background pair) not picked.
- Picker nearby shades (Aseprite-style): chips in the options bar (B) built with the tray of every
  shade (B2); the loupe at the pointer (A), the hold-to-open ring (C) and the lightness ramp (B3)
  not picked. The tray is anchored with `useAnchoredList`, as the colour box's popup is. Open:
  merging shades into one colour, and feeding the grouping into `ColorBox`'s *in this frame* list.
- 2026-10-26, UI consistency canvas (https://claude.ai/artifact/CuWEhZbkfKfDPbBHTzbjJc), board 3
  (I2, S2, N2, L2): the anchors fold's *no marks on this frame* is an inline `EmptyState`; the
  canvas waits with *reading the frame…*, the steps with *reading the steps…* and the heights
  with *measuring the frames…*, all `Loading`.
- 2026-10-30, transform (canvas https://claude.ai/artifact/Yb8yx3ZZhxehEorkVy9zib, 11A + 11B
  built): a tool on the rail and the same operations in the frame's and the filmstrip's menus.
  Keys: `shift+H` / `shift+V` (Aseprite's; `h` is the hand) and `ctrl+[` / `ctrl+]` (plain `[ ]`
  size the brush). The turn happens on the page and its result is sent as the frame's source, not
  replayed on the server, so the saved frame is the one shown. A set keeps one size: grow canvas
  grows every frame to the largest, centred (sprite sheets want one cell). `ContextMenu` grew
  submenus for it. Open: *undo its hand work* does not take a turn's anchors back; the history panel's jump
  is per frame, not by group.
- 2026-11-16, TODO canvas (2), EA: the stage edits one picture of the assets through a working
  set of one frame rather than a second editor or a picture mode in the routes: every tool, the
  history and the save work as they do on a set. The set is dropped as the page leaves; a page
  closed with the window leaves it behind (`picture-<id>`, removable like any set, made again
  over the next time). The crop is a box laid on as the picture is kept, since a set keeps one size
  and the stage crops only the set (crop…, below).
- 2026-11-18, TODO canvas 2026-11-18-b, S1 + S3: the edit page of one picture gained *match size
  to…*, laid on at keep like the crop (the server measures the saved frame again, so turns made
  after choosing it are fine); the normalise dialog gained the target *a frame*.
- 2026-11-30, frame sets TODO canvas, C2: *crop…* cuts the set to one box as a derive (`op:
  "crop"`, the operations registry), so it is the set's next version (ADR 0004) or a new set like a
  resize. The pixels are frame-sizer's (`frame_sizer.crop`, `size-frames --crop`); the box of
  several frames is their union, so a run keeps one cell. Hand work is baked in before the cut and
  the anchors are moved with it; a compose's layer offsets are not. Only every frame cropped may
  take the box's size; some frames are scaled back or centred in the set's. Open: a new set made
  from a crop does not carry the moved anchors (a version does).
- 2026-12-19, TODO canvas, D19: crop is a tool of the one set: the frame on a stage as large as the
  dialog allows, the strip under it, the decisions a 320 column; *after the crop* is three short
  words, the chosen one said in full under them; the title names the set.
- 2026-12-19, TODO canvas, D20: normalise is a tool of the one set; its table gained *all ·
  rescaled*, and the foot says why when nothing would change.
- 2026-12-21, edit page review (canvas https://claude.ai/artifact/6rWxswnqEiCdUcnMXLvfmu): the filmstrip
  A (one head, captions under the pictures) over B (a lane of heights) and C (the old strip put
  right); the panel P1 (the docks kept, one open at a time in a low window) over P2 (one column); and
  the bars and canvas whole. The size strip, the frames tab and the tools' *apply to* went into the
  strip's head and the one *work on* row. *save & continue to sheet* became *save v<n>*, then *open the
  sheet*: saving and leaving are two acts. Left alone: the set bar (since 2026-12-22 under the editor's tabs, [build](build.md)), the
  layers list, the tool order, the crop and normalise dialogs, and what *with AI* asks.
- 2026-12-23, canvas size (canvas https://claude.ai/artifact/Di8q9DxePdiLxT9pAM7rms): A, a tool with its
  numbers in the size tab, over B, a dialog. It is set on the page like a turn, not derived like *crop…*,
  so it undoes with the hand work and is saved with it. *Clear the selection* became *deselect* and
  moved to the head of the selection's rows in the frame's menu, where it had not been found.
- 2026-12-25: a save no longer asks *keep the old one / replace* over the cutouts of the save
  before, the user agreeing. Every edit save is the set's next version, so the earlier cutouts are
  safe as theirs, and the question sounded like losing work on a button reading *save v6*. As for a
  pick; a sheet and a preview file, which have no versions, still ask.
