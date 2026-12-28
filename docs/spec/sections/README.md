# Section specs

One short file per section of asset-workbench: what it is for, what the person sees, where
its state lives, and where its code is. They exist so a session can find the right files and
the decisions already made without re-reading the whole app.

| section                | place                   | file                         | what it is                                                         |
| ---------------------- | ----------------------- | ---------------------------- | ------------------------------------------------------------------ |
| shell                  | around every place      | [shell.md](shell.md)         | title bar, game menu, places rail, stepper, history, settings      |
| board                  | board                   | [board.md](board.md)         | the idea board: pictures, markdown notes, groups, relations        |
| prompts                | generate, prompts       | [prompts.md](prompts.md)     | prompts step, saved prompts, refine loop                           |
| recipes                | recipes                 | [recipes.md](recipes.md)     | named plans of steps run on the server; runs that park for you     |
| generate               | generate                | [generate.md](generate.md)   | pipeline step, render knobs, the server-kept render line           |
| assets                 | assets                  | [assets.md](assets.md)       | review renders, keep, search, looks, compare, hand-offs, history   |
| pickers                | everywhere              | [pickers.md](pickers.md)     | every place a picture is chosen: one tile, one body, one pane      |
| build                  | edit, sheet, layers     | [build.md](build.md)         | frame sets, the set bar, versions, how the frame places are hosted |
| frame sets (in assets) | assets' frame sets chip | [framesets.md](framesets.md) | the game's sets in assets: size, versions, used by, remove         |
| game                   | game                    | [game.md](game.md)           | the game place: disk, pipelines, sources, tags, licences, Godot    |
| disk                   | game › disk             | [disk.md](disk.md)           | the game's disk tab; prune rules for what can be remade            |
| pick                   | edit (pick \| edit)     | [pick.md](pick.md)           | choose frames from a measured set; likeness; size advisory         |
| edit                   | edit                    | [edit.md](edit.md)           | paint, remove background, resize, normalise, anchors               |
| pack                   | sheet                   | [pack.md](pack.md)           | the sheet place: sheet, atlas, pixel snap, engine exports          |
| animate                | sheet                   | [animate.md](animate.md)     | the sheet's named animations: timing, loop seam, preview files     |
| compose                | layers                  | [compose.md](compose.md)     | layers riding one of the open sheet's animations, made a set       |
| catalog                | catalog                 | [catalog.md](catalog.md)     | the catalog page, game export (data model: `../catalog.md`)        |
| levels                 | levels                  | [level.md](level.md)         | each catalog area as a level: parallax, sprites, markers           |
| story                  | story                   | [story.md](story.md)         | acts, quests and steps; what each owes the catalog; the map        |
| sound                  | voices, effects         | [sound.md](sound.md)         | voices and their lines; sound effects; takes made and picked        |
| log                    | the log dock            | [log.md](log.md)             | the audit trail: what is recorded, `@audited`, the bottom dock     |

The board comes first; generate runs shell, prompts, generate, assets; the frame places (edit,
sheet, layers) run build, pick, edit, pack, animate, compose. A spec keeps its section's old name
where the place has a new one: the *sheet* place is pack.md and animate.md, the *layers* place is
compose.md, and pick is an action of edit, not a place. Read [build.md](build.md) before any frame
place: it says how each one finds its frames (a set's versions) and why derived sets are never
edits in place.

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
