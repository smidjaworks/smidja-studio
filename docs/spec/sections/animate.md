# Animate

## Purpose
`build-animation`' timing knobs, and the frames played at them. The page plays files it
already holds; nothing is encoded until Save.

## What the person sees
- A player and the knobs; under the player a sequence strip, one tile per played position,
  duplicates visible. Where a frame's repeat count is set it is the same knob `--repeat`
  spells on the command line.

## State
Knobs are page state; Save encodes the animation.

## Routes
`libs/sprite-workbench/src/sprite_workbench/web/routes/animate.py`: `thumb/{i}`, `frame/{i}`,
`plan`, `save`.

## Code map
- `sw-static/stages/animate.js`
- `libs/sprite-workbench/src/sprite_workbench/animate.py`; the tool is `tools/animation-builder`

## Decisions and open
- Attaching one sprite to another (a weapon on a hand) lives in [compose.md](compose.md), not here.
