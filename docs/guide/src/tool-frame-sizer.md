# frame-sizer

frame-sizer keeps a character the same size from frame to frame. Frames cut from a video, or painted one by one by an image model, seldom hold the character at one height: the camera zooms a little, or the model draws one frame a head taller. Played back, the sprite seems to shrink for a moment. frame-sizer measures the character in every frame, tells you which frames are off, and brings them back to the set's height with the feet on one line. It can also bring a whole set to one size, such as 32 by 32, put pixel art back on the grid it was painted on, and cut every frame down to the box around the character.

It works on *cutouts*: frames with the background already taken out, as [`background-remover`](tool-background-remover.md) writes them, because the character is whatever the background removal kept. Run it after background-remover (and [`sprite-cleaner`](tool-sprite-cleaner.md), if you use it) and before [`sprite-packer`](tool-sprite-packer.md) or [`animation-builder`](tool-animation-builder.md).

## Setting it up

The tools run from the project's repository. You need it cloned to your disk (the [overview](index.md#install) shows how) and [uv](https://docs.astral.sh/uv/), which runs them. Each tool is a project of its own, so install it once from its folder:

```
cd tools/frame-sizer
uv sync
```

Then run the commands below from that folder.

## Which frames are off?

Give it a folder of cutouts and nothing else, and it only looks:

```
uv run size-frames cutouts/fox-girl
```

It prints a line per frame: the character's height in pixels, and how far that is from the set's own height (the median of all frames), as a percentage. A frame more than 10% off is marked `off`, and the last line says how many there are. Nothing is written.

10% is what most sets need. `--flag 4` looks closer, and `--target 64` compares every frame with a height you choose instead of the median.

## Bringing them to one height

Add `--normalise` and it fixes what it found:

```
uv run size-frames cutouts/fox-girl --normalise
```

Each frame marked off is scaled to the set's height, then moved so its feet stand on the same row as the other frames'. The frames that were already fine keep every pixel. The result goes into `sized/fox-girl/`, one picture per frame under its old name, ready for sprite-packer.

Some frames are short on purpose: a crouch, a landing. Name them with `--keep` and they are left alone. Frames count from 1, so `--keep 4,9` leaves the fourth and the ninth. `--rescale 2` does the opposite and rescales a frame even though it was inside the band.

When a camera zoomed out partway through a clip, the median may already be the wrong height. `--reference 1` uses the first frame's height as the target instead, so the frames that shrank grow back to it.

Feet are the usual line to keep, since a character stands on the ground. `--anchor centre` or `--anchor top` keeps the middle or the top of the character still instead, which suits something floating. The frames keep their size, so a frame scaled up is cut off at the edge; `--grow` lets every frame grow to fit the largest.

## Bringing a set to one size

`--to` brings every frame to one size:

```
uv run size-frames cutouts/slime --to 32x32 --anchor feet
```

The set is handled as one, so a walk stays steady:

1. Pixel art is put back on its grid first. An image model asked for pixel art paints each art pixel as a soft block of screen pixels; the tool finds the block size and turns each block back into one pixel.
2. The set is cropped to the smallest box that holds the character in every frame. `--no-trim` keeps the whole frame instead.
3. That box is scaled into the size. `--fit pad` (the default) fits it inside and fills the rest with transparency, `--fit crop` fills the size and cuts what spills over, and `--fit stretch` ignores the proportions. `--anchor feet` stands the character on the bottom edge; the default centres it.

`--to art` stops after the first two steps and gives you the art at the size it was painted at. For a render that is not pixel art, add `--resample smooth`, which blends pixels instead of keeping them hard.

When the scale does not divide evenly, some pixels come out wider than others. The tool says so in a note and names a size that keeps them even.

## Cutting the frames to the character

`--crop` cuts every frame to one box:

```
uv run size-frames cutouts/fox-girl --crop character
```

`character` finds the box that holds the character in every frame, so the frames still line up, and keeps 4 pixels of room around it. `--room 0` cuts tight; a larger number keeps more. `everything` takes every pixel that is not see-through, stray specks too. You can also give the box yourself, as x, y, width and height: `--crop 20,4,88,120`.

When the character travels through the picture, as in a jump, each frame needs the box at a place of its own: that is [`frame-placer`](tool-frame-placer.md). A picture that has to lie on a floor or hang on a wall in perspective is work for [`frame-warper`](tool-frame-warper.md).

The frames come out the size of the box. `--after fit` scales the cut back up to the frames' own size instead, and `--after centre` keeps its pixels and puts it in the middle of a frame of the old size, which keeps a sheet's cells the same.

## Options

| Option         | Default                       | Meaning                                             |
| -------------- | ----------------------------- | --------------------------------------------------- |
| `input`        |                               | a folder of cutouts                                 |
| `-o, --output` | `sized/<folder>`              | where the frames are written                        |
| `--normalise`  | off                           | bring the frames to one height                      |
| `--to`         |                               | bring the set to one size: `64x64`, `32`, or `art`  |
| `--crop`       |                               | cut to one box: `character`, `everything`, or yours |
| `--after`      | `keep`                        | with `--crop`: `keep`, `fit` or `centre`            |
| `--room`       | 4                             | with `--crop`: pixels kept around the character     |
| `--anchor`     | `feet`; `centre` with `--to`  | the line that stays put: `feet`, `centre`, `top`    |
| `--resample`   | `nearest`; `snap` with `--to` | `nearest` or `smooth`; `--to` also `snap`           |
| `--flag`       | 10                            | how many percent off counts as off                  |
| `--target`     | the median                    | the height to bring frames to, in pixels            |
| `--reference`  |                               | use this frame's height as the target               |
| `--keep`       |                               | frames to leave alone, like `4,9`                   |
| `--rescale`    |                               | frames to rescale even though inside the band       |
| `--grow`       | off                           | let the frames grow to hold the largest             |
| `--fit`        | `pad`                         | with `--to`: `pad`, `crop` or `stretch`             |
| `--no-trim`    | off                           | with `--to`: keep the whole frame                   |
| `--sort`       | `natural`                     | frame order: `natural`, `name`, `mtime`, `none`     |
| `--dry-run`    | off                           | say what would change, write nothing                |
| `--force`      | off                           | write into a used folder, replacing the last run    |
| `-q, --quiet`  | off                           | no progress or summary; errors still print          |

## What it writes

```
sized/
  fox-girl/
    frame_000005_t0.208s.png
    ...
    manifest.json
```

Every frame is written as a PNG under its own name. `manifest.json` records the folder that was read, what was done, and for each frame its size before and after and how much it was scaled.

To run it again into the same folder, add `--force`. The frames the last run put there are replaced by the new ones, so a shorter run leaves none of the old ones behind, and your own files in the folder are left alone. The command tells you how many old files it took out, and `--dry-run` tells you how many it would, so you notice when you named the wrong folder. If a run was stopped halfway, the frames it had written stay too, and a note tells you how many other pictures are there so you can clear them out yourself. Two folders are always refused, even with `--force`: the one your frames are read from, and one that holds the `manifest.json` of another tool.

A frame with no see-through pixels has not had its background removed, so the tool cannot tell the character from the background and measures the whole frame. It tells you how many such frames it found; run background-remover on them first.

If the folder holds anchors placed in Smidja Studio's [edit](app-edit.md) (an `anchors.json`: where the character stands and where it can be hit), they are not copied, because the frames moved and the marks would no longer fit them. The tool says so; place them again on the new frames.

The examples page shows each of these commands run on the sample cutouts, with what they printed.
