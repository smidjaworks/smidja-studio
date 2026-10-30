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
- With no saved sheet: *Animations are made on a sheet* and *back to the sheet*. Every route but
  `state.json` answers 409 (`no saved sheet yet; pack it first`).
- **List** of the sheet's animations (name · frames · ms · loops), *+ new animation*, and
  *duplicate "X"*. An animation changed and left unsaved keeps its draft and shows `•`.
- **Editor**: the *name* (letters, digits, space, `_ . -`, up to 64; a name another one has is
  refused), the summary (played · ms · loop), *play / pause*, **save to sheet**. Timing knobs:
  fps *or* a per-frame duration *or* `durations`, `holds` (`last=400`, `5-8=200`: positions in the
  animation, counted from 1 like every frame on the page; the builder counts from 0, so the page
  shifts a hold down when it sends it and up when it opens a saved one), loop (0 forever), reverse, boomerang.
- **Sheet strip** under the player: every frame of the sheet; click puts a frame in or takes it
  out (at least one stays); an included frame's `+` / `-` sets how many times it plays where it
  stands (`--repeat`). The tile playing now is scrolled to.
- **Loop seam card**, as before: *show the seam*, *play there and back*, *it is fine*.
- **Preview file** (folded): format, scale, resize, resample, background, gif colours and dither,
  webp lossless and quality; *write gif file* once the animation is saved. These knobs are
  remembered (`animate.file`) and are not part of the animation.
- *remove "X" from the sheet…*, asked first (the host's `ConfirmDialog`, through `api.askFirst`).
- **Flips** (canvas C6): *+ flip of "X"* under the list makes `X_left` (or `X_up`), a flip of `X`.
  Its editor has the name, *mirror* (left – right / up – down), the line *timing, holds and loop
  follow "X"*, and a player that plays `X`'s frames mirrored; no knobs and no strip. The list row
  reads *flip of X · left – right*. A flip of a flip is not offered; removing `X` removes its flips.

## State
- Stored in the atlas: `{name, frames: [sheet index per position], durations: [ms per position],
  loop, knobs}`; `knobs` (frames, fps, holds, repeats, ...) lets the page open it again as it was
  made. An animation stored by another tool (no `knobs`) opens frame by frame.
- A flip is `{name, flip_of, flip: "h" | "v", frames, durations, loop}`: its frames are mirrored
  copies (`sprite_packer.mirror_frames`) put on the sheet under the packed frames, its durations
  and loop its source's. `animate.reflipped` makes every flip again whenever the animations are
  stored (a source stored, renamed or removed) and when the sheet is packed again
  (`PackStage.save`, which packs without the flips and adds them after); the copies no flip plays
  are taken off. `SheetStage.count` (the strip, `state.json`'s `count`) is the packed frames only.
  Engines get plain frames; the atlas's `flip_of` and `flip` are there for one that flips at play.
  Refusals: `animate.flip_of_flip`, `animate.bad_flip`, `animate.flip_of_itself`.
- Page state: the drafts, repeats (by sheet frame; sent as positions), waved-through seams. Undo /
  redo step through knobs, frames, repeats and seams.
- The animate revision stamps the sheet image only: storing an animation does not remount the
  page; packing again does, and the list is read anew.
- `SaveFlow.animate` stores (and renames with `previous`), refreshes the library's copy of the
  sheet (its atlas and engine files), logs `animated` as `<sheet> › <name>` and calls the host's
  `_record_animation`. `SaveFlow.export_animation` writes the preview file (refusing an existing
  one unless overwrite is on), copies it to the library and records it as kind `animation`.

## Routes
`libs/sprite-workbench/.../web/routes/animate.py` (under `/build`): `animate/state.json`,
`animate/thumb/{i}`, `animate/frame/{i}`, `animate/plan` (knobs incl. `frames`; answers `base`
too), `animate/save` (`{name, previous, knobs}`, or `{name, previous, flip_of, flip}` for a flip),
`animate/remove` (`{name}`),
`animate/export` (`{name, knobs}`).

## Code map
- `static/stages/build/animate.js` (`SheetAnimations`, the editor; also exports `DEFAULTS` and
  `payload`, which compose reuses)
- `libs/sprite-workbench/src/sprite_workbench/animate.py` (`AnimateStage`, `SheetStage`,
  `clean_name`, `animation_args`), `chain.py` (`NoSheet`, `note_saved_sheet`)
- `tools/sprite-packer` (`animations.py`, engines), `tools/animation-builder` (`sheet.py`:
  plays a packed sheet or one of its animations; timing, seam, encoders)
- Tests: `libs/sprite-workbench/tests/test_{animate,chain,saves,routes}.py`;
  `tests/e2e/frames/test_animate_seam.py`, `test_undo.py`.

## Decisions and open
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
