# Compose (the layers place)

The rail's *layers* place (build places rethink canvas 2026-11-17). Its id is still `compose`, and an
old `#/projects/compose/...` address still opens it (see [shell](shell.md)). Layering **makes a set**:
the way out is *make a set of it…*, no longer a composed animation file or a catalog scene.

**Names.** The place is *layers*, and specs and the guide call it and its step that. Its step's id
is `compose` (the stage, its routes, `compose.json`), and the address and the code name the step
*scene* (`#/projects/layers/scene`, `app/steps.ts`), as some of the page's words still do (*a
scene is made on a sheet*, the catalog's *open in scene →*). *Scene* in prose is the catalog's
entity alone ([catalog](catalog.md), *scenes*), which layers no longer makes.

## Purpose
Sprites attached to one animation of the open set's saved sheet (a weapon on a hand), each moving
on its own frames, and the animation they make together. The **base** is a sheet animation
(`fox-run › run`): its frames in its played order, at its own milliseconds and loop. A layer rides
a **point** of the base (the `hand` placed in edit's anchors tool) by its own **grip** (its pivot,
or a point of its own). The server works out where every layer stands on every played position;
the page only draws it, so what is drawn is what a save encodes. Compose borrows animate's plan
and encoder. The base's frames are the ones the sheet is packed from (where the anchors are),
served by played position (`compose/base/{i}`, `compose/base-thumb/{i}`).

A catalog character's attached item (docs/spec/catalog.md, *Variations and items*) is the same
idea kept as data rather than drawn: its slot names the point (`hand`, `shoulders`, ...), the
item's `grip` is its grip and the slot's layer says in front or behind. Compose does not read
items yet; an attachment is not composed or exported per frame (docs/next-steps.md).

## What the person sees
- **Opened from the catalog with a base**: the catalog's *open in scene →* (a reel sprite's menu
  and hover action, the slot player) opens the set the slot's sheet was saved from, in its project,
  and lands here with the slot's sheet animation as the base. The host chooses it as the header
  would, with `PUT /compose/layers` (the layers and holds as they were, `base` the animation)
  before the step shows (`app/navigation.ts`, `openFrameSet` with `lineage.base`), so undo here does not
  reach it; a name the sheet does not carry leaves the base as it was.
- **No sheet yet**: *a scene is made on a sheet* with *back to the sheet*. Every route but the
  state is refused (409) until the sheet is saved.
- **Header**: titled *layers*; its button is *make a set of it…*, a `NameDialog` (*set name*,
  `<sheet>-layered` to start) that draws every composed position, the base with its layers on
  (`ComposeStage.drawn_frames`), into a new frame set made from the open one and opens it in edit
  (`POST /build/layers/make-set`; its history says *layered from*). *on `<sheet>` ›* picks the base among the sheet's animations (each with its frames
  and pace); the count reads positions · ms · size · layers.
- Knobs: the timing only. It is the base animation's own (*run's own · 7 · 12 fps · loops*, with *change it on the sheet →*); fps,
  loop, reverse and boomerang come back only when the sheet has no animation and the base is
  every frame of it (*make an animation on the sheet →*). With holds it adds *N positions held here*.
  The timing plays the preview; the new set is frames, untimed.
- **Layers strip** (canvas 5B, the shared `LayersStrip`, edit's and the board's too): one list,
  top drawn last, with the **base** a row like the others (the base frame's thumbnail, *base*,
  *sheet › animation · N frames*). Any row drags to a new place, the base included: a layer
  above the base stands in front of it, below it behind. A row is a thumbnail, the layer's
  **name** (its id until renamed; double-click or F2 types over it, the id stays the key) and a
  line: *on `<point>`*, its window, its opacity under 100 % and its blend (a shadow's *under the
  base*, a gone one's *its set is gone*); the source is the pick's title. Then a **lock**: a
  locked layer is not dragged on the preview nor nudged by the arrows (the inspector's fields
  still move it); and the **eye**: a layer's hides it, the base's hides the base in the preview
  only, alt+click shows that row alone (a *showing only …* note with *show all* over the
  preview; neither is saved). The head's `+` and the foot's *+ layer* open the source drawer,
  *+ shadow* adds the shadow (one per base set) right under the base; up to 8 layers, at most 96
  played positions. The foot's *opacity* slider is the selected layer's own (`opacity`, what a
  frame without a key shows). Right-click a row (or the foot's ⋯) for its menu, headed by its
  name: rename (F2), duplicate (ctrl+J, a copy right above it), replace the picture…, bring to
  the front (`}`, shift+]), send behind the base, show only this (alt+click), remove. One hint
  line under the strip. A layer whose set is gone stays in the document, shown as gone.
- **Source drawer** (the strip's `+` or *+ layer*, or *replace* in the inspector or the menu): tabs *sheets* (first: every
  saved sheet's animations, grouped by sheet, each with its frames and pace; a layer from one
  plays at its own timing, mode `time`), *assets* (the host's
  renders and library through the shared inline picker, `pickers.md`; several pictures numbered in pick order become one layer), *frame sets*
  (first frame shown; a strip picks the window of frames, click starts it, shift-click ends it) and
  *file*; *ride* picks the point. Picture files dropped on the preview, or the drawer, add a layer.
- **Player**: base and layers drawn where the server says. Under it the **view row**, the sheet
  animations' own (`ViewBar`, canvas MLVWGWDS26dGAm4NevsYAT, V1): `Transport` (a frame back, play /
  pause, a frame on, its counter `1 / 8`) is the scene's one play control (the head keeps only
  *save composed animation*, and space plays and pauses anywhere in the view, sheet canvas P2);
  then *speed* ½× 1× 2× (only how fast it plays here), *zoom* fit 1× 2× 4× (fit: the largest whole
  zoom in 640 × 300; past the box it scrolls), *onion skin* (the position played before, layers and
  base, at 25 % beneath), *pixel grid* (from 3×), *behind* checker / dark / light, *show the point*,
  and at the row's end what a drag does, a `Segmented` *move | turn*. Speed, zoom, onion skin and
  grid are remembered for the person (`compose.view.*`), behind for every player alike
  (`anim.behind`). Any row of the strip drags with an accent line where it lands (`useReorder`), and
  alt+↑/↓ moves the focused row a place. Tools: *move* (drag the selected layer
  on the frame in view) and *turn* (rotate clockwise about the grip). Arrows nudge (shift = 5 px),
  Del lets it follow the hand again, ctrl+d copies the previous frame's key; a locked layer
  says so in the hint instead. *Show the point*
  draws the point it rides.
- **Inspector**: duplicate / replace / remove, the layer's set and its frame window, the point and grip, its place on the frame in view, and how its
  frames line up with the base (see modes). A change applies to **this frame**, **from here**, or
  **all frames** (`SCOPES`). Its **look**: *blend* (normal, add, multiply, each with a line on what
  it does) and *opacity %*, which is keyed like a place, by the scope.
- **A shadow under the base** (*+ shadow* in the strip's foot, one per base set): a soft dark
  ellipse drawn under the base's feet, no picture needed. Its inspector: *size %* (of what the
  base draws), *softness px*, *shrink as the pivot rises*, opacity, and a nudge; it starts behind
  the base (the row right under the base). It stays on the ground line of the lowest frame, so
  a jump leaves it on the ground, smaller. The strip and the timeline draw it as a small ellipse.
- **Timeline**: first **what plays**, the sheet's own (`PlayedSequence`, U2), drawn from the
  plan's `animate`: a segment per played position as wide as it lasts (or the pictures), a
  dragged playhead and a peek, and a held position marked with an `--accent-warn` foot. Its
  pictures are the base's frames (`compose/base-thumb`): the server keeps no small picture of a
  composed frame. Under it one column per composed position; rows for the base frame, how long it plays
  (held ones in the accent), the layer frame, where it was moved (a key), and in front or behind (a frame's `z`,
  which takes it to the other side of the base on that frame only). Frames and positions are numbered from 1, like
  everywhere else on the page: the inspector's *from position*, *position N shows* and its
  frames, and the timeline's labels too (the document keeps them from 0).
- **Hold** under the timeline (`HoldRow`, shared with the sheet): *position k plays [ms]* holds the
  position in view longer (empty plays it as the base does; the base's ms is the placeholder, the
  box in `--accent-warn` while held), *×2* doubles it; `h` doubles it too and shift+h lets it go,
  with or without a layer selected. Typing undoes as one step, each key as its own.
- **Loop seam** (`SeamCard`, the sheet's): when the composed loop jumps where it starts again
  (`plan.animate.seam`, between composed positions), *position 14 to 1 differs by …*, *show the
  seam* (the last position), *it is fine* (for this visit; not saved), and *play there and back*
  only where the scene times its frames itself (a base that is every frame of the sheet).

## Document (`compose.json`, one per base set)
`base` names the sheet animation the layers ride (left out: the sheet's first). Keys may name
any frame of the sheet, so they outlive a change of base; a later `at` moves back onto a shorter
base's last position. Layers with `id`, `set` (a project set, `anim:<name>` for an animation of
the open sheet, `anim:<set>:<name>` for another set's, or `image:<name>`), `use` (optional `[first, last]` window
of the set's frames; `start` and `pin` count inside it), `name` (optional, up to 40, what the page
calls it), `to` (point), `grip`, `mode`, `speed`, `start`, `at`, `before`, `after`,
`pin`, `between`, `missing`, `order`, `flip`, `visible`, `lock` (the page's only), `dx`, `dy`, `rot`, `blend` (`normal`, `add`,
`multiply`), `opacity` (0-100), and `frames`: keys named by the base frame's file stem (so numbers
survive a re-sorted folder), each `{dx, dy, rot, opacity, z}`. `set` `shadow:` is a drawn shadow:
`to` and `grip` are `pivot`, and it has `size` (10-400 %), `softness` (0-64 px) and `shrink`.
- The stack: `layers` are drawn first to last, every `behind` one before every `front` one, the
  base between the two, so the list's order and `order` together are the strip's order (the
  base's place in it is where `behind` ends). `compose.stacked` keeps them so in `clean` and on
  `read`, moving the behind ones first in their order; a document from before (`order` mixed
  through the list) draws as it always did, since the two sides were drawn apart then too. No
  version change: version 1 documents read the same.
- Feet: a frame's pivot when edit marked any on the set, else the bottom middle of its pixels;
  a shadow is centred under them on the lowest feet's line, `SHADOW_FLAT` as high as it is wide,
  `SHADOW_ALPHA` dark, and with `shrink` narrower by how far the feet rise against the base's
  height (to `SHADOW_LEAST` at most). A plan row of a shadow carries `shadow: {width, height,
  softness}`; every row carries `opacity` and `blend`.
- Blends are the browser's: `add` is `mix-blend-mode: plus-lighter` (the light of both, summed)
  and `multiply` is `multiply`; `compose.blended` does the same arithmetic on save, so the preview
  is what is written. The player's box is `isolation: isolate`, so a blend never reaches the
  checker behind it.
- Modes: `time` (*own timing*: a sheet animation's milliseconds against the base's, from `start`,
  `speed` times as fast; each position shows the frame playing as it begins, over as many base
  cycles as it takes to come round again; without both timings it runs a frame a position),
  `runs` (cycles at `speed` frames a position; the animation is as long as both take to line
  up again), `fit` (its frames spread over the base's positions), `once` (plays from position `at`
  then rests: `before` / `after` are `first`, `last` or `hidden`), `pin` (each position names the
  frame it shows; null hides it).
- `holds`: `{"<composed position, from 0>": ms}` (10 to 60000), the scene's own: a position plays
  that long in the composed file and the layers file, while the sheet's animation, game export and
  other scenes keep the base's timing. Over a base with no animation the holds go over the fps knob
  and count positions before reverse, as animate's do. A hold past the composed length is kept and
  plays nowhere. `PUT /compose/layers` without `holds` keeps them; `{}` lets them go.
- A frame without a key follows the hand with the layer's own offset; between two keys it is worked
  out (`between`: `hold`, `linear`, `ease`; `missing`: `hold`, `interpolate`, `hide`).

## State
- Every edit function in `compose_model.ts` returns a new document, never touching the old one,
  so undo holds the previous (`useHistory`). Each change is `PUT /compose/layers`, which checks it
  (`compose.clean`) and answers the state plus a plan.
- Composed frames are drawn into a cache folder (`<output>/compose/<set>-drawn/`) only when the
  document, resample or any source file changed; animate's stage then times and encodes them.
- Each position plays as long as its base frame does in the base animation, or its hold, and the
  file loops as it does (`ComposeStage._timed`, which hands the holds to animate as its `holds`).
  A stretched position only plays longer: a `time` layer is still sampled where it begins.
- Save writes `anims/<set>.<animation>-compose.<ext>` and a `.layers.json` beside it (the sockets
  for an engine that puts the layers together itself, naming the sheet and the animation, with
  `durations` per composed position, holds included, unless the file is reversed or boomeranged); it
  refuses an existing layers file unless overwrite is on. The layers file keeps each layer's
  `blend`, `opacity` and a shadow's numbers, for an engine that lays the layers itself.
- The save also copies the file, its manifest and its layers file into the library's `anims/`
  (named `<game>-<set>.<animation>-compose.<ext>`, as animate's preview files are) and keeps it as an
  animation entry (`BuildFlow._record`, op `compose`, *composed from* the set; its provenance names
  the sheet `animation` it rides; the `composed` activity event as before). A save with overwrite
  on replaces its own earlier copy (the copy's layers file names the same base, sheet and
  animation, `_composed_here`); another file of that name stays, and `note` says so. No catalog
  slot is filled with it: a scene points at it once the person says which. The answer carries
  `set`, `library_copy`, `note` and `library_id`.
- The page no longer saves (`compose/save` stays in the API for the agent tools and old
  callers); the scene dialog (`compose_scene.tsx`) is gone.

## Routes
`libs/sprite-workbench/.../web/routes/compose.py` (under `/build`): `compose/state.json`,
`PUT compose/layers` (`{layers, base}`), `compose/base/{i}`, `compose/base-thumb/{i}`,
`compose/layer/{name}/{i}` (a sheet animation's frames in its played order), `POST
compose/images/{name}` (one picture, the request body, as the next frame of `image:<name>`),
`compose/plan`, `compose/save`; the app's `POST /build/layers/make-set` (`{name}`).

## Code map
- `static/stages/build/compose.tsx` (page, keys: the `compose` scope of the keymap, rebound in
  settings › keys: `h` hold, `shift+H` release, arrows nudge the layer (fixed; shift 5 px), Del
  lets it follow the hand, ctrl+D copies the previous frame's placement, F2 renames the layer,
  ctrl+J duplicates it, `}` brings it to the front, space plays and pauses, undo and redo; the
  loop is `lib/player.ts`'s `usePlayer`, its control `shared/anim_play.tsx`'s `ViewBar` (`Transport`
  and the view); what plays, the seam and the preview file are animate's `animate_seq.tsx`,
  `animate_seam.tsx`, `animate_file.tsx`, the hold `holds.tsx`; the shift nudge is a knob,
  settings › behaviour; save; the strip's rows and menu), `layers_strip.tsx` (the shared strip,
  props only; `compose_model.ts` has the stack's arithmetic: `BASE`, `stackOf`, `restacked`,
  `moved`, `toFront`, `behindBase`, `nameOf`),
  `compose_model.ts`, `compose_state.ts` (the page's hooks), `compose_rows.tsx` (the strip's rows and menu), `compose_inspector.tsx`,
  `compose_player.tsx`, `compose_timeline.tsx`, `compose_sources.tsx` (drawer), `compose_strip.tsx`;
  `edit/pills.tsx`. The drawer's gallery tab is the host's `stages/build/compose_gallery.tsx`, passed
  to the page as `Gallery`.
- `libs/sprite-workbench/src/sprite_workbench/compose.py` (maths and `ComposeStage`),
  `anchors.py`, `animate.py`
- Layer sets come from the host's frame sets (`get_layers` in sprite-workbench's `web/deps.py`);
  other sets' sheets from its `sheet(name)` (asset-workbench's `features/frames/layers.py`).
- Tests: `libs/sprite-workbench/tests/{test_compose,test_compose_routes}.py`;
  `tests/e2e/frames/test_compose_sheet.py`, `test_compose_blend_shadow.py`,
  `test_compose_layers_strip.py` (the stack, rename, lock, menu, solo), `test_animate_view.py` (the
  view row, what plays, the seam); opened from the catalog with a base,
  `tests/e2e/catalog/test_catalog_playing.py`; the save's library copy,
  `tests/catalog/test_catalog_routes.py`; *make a set of it…*,
  `tests/e2e/catalog/test_catalog_scenes_play.py`.

## Decisions and open
- 2026-11-13, scene + sheet animate controls canvas (https://claude.ai/artifact/MLVWGWDS26dGAm4NevsYAT),
  U + V1 picked: one animate block on the sheet and the scene. The scene gained the view row
  (V1, a row rather than V2's menu), what plays, the loop seam and the preview file's knobs; the
  hold field and keys became one shared piece the sheet has too. Page only: the plan already
  answered the sheet's whole timing. Who owns the scene's timing (row A) was not picked; the
  read-only *timing: idle's own* line stays.
- 2026-11-13, the same canvas, C1: a composed animation is kept in the library like animate's
  preview files, and offered to the catalog as a scene after the save. The page's change was the
  save handler's alone (`useSceneOffer`); since 2026-11-17 the page no longer saves, so the offer
  is gone.
- 2026-11-03, sheet canvas (https://claude.ai/artifact/3PjAwHLG25CyARCxCUSrWx), P2: the head's
  text play / pause went; `Transport` under the preview is the one control, as in animate, the
  sheet's play view and the frame set viewer.
- 2026-10-30, canvas C2: an animation of frames another set brought to the sheet (`sets` in the
  atlas) plays them from that set's folder, and holds by that set's anchors when all its frames
  are one set's. Since the sheet canvas (O1) the open set's frames need not come first: the atlas
  marks them `own`.
- 2026-10-29, reel canvas https://claude.ai/artifact/4BRtyJ7PBrVyhVkbZQGqRV: the catalog's reel
  opens an animation here as the base (*open in scene*). The base is written to the document
  before landing rather than passed in the address, so a reload keeps it and the page needs no
  new parameter.
- 2026-10-23, canvas *pack · animate · compose*, board D (redrawn on 9527a2f): compose rides a
  sheet animation, and a sheet animation is a layer source at its own timing. A layer is sampled
  at the base's positions, so a frame of it shorter than a base frame can be skipped.
- Shipped as 9785ea3. The attach-layers canvas had A / B / C layouts plus D / E / F drawn with
  nothing picked at the time; the built page is its own take, so ask before reshaping it.
- 2026-10-25: a scene position can be held longer. Holds are compose's own (not written to the
  sheet's animation) and only stretch a position; inserting repeated positions or freezing one
  layer were not picked. No canvas: one field, ×2, `h` and a timeline row.
- Imported pictures live in `<output>/compose/<set>-images/<name>/` (`WithImages` in `compose.py`),
  uploaded from the page so a layer outlives the gallery; not removed with the layer, since undo
  may bring it back. A plan row's `child` counts inside the window, `file` in the whole set.
- Gallery pictures are taken as already cut out. Not built from the canvas: live preview of a
  hovered picture, dragging from the gallery tab (only files drop).
- 2026-11-01, compose layers canvas (https://claude.ai/artifact/1XifN6anxgxS2YauT41kdS), board
  5B (*strip + menu, base is a row you move past*): the layer list is edit's strip, made one
  shared component; the base is a row, so front and behind are where a layer stands against
  it, not a per-layer switch. The stack stays in the document as the list's order plus `order`
  (the base's place), not a new field, so old documents and the per-frame `z` work as before.
  `remove` in the menu does not ask (undo brings it back), so it has no `…`; Del stays *follow
  the hand again*, so remove has no key. The base's eye and solo are the page's, not saved.
- 2026-10-26, UI consistency canvas (https://claude.ai/artifact/CuWEhZbkfKfDPbBHTzbjJc), board 3
  (I2, S2, N2, L2): a set with no saved sheet is an `EmptyState needs` page (*a scene is made on a
  sheet*, *back to the sheet*), the player with nothing to show an `EmptySlot`, and the set is read
  with *reading the set…*.
- 2026-10-30, generate + compose ideas canvas (https://claude.ai/artifact/RDb7iQSugTfJyhZZPWK6D7),
  board C5: blend and opacity per layer (opacity keyed by the scope), and a shadow layer kind
  drawn from the base's feet. The shadow is a button beside *+ add layer* rather than an item of a
  menu: the drawer is where pictures come from, and a shadow has none. Blends are the two a
  browser has and a save can match exactly (`plus-lighter`, `multiply`); screen and overlay were
  left out. numpy is sprite-workbench's own dependency for the blend arithmetic.
- A sheet animation that is a flip (canvas C6) is not offered as a base or a layer: it plays
  mirrored copies with no frame file of their own; a layer's own *flip* mirrors one here.
