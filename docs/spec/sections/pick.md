# Pick

## Purpose
The folder of frames arrives measured; the selection leaves as a list of indices. It opens with
the suggested frames picked (`pick-frames`' grouping), and while the person has not changed the
picks by hand they follow the knobs. Saving writes the picks as a thinned set that edit, pack and
animate read next.

## What the person sees
- A grid of frames; runs alternate two tones along the tiles' feet so where one ends shows
  without a badge. A folded **runs** line says the grouping knobs (`runs: t 5 · vs last · no cuts`).
- Knobs (all sent together on every change): `unique`, `threshold`, `compare` (`last`, ...),
  `scenes`, `scene_threshold`, `pick` (`first`, ...). Remembered between visits (`pick.knobs`).
- Keys (the `pick` scope of the keymap, rebound in settings › keys; arrows, space, Enter and
  Escape fixed): arrows move, space or click picks, shift-click takes a range, `l` or double-click
  enlarges, ctrl+z undoes.
- **Picks tray** along the foot (`pick_tray.tsx`): picks in frame order (the play order), played
  as a loop at 8 fps, past a cap the rest are counted. Click a pick to find it in the grid, x
  unpicks. The save button is here.
- **Size advisory**: how tall the character is in each frame, measured after the grid is up
  (`/pick/sizes.json`). Picks off the set's height are flagged; the line says which are taller or
  shorter and the spread, against the median or, with `standing`, the catalog character's
  height. Controls: show only off-size picks, and *normalise on save* (arms edit's normalise
  dialog once, for the picks just saved, via `size.arm`). The zoom (`pick.view`) is remembered
  for every project, not per project.
- Host extras (props, set by the build host): a **likeness** toolbar and tags (frames
  marked "odd"), a `only` filter, and `CellAction` (the open-in-program icon on each frame).

## State
- Selection is page state with undo (`useHistory`), keyed by folder + revision and kept in
  `sessionStorage` only once changed by hand; one that still follows the suggestions is worked out
  again. The knobs are not part of undo.
- Save: `POST /pick/save {indices}` copies the picked frames to `picked/<set>/` and writes the
  `pick-frames` manifest (`settings.mode = manual`, the grouping recorded as advice). It refuses a
  non-empty output unless overwrite is on, and picks saved as fewer drop the un-picked files.
  `SaveFlow.pick` then re-aims edit, pack and animate at the new picks.

## Likeness (the odd-one-out check)
The describe pipeline describes each checked frame, each in its turn on the render line (the
check's job waits when a frame's describe does, `generate.md`), the writer's model compares the
descriptions, and frames that do not look like the same character are tagged `odd` with what
differs. 3 to 32 frames at a time. Each has "it is fine" and "unpick it". Watchable and stoppable
(`POST /build/likeness`); the state lives in the build host so a re-mount keeps it.

## Routes
`libs/sprite-workbench/.../web/routes/pick.py` (mounted under `/build`): `pick/frames.json`,
`pick/sizes.json`, `pick/thumb/{i}`, `pick/frame/{i}`, `pick/group`, `pick/save`;
`/build/likeness` is asset-workbench's.

## Code map
- `static/stages/build/pick.tsx` (with `pick_parts.tsx`, `pick_model.ts`), `pick_tray.tsx`, `sizes.ts`; `static/lib/gridnav.ts`
- `libs/sprite-workbench/src/sprite_workbench/pick.py` (drives `frame_picker`), `size.py`
- `static/stages/build/likeness.tsx`, `features/gallery/likeness_service.py`
- Tests: `libs/sprite-workbench/tests/test_pick.py`, `tests/e2e/frames/test_pick_tray.py`.

## Decisions and open
- Declutter redesign: option C (leaner view plus the picks tray) was picked and merged.
- Frame-pick methods work (a separate branch) must rebase onto it.
- 2026-10-26, UI consistency canvas (https://claude.ai/artifact/CuWEhZbkfKfDPbBHTzbjJc), board 3
  (I2, S2, N2, L2): a folder with no frames is the shared `EmptyState` (film icon, what pick reads,
  how to fill it); the picks tray's loop box before any pick is a dashed slot with the play icon.
