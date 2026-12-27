# frame-placer

Cut every frame of a folder to a box of one size, each frame at a place of its own.

`size-frames --crop` cuts every frame to the same box, so what moves in the clip moves in the
sheet. A jump is the other case. Its clip is tall and the character crosses it, but in the game
the engine moves the sprite, so on the sheet she has to stay where she is. `place-frames` keeps
the box's size and moves the box with her, frame by frame, to where you say. Bringing the frames
to one height instead (`size-frames --normalise`) would stretch her crouch.

It sits between `remove-background` and `size-frames` in the chain:

```
remove-background -> cutouts/ -> place-frames -> placed/ -> size-frames -> sized/
```

## Setup

```powershell
cd tools/frame-placer
uv sync
```

## Usage

```powershell
# A jump of five frames: the box goes up with her and down again, into placed/jump/
uv run place-frames cutouts/jump --size 544x575 --at 0,383 0,257 0,82 0,209 0,383

# One place for every frame
uv run place-frames cutouts/walk --size 675x675 --at 30,29

# Room on every side: the box starts outside the frame
uv run place-frames cutouts/walk --size 140x140 --at=-6,-6
```

## Examples

[`examples/`](examples/README.md) runs each of these on a set cut from a short clip, with what
they printed.

## How it decides

It does not: you say where the box is. `--at` takes the box's top-left corner in each frame, as
`X,Y` in the frame's own pixels, in the frames' order. There is one for each frame, or a single
one for all of them; any other number is refused.

Nothing is scaled or smoothed: a pixel kept is the pixel it was. A box may reach past its frame,
and what lies there is see-through; the command says how many do. A box that shows nothing of its
frame is refused, since that is a slip. On the command line a place that starts with a minus is
joined with `=` (`--at=-6,-6`), or it would read as a flag.

A folder's `anchors.json` (the pivots and boxes `pack-sprites` carries) is not copied: the frames
moved, so its numbers would not fit them. The command says so.

## Options

| flag           | default           |                                                                |
| -------------- | ----------------- | -------------------------------------------------------------- |
| `input`        | —                 | folder of frames                                               |
| `--size`       | required          | the box's size, `WxH`; every frame comes out at it             |
| `--at`         | required          | the box's top-left corner in each frame, `X,Y`, or one for all |
| `-o, --output` | `placed/<folder>` | output folder                                                  |
| `--sort`       | `natural`         | `natural`, `name`, `mtime`, `none`                             |
| `--dry-run`    | off               | report what would change, write nothing                        |
| `--force`      | off               | write to a non-empty folder, replacing the last run            |
| `-q, --quiet`  | off               | no progress or summary output                                  |

Two frames that share a name (`a.png`, `a.webp`) are refused, since each is written as its name's
PNG.

## Output

```
placed/
  jump/
    jump_0.png
    ...
    manifest.json
```

Every frame is written as a PNG under its own name. `manifest.json` records the folder read (as a
path from the manifest's own folder), under `place` the box's `size`, each frame's place (`at`),
how many boxes reach `outside` and each frame's move, whether an `anchors.json` was left behind,
and per frame its `source`, `file`, `at`, and `from` and `to` sizes.

A folder that is not empty is refused without `--force`. With it, the frames an earlier run left there
(those its `manifest.json` lists) are replaced by the new ones once these are written, so a shorter
run does not leave the longer one's between them. Any other file stays, and a
note counts the pictures no manifest says this command wrote, as a run that was stopped leaves them.
The summary, and `--dry-run`, say how many files of the last run go. Refused with `--force` too: the
folder the frames are read from, and a folder whose `manifest.json` is another command's.

## As a library

```python
from PIL import Image

from frame_placer import place_set, place_settings

frames = [Image.open(f"cutouts/jump/jump_{i}.png") for i in range(3)]
settings = place_settings({"size": [544, 575], "at": [[0, 383], [0, 82], [0, 383]]})
placed, info = place_set(frames, settings)
```

`info["moves"]` says for each frame how its pixels moved, `[sx, sy, dx, dy]` (a point at x lands
at x·sx + dx), as frame-sizer's crop does; a caller moves its marks by it. `place_folder` is what
the command does.

A size, a place or a set it cannot work with raises a `PlaceError`: a `ValueError` that also
carries a stable `code`, the sentence's `template` and its `params`.

## Tests

```powershell
uv run pytest
```
