# frame-placer

frame-placer cuts every frame to a box of one size and lets you say, frame by frame, where the box is. It is for a character that travels through the picture. In a clip of a jump she leaves the ground and comes back; in the game the engine moves the sprite up and down, so on the sheet she has to stay where she is. You move the box with her.

[`frame-sizer`](tool-frame-sizer.md) cuts too, but with one box for the whole set, and it can bring every frame to one height, which would stretch a crouch until it is as tall as a stand. frame-placer changes no size: a pixel it keeps is the pixel it was.

Run it on cutouts, after [`background-remover`](tool-background-remover.md) (and [`sprite-cleaner`](tool-sprite-cleaner.md), if you use it) and before frame-sizer.

## Setting it up

The tools run from the project's repository. You need it cloned to your disk (the [overview](index.md#install) shows how) and [uv](https://docs.astral.sh/uv/), which runs them. Each tool is a project of its own, so install it once from its folder:

```
cd tools/frame-placer
uv sync
```

Then run the commands below from that folder.

## A place for each frame

```
uv run place-frames cutouts/jump --size 544x575 --at 0,383 0,257 0,82 0,209 0,383
```

`--size` is the box, width by height. `--at` takes its top left corner in each frame, in pixels from the frame's own top left, one after another in the frames' order. Here the box starts low, rises with her and comes down again.

To find the numbers, look where her feet stand in each frame: the box's bottom edge goes on that row for a frame on the ground, and as much lower or higher as you want her to hang in the air.

One place serves every frame:

```
uv run place-frames cutouts/walk --size 675x675 --at 30,29
```

Any other count is refused, so a forgotten number never shifts the rest.

## A box that reaches past the frame

A box may start outside the frame or end past it. What lies there is see-through, which is a way to give a tight set some room:

```
uv run place-frames cutouts/walk --size 140x140 --at=-6,-6
```

Write a place that starts with a minus with `=`, as here, or it reads as an option. The tool says how many boxes reach past their frame. A box that would show nothing of its frame is refused.

## Options

| Option         | Default           | Meaning                                                              |
| -------------- | ----------------- | -------------------------------------------------------------------- |
| `input`        |                   | the folder of frames                                                 |
| `--size`       |                   | the box, like `544x575`; you have to say it                          |
| `--at`         |                   | its top left corner in each frame, like `0,383`, or one for them all |
| `-o, --output` | `placed/<folder>` | the output folder                                                    |
| `--sort`       | `natural`         | frame order: `natural`, `name`, `mtime`, `none`                      |
| `--dry-run`    | off               | say what would change, write nothing                                 |
| `--force`      | off               | write into a used folder, replacing the last run                     |
| `-q, --quiet`  | off               | no progress or summary; errors still print                           |

## What it writes

```
placed/
  jump/
    jump_0.png
    ...
    manifest.json
```

Every frame is written as a PNG under its own name. `manifest.json` records the folder, the box, and for each frame where its box was.

To run it again into the same folder, add `--force`. The frames the last run put there are replaced by the new ones, so a shorter run leaves none of the old ones behind, and your own files in the folder are left alone. The command tells you how many old files it took out, and `--dry-run` tells you how many it would, so you notice when you named the wrong folder. If a run was stopped halfway, the frames it had written stay too, and a note tells you how many other pictures are there so you can clear them out yourself. Two folders are always refused, even with `--force`: the one your frames are read from, and one that holds the `manifest.json` of another tool.

If the folder holds anchors placed in Smidja Studio's [edit](app-edit.md) (an `anchors.json`), they are not copied, because the marks would no longer fit. In the app itself `place_frames` moves them along (see [What an agent can do](app-agent-tools.md#sprites)), and the recipe **pixel clip to sheet** has a step for it.

The examples page shows each of these commands run on the sample cutouts.
