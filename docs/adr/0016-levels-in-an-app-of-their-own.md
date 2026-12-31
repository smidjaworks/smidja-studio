# ADR 0016: Levels are made in an app of their own, Smidja Level

- **Status:** accepted (2026-12-31)
- **Deciders:** ppincak
- **Touches:** `apps/asset-workbench` (the levels place, its routes and its table, the Godot sync, the
  render line), `libs/export-model`, `libs/export-godot`, `libs/export-tiled`, `libs/export-json`
  (gone), `schemas/workbench-api`
- **Related:** [ADR 0006](0006-a-game-inside-its-godot-project.md) (what sync writes),
  [catalog](../spec/catalog.md), [sprite-packer's `tiled-set`](../../tools/sprite-packer/README.md#tilesets-for-tiled);
  the repo `smidja-level`

## Context

The studio drew each area of the catalog as a level: parallax layers, sprites, props, markers and
painted tiles, a play mode, a memory budget, and an export as a Godot scene, a Tiled map or JSON. It
was one place among a dozen, *experimental* from its first day to its last.

A level editor is a program of its own size. It wants the whole window, tools under one hand, the
level drawn as the game draws it, rooms put together, and to play in the game itself. The place here
had none of that: it ran a stand-in for the game in the page, and what it exported was a scene made
from the outside, which the game's own code then had to be fitted to. Levels that were really used
were laid out in Tiled, for which the studio writes tilesets (`tiled-set`).

Meanwhile Smidja Level was begun: a level editor for side-view games made in Godot, which works on
the game's own level files and has tools an agent can call. Two level editors in one family would
mean every change made twice, or one of them left behind.

## Decision

1. **Levels are made in Smidja Level**, a repo and an app of its own. The studio makes what a level is
   made of and has no level editor. The place goes whole: its routes (`/levels/*`), its feature flag,
   its table, its exports, and splitting a picture into layers and mending a seam, which only it had.
2. **What stays here is what is drawn and planned.** The catalog keeps its areas and their backgrounds
   (type, depth, scroll, size, status) and the layer presets; a story's step still happens in an area.
   `tiled-set` and `export-tiled` keep writing tilesets and types for Tiled.
3. **The two share files, not code.** Neither depends on the other or asks it anything. A game's folder
   is what they have in common: the art sync puts there, and the `tiled-set` list, whose `places` say
   what belongs where. An agent reaches both, each by its own server: this repo's `.mcp.json` names
   `smidja-level-mcp` beside the studio's.
4. **Saved levels are kept as a file.** The migration that drops the table (0008) first writes every
   saved level into `levels-kept.json` beside the game's catalog, with its area's name and its whole
   document. No file is written over; with no levels there is no file. The copy made before any
   upgrade (`backups/catalog-0007.sqlite3`) has them too.
5. **What was exported stays the game's.** The sync no longer lists levels, and it never takes away
   what it does not list: scenes under `<art>/levels/` stay as they are, and *what made this file*
   still says what a picture beside one was made from.
6. **The export libraries say only what something uses.** `export-model` describes sheets and sounds,
   `export-godot` writes those two, `export-json` wrote only levels and is gone. `export-tiled` is no
   adapter any more: it writes tilesets and a project's types, and depends on nothing.

## What it costs

- A level saved here opens nowhere. `levels-kept.json` can be read by a person or a script, and Smidja
  Level does not take it in; whoever wants such a level again draws it there.
- An exported scene is not updated any more. A sheet changed since goes to its own place in the art
  folder, not into the copy beside the scene.
- Splitting one picture into parallax layers and mending a seam have no place in the studio now.
- Smidja Level is young: Windows only, no release yet, and made with one game. Until it has one,
  Tiled is the other way.
- The `level.*` error codes are taken out rather than marked *retired* as the rule is
  ([errors](../spec/errors.md#codes)): nothing kept answers that carry them. They are not to be used
  again for anything else.
