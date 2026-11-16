# Section specs

One short file per section of asset-workbench: what it is for, what the person sees, where
its state lives, and where its code is. They exist so a session can find the right files and
the decisions already made without re-reading the whole app.

| section   | file                         | what it is                                                          |
| --------- | ---------------------------- | ------------------------------------------------------------------- |
| shell     | [shell.md](shell.md)         | title bar, project tabs, places rail, stepper, history, settings    |
| board     | [board.md](board.md)         | the idea board: pictures, markdown notes, groups, relations         |
| prompts   | [prompts.md](prompts.md)     | prompts step, saved prompts, refine loop                            |
| recipes   | [recipes.md](recipes.md)     | named plans of steps run on the server; runs that park for you      |
| generate  | [generate.md](generate.md)   | pipeline step, render knobs, the server-kept render line            |
| assets    | [assets.md](assets.md)       | review renders, keep, search, looks, compare, hand-offs, history    |
| pickers   | [pickers.md](pickers.md)     | every place a picture is chosen: one tile, one body, one pane       |
| build     | [build.md](build.md)         | frame sets, the set bar, and how the build steps are hosted         |
| framesets | [framesets.md](framesets.md) | the place that lists the game's sets: size, used by, remove         |
| game      | [game.md](game.md)           | the game place: disk, pipelines, footage sources, about             |
| disk      | [disk.md](disk.md)           | the game's disk tab; prune rules for what can be remade             |
| pick      | [pick.md](pick.md)           | choose frames from a measured folder; likeness; size advisory       |
| edit      | [edit.md](edit.md)           | paint, remove background, resize, normalise, anchors                |
| pack      | [pack.md](pack.md)           | the sheet step: sheet, atlas, pixel snap, engine exports            |
| animate   | [animate.md](animate.md)     | the sheet's named animations: timing, loop seam, preview files      |
| compose   | [compose.md](compose.md)     | layers riding one of the open sheet's animations                    |
| catalog   | [catalog.md](catalog.md)     | the catalog page, game export (data model: `../catalog.md`)         |
| levels    | [level.md](level.md)         | each catalog area as a level: parallax, sprites, markers            |
| story     | [story.md](story.md)         | acts, quests and steps; what each owes the catalog; the map         |
| log       | [log.md](log.md)             | the audit trail: what is recorded, `@audited`, the bottom dock      |

The board comes first; the make half runs shell, prompts, generate, assets; the build half runs build, pick, edit,
pack, animate, compose. Read [build.md](build.md) before any build step: it says how each one
finds its frames and why derived sets are never edits in place.

## Shape of a spec

Most specs have these sections; one with nothing to say under a heading (a place with no routes
of its own) leaves it out.

1. **Purpose**: one paragraph.
2. **What the person sees**: regions and controls, and which shared component each is
   (`../component-catalog.md`).
3. **State**: what is kept, where (project folder, home, catalog, server job), and the rules that
   are not obvious from the code.
4. **Routes**: the route files; the contract is `schemas/workbench-api/schema/`, not copied here.
5. **Code map**: the files to open first, and the tests.
6. **Decisions and open**: what a design canvas picked, what was rejected, what is unbuilt.

## Keeping them true

- Record what code does not say: why, what was rejected, what is open. Link, do not copy.
- A change to a section's behaviour updates its spec in the same commit.
- A route listed here that no longer exists, or a path that moved, is a bug in the spec: fix it.
- Paths are relative to the repo root except where a spec says otherwise. One shorthand:
  `static/` is `apps/asset-workbench/src/asset_workbench/ui/static/`. Routes and services without a prefix
  are under `apps/asset-workbench/src/asset_workbench/`, except where a spec names
  `libs/sprite-workbench/`.
- The design canvases (Claude Design artifacts) are not in the repo; their outcomes are kept in the
  "Decisions and open" section of each spec.
