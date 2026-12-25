# Pick

## Purpose
Pick is a mode of a frame set's tab on the edit place, not a place of the rail (editor tabs canvas
2026-12-22, Q3 B): the set bar's *pick | edit* switches the open set's tab between the step `pick`
and the step `edit`, each tab keeps the mode it was left on, and pick has the step's address
(`#/projects/<game>/edit/pick`), so a reload, Back or the rail's edit come back to it. A clip's
*decode frames…* makes a set of the clip's frames and opens it on pick, under the clip band
([assets](assets.md), [build](build.md)); the save (*save N picks →*) moves the tab on to
edit. The frames arrive measured; the selection leaves
as a list of indices. It opens with the suggested frames picked (a set number of them, or
`pick-frames`' grouping), and
while the person has not changed the picks by hand they follow the knobs. A set just decoded with
*start the pick with · every frame* (the clip band's note, `isEvery`) opens with every frame
picked instead, held as picks by hand, so *back to suggestions* is offered. A save makes the set's
next version ([build](build.md), *Versions*), which every frame place reads from then on.

## What the person sees
- A grid of frames (`FrameGrid`, `pick_parts.tsx`: a listbox of picked and unpicked options, apart
  from the shared `PickGrid`); runs alternate two tones along the tiles' feet so where one ends shows
  without a badge. A folded **runs** line says the grouping knobs (`runs: t 5 · vs last · no cuts`).
- **Pick by** (`PickBy`, `pick_count.tsx`; the `by` knob): *a number* (`count`, what the page opens
  on until *what differs* is chosen; the server's own default is `difference`, so a body without `by`
  and the recipes' pick step group as before) or *what differs* (`difference`, the grouping knobs).
- **A number** (`pick-frames --count`, `frame_picker.poses`): *movement* (`MOVEMENTS`, `pick_model.ts`:
  idle 6, walk 8, run 8, attack 6, jump 5, hurt 3, death 6; idle, walk and run loop), *frames*
  (1 to 60) and *loops*. A set whose name says a movement opens on it, else on the one last chosen;
  the number and loops are remembered per movement (`pick.counts`, `pick.movement`). Along the knobs'
  foot the clip is a `FilmBand` with the stretch picked from between two ends that drag (arrow keys
  too) and a line at each pick. The stretch is one round found (`cycle`), the range asked for
  (`given`, the `within` knob) or every frame (`whole`); *find one round* and *whole clip* set it.
  `within` belongs to the open set and is never remembered; turning *loops* drops it. The grid shows
  the stretch's frames alone, beside any picked by hand outside it. Tiles say no runs, and a
  suggested pick in the tray says how many frames it stands for when more than itself
  (`stands_for`, ×3). A note says when there are fewer poses (or frames in the range) than asked
  for, or when a loop has no round (`CountNote`); none when every frame of the set is suggested. Turning any of these picks the suggestions again even after a change by hand,
  which is one undo step; the grouping knobs still leave hand picks alone.
- The grouping knobs, by *what differs* (every knob is sent together on every change): `unique`, `threshold`, `compare` (`last`, ...),
  `scenes`, `scene_threshold`, `pick` (`first`, ...), `skip_blur`. Remembered between visits
  (`pick.knobs`). `skip_blur` (*skip blurred*, on by default; a body without it gets on) is
  `pick-frames --skip-blur` at the tool's margin, 0.03: a frame whose blur score (Crete-Roffet,
  0 crisp .. 1 smeared, independent of how much the picture holds) is more than that above the
  crispest frame of its own run (for a run of one, of the nearest held run, two or more frames,
  on each side too) is never suggested, and a run that is all blur suggests nothing. Only while
  frames are grouped: with *near-duplicates* off every frame is suggested and the switch is
  greyed. Laplacian sharpness compared across frames measured content (a 44 px figure beside
  64 px ones, a plainer shot beside a busy one), hence the separate score. Grouping alone suggests a quick move's smeared frames, since each differs
  most from its neighbour (a run of one) and the frame opening the pose after it is still settling.
- Help: a `HelpTip` after *near-duplicates* opens the guide's `app-pick#how-runs-are-made`,
  one after *skip blurred* `app-pick#skipping-blurred-frames`; the page's words there, with real
  picks of a clip as its example.
- Keys (the `pick` scope of the keymap, rebound in settings › keys; arrows, space, Enter and
  Escape fixed): arrows move, space or click picks, shift-click takes a range, ctrl+a (`pickAll`,
  while the grid has the focus) picks every frame shown, `l` or double-click enlarges, ctrl+z
  undoes.
- **Enlarged frame** (`frame_lightbox.tsx`): the frame large on a scrim; arrows step, space picks
  or unpicks it, Esc closes. Under the frame (TODO 2026-12-22, 2) its state, *picked* (a tick, in
  `--accent-info`) or *not picked*, and a button, *pick it* (tonal) or *unpick it* (text), that
  takes space's path (`pick.toggle`); then the caption.
- The head's actions: *back to suggestions* (while the picks are not the suggestions), *select
  all* (added with the pick from a clip canvas 2026-11-22, P1: every frame shown picked beside the picks there are, one undo
  step; with no filter on, every frame; disabled once they all are) and *deselect*.
- **Picks tray** along the foot (`pick_tray.tsx`): picks in frame order (the play order), played
  as a loop at 8 fps, past a cap the rest are counted. Click a pick to find it in the grid, x
  unpicks. The save button is here.
- **Picks viewer** (`pick_viewer.tsx`): *view…* (zoom-in icon) in the tray's head, or a pick
  double-clicked (opening at that pick); *view…* is disabled with no picks. The frame set viewer's
  shell (`ViewerShell`, `StageNav`, `FramesBar`, `FrameStrip`, `useViewerKeys`, `usePreloaded`)
  over the picks alone: the pick large (`/pick/frame/{i}`), a strip of the picks in play order
  (`/pick/thumb/{i}`), a play bar at the tray's 8 fps with an fps field. Titled `your picks ·
  <set>`; its facts: pick `n / N`, frame `n of M` in the source, run (`group ×group_size`, as the
  tile says it), sharpness, height (once the size check has measured), size (w×h, once the frame
  has loaded) and the file. Nothing is picked here, no versions, no history; the pick shown can be
  unpicked (TODO 2026-12-22, 2). Its foot: *find it in the grid* (closes, and the grid's cursor
  lands on that frame as a tray click does), *unpick it* (the tray's x on the pick shown: it leaves
  the picks and the viewer shows the next, or the one before at the end; the last one closes it)
  and *close*. Keys: ←/→ step, Home/End, space plays, Esc closes; it is a modal key
  layer and takes the focus while open, so the grid hears no key (space never changes the picks).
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
- What pick chooses from is `Versions.pick_source`: what the current version was picked from
  when it is a pick, else the current version, so picking again offers every frame, not only the
  ones kept.
- Save: `POST /pick/save {indices, revision}` (and `pick/group`) is refused as `conflict.stale`
  when `revision` is not the open set's: another set was opened since. It writes the picked frames and the `pick-frames` manifest
  (`settings.mode = manual`, the grouping, or the number and its stretch, recorded as advice) to the scratch
  `versions/<set>/.pick/` (`PICK_SCRATCH`), which `note_saved_picks` moves in as the set's next
  version (`services/saves.py`); edit works on it from then on (`edit_base`), and pack, animate
  and compose read it as the current version.

## Likeness (the odd-one-out check)
The describe pipeline describes each checked frame, each in its turn on the render line (the
check's job waits when a frame's describe does, `generate.md`), the writer's model compares the
descriptions, and frames that do not look like the same character are tagged `odd` with what
differs. 3 to 32 frames at a time. Each has "it is fine" and "unpick it". Watchable and stoppable
(`POST /build/likeness`); the state lives in the build host so a re-mount keeps it, and an answer
for a set no longer shown is dropped.

## Routes
`libs/sprite-workbench/.../web/routes/pick.py` (mounted under `/build`): `pick/frames.json`,
`pick/sizes.json`, `pick/thumb/{i}`, `pick/frame/{i}`, `pick/group` (a range outside the set is
`pick.range_outside`), `pick/save`;
`/build/likeness` is asset-workbench's.

## Code map
- `static/stages/build/pick.tsx` (with `pick_parts.tsx`, `pick_knobs.ts`, `pick_model.ts`), `pick_count.tsx`, `film_band.tsx`, `pick_tray.tsx`, `sizes.ts`; `static/lib/gridnav.ts`
- `static/stages/build/pick_viewer.tsx` (the picks viewer), on `static/shared/viewer_shell.tsx`
- `libs/sprite-workbench/src/sprite_workbench/pick.py` (drives `frame_picker`), `size.py`
- `static/stages/build/likeness.tsx`, `features/gallery/likeness_service.py`
- Tests: `libs/sprite-workbench/tests/test_pick.py`, `tests/e2e/frames/test_pick_tray.py` (the tray and the picks
  viewer), `tests/e2e/frames/test_pick_count.py`, `tests/e2e/frames/test_pick_help.py`.

## Decisions and open
- Declutter redesign: option C (leaner view plus the picks tray) was picked and merged.
- 2026-10-26, UI consistency canvas (https://claude.ai/artifact/CuWEhZbkfKfDPbBHTzbjJc), board 3
  (I2, S2, N2, L2): a folder with no frames is the shared `EmptyState` (film icon, what pick reads,
  how to fill it); the picks tray's loop box before any pick is a dashed slot with the play icon.
- 2026-11-24, TODO canvas (https://claude.ai/artifact/FnC4qLxPQhir4APUMTxx7M), board p1b-viewer:
  1B, *view picks…*: the frame set viewer on the picks, a pure view.
- 2026-12-22, pick a set number canvas (https://claude.ai/artifact/6goq41ikmwyh41Zs77Wv8J), layout C:
  the film band with the grid on the round. Open: *×N* as each frame's hold in the sheet.
- 2026-12-22, editor tabs canvas (https://claude.ai/artifact/KarCExcPb3a4Fnd7Be9sBf), Q3 B over Q3 A
  (pick a page of its own under assets, with a crumb back) and Q3 C (pick a second tab of the set):
  pick is a mode of the set's tab, *this set › pick again…* gone. Q1 B: a clip's first click stays
  the decode frames dialog.
