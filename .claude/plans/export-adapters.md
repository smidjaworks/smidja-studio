# Export adapters: a neutral model plus one lib per engine

Asked 2026-11-04: every kind of export should go through a generic `Adapter` interface with
individual adapters, fed a generic structure (with a schema), and the Godot and other engine
logic should live in projects of their own. Built the same day, on `main` at d31cc745.

## Why

Engine knowledge was spread over three projects:

| Where (before)                         | What it knew                                                        |
| -------------------------------------- | ------------------------------------------------------------------- |
| `tools/sprite-packer/.../engines.py`   | sheet → Godot `SpriteFrames`, Unity `.png.meta`, Aseprite JSON       |
| `tools/sprite-packer/.../godot_scene.py` | level → Godot `.tscn` and `TileSet` (nothing to do with packing)  |
| `apps/asset-workbench/.../exports/game.py` | its own copy of each engine's file suffixes                     |
| `apps/asset-workbench/.../exports/level.py` | Godot only: `project.godot`, `res://`, picture kinds, pivot maths |

Most of the parts already existed: the atlas sprite-packer writes was already a neutral sheet
format (every engine writer read only it), and the dict the level scene took was nearly a neutral
level. The work was to formalise those shapes with schemas, put the writers behind one interface,
and split the app's exports into *gather* (the app) and *write* (the adapter).

## Decisions

- **One lib per engine** (user's pick): `libs/export-godot`, `libs/export-unity`,
  `libs/export-aseprite`, over `libs/export-model`. Each uses only the standard library and the model.
- **sprite-packer depends on the adapters** (user's pick). It is the one lib a tool may take, so an
  engine's format lives in one place. Written into CLAUDE.md and CONTRIBUTING.md.
- **The app's policy stays in the app**: which sheets, status filters, height drift, what is held
  back and why, ids from patterns, `assets.json`, sizes and scales. An adapter only says it in its
  engine's words.
- **Board, bundle and handoff are not adapters.** They are the app's own formats (zip, markdown,
  csv), not engine targets; a neutral model would add nothing.
- **An explicit registry, not entry points**: the app lists its engines in `exports/engines.py`,
  sprite-packer in `engines.py` (`ADAPTERS`).
- **JSON Schemas ship in the model's package** (`export_model/schema/*.schema.json`), checked in
  tests with `jsonschema`, never at run time. A level's sheets `$ref` the sheet schema.
- **Output stays byte for byte the same.** A game folder's ledger hashes what was written, so a
  changed byte would mark every exported file as an update. Golden files in each adapter
  (`tests/golden/`, `-text` in `.gitattributes`) and a hash test in
  `tests/export/test_level_export.py` guard it.

## What was built

- `libs/export-model`: `Sheet`, `Level` (TypedDicts), `sheet.schema.json`, `level.schema.json`,
  `Adapter(name, label, sheet, level, recognises)`, `SheetWriter(file_of, render)`,
  `LevelWriter(pictures, render, reference)`, `LevelFiles`, `Registry`, `played`, `whole_sheet`.
  A test checks every `export-*` lib imports only the standard library and the model.
- `libs/export-godot`: `sprite_frames`, `level_scene`, `tileset`, `render_level` (a neutral level as
  the scene, a TileSet per tile layer, a SpriteFrames per sheet, `res://` paths, pivot offsets).
- `libs/export-unity`: `texture_meta`. `libs/export-aseprite`: `sheet_json`.
- sprite-packer: `engines.py` is a thin loop over the adapters; `--export` choices come from them.
- asset-workbench:
  - `exports/engines.py`: the app's registry (godot, unity, plus `plain`).
  - `game.py` reads its engines and file suffixes from the registry.
  - `level.py` is `gather` (the neutral level and its copied pictures) and then the adapter.
  - `/levels/export` and its plan take an `engine` (Godot, the only one that writes levels).
  - A folder that is not the engine's project is `export.not_engine_project`, naming the engine.
  - A test keeps the API's engine enums, the app's registry and sprite-packer's engines agreeing.

- 2026-11-05, two more level engines (the user picked Tiled + plain JSON):
  - `libs/export-tiled`: a level as a Tiled 1.10 `.tmx` (image layers, embedded tilesets with a box
    on solid tiles, sprites and props as tile objects, markers as points), with a golden map.
  - `libs/export-json`: the neutral `Level` itself, naming its schema, valid against it.
  - The model's `Level` gained `tile` (the level's cell), which Tiled needs.
  - The app's registry holds godot, unity, tiled and json. An engine with no project folder takes
    any folder that is there (`export.folder_missing` otherwise).
  - A level remembers `export.engine` (in its doc JSON, so no migration was needed); the export
    saves it and the live link writes with it. `GET /levels/engines.json` lists the engines.
  - `export_godot/scene.py` is split into a `_Scene` builder; its ruff excuses are gone.
  - The dialog picks the engine in its head ("export level to [engine]", a SelectBox; canvas
    https://claude.ai/artifact/9q9BgYuRRND4oqjMk8HyvR, pick C), its words follow the engine, and
    the level head's button names it. The dialog and the button speak Czech (`cs/level.js`).

## Left for later

- Nobody has opened an exported `.tmx` in Tiled or a level scene in Godot by hand yet; the goldens
  only prove the output did not drift.
- Unity and Aseprite level adapters are new features, not part of the refactor.
- One naming edge case changed: the app no longer counts the Godot `.tres` names in a folder when it
  picks a new picture's name. A picture named like an existing TileSet could get a different name
  than before; no two files can share a path.
