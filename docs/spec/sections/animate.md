# Animate (the sheet's animations)

## Purpose
A saved sheet carries many **named animations** (idle, run, attack), each its own frame list and
timing, the way Godot's SpriteFrames and Aseprite's tags do. They are made in the
[sheet step](pack.md)'s *animations* view, on the sheet's own frames (cut out at their atlas boxes
and put back at their offsets), so trim, snap and padding are what the game gets. An animation is
stored by name in the sheet's atlas (`sheets/<set>.json`, `animations`), and the engine files
beside the sheet are written again to carry every one. A gif, apng or webp of one is an optional
**preview file**, `anims/<set>.<name>.<ext>` with a `.json` naming the sheet and the animation.
Nothing is encoded to show it: the page plays the sheet's frames at the durations the atlas will
store; the server mirrors `write_animation`'s arithmetic (gif's rounding included).

## What the person sees
- With no saved sheet: *animations are made on a sheet* and *back to the sheet*. Every route but
  `state.json` answers 409 (`no saved sheet yet; pack it first`).
- **List** of the sheet's animations (name · frames · ms · loops), *+ new animation*, and
  *duplicate "X"*. An animation changed and left unsaved keeps its draft and shows `•`. The drafts are held for the
  session (`animate_held.ts`, `sessionStorage` per sheet, as pick holds its selection), the one
  being edited as it changes: a reload puts them back, dots and all. A draft is let go when it is
  saved or its animation removed, and all of a sheet's when the sheet has another number of
  frames than they were made on. Undo history does not survive the reload. A row
  drags into another place by its grip (`ReorderList`; alt+↑/↓ on a focused row): the atlas keeps
  the new order (`animate/order`) and the engine files follow; what each one plays does not change.
- **Editor**: the *name* (letters, digits, space, `_ . -`, up to 64; a name another one has, or
  has but for case, is refused, `animate.name_taken`; a device name (`nul`, `com1`) is
  `animate.name_reserved`), the summary (played · ms · loop), **save to sheet**. The head has no play: under the
  player its **view row** (`ViewBar`, canvas MLVWGWDS26dGAm4NevsYAT, V1, the layers place's and the
  lightbox's too): `Transport` plays, pauses and steps (space plays and pauses anywhere in the
  view), its counter reading `6 / 11`; then *speed* ½× 1× 2× (only how fast it plays here, not the
  timing), *zoom* fit 1× 2× 4× (fit: the largest whole zoom in 640 × 300; past the box it
  scrolls), *onion skin* (the frame played before at 25 % beneath), *pixel grid* (from 3×) and
  *behind* checker / dark / light, then the pass the counter is on. Speed, zoom, onion skin and grid
  are remembered for the person (`animate.view.*`), behind for every player alike
  (`anim.behind`). Timing knobs:
  fps *or* a per-frame duration *or* `durations`, `holds` (`last=400`, `5-8=200`: positions in the
  animation, counted from 1 like every frame on the page; the builder counts from 0, so the page
  shifts a hold down when it sends it and up when it opens a saved one), loop (0 forever), reverse, boomerang.
- **Hold** under *what plays* (`HoldRow`, the layers place's too): *position k plays [ms]* for the frame
  playing now, k its place among the frames the animation is made of (as the holds knob counts,
  before repeats and runs, so it can differ from the counter); the frame's ms is the placeholder,
  *×2* doubles it, `h` doubles it too and shift+h lets it go. Each writes the holds knob: the
  position's own `k=ms` is taken out and the new one put last, so it wins over a range that covers
  it (shift+h then leaves the range's hold). *as the timing says* (on a held one) lets it go too.
- **Each step plays** under *what plays* (`StepTimes`, `animate/animate_steps.tsx`; build places
  rethink canvas 2026-11-17, the layers place's timeline rows moved here): a column per played step, its
  picture and how long it plays (`.tl-hold`, held ones in the accent). A click puts the playhead on
  that step, so the hold row says it; shift-click chooses more steps beside the one in view (a
  plain click lets them go), and the hold row then says *steps 6, 12 play* and writes one `k=ms`
  per frame among them.
- **Sheet strip** under the player: every frame of the sheet, the animation's own in the order it
  plays them in the places they take (a frame left out keeps its place). A `Segmented` *frames |
  runs* over it says what a click does, with a hint beside it.
  - *frames*: a click puts a frame in or takes it out (at least one stays; a frame put in takes its
    place on the strip); an included frame's `+` / `-` sets how many times it plays where it
    stands (`--repeat`); an included frame drags to play elsewhere (`useReorder`: it fades, an
    accent line marks where it lands; alt+←/→ on a focused tile). While the order is not the
    sheet's, a line under the strip reads *drag a frame to play it elsewhere: 1 2 7 3 … · the
    sheet does not change*. A run the new order turned round is kept the right way round; one it
    ran into another is let go.
  - *runs*: the steppers hide; a click starts a run and a second click ends it (the run is made at
    ×2 and selected), the first frame clicked again lets go, and a click on a run's outline selects
    it (or lets go of the one selected).
  - Esc lets go of the frames picked, then of the run selected. The tile playing now is scrolled
    to, along the strip only (the page does not move, and a menu open over the strip stays open).
- **Runs**: a stretch of frames played several times over, one pass after another. Shift-click two
  frames to pick them (a dashed outline; in *runs*, two plain clicks), right-click for the strip's `ContextMenu`: *play 3 – 6
  more than once* (a run at ×2), *loop 3 – 6 until the game says*, *take 3 – 6 out*. A run is an
  outline round its tiles badged `3 – 6 ×3`; clicking the badge selects it, and the selected one has
  two drag ends and a row under the strip: *run 3 – 6 · 4 frames*, a `Segmented` ×2 ×3 ×4 (and its
  own count past 4) / *until the game says*, *play the end* (for the loop), *take the run off*, and
  what the engines get. Runs may not overlap. The counter adds the pass (`frame 5 · pass 2 of 3`,
  `in the loop · pass 4`).
- **What plays** (sheet canvas S7), under the player and its `Transport`: the plan drawn as it
  plays, a `Segmented` *timeline | pictures* (remembered for the person, `animate.what_plays`).
  - *timeline*: a segment per played position, as wide as it lasts; a run's passes tinted
    (`--accent-info-bg`) and labelled above (`2 – 4 ×2`, `… until`), a pass's seam marked, the
    selected run outlined; a playhead that drags (and ←/→ on the focused bar, a slider), and a
    peek on hover (the frame's thumbnail, `frame 5 · 80 ms`), a scale of ms under it.
  - *pictures*: the played frames as thumbnails, each run's pass in a group of its own
    (`2 – 4 ×2 · pass 1`); the playing one is outlined and scrolled to (along the row only).
  - A mono caption: the played frame numbers (a run's tinted, the playing one marked), then
    `· 9 played · 720 ms`.
  - A click (or a drag on the timeline) moves the player there and pauses it. On *runs* a click on
    a run's segment or group also selects that run, as on the strip; on *frames* it only moves the
    playhead. Esc lets go here as on the strip. It follows the runs as they are made, changed and
    taken off, since it draws the plan the server answers.
- **runs** field beside holds: the same runs typed, frames numbered as the strip numbers them,
  `3-6x3, 8x2`, and `x0` for until the game says. It and the strip follow each other; a typed line
  that does not read is said on leaving the field and put back.
- **Until the game says**: one run per animation may loop until the game moves on (a jump's hang).
  The player then goes round the loop until *play the end*, plays the end and starts over; the
  summary reads `start 2 · loop 4 · end 2`; the loop knob is off (the loop part loops, the start and
  end play once); reverse and boomerang are refused with it (`animate.until_turns`). The seam card
  and mark are the loop's own (its last frame back to its first), without *play there and back*.
  Saved, it becomes three animations in the atlas, `<name>_start` (plays once), `<name>_loop`
  (loops) and `<name>_end` (plays once), each with `part_of: <name>` and `part`; the knobs are kept
  on the loop part. The list shows them as one row (*6 frames · start, loop, end*); renaming,
  saving and removing work on the three. It has no *+ flip of* (`animate.flip_of_parts`), one with
  flips cannot be split (`animate.parts_flipped`), and its preview file is not offered.
- **Loop seam card** (`SeamCard`, the layers place's too), as before: *show the seam*, *play there and
  back*, *it is fine*.
- **Preview file** (folded): format, scale, resize, resample, background, gif colours and dither,
  webp lossless and quality; *write gif file* once the animation is saved. These knobs are
  remembered (`animate.file`) and are not part of the animation.
- *remove "X" from the sheet…*, asked first as every remove is (the host's `RemoveDialog`, through
  `api.askFirst` with `remove`; `animate_remove.ts`): *goes with it* counts the flips of it, and
  under the warning line it names what stays and is left without it: each catalog slot that is
  this animation of the set's sheet (*catalog slot Fox › walk left*) and the set's layers document when
  its layers ride it. The button waits until those are read; a read that fails names nobody. A flip
  asks the same way.
- **Flips** (canvas C6): *+ flip of "X"* under the list makes `X_left` (or `X_up`), a flip of `X`.
  Its editor has the name, *mirror* (left – right / up – down), the line *timing, holds and loop
  follow "X"*, and a player that plays `X`'s frames mirrored; no knobs and no strip. The list row
  reads *flip of X · left – right*. A flip of a flip is not offered; removing `X` removes its flips.

## State
- Stored in the atlas: `{name, frames: [sheet index per position], durations: [ms per position],
  loop, knobs}`; `knobs` (frames, fps, holds, repeats, runs, ...) lets the page open it again as it
  was made. An animation stored by another tool (no `knobs`) opens frame by frame. A run is
  `{start, end, times}` in positions of the frames it is made of (from 0, before repeats; `times`
  0 until the game says); the plan writes its passes out after the frames' repeats and before
  reverse and boomerang, and answers `passes` (`[run, pass]` per position) and `parts`
  (`{start, loop, end}` counts, or null). An animation in parts is three atlas entries with
  `part_of` and `part` (see Runs above). Refusals: `animate.runs_not_list`, `animate.bad_run`,
  `animate.run_outside`, `animate.runs_overlap`, `animate.two_untils`, `animate.until_turns`.
- A flip is `{name, flip_of, flip: "h" | "v", frames, durations, loop}`: its frames are mirrored
  copies (`sprite_packer.mirror_frames`) put on the sheet under the packed frames, its durations
  and loop its source's. `animate.reflipped` makes every flip again whenever the animations are
  stored (a source stored, renamed or removed) and when the sheet is packed again
  (`PackStage.save`, which packs without the flips and adds them after); the copies no flip plays
  are taken off. `SheetStage.count` (the strip, `state.json`'s `count`) is the packed frames only,
  and so is an animation's base: none sent (the whole sheet) is every packed frame, and a copy is
  no frame to name (`animate.no_frame`). A flip's name is refused when an animation in parts is
  called that (`animate.name_taken`).
  Engines get plain frames; the atlas's `flip_of` and `flip` are there for one that flips at play.
  Refusals: `animate.flip_of_flip`, `animate.bad_flip`, `animate.flip_of_itself`.
- Page state: the drafts, repeats and runs (by sheet frame; sent as positions), the strip's mode
  (*frames* on opening), the frames being picked, the selected run, waved-through seams. An
  animation's `frames` keep the order they play in; every frame of the sheet in the sheet's order
  is sent as none (the whole sheet). Undo / redo step through knobs, frames, repeats,
  runs and seams.
- The animate revision stamps the sheet image only: storing an animation does not remount the
  page; packing again does, and the list is read anew. The sheet page reads it after each save
  and each time the animations view opens, and keys the view on it (not on a count of its own
  saves), so a sheet written from another tab or by a flip's copies is read anew too; frame and
  thumb URLs carry it (they are cached for an hour).
- The frames are cut out of the sheet's picture once and kept with its size and time;
  `Workbench.animate` cuts them again whenever the picture on disk is another (packed again by
  anything, or a sheet of another name after picks or cutouts re-aimed the chain), and is None
  once the sheet is gone. `state.json` also answers `sets` (where each set's frames sit, for a
  sheet other sets joined) and `behind` (the sheet was packed from
  another of the set's versions than the current, by the folder its atlas names, or the frames
  pack reads were written after it: the list then says the animations play the saved sheet until it is saved again).
- A new animation starts on every frame of the sheet, or on the open set's own frames when other
  sets joined it: their frames may differ in size, and a plan of the whole sheet is then refused
  (`animate.sizes_differ`).
- `SaveFlow.animate` stores (and renames with `previous`), copies the sheet into its library
  copy again, picture and atlas whole (a flip's copies change both), and its engine files, when
  that copy is the workbench's own (see [pack](pack.md)), logs `animated` as `<sheet> › <name>` and calls the host's
  `_record_animation`. `SaveFlow.export_animation` writes the preview file (refusing an existing
  one unless overwrite is on), copies it to the library and records it as kind `animation`.

## Routes
`libs/sprite-workbench/.../web/routes/animate.py` (under `/build`): `animate/state.json`,
`animate/thumb/{i}`, `animate/frame/{i}`, `animate/plan` (knobs incl. `frames`; answers `base`
too), `animate/save` (`{name, previous, knobs}`, or `{name, previous, flip_of, flip}` for a flip),
`animate/remove` (`{name}`), `animate/order` (`{names}`: every row of the list once, one in
parts by the animation its parts are of, else `animate.order_mismatch`; `SheetStage.order`,
`SaveFlow.order_animations`),
`animate/export` (`{name, knobs}`).

## Code map
- `static/stages/build/animate/` (`animate.tsx` (`SheetAnimations`, the view's entry; also exports `DEFAULTS`
  and `payload`, which compose reuses), `animate_model.ts` (what an animation is and the steps to
  and from what the server reads: `payload`, `opened`, `grouped`, `runsAt`, `parseRuns`,
  `stripOrder`; no state), `animate_list.tsx` (`AnimationList`), `animate_editor.tsx`
  (`AnimationEditor`) drawn from `animate_parts.tsx` (`AnimHead`, `TimingKnobs`, `AnimPlayer`,
  `StripMode`, `StripOrderHint`), `animate_draft.ts` (`useDraft`: the editor's state and undo;
  `useFrameEdits`), `animate_runs.ts` (`useRuns`), `animate_run_menu.tsx` (`useRunMenu`, the
  strip's right-click), `animate_run_row.tsx` (`RunRow`), `animate_strip.tsx` (`SheetStrip`),
  `animate_seam.tsx` (`SeamCard`), `animate_play.ts` (`useLoopPlayer`, the loop until the game
  says), `animate_actions.ts` (save, preview file, remove), `animate_file.tsx` (`PreviewFile`),
  `animate_flip.tsx` (`FlipEditor`), `animate_seq.tsx` (`PlayedSequence`, what plays));
  `static/stages/build/holds.tsx` (`HoldRow`, `holdKeys`: the hold of the position in view, the
  layers place's too); `static/shared/anim_play.tsx` (`ViewBar`, `PixelGrid`) and `anim_clock.ts`
  (`useViewChoices`);
  `static/lib/history.ts` (the undo history and its keys)
- `libs/sprite-workbench/src/sprite_workbench/animate.py` (`AnimateStage`, `SheetStage`,
  `clean_name`, `animation_args`), `chain.py` (`NoSheet`, `note_saved_sheet`)
- `tools/sprite-packer` (`animations.py`, engines), `tools/animation-builder` (`sheet.py`:
  plays a packed sheet or one of its animations; timing, seam, encoders)
- Tests: `libs/sprite-workbench/tests/test_{animate,chain,saves,routes}.py`;
  `tests/e2e/frames/test_animate_seam.py`, `test_animate_runs.py`, `test_animate_new.py`,
  `test_sheet_what_plays.py`, `test_undo.py`, `test_animate_view.py` (the view row and the hold).

## Decisions and open
- 2026-11-13, scene + sheet animate controls canvas (https://claude.ai/artifact/MLVWGWDS26dGAm4NevsYAT),
  U + V1 picked: one animate block on the sheet and the scene (see [compose](compose.md)). The sheet
  gained the view row under its player (V1: a row; V2's view menu not picked) and the scene's
  per-position hold field and keys, writing the holds knob. The flip editor's player keeps its
  plain `Transport` (it was not drawn).
- 2026-11-03, sheet canvas (https://claude.ai/artifact/3PjAwHLG25CyARCxCUSrWx): P2 (one play
  control, `Transport` under the player, the head's text play / pause gone, space plays), R2 (the
  strip's *frames | runs* switch, so no click does two things) and O1 (the list and the strip's
  frames drag into another order, `ReorderList` / `useReorder`) picked and built. Then S7 (what
  plays, a timeline or the pictures, under the player) built; S3–S6 not. M3 and F2a are the
  sheet's (see [pack](pack.md)); a frame moved there takes every saved animation's frames with it.
- 2026-11-02, sheet grid + section loops canvas (https://claude.ai/artifact/4pNxDTSCjZM4gXMEUR5n9z), L3 picked (redrawn with the clip
  player's range parts, see `docs/design/decisions.md`), plus a typed **runs** field the user asked
  for. Godot's SpriteFrames has one frame list and one loop flag, so ×N is the run written out and
  a loop until the game says is its own animation, chained by the game on `animation_finished`.
  Game export plays an animation in parts as one, start, loop once and end (`features/catalog/exports/game.py`
  `_joined_parts`); exporting the three to the game folder as parts is open.
- 2026-10-23, canvas *pack · animate · compose*: 0B (one sheet page) + B1 (list + player) picked;
  animate needs a saved sheet ("pack first"); many animations per sheet.
- D built: compose rides one of the sheet's animations, and any saved sheet's animation is a
  layer source (see [compose](compose.md)).
- E built: a catalog slot points at a sheet and one of its animations (`anim_name`, revision
  0014), the assign dialog picks the animation, and the game export plays it (see
  [catalog](catalog.md)). Open: exporting every animation of a sheet, not only the slot's.
- Attaching one sprite to another lives in [compose](compose.md); compose borrows the plan and
  encoder, and the timing knobs only when the sheet has no animation yet.
- 2026-10-26, UI consistency canvas (https://claude.ai/artifact/CuWEhZbkfKfDPbBHTzbjJc), board 3
  (I2, S2, N2, L2): a set with no saved sheet is an `EmptyState needs` page (*animations are made on
  a sheet*, *back to the sheet*); the preview before the knobs is an `EmptySlot`, and the sheet is
  read in a `Loading` slot.
- 2026-10-30, generate + compose ideas canvas (https://claude.ai/artifact/RDb7iQSugTfJyhZZPWK6D7),
  board C6: a flip is an animation, not a mirrored set, so it cannot go out of date. Its timing
  always follows its source; the board's "unless changed here" (a flip with timing of its own) was
  left out. Mirrored copies go on the sheet because Godot's SpriteFrames and Aseprite's tags cannot
  flip a frame. Compose does not ride a flip, and game export does not pack one (the row says to
  give the slot its source: the game mirrors it).
