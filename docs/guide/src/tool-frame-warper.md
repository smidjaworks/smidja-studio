# frame-warper

frame-warper puts a flat drawing in perspective. A rug is easy to draw from straight above and a sign from straight in front, but in a game that looks into a room from a high corner both have to lie at an angle. You say where the thing goes, on the floor or on a wall and over how many tiles, and the tool works out the angle. The same sign can hang on the left wall and on the right one, and you can read it on both.

It can also put the four corners of a picture anywhere you like, as the distort tool of a picture editor does, and it can go the other way: take a carpet out of a drawn room and make it flat.

It shows nothing that is not in the drawing. A rug stays as flat as paper, and a table seen from another side has to be drawn again.

Run it last, on a picture that is cut out already ([`background-remover`](tool-background-remover.md)), and at its full size. It shrinks and tilts in one go, and a drawing shrunk before that loses twice.

## Setting it up

The tools run from the project's repository. You need it cloned to your disk (the [overview](index.md#install) shows how) and [uv](https://docs.astral.sh/uv/), which runs them. Each tool is a project of its own, so install it once from its folder:

```
cd tools/frame-warper
uv sync
```

Then run the commands below from that folder.

## On the floor

```
uv run warp-frames art/rug --floor 3x2 --tile 120x60
```

`--floor` says how many tiles the drawing covers, along the right wall and along the left one. Parts of a tile are fine: `1.5x1`. The drawing's top left corner lies in the room's far corner.

`--tile` is one tile of your game's floor as it looks on the screen, width by height. You always have to say it, because a wrong one would only look a little off.

## On a wall

```
uv run warp-frames art/sign --wall left --wide 1.5 --tile 120x60
```

`--wide` is how many tiles of the wall it takes. Its height follows from the drawing's shape, so a square drawing still looks square. `--high 80` sets the height in pixels instead. Upright edges stay upright.

In both cases the middle of the picture you get is the middle of the tiles it covers, which is the point to place it by in the game.

## Four corners

```
uv run warp-frames art/sign --corners 0,20 90,0 90,60 0,88
```

The corners go round clockwise: top left, top right, bottom right, bottom left. Corners that cross or make a dent are refused. When one starts with a minus, join it with `=` and say the option again for the ones after it: `--corners=-5,10 --corners 80,0 90,60 0,70`.

## Made flat again

```
uv run warp-frames art/inn --from 480,196 750,330 480,466 210,330 --to 512x512
```

`--from` names four corners in the picture itself, and only what lies between them is taken. `--to` is the size it comes out at. Details that were drawn small stay coarse.

`--from` works with the floor, a wall and four corners too, to use only a part of a drawing.

## Pixels

Pixels are copied as they are, so pixel art keeps its colours and hard edges, and floor tiles laid side by side leave no gap. For painted art add `--resample smooth`, which blends them.

## Options

| Option         | Default           | Meaning                                                               |
| -------------- | ----------------- | --------------------------------------------------------------------- |
| `input`        |                   | the folder of pictures                                                |
| `--floor`      |                   | lie on the floor: tiles along the right wall and the left, like `3x2` |
| `--wall`       |                   | hang on the `left` or the `right` wall                                |
| `--corners`    |                   | where the four corners go, clockwise from the top left                |
| `--to`         |                   | with `--from`: made flat, at this size                                |
| `--tile`       |                   | one tile of the floor on the screen, like `120x60`                    |
| `--wide`       |                   | with `--wall`: how many tiles wide                                    |
| `--high`       | from the drawing  | with `--wall`: the height in pixels                                   |
| `--from`       | the whole picture | take only what lies between these four corners                        |
| `--resample`   | `nearest`         | `nearest` copies pixels as they are, `smooth` blends them             |
| `-o, --output` | `warped/<folder>` | the output folder                                                     |
| `--sort`       | `natural`         | picture order: `natural`, `name`, `mtime`, `none`                     |
| `--dry-run`    | off               | say what would change, write nothing                                  |
| `--force`      | off               | write into a used folder, replacing the last run                      |
| `-q, --quiet`  | off               | no progress or summary; errors still print                            |

You have to say one of `--floor`, `--wall`, `--corners` and `--to`.

## What it writes

```
warped/
  rug/
    rug.png
    manifest.json
```

Every picture is written as a PNG under its own name. `manifest.json` records the folder, what was asked, and for each picture where its corners went.

To run it again into the same folder, add `--force`. The pictures the last run put there are replaced by the new ones, so a shorter run leaves none of the old ones behind, and your own files in the folder are left alone. The command tells you how many old files it took out, and `--dry-run` tells you how many it would, so you notice when you named the wrong folder. If a run was stopped halfway, the pictures it had written stay too, and a note tells you how many other pictures are there so you can clear them out yourself. Two folders are always refused, even with `--force`: the one your pictures are read from, and one that holds the `manifest.json` of another tool.

If the folder holds anchors placed in Smidja Studio's [edit](app-edit.md) (an `anchors.json`), they are not copied, because the marks would no longer fit. In the app itself `warp_frames` moves them along (see [What an agent can do](app-agent-tools.md#sprites)), and the recipe **picture to game piece** has a step for it.

The examples page shows each of these commands run on a drawn rug and a drawn sign.
