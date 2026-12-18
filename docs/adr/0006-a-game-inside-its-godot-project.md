# ADR 0006: a game inside its Godot project

- **Status:** accepted (2026-11-21)
- **Deciders:** ppincak
- **Touches:** `apps/asset-workbench` (`godot_project.py` new, `projects.py`, `studio.py`,
  `services/registry.py`, `services/godot_move.py` new, `features/catalog/exports/godot_sync.py`
  new, `features/catalog/routes/godot.py` new, `features/catalog/exports/game.py` and `level.py`,
  `features/core/routes/projects.py`, `features/core/fsbrowse.py`; the page's `stages/open.tsx`,
  `shared/godot_tab.tsx`, `shared/godot_about.tsx`, `shared/godot_model.ts`),
  `schemas/workbench-api` (`godot.yaml`, the `/catalog/export/godot` and `/projects/godot` routes),
  `libs/export-godot` (a golden file with `res://` sheet paths)
- **Related:** `docs/spec/sections/game.md` (the Godot tab, about), `docs/spec/sections/level.md`,
  `docs/spec/sections/disk.md`, `docs/research/platformer-gaps-2026-11-21.md` (item 9), the guide's
  *Working in a Godot project*, canvas 2026-11-21 (1A, 2A + 2B, 5A)

## Context

A game was a folder of its own. Its renders, frames, `out/`, pipelines and `.asset-workbench/`
sat at the top of it, and the art reached the game by an export into another folder, the Godot
project, chosen by hand each time. Opening the Godot project itself as the game put several
hundred megabytes of renders and frames inside it, where Godot imported every png and git saw
all of it. So a game and its Godot project were always two folders, kept in step by hand.

## Decision

A game opened on a folder that holds `project.godot` lives in that project:

- Its work goes in `<project>/smidja/`: `renders/`, `frames/`, `out/`, `pipelines/` and
  `.asset-workbench/`. The folder holds an empty `.gdignore`, so Godot imports none of it.
  Opening it can also add `smidja/renders/`, `smidja/frames/` and `smidja/out/` to the
  project's `.gitignore` (the open dialog's tick, on by default). Nothing else in the file
  changes.
- *Sync* writes the engine files into `<project>/<art>/`. The art folder is a setting of the game
  (`godot.json` in its state, `art` by default, never under `smidja/`). Sync is the game export
  and every saved level's export at once. The sheets, atlases and SpriteFrames go in the art
  folder, each SpriteFrames naming its png by `res://` path. The levels go under
  `<art>/levels/<slug>/`. It goes through `GameFolder`, so a file changed in Godot since it was
  synced is kept, never written over. The game's `assets.json` manifest is merged, so it is
  replaced.
- The list entry keeps `path` as the project and adds `godot: true` and `work_root`. The studio is
  built on the work root, so everything that reads a game's state, renders or frames follows
  unchanged. `game_folder` names the project. An entry made before has no `work_root`, so its
  work stays at `path`.
- A game made before can be moved into a project (about › *move into a Godot project…*). Its
  folders move under `smidja/`, the entry is rewritten, and the paths the catalogs and its JSON
  files hold are rewritten to the new place. The move is refused while a job runs, or when the
  project's `smidja/` already holds a game.
- The exports keep their folder field. In a Godot game, the game export starts on the art folder
  and the level export on the project. Either one, aimed there, writes what sync writes.

## How it fits

- `godot_project.py` (base) knows the folders: what holds a project, where its work goes, the
  `.gdignore`, the `.gitignore` lines and the art folder's rules. `export-godot` still knows only
  Godot's formats. Its SpriteFrames already took the sheet's path, so a `res://` path is the
  caller's choice, held by a golden file.
- Sync is `features/catalog/exports/godot_sync.py`, the catalog area's. It reuses the game
  export's packing (`game_export.pack`) and the level export's files (`level_export.files_for`).
  So the plan packs the sheets and can say what is unchanged.
- The refusals are `export.not_engine_project` (sync or a move outside a Godot project),
  `godot.bad_art`, `godot.already_in_project` and `godot.work_taken`.

## Costs

- The title bar names `studio.folder`, which for a Godot game is `smidja`. It should name
  `game_folder`. That is the title bar's own change, left for later.
- The move rewrites paths as text: every text column of the moved catalog and the home catalog,
  and the JSON under `frames/`, `out/` and `.asset-workbench/`. A path written some other way, as
  a relative path or in a file of another kind, is not found.
- A plan packs every sheet, so a game with many sheets takes a moment before the tab shows it.
