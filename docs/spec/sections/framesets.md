# Frame sets (the place)

## Purpose
See and manage the frame sets of every project in one place, without opening each project: how
big a set is on disk, what was made from it, which catalog entries use it, and remove it. The
build half still works on one open set ([build](build.md)); this is the overview beside it.

## What the person sees
- A **place** on the rail (*frame sets*, `panels/places.js`), laid out as the library is
  (`panels/frame_sets.js`): a grid of `ImageTile` cards and a `lib-drawer` for the one in focus.
- **Card**: the set's first frame, its name, `N frames · size`, the set it was made from (`↩ <set>`,
  else its project), *open* (to pick, through `openFrameSet`), *remove* (a trash icon at the row's
  end, as on every `ImageTile`), and a tick for selecting.
- **Chips** (all / made from another / unused), a **search**, and a **project** select. The project
  is kept in the address (`#/framesets?project=<id>`); the set bar's *this set ▾ → manage sets…*
  opens the place on the open project, with a *← back to <project>* link.
- **Drawer**: frames, size on disk, made from, updated, *used by* (the catalog entries linking to
  the set), the set's `History`, *open in pick*, *remove…*.
- **Remove** asks first (`shared/removeset.js`, the dialog the set bar uses too): the counts of
  frames, picks, cutouts, sheets and animations, the size, and the sets made from it that stay.
  Several sets can be ticked and removed together, across projects.
- A folder of frames opened as it is (an *external* set) is listed but cannot be removed here.

## State
Nothing of its own. Sets are `<project>/frames/<name>/` ([build](build.md)); the size is the set
plus what the stages wrote for it (`picked/`, `cutouts/`, `sheets/`, `anims/` under the output
root). *Used by* is read from the catalog's links (`services/catalog_links.used_by`: portrait,
references, animation / background / asset sources); library sheets and animations built from a set
are counted in the remove dialog, not in *used by*.

## Routes
`web/routes/framesets.py`, prefix `/framesets`: `overview.json` (every known project's sets, sized,
with `used_by`; `?project=<folder>` narrows it), `footprint?project&name`, `DELETE ?project&name`.
Any known project works, open or not; an unknown folder is a 404. Removing in the open project goes
through its `Studio.remove_set` (stage caches, activity log, the open set moves on); in another
project it goes straight to the folder (`services/set_admin.py`, which both share) and logs a
`removed` event there. `GET /catalog/frameset/thumb` takes `index` for the n-th frame. Contract:
`apps/asset-workbench-api/schema/`.

## Code map
- `static/panels/frame_sets.js`, `static/shared/removeset.js`, `static/lib/api.js` (`framesets`)
- `services/set_admin.py` (footprint, size, remove for any folder), `services/catalog_links.py`
  (`used_by`), `services/registry.py` (`studio_at`)
- Tests: `tests/frames/test_framesets_place.py`, `tests/e2e/frames/test_frame_sets_place.py`.

## Decisions and open
- Canvas of 2026-10-22: the dropdown stays in the set bar and gains *manage sets…* in its menu
  (not a rich dropdown with thumbnails); the place shows the same list for one project or all.
  Drawn as a table with a detail panel; built as the library's cards and drawer so it reuses
  `ImageTile`, `lib-drawer`, `History` and `RemoveSheet`.
- Rename is not built: it would have to move the folder, the stage outputs, the lineage node and
  every catalog link that names the set.
- Not built: a filmstrip of several frames in the drawer (the thumb route takes `index` for it),
  and bulk selection by keyboard.
