# ADR 0007: frame sets are catalog rows; links name a set by id

- **Status:** accepted (2026-11-23)
- **Deciders:** ppincak
- **Touches:** `apps/asset-workbench` (`catalog/db/framesets.py` new, revision `0002_frame_sets`,
  `catalog/repository/framesets.py` new, `mapper.py`, `refs.py`, `catalog.py`, `set_rows.py` new,
  `studio.py`, `services/set_admin.py`, `services/sheets.py`, `features/catalog/catalog_links.py`,
  `character_sizes.py`, `variations_made.py`, `features/frames/build_flow.py`, `set_rename.py`,
  `recolour.py`, `features/gallery/lineage_service.py`, the catalog's link pickers), `schemas/workbench-api`
- **Related:** the sets and characters canvas (2026-11-22, https://claude.ai/artifact/DzsSbTgnRG5vT1o92MpQuU,
  board B1; A1 and C1 build on this), [ADR 0004](0004-frame-set-versions.md) (versions),
  `docs/spec/catalog.md` (*Frame sets*), `docs/spec/sections/framesets.md`, `docs/spec/sections/build.md`

## Context

A frame set was only a folder, `<work root>/frames/<name>/` and its `frameset.json`. Everything
that pointed at one named it by its name and the absolute path of its project's folder: a slot's,
a scene's, a background's and an asset's source, a portrait and a gallery picture, a library
sheet's provenance, a sheet started under its own name (`sheets.json`), the set's item in the
history. So:

- removing a set left every link pointing at nothing, and a new set of the same name inherited
  them all, its sheets and its history too;
- renaming had to chase every place that named the set (and missed recipes, levels and events);
- moving the game's folder broke every link;
- *made from* was said twice, in the manifest's `source.set` and in the history, and the two could
  disagree;
- whose a set was (its character) was never stored, and was guessed three ways;
- *earlier sets from this clip* matched the clip by its file's name.

## Decision

1. **A set is a row** of the game's catalog, `frame_sets`: `id`, `name` (a label, unique among the
   game's live sets), `folder` (relative to the work root: `frames/<name>`), `footage` (the
   `sources.json` id of a footage folder read as a set, `''` for the folder the game was opened on;
   null for a set built here), `character_id` (→ characters, set null), `made_from_set`
   (→ frame_sets), `made_from_version`, `made_how`, `source_clip_id` and `source_render_id` (the
   clip a set was decoded from), `removed_at`, `created`. The folder and its manifest stay, for
   the tools, but they no longer say what links to what.
2. **Links name the id.** Every frame-set link has `<prefix>_set` and an optional
   `<prefix>_version` beside its old columns (no foreign key, like `sheet_ref`: a removed set's row
   stays and a dump restored elsewhere reads as missing). Read, a link by id answers its set's name
   and folder as they are now and `removed`. A library sheet's provenance carries `set_id` and the
   `version` packed; a sheet started under its own name records its set's id in `sheets.json`; the
   history keys a set's item by its id.
3. **Rename is one column** (and the folder's move, as before); **remove stamps `removed_at`**: a
   link to it says *removed*, a new set of the name is another row and inherits nothing.
4. **What a set was made from is the row's** `made_from_*`, written when the set is made (with the
   version of the source it was made from); the set list's `from` is read from it.
5. **Whose a set is, is stored.** A set made from a character's render or from another set takes
   that character; a character's slot, portrait or gallery picture linking a set gives it to that
   character when it has none. Standing height and the recolour's variation read it; the guess
   from the slots is gone (the migration made it once).
6. **Footage folders** are rows too (`made_how: footage`): their folder is relative when it is
   inside the game, else the person's own absolute path, which does not move with the game. A set
   built inside a footage folder that was a project of its own has no row in this game; a link to
   it keeps its name and folder.
7. **A picture's working set** (the edit page of one picture) is no row: it is scratch.

## How it works with the rest

- `set_rows.py` is what the studio and the set admin use: `made` when a set is written (every
  studio path goes through `_opened`), `adopt` when the sets are listed (a set on disk with no row:
  made by a tool, copied in, or built before the game had a catalog file), `renamed`, `removed`.
  A catalog that cannot be written leaves the set standing without its row, as the history does.
- The API keeps answering names: a link carries `set_id` beside `ref` and `project`, the set
  lists and a built set's answer carry `id`, `/catalog/framesets.json` carries each set's `id`.
  For one release a link may still be sent by name and project folder: the game's set of that name
  is kept by its id, another project's set by its name. The page sends ids from the link pickers.
- Revision `0002` creates the table and the columns, then, in a game's own catalog, reads every
  `frames/<set>/frameset.json` (a picture's working set skipped) and every footage folder of its
  `sources.json` into rows, `source.set` into `made_from_set`, guesses each set's character once
  (as the app guessed it: the character with the most slots linking it, a portrait counting one; a
  set made from one takes its source's), and gives the links that match a set by name and folder
  its id, as well as the library's provenance and the set's item in the history. A link that
  matches nothing keeps its old values: it resolves as before when its project is known, else it
  shows as missing. A catalog outside a game's folder (the home's) gets the empty table.
- A catalog restore keeps the sets' characters (deleting the characters set them to null).

## Costs

- Every listing of the sets reads the rows (and writes the ones missing): a few small queries
  per `/state.json`.
- The rows can drift from the disk: a set folder deleted by hand keeps its live row until the set
  is listed again (its links then read missing, as before). A row is never deleted.
- Links by name stay possible for a release, so two kinds of frame-set link exist side by side;
  the old kind is only written for a set the game has no row for.
- The downgrade of `0002` writes each link by id back as its set's name and the game's folder.

## Note (2026-11-23): a derive is a version, an old derived set folds

Since ADR 0004's amendment of 2026-11-23 (b) a remove-background, resize or normalise makes the
set's next version, so `made_how` names those operations only on sets made before it, or asked for
as a new set. Such a set is offered once to fold into its `made_from_set`: its links (`<prefix>_set`
and `<prefix>_version`, and a character's set references), the library's provenance and the sheets
naming its id move to the source's id and the version its frames became, and its row is stamped
`removed_at`. A decline is the row's `fold_kept_at` (revision `0003`).
