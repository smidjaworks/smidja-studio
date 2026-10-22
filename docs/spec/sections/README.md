# Section specs

One short file per section of asset-workbench: what it is for, what the person sees, where
its state lives, and where its code is. They exist so a session can find the right files and
the decisions already made without re-reading the whole app.

| section        | file                                     | what it is                                                  |
| -------------- | ---------------------------------------- | ----------------------------------------------------------- |
| shell          | [shell.md](shell.md)                     | title bar, project tabs, activity rail, settings            |
| prompts        | [prompts.md](prompts.md)                 | prompts step, prompt library, refine loop                   |
| generate       | [generate.md](generate.md)               | render knobs, queue through ComfyUI, results                |
| pick           | [pick.md](pick.md)                       | choose frames from a measured folder                        |
| edit           | [edit.md](edit.md)                       | resize, remove background, size strip, anchors              |
| pack           | [pack.md](pack.md)                       | sprite sheet, atlas, engine export                          |
| animate        | [animate.md](animate.md)                 | timing, repeat counts, gif/video save                       |
| compose        | [compose.md](compose.md)                 | layers attached to points of the open set                   |
| catalog        | [catalog.md](catalog.md)                 | global catalog tabs (the data model is `../catalog.md`)     |

## Shape of a spec

1. **Purpose**: one paragraph.
2. **What the person sees**: regions and controls, and which shared component each is
   (`../component-catalog.md`).
3. **State**: what is kept, and where (project folder, catalog, server job).
4. **Routes**: the route files; the contract is `apps/asset-workbench-api/schema/`, not copied here.
5. **Code map**: the files to open first.
6. **Decisions and open**: what a design canvas picked, what was rejected, what is unbuilt.

## Keeping them true

- Record what code does not say: why, what was rejected, what is open. Link, do not copy.
- A change to a section's behaviour updates its spec in the same commit.
- Paths are relative to the repo root. `static/` below is
  `apps/asset-workbench/src/asset_workbench/ui/static/`; `sw-static/` is
  `libs/sprite-workbench/src/sprite_workbench/ui/static/`.
