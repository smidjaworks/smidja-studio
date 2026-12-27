# frame-warper

Lay flat pictures on the floor or a wall of an isometric room, or pull their four corners
anywhere.

A rug is easy to draw from straight above and a sign from straight in front. In a room seen from
a high corner both lie at an angle. `warp-frames` brings the flat drawing to that angle: say how
many tiles it covers, and it works out where the corners go. The same sign hangs on the left wall
and on the right one, and its writing reads the right way on both, which a mirrored copy's does
not. Four corners of your own work too, and so does the way back: a carpet out of a drawn room,
made straight.

It comes last, on a picture that is cut out already:

```
remove-background -> cutouts/ -> warp-frames -> warped/ -> pack-sprites
```

It shows nothing that is not in the drawing. A rug stays as flat as paper, and a table or a
character seen from another side has to be drawn again.

## Setup

```powershell
cd tools/frame-warper
uv sync
```

## Usage

```powershell
# A rug over 3 by 3 tiles of a floor whose tiles are 120x60 on the screen, into warped/rug/
uv run warp-frames art/rug --floor 3x3 --tile 120x60

# A sign one and a half tiles wide, on each wall
uv run warp-frames art/sign --wall left --wide 1.5 --tile 120x60 -o warped/sign-left
uv run warp-frames art/sign --wall right --wide 1.5 --tile 120x60 -o warped/sign-right

# Four corners of your own
uv run warp-frames art/sign --corners 0,20 90,0 90,60 0,88

# A carpet out of a drawn room, made straight
uv run warp-frames art/inn --from 480,196 750,330 480,466 210,330 --to 512x512
```

## Examples

[`examples/`](examples/README.md) runs each of these on two small drawings, with what they
printed.

## How it decides

**On the floor** (`--floor 3x2`) the drawing covers 3 tiles along the right wall and 2 along the
left one. Its top left corner lies in the room's far corner, its top edge along the right wall.
`--tile` is one tile as it is on the screen, `120x60` or `64x32`. It has no default, because a
wrong one would only look a little off.

**On a wall** (`--wall left`, `--wide 1.5`) the upright edges stay upright and the others follow
the wall. The height follows from the drawing's shape. A tile's own length is 60 pixels across on
a wall of 120×60 tiles, but 73 pixels high, because the floor is seen at a sharper angle than the
wall; so a square drawing one tile wide comes out 73 pixels high and looks square. `--high` sets
the height in pixels instead.

In both cases the middle of the picture made is the middle of the tiles, or of the piece of wall,
that it covers. That is the point to place it by.

**Four corners** (`--corners`) go round clockwise from the top left. Corners that cross, make a
dent or lie on one line are refused, and so are ones that go round the other way, which would
mirror the drawing. The picture made is the box round them, and the manifest says where that box
begins (`at`).

**Pixels** are copied as they are. Every pixel of the result asks which point of the drawing lies
there, so none is left empty, no colour is new, and floor tiles laid side by side leave no gap
and share no pixel. `--resample smooth` blends instead, for painted art. Give the tool the
drawing at its full size: it shrinks and tilts in one go, and a drawing shrunk before loses twice.

A folder's `anchors.json` (the pivots and boxes `pack-sprites` carries) is not copied: the pixels
moved, so its numbers would not fit them. The command says so.

## Options

One of `--floor`, `--wall`, `--corners` and `--to` is required.

| flag           | default           |                                                                                    |
| -------------- | ----------------- | ---------------------------------------------------------------------------------- |
| `input`        | —                 | folder of pictures                                                                 |
| `--floor`      |                   | lie on the floor, `WxD` tiles: along the right wall, along the left one            |
| `--wall`       |                   | hang on the `left` or the `right` wall                                             |
| `--corners`    |                   | where the four corners go, `X,Y` each, clockwise from the top left                 |
| `--to`         |                   | with `--from`: made flat, at this size, `WxH`                                      |
| `--tile`       |                   | one tile of the floor on the screen, `WxH`; needed by `--floor` and `--wall`       |
| `--wide`       |                   | with `--wall`: how many tiles wide it hangs                                        |
| `--high`       | from the drawing  | with `--wall`: its height in pixels                                                |
| `--from`       | the whole picture | take only what lies between these four corners of it                               |
| `--resample`   | `nearest`         | `nearest` copies pixels as they are, `smooth` blends them                          |
| `-o, --output` | `warped/<folder>` | output folder                                                                      |
| `--sort`       | `natural`         | `natural`, `name`, `mtime`, `none`                                                 |
| `--dry-run`    | off               | report what would change, write nothing                                            |
| `--force`      | off               | write to a non-empty folder, replacing the last run                                |
| `-q, --quiet`  | off               | no progress or summary output                                                      |

A corner that starts with a minus is joined with `=`, and the flag is said again for the ones
after it (`--corners=-5,10 --corners 80,0 90,60 0,70`), or it would read as a flag. Two pictures
that share a name (`a.png`, `a.webp`) are refused, since each is written as its name's PNG.

## Output

```
warped/
  rug/
    rug.png
    manifest.json
```

Every picture is written as a PNG under its own name. `manifest.json` records the folder read (as
a path from the manifest's own folder), under `warp` the `way` it was said, the `resample`, where
the result begins (`at`), and each picture's corners and map, whether an `anchors.json` was left
behind, and per picture its `source`, `file`, `corners`, and `from` and `to` sizes.

A folder that is not empty is refused without `--force`. With it, the pictures an earlier run left there
(those its `manifest.json` lists) are replaced by the new ones once these are written, so a shorter
run does not leave the longer one's between them. Any other file stays, and a
note counts the pictures no manifest says this command wrote, as a run that was stopped leaves them.
The summary, and `--dry-run`, say how many files of the last run go. Refused with `--force` too: the
folder the pictures are read from, and a folder whose `manifest.json` is another command's.

## As a library

```python
from PIL import Image

from frame_warper import warp_set, warp_settings

settings = warp_settings({"wall": "left", "wide": 1.5, "tile": [120, 60]})
(sign,), info = warp_set([Image.open("art/sign/sign.png")], settings)
```

`info["moves"]` says for each picture how its pixels moved, as the nine numbers of a 3×3 matrix,
row by row: a point `(x, y)` lands at `((a·x + b·y + c) / w, (d·x + e·y + f) / w)`, with
`w = g·x + h·y + i`. A caller moves its marks by it. `warp_folder` is what the command does.

Corners, a size or a set it cannot work with raises a `WarpError`: a `ValueError` that also
carries a stable `code`, the sentence's `template` and its `params`.

## Tests

```powershell
uv run pytest
```
