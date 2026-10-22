# Animate

## Purpose
`build-animation`'s timing knobs, and the frames played at them. Nothing is encoded to show it:
the page plays the frames it already holds at the durations the file would store, and the only
encoding happens on Save. The server mirrors `write_animation`'s arithmetic (including gif's
hundredths-of-a-second rounding), so the preview is what the file will do. Animate reads the
cutouts (falling back to the picks, then the raw set) and writes `anims/<set>.<gif|png|webp>` and
a `.json` beside it.

## What the person sees
- Header: frame count, played count, total ms and size; **play / pause** and **save animation**.
- **Knobs**: format (`gif`, `apng`, `webp`), fps *or* a per-frame duration *or* a list of
  `durations`, `holds` (`last=400, 4-7=200`), loop count (0 forever), reverse, boomerang
  (append the return leg), scale, exact resize `WxH`, resample (nearest keeps pixel art crisp),
  background, and per format: gif colours and dither; webp lossless and quality.
- **Sequence strip** under the player: one tile per played position (duplicates visible); a
  frame's **repeat count** is set with the `+` / `-` on its tile, the same knob `--repeat` spells.
  The tile playing now is scrolled to.
- **Loop seam card**: when the loop jumps where it starts again (the first and last frames differ
  by more than a typical step) the card shows both frames, how far apart they are, and offers
  *show the seam*, *play there and back* (turns boomerang on), or *it is fine* (waves that seam,
  keyed by where it is and how big, through).
- Notes: gif rounding is reported (`N of M frames will move`); a webp side over its limit is
  refused; frames of different sizes are refused until a resize is set.

## State
- Knobs remembered (`animate.knobs`); repeats and waved-through seams are page state. Undo / redo
  step through knobs, repeats and seams (never the player position); a knob turned again within
  half a second is the same step.
- Every change re-plans (`POST /animate/plan` returns `order`, `durations`, `effective`, `seam`,
  `notes`). The player waits `max(20 ms, duration)` per frame.
- Save refuses an existing file unless overwrite is on, copies to the library when the host names
  one and records it (`SaveFlow.animate`).

## Routes
`libs/sprite-workbench/.../web/routes/animate.py` (under `/build`): `animate/thumb/{i}`,
`animate/frame/{i}`, `animate/plan`, `animate/save`.

## Code map
- `sw-static/stages/animate.js` (also exports `DEFAULTS` and `payload`, which compose reuses)
- `libs/sprite-workbench/src/sprite_workbench/animate.py` (`AnimateStage`, `animation_args`)
- `tools/animation-builder` (timing, seam detection, encoders)
- Tests: `libs/sprite-workbench/tests/test_animate.py`; `tests/e2e/frames/test_animate_seam.py`.

## Decisions and open
- Attaching one sprite to another (a weapon on a hand) lives in [compose](compose.md); compose
  borrows animate's knobs, plan and encoder.
