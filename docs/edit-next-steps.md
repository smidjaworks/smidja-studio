# Edit: next steps

Notes left after the layers strip (main 7358332, 2026-10-25). The section spec is
[spec/sections/edit.md](spec/sections/edit.md); the design canvas is "Edit layers panel"
(B2 + F1 picked). The order below is the one agreed: the state move first, then the history.

## 1. Move `EditStage`'s remaining state out of `index.js`

**Why:** `index.js` is about 830 lines; the target was 400 or less. The editor core split the
concerns out (`pointer.js`, `keptwork.js`, `selecting.js`, `frame_menus.js`, `editkeys.js`,
`actions.js`, `view.js`, `placing.js`, `overlays.js`, `layering.js`), but the component still
holds about 30 `useState`s: the active frame, the checked frames, settings, zoom and pan,
preview/compare/size view, the survey, the anchors' drafts (draft, corners, rubber, lasso,
loop), space/alt held, hover, menu, sampling, busy, saved, tick, and now solo, the strip's
fold and the rename ask.

**How:**
- One store hook (`useEditState`, its own file) that owns that state and its setters, returning
  grouped slices: `view` (zoom, pan, sizeView, comparing, previewMask, solo), `frames` (active,
  checked, frames), `anchors` (draft, corners, rubber, lasso, loop), `ui` (menu, busy, saved,
  sampling, held keys, nameAsk, stripOpen).
- `live.current` is built from it in one place, not spread over the component.
- The `make<Name>(env)` modules take the slices instead of loose names; `env.late()` should
  mostly disappear.
- `index.js` keeps the effects that load frames, the canvas drawing and the layout markup.

**Done when:** `index.js` is at most 400 lines, no behaviour changes, and the edit tests
(`tests/e2e/frames/test_edit_*`, `test_undo`, `test_pixel_pencil`, `test_anchors*`) pass
unchanged.

## 2. Keep the undo history across a reload

**Why:** the work survives a reload, but the steps do not: after a reload ctrl+Z only takes off
the whole "kept work" at once.

**How:**
- Per frame, next to the kept work: `cutouts/<set>/.edit/<stem>.history`, with the frame's ops
  (`patch`: rect + before/after slices of the layers; `swap`: whole source and layers) and the
  cursor. Binary slices compressed (deflate, or PNG per slice); `seq` kept so the order against
  the layout's ops survives.
- The set's layout history (`model/layout.js` `layout.ops`) goes into `.edit/.layout.json` the
  same way (its `remove` and `merge` ops carry per-frame pixel data).
- Written with the kept work (the same 600 ms send, `POST /build/edit/work`), only the ops added
  since the last send. A cap per set in bytes, dropping the oldest ops first.
- Cleared when the frame's stamp changes (the frame is not the one the history was made on),
  and when the set's revision moves on.
- Undecided: whether a save or "remove background" (a new linked set) clears it.
- Schema change in `EditWorkBody` / `EditWork`; the spec's "Kept work" paragraph.

## 3. The "replace?" question on save (skipped for now)

Edit's and pick's save refuse with "`<folder>` is not empty; save with overwrite on…"
(`edit.py`, `pick.py`), but the page asks "replace?" only for "already exists"
(`api.js`, the 409 check). So the person gets a banner instead of the question.
Fix: the server marks the refusal with a code (e.g. `"exists"`) and `api.js` checks the code,
not the wording; both stages and the other savers use it.

## Smaller things left from the layers strip

- Not built from the canvas: a mask's keep / cut buttons on the colour brush (the restore brush
  and the eraser already paint a picked mask); the delete key clearing a layer (it stays the
  selection's erase).
- "on N" on a row and the filmstrip marks count only the frames loaded in the page.
- Light theme not looked at; the strip was checked in the dark theme on test data only.

## Flaky tests seen while finishing (not from the strip)

- `tests/e2e/core/test_page_smoke.py::test_stopping_a_refine_round_that_is_waiting_for_the_queue_leaves_the_running_render_alone`:
  fails every time, on main before the edit work too (refine / render line).
- `tests/e2e/frames/test_character_size.py::test_the_catalog_keeps_a_standing_height_read_against_the_sets_it_links`:
  fails about one run in three on main (the second save sends 64, not the 100 typed).
- `tests/e2e/frames/test_pixel_pencil.py` colour picker tests and
  `tests/e2e/core/test_preferences_on_page.py::test_a_size_typed_on_generate_wins_over_the_last_render_and_is_shared`:
  failed once under load, pass alone.
