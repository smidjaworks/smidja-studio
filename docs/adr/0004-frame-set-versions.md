# ADR 0004: a frame set's frames have versions; the picks and cutouts chain goes

- **Status:** accepted (2026-11-17)
- **Deciders:** ppincak
- **Touches:** `libs/sprite-workbench` (`versions.py` new, `chain.py`, `services/saves.py`,
  `web/routes/versions.py`), `apps/asset-workbench` (`studio.py`, `services/set_admin.py`,
  `features/core/prune.py`, `features/catalog/catalog_links.py`, `features/frames/layers.py`,
  `features/frames/build_flow.py`, the build pages), `schemas/workbench-api`
- **Related:** `docs/spec/sections/build.md` (*Versions*), the build places rethink canvas
  (2026-11-17, boards K, K2, O, B)

## Context

A set's build half was a chain of folders, each written over in place: `picked/<set>` (pick's
save), `cutouts/<set>` (edit's save), then the sheet. What edit and pack read was worked out
from which of these existed and whether the cutouts were still *current* for the picks
(`chain.stage_inputs`, `work.cutouts_of`); picks saved again left the cutouts *behind*, and the
page carried a band to cut out again. A pick or an edit could not be undone, nothing showed
what a set had been through, and the canvas's new places (edit and sheet as places of their
own, the assets place showing a set's history) needed a history to show.

## Decision

1. **A set's frames have versions.** v1 is the set's own folder (nothing copied). Every pick
   save, edit save and going back makes the next version: a folder
   `<output_root>/versions/<set>/<n>/`, never written again. `versions.json` beside them lists
   each (`n`, `what`, `detail`, `at`, `count`, `by`: import, pick, edit or revert, `base`) and
   says which is `current` and which one edit works on (`edit_base`).
2. **Every stage reads the current version, except edit and pick.** Pick chooses from what the
   current version was picked from, when it is a pick, so picking again offers every frame. Edit reads `edit_base`, lays its
   kept hand work on it and writes `cutouts/<set>/` as before; its save copies the cutouts in as
   the next version. So the hand work is never laid on twice, and edit's engine is unchanged.
3. **Going back is a new version on top**, never a rewind: the versions after it stay.
4. **A set from before** is read into versions once, when its stages are first built:
   `picked/<set>` as v2, the cutouts as v3 when they were current. Nothing is deleted.
5. **A sheet is named** by the workbench (`sheet=`, the set's name by default), not after the
   folder pack reads, so a version folder never names a sheet.

## How it works with the rest

- The stage routers gain `/versions.json`, `/versions/{n}/current` and `DELETE /versions/{n}`.
- The footprint and disk sizes count `versions` instead of `picks`; prune's `built-versions`
  clears older versions (not the current one or edit's); a version whose folder is gone drops
  out of the list.
- The catalog's stage check reads `versions.json` (a pick or an edit version) besides the old
  folders.

## Costs

- Disk: every version is a copy of its frames (going back hard-links when it can). Prune clears
  the older ones.
- A version cannot be edited; a mistake is undone by going back, not by fixing the version.
